package control

import (
	"context"
	"crypto/subtle"
	"encoding/json"
	"net"
	"net/http"
	"strings"
	"time"
)

// Server is the local switch for the director agent. It listens on 127.0.0.1 only.
type Server struct {
	Addr      string
	Secret    string
	Version   string
	MatchID   string
	ObsStatus func() string
	Scene     func(context.Context) (string, error)
	CutArmed  func() bool
	TechPause func(context.Context) bool
	Refresh   func(context.Context) error
	Shutdown  func()
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/v1/health", s.health)
	mux.HandleFunc("/v1/shutdown", s.shutdown)
	mux.HandleFunc("/v1/overlay/refresh", s.refresh)
	return mux
}

func (s *Server) Serve(ctx context.Context) error {
	addr := s.Addr
	if addr == "" {
		addr = "127.0.0.1:27110"
	}
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		return err
	}
	if !strings.HasPrefix(ln.Addr().String(), "127.0.0.1:") && ln.Addr().String() != "127.0.0.1" {
		_ = ln.Close()
		return errListenNotLocal
	}
	srv := &http.Server{Handler: s.Handler(), ReadHeaderTimeout: 3 * time.Second}
	go func() {
		<-ctx.Done()
		shut, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		defer cancel()
		_ = srv.Shutdown(shut)
	}()
	err = srv.Serve(ln)
	if err == http.ErrServerClosed {
		return nil
	}
	return err
}

var errListenNotLocal = errLocal("control port is not local")

type errLocal string

func (e errLocal) Error() string { return string(e) }

func (s *Server) allowed(r *http.Request) bool {
	got := r.Header.Get("X-STK-Control")
	if got == "" || s.Secret == "" {
		return false
	}
	return subtle.ConstantTimeCompare([]byte(got), []byte(s.Secret)) == 1
}

func (s *Server) health(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet || !s.allowed(r) {
		http.Error(w, "forbidden", http.StatusForbidden)
		return
	}
	scene := ""
	if s.Scene != nil {
		name, err := s.Scene(r.Context())
		if err == nil {
			scene = name
		}
	}
	cut := false
	if s.CutArmed != nil {
		cut = s.CutArmed()
	}
	pause := false
	if s.TechPause != nil {
		pause = s.TechPause(r.Context())
	}
	status := ""
	if s.ObsStatus != nil {
		status = s.ObsStatus()
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"status":     "ok",
		"version":    s.Version,
		"match_id":   s.MatchID,
		"obs":        status,
		"scene":      scene,
		"cut_armed":  cut,
		"tech_pause": pause,
	})
}

func (s *Server) shutdown(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost || !s.allowed(r) {
		http.Error(w, "forbidden", http.StatusForbidden)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"status": "stopping"})
	if s.Shutdown != nil {
		s.Shutdown()
	}
}

func (s *Server) refresh(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost || !s.allowed(r) {
		http.Error(w, "forbidden", http.StatusForbidden)
		return
	}
	if s.CutArmed != nil && s.CutArmed() {
		writeJSON(w, http.StatusConflict, map[string]any{"error": "cut_armed"})
		return
	}
	scene := ""
	if s.Scene != nil {
		name, err := s.Scene(r.Context())
		if err != nil {
			writeJSON(w, http.StatusConflict, map[string]any{"error": "scene"})
			return
		}
		scene = name
	}
	pause := false
	if s.TechPause != nil {
		pause = s.TechPause(r.Context())
	}
	if scene == "ingame" && !pause {
		writeJSON(w, http.StatusConflict, map[string]any{"error": "wait_scene", "scene": scene})
		return
	}
	if s.Refresh != nil {
		if err := s.Refresh(r.Context()); err != nil {
			writeJSON(w, http.StatusBadGateway, map[string]any{"error": "refresh"})
			return
		}
	}
	writeJSON(w, http.StatusOK, map[string]any{"status": "refreshed"})
}

func writeJSON(w http.ResponseWriter, code int, body map[string]any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(body)
}
