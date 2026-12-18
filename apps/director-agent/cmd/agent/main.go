package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/bestcstournaments/director-agent/internal/application"
	"github.com/bestcstournaments/director-agent/internal/infrastructure/logx"
	"github.com/bestcstournaments/director-agent/internal/infrastructure/obs"
	webrtcpub "github.com/bestcstournaments/director-agent/internal/infrastructure/webrtc"
	"github.com/bestcstournaments/director-agent/internal/presentation/control"
	"github.com/bestcstournaments/director-agent/internal/presentation/platform"
)

// version is set by the build: -ldflags "-X main.version=...".
var version = "dev"

func main() {
	platformBase := flag.String("platform", envOr("STK_PLATFORM_URL", "http://127.0.0.1:8000"), "Platform HTTP base (ws derived)")
	matchID := flag.String("match", envOr("STK_MATCH_ID", ""), "Match id")
	token := flag.String("token", envOr("STK_AGENT_TOKEN", "dev_agent_token_change_me"), "Agent WS token")
	fakeOBS := flag.Bool("fake-obs", false, "Use in-memory Fake OBS (CI/GATE without OBS Studio)")
	fakeWebRTC := flag.Bool("fake-webrtc", false, "Publish synthetic VP8 test pattern via Platform signaling (Pion)")
	liveWebRTC := flag.Bool("live-webrtc", false, "Publish OBS Virtual Camera via FFmpeg → Pion (TZ008); or STK_LIVE_WEBRTC=1")
	webrtcDevice := flag.String("webrtc-device", envOr("STK_WEBRTC_DEVICE", webrtcpub.DefaultWebRTCDevice), "DirectShow video device name")
	webrtcFFmpeg := flag.String("webrtc-ffmpeg", envOr("STK_WEBRTC_FFMPEG", ""), "Path to ffmpeg (default: PATH)")
	obsURL := flag.String("obs-url", envOr("STK_OBS_URL", "ws://127.0.0.1:4455"), "OBS WebSocket v5 URL")
	obsPassword := flag.String("obs-password", envOr("STK_OBS_PASSWORD", ""), "OBS WebSocket password")
	showVersion := flag.Bool("version", false, "print build id and exit")
	flag.Parse()
	if *showVersion {
		fmt.Println(version)
		os.Exit(0)
	}

	closer, logErr := logx.Setup("director-agent")
	if closer != nil {
		defer closer.Close()
	}
	if logErr != nil {
		log.Printf("log file unavailable: %v", logErr)
	}

	if *matchID == "" {
		log.Fatal("required: --match or STK_MATCH_ID")
	}
	if !claimAgentPID() {
		log.Fatal("director-agent already running")
	}
	live := *liveWebRTC || os.Getenv("STK_LIVE_WEBRTC") == "1"
	if *fakeWebRTC && live {
		log.Fatal("use either --fake-webrtc or --live-webrtc, not both")
	}

	wsURL, err := platform.BuildAgentWSURL(*platformBase, *matchID)
	if err != nil {
		log.Fatalf("platform url: %v", err)
	}

	var ctrl obs.Controller
	var obsClient *obs.Client
	if *fakeOBS {
		log.Printf("using FakeOBS")
		ctrl = obs.NewFakeOBS("waiting")
	} else {
		log.Printf("using OBS WebSocket %s", *obsURL)
		obsClient = obs.NewClient(*obsURL, *obsPassword)
		ctrl = obsClient
	}

	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()

	if err := ctrl.Connect(ctx); err != nil {
		logObsError("OBS не отвечает, программа остаётся включённой и пробует снова", err)
	}
	defer ctrl.Close()

	if obsClient != nil {
		go reconnectOBS(ctx, obsClient, *matchID, envOr("STK_OVERLAY_URL", ""), envOr("STK_MUSIC_FILE", ""), envOr("STK_MUSIC_DIR", ""), envOr("STK_CS2_CAPTURE", "local"), envOr("STK_CS2_SRT_URL", ""))
	}

	if client, ok := ctrl.(*obs.Client); ok && client.Status() == "connected" {
		spec := obs.StudioSpec{
			MatchID:    *matchID,
			OverlayURL: envOr("STK_OVERLAY_URL", ""),
			MusicFile:  envOr("STK_MUSIC_FILE", ""),
			MusicDir:   envOr("STK_MUSIC_DIR", ""),
			Capture:    envOr("STK_CS2_CAPTURE", "local"),
			SRTURL:     envOr("STK_CS2_SRT_URL", ""),
		}
		report, err := client.EnsureStudio(ctx, spec)
		for _, warning := range report.Warnings {
			log.Printf("obs studio warning: %s", warning)
		}
		if err != nil {
			log.Printf("obs studio setup failed: %v", err)
			log.Printf("agent will still switch scenes that already exist in OBS")
		} else {
			log.Printf("obs studio ready: 6 scenes, overlay above the game, music off during the round")
		}
	}

	session := &platform.Session{
		WSURL:   wsURL,
		Token:   *token,
		MatchID: *matchID,
		Version: version,
	}
	rec := application.NewReconciler(ctrl, session)
	defer rec.Stop()
	session.Reconciler = rec

	controlSrv := &control.Server{
		Addr:      "127.0.0.1:" + envOr("STK_AGENT_CONTROL_PORT", "27110"),
		Secret:    controlSecret(),
		Version:   version,
		MatchID:   *matchID,
		ObsStatus: ctrl.Status,
		Scene:     ctrl.GetCurrentProgramScene,
		CutArmed:  rec.CutArmed,
		TechPause: func(c context.Context) bool { return platformPaused(c, *platformBase, *matchID) },
		Refresh:   refreshOverlay(ctrl),
		Shutdown: func() {
			rec.Stop()
			session.CloseConn()
			cancel()
		},
	}
	go func() {
		if err := controlSrv.Serve(ctx); err != nil && ctx.Err() == nil {
			log.Printf("control server: %v", err)
		}
	}()

	if *fakeWebRTC {
		ivfPath, err := webrtcpub.DefaultIVFPath()
		if err != nil {
			log.Fatalf("fake-webrtc ivf: %v", err)
		}
		fake, err := webrtcpub.NewFakeTrackFromIVF(ivfPath)
		if err != nil {
			log.Fatalf("fake-webrtc track: %v", err)
		}
		pub := &webrtcpub.Publisher{
			PlatformBase: *platformBase,
			MatchID:      *matchID,
			Token:        *token,
			VideoTrack:   fake.Track,
		}
		go func() {
			if err := fake.Run(ctx); err != nil && ctx.Err() == nil {
				log.Printf("fake track ended: %v", err)
			}
		}()
		go func() {
			if err := pub.Run(ctx); err != nil && ctx.Err() == nil {
				log.Printf("webrtc publisher ended: %v", err)
			}
		}()
		log.Printf("fake-webrtc publisher started (signaling separate from OBS reconcile)")
	}

	if live {
		liveTrack, err := webrtcpub.NewLiveTrack(*webrtcFFmpeg, *webrtcDevice)
		if err != nil {
			log.Fatalf("live-webrtc: %v", err)
		}
		pub := &webrtcpub.Publisher{
			PlatformBase: *platformBase,
			MatchID:      *matchID,
			Token:        *token,
			VideoTrack:   liveTrack.Track,
		}
		go func() {
			if err := liveTrack.Run(ctx); err != nil && ctx.Err() == nil {
				log.Printf("live track ended: %v", err)
			}
		}()
		go func() {
			if err := pub.Run(ctx); err != nil && ctx.Err() == nil {
				log.Printf("webrtc publisher ended: %v", err)
			}
		}()
		log.Printf("live-webrtc publisher started device=%q ffmpeg=%s", liveTrack.Device, liveTrack.FFmpegPath)
	}

	log.Printf("director-agent version=%s match=%s platform=%s obs=%s fake-obs=%v fake-webrtc=%v live-webrtc=%v",
		version, *matchID, logx.PublicURL(wsURL), logx.PublicURL(*obsURL), *fakeOBS, *fakeWebRTC, live)
	if err := session.Run(ctx); err != nil && ctx.Err() == nil {
		log.Fatalf("session: %v", err)
	}
	log.Printf("shutdown")
}

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func reconnectOBS(ctx context.Context, client *obs.Client, matchID, overlayURL, musicFile, musicDir, capture, srtURL string) {
	backoff := time.Second
	const maxBackoff = 15 * time.Second
	for ctx.Err() == nil {
		if client.Status() == "connected" {
			backoff = time.Second
			select {
			case <-ctx.Done():
				return
			case <-time.After(time.Second):
				continue
			}
		}

		log.Printf("OBS ещё не запущена или порт закрыт. Повтор через %s", backoff)
		select {
		case <-ctx.Done():
			return
		case <-time.After(backoff):
		}
		if err := client.Connect(ctx); err != nil {
			logObsError("OBS reconnect failed", err)
			backoff *= 2
			if backoff > maxBackoff {
				backoff = maxBackoff
			}
			continue
		}
		log.Printf("OBS connected; configuring broadcast scenes")
		report, err := client.EnsureStudio(ctx, obs.StudioSpec{
			MatchID: matchID, OverlayURL: overlayURL, MusicFile: musicFile,
			MusicDir: musicDir, Capture: capture, SRTURL: srtURL,
		})
		for _, warning := range report.Warnings {
			log.Printf("obs studio warning: %s", warning)
		}
		if err != nil {
			logObsError("OBS studio setup failed; will retry", err)
			_ = client.Close()
			backoff = time.Second
			continue
		}
		log.Printf("obs studio ready: 6 scenes, overlay above the game, music off during the round")
		backoff = time.Second
	}
}

func logObsError(message string, err error) {
	log.Printf("\x1b[31m%s: %v\x1b[0m", message, err)
}

func claimAgentPID() bool {
	dir, err := logx.Dir()
	if err != nil {
		return true
	}
	path := filepath.Join(dir, "agent.pid")
	if raw, err := os.ReadFile(path); err == nil {
		pid, _ := strconv.Atoi(strings.TrimSpace(string(raw)))
		if pid > 0 && pid != os.Getpid() && pidAlive(pid) {
			return false
		}
	}
	if err := os.WriteFile(path, []byte(strconv.Itoa(os.Getpid())), 0o644); err != nil {
		return true
	}
	return true
}

func controlSecret() string {
	dir, err := logx.Dir()
	if err != nil {
		return ""
	}
	path := filepath.Join(dir, "director-agent.control")
	if raw, err := os.ReadFile(path); err == nil {
		secret := strings.TrimSpace(string(raw))
		if secret != "" {
			return secret
		}
	}
	buf := make([]byte, 32)
	if _, err := rand.Read(buf); err != nil {
		return ""
	}
	secret := hex.EncodeToString(buf)
	if err := os.WriteFile(path, []byte(secret), 0o600); err != nil {
		return ""
	}
	return secret
}

func refreshOverlay(ctrl obs.Controller) func(context.Context) error {
	type refresher interface {
		RefreshOverlay(context.Context) error
	}
	return func(ctx context.Context) error {
		r, ok := ctrl.(refresher)
		if !ok {
			return fmt.Errorf("obs has no overlay refresh")
		}
		return r.RefreshOverlay(ctx)
	}
}

func platformPaused(ctx context.Context, base, matchID string) bool {
	req, err := http.NewRequestWithContext(
		ctx,
		http.MethodGet,
		strings.TrimRight(base, "/")+"/api/v1/matches/"+matchID+"/overlay",
		nil,
	)
	if err != nil {
		return false
	}
	client := &http.Client{Timeout: 2 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	var body struct {
		Paused bool `json:"paused"`
		Data   struct {
			Paused bool `json:"paused"`
		} `json:"data"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&body); err != nil {
		return false
	}
	return body.Paused || body.Data.Paused
}
