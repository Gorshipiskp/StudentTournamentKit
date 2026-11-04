package obs

import (
	"context"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"github.com/bestcstournaments/director-agent/internal/domain"
	"github.com/bestcstournaments/director-agent/internal/infrastructure/logx"
)

const (
	inputOverlay   = "STK Overlay"
	inputMusic     = "STK Music"
	inputCS2Local  = "CS2 local"
	inputCS2Remote = "CS2 remote"
)

// StudioSpec is what the agent should make sure exists in OBS.
type StudioSpec struct {
	MatchID    string
	OverlayURL string
	MusicFile  string
	MusicDir   string
	// Capture is "local" (game window on this PC) or "remote" (picture from another PC).
	Capture string
	SRTURL  string
}

// ResolveMusicFile picks one audio file. An explicit file wins.
// A folder is used when it contains exactly the tracks Artem dropped in.
func ResolveMusicFile(file, dir string) (string, error) {
	file = strings.TrimSpace(file)
	dir = strings.TrimSpace(dir)
	if file != "" {
		if _, err := os.Stat(file); err != nil {
			return "", fmt.Errorf("music file %s: %w", file, err)
		}
		return file, nil
	}
	if dir == "" {
		return "", nil
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		return "", fmt.Errorf("music folder %s: %w", dir, err)
	}
	var hits []string
	for _, e := range entries {
		if e.IsDir() {
			continue
		}
		switch strings.ToLower(filepath.Ext(e.Name())) {
		case ".mp3", ".wav", ".ogg", ".flac", ".m4a":
			hits = append(hits, filepath.Join(dir, e.Name()))
		}
	}
	sort.Strings(hits)
	if len(hits) == 0 {
		return "", fmt.Errorf("music folder %s has no audio file", dir)
	}
	if len(hits) > 1 {
		return "", fmt.Errorf("music folder %s has %d audio files; leave one", dir, len(hits))
	}
	return hits[0], nil
}

type sceneItem struct {
	ID      int
	Source  string
	Enabled bool
	Index   int
}

type studioAPI interface {
	listScenes(ctx context.Context) ([]string, error)
	createScene(ctx context.Context, name string) error
	listSceneItems(ctx context.Context, scene string) ([]sceneItem, error)
	inputExists(ctx context.Context, name string) (bool, error)
	getInputSettings(ctx context.Context, name string) (map[string]any, error)
	createInput(ctx context.Context, scene, name, kind string, settings map[string]any, enabled bool) error
	setInputSettings(ctx context.Context, name string, settings map[string]any) error
	createSceneItem(ctx context.Context, scene, source string, enabled bool) error
	removeSceneItem(ctx context.Context, scene string, itemID int) error
	setSceneItemEnabled(ctx context.Context, scene string, itemID int, enabled bool) error
	setSceneItemIndex(ctx context.Context, scene string, itemID, index int) error
	setSceneItemTransform(ctx context.Context, scene string, itemID int, transform map[string]any) error
}

// StudioReport is what EnsureStudio finished. Warnings do not stop the show.
type StudioReport struct {
	Warnings []string
}

// EnsureStudio creates the six broadcast scenes, the overlay, and the music bed.
// Safe to run again: existing game-window choice is not overwritten.
func (c *Client) EnsureStudio(ctx context.Context, spec StudioSpec) (StudioReport, error) {
	return ensureStudio(ctx, c, spec)
}

// RefreshOverlay reloads the broadcast browser page without changing its address or the scene.
func (c *Client) RefreshOverlay(ctx context.Context) error {
	reqType, data := OverlayRefreshCall()
	_, err := c.request(ctx, reqType, data)
	if err != nil {
		log.Printf("obs overlay refresh refused: %v", err)
		return err
	}
	return nil
}

// OverlayRefreshCall is the OBS button press. It must not include a new page address.
func OverlayRefreshCall() (string, map[string]any) {
	return "PressInputPropertiesButton", map[string]any{
		"inputName":    inputOverlay,
		"propertyName": "refreshnocache",
	}
}

func ensureStudio(ctx context.Context, api studioAPI, spec StudioSpec) (StudioReport, error) {
	overlayURL := strings.TrimSpace(spec.OverlayURL)
	var report StudioReport
	if overlayURL == "" {
		if spec.MatchID == "" {
			return report, fmt.Errorf("overlay url or match id required")
		}
		overlayURL = "http://127.0.0.1:5173/overlay/" + spec.MatchID
	}
	musicPath, musicErr := ResolveMusicFile(spec.MusicFile, spec.MusicDir)
	capture := strings.TrimSpace(strings.ToLower(spec.Capture))
	if capture == "" {
		capture = "local"
	}
	if capture != "local" && capture != "remote" {
		report.Warnings = append(report.Warnings, "unknown capture mode, using the game window on this PC")
		capture = "local"
	}
	if capture == "remote" && strings.TrimSpace(spec.SRTURL) == "" {
		report.Warnings = append(report.Warnings, "remote picture requested but no SRT address; keeping the game window on this PC")
		capture = "local"
	}
	log.Printf("obs studio: overlay=%s capture=%s music=%s srt=%s",
		overlayURL, capture, musicLabel(musicPath, musicErr), logx.PublicURL(spec.SRTURL))

	have, err := api.listScenes(ctx)
	if err != nil {
		return report, err
	}
	known := map[string]bool{}
	for _, name := range have {
		known[name] = true
	}
	for _, name := range domain.ProductionScenes() {
		if known[name] {
			continue
		}
		if err := api.createScene(ctx, name); err != nil {
			return report, fmt.Errorf("create scene %s: %w", name, err)
		}
		log.Printf("obs studio: created scene %s", name)
	}

	if err := ensureOverlay(ctx, api, overlayURL); err != nil {
		return report, err
	}
	if err := ensureGame(ctx, api, capture, strings.TrimSpace(spec.SRTURL)); err != nil {
		return report, err
	}
	if musicErr != nil {
		report.Warnings = append(report.Warnings, musicErr.Error())
	} else if musicPath != "" {
		if err := ensureMusic(ctx, api, musicPath); err != nil {
			return report, err
		}
	}
	for _, scene := range domain.ProductionScenes() {
		if err := raiseOverlay(ctx, api, scene); err != nil {
			return report, err
		}
	}
	return report, nil
}

func ensureOverlay(ctx context.Context, api studioAPI, url string) error {
	settings := map[string]any{
		"url":                 url,
		"width":               1920,
		"height":              1080,
		"fps":                 30,
		"shutdown":            false,
		"restart_when_active": false,
		"css":                 "body { background-color: rgba(0,0,0,0); margin: 0; overflow: hidden; }",
	}
	exists, err := api.inputExists(ctx, inputOverlay)
	if err != nil {
		return err
	}
	if !exists {
		if err := api.createInput(ctx, domain.SceneWaiting, inputOverlay, "browser_source", settings, true); err != nil {
			return fmt.Errorf("overlay: %w", err)
		}
	} else if err := updateInputIfChanged(ctx, api, inputOverlay, "url", url, settings); err != nil {
		return fmt.Errorf("overlay settings: %w", err)
	}
	for _, scene := range domain.ProductionScenes() {
		items, err := api.listSceneItems(ctx, scene)
		if err != nil {
			return err
		}
		if sceneHas(items, inputOverlay) {
			continue
		}
		if err := api.createSceneItem(ctx, scene, inputOverlay, true); err != nil {
			return fmt.Errorf("overlay on %s: %w", scene, err)
		}
	}
	return nil
}

func ensureMusic(ctx context.Context, api studioAPI, path string) error {
	settings := map[string]any{
		"local_file":          path,
		"is_local_file":       true,
		"looping":             true,
		"restart_on_activate": false,
		"close_when_inactive": true,
	}
	exists, err := api.inputExists(ctx, inputMusic)
	if err != nil {
		return err
	}
	if !exists {
		first := domain.SceneWaiting
		if err := api.createInput(ctx, first, inputMusic, "ffmpeg_source", settings, true); err != nil {
			return fmt.Errorf("music: %w", err)
		}
	} else if err := updateInputIfChanged(ctx, api, inputMusic, "local_file", path, settings); err != nil {
		return fmt.Errorf("music settings: %w", err)
	}
	for _, scene := range domain.ProductionScenes() {
		items, err := api.listSceneItems(ctx, scene)
		if err != nil {
			return err
		}
		item, ok := findItem(items, inputMusic)
		want := domain.MusicBed(scene)
		if want && !ok {
			if err := api.createSceneItem(ctx, scene, inputMusic, true); err != nil {
				return fmt.Errorf("music on %s: %w", scene, err)
			}
			continue
		}
		if !want && ok {
			if err := api.removeSceneItem(ctx, scene, item.ID); err != nil {
				return fmt.Errorf("music off %s: %w", scene, err)
			}
		}
	}
	for _, scene := range domain.ProductionScenes() {
		if !domain.MusicBed(scene) {
			continue
		}
		items, err := api.listSceneItems(ctx, scene)
		if err != nil {
			return err
		}
		item, ok := findItem(items, inputMusic)
		if !ok {
			continue
		}
		// Audio only. Failure here must not stop the show: the overlay is raised above this source next.
		_ = api.setSceneItemTransform(ctx, scene, item.ID, map[string]any{
			"scaleX": 0.0,
			"scaleY": 0.0,
		})
	}
	return nil
}

func ensureGame(ctx context.Context, api studioAPI, capture, srtURL string) error {
	exists, err := api.inputExists(ctx, inputCS2Local)
	if err != nil {
		return err
	}
	if !exists {
		if err := api.createInput(ctx, domain.SceneIngame, inputCS2Local, "game_capture", map[string]any{
			"capture_mode":   "window",
			"capture_cursor": false,
		}, capture != "remote"); err != nil {
			return fmt.Errorf("cs2 local: %w", err)
		}
	}
	if srtURL != "" {
		remoteExists, err := api.inputExists(ctx, inputCS2Remote)
		if err != nil {
			return err
		}
		settings := map[string]any{
			"is_local_file": false,
			"input":         srtURL,
			"looping":       true,
		}
		if !remoteExists {
			if err := api.createInput(ctx, domain.SceneIngame, inputCS2Remote, "ffmpeg_source", settings, capture == "remote"); err != nil {
				return fmt.Errorf("cs2 remote: %w", err)
			}
		} else if err := updateInputIfChanged(ctx, api, inputCS2Remote, "input", srtURL, settings); err != nil {
			return fmt.Errorf("cs2 remote settings: %w", err)
		}
	}
	items, err := api.listSceneItems(ctx, domain.SceneIngame)
	if err != nil {
		return err
	}
	localOn := capture != "remote"
	if item, ok := findItem(items, inputCS2Local); ok && item.Enabled != localOn {
		if err := api.setSceneItemEnabled(ctx, domain.SceneIngame, item.ID, localOn); err != nil {
			return err
		}
	}
	if item, ok := findItem(items, inputCS2Remote); ok && item.Enabled == localOn {
		if err := api.setSceneItemEnabled(ctx, domain.SceneIngame, item.ID, !localOn); err != nil {
			return err
		}
	}
	return nil
}

func raiseOverlay(ctx context.Context, api studioAPI, scene string) error {
	items, err := api.listSceneItems(ctx, scene)
	if err != nil {
		return err
	}
	item, ok := findItem(items, inputOverlay)
	if !ok {
		return nil
	}
	maxIndex := 0
	for _, other := range items {
		if other.Index > maxIndex {
			maxIndex = other.Index
		}
	}
	// OBS accepts 0..count-1. count-1 is already the top; a higher index is rejected.
	if item.Index >= maxIndex {
		return nil
	}
	target := maxIndex
	if target >= len(items) {
		target = len(items) - 1
	}
	if target < 0 || item.Index == target {
		return nil
	}
	return api.setSceneItemIndex(ctx, scene, item.ID, target)
}

// updateInputIfChanged avoids reloading a live browser or music file when nothing changed.
func updateInputIfChanged(ctx context.Context, api studioAPI, name, key, want string, settings map[string]any) error {
	current, err := api.getInputSettings(ctx, name)
	if err != nil {
		return nil
	}
	if sameSetting(current[key], want) {
		return nil
	}
	return api.setInputSettings(ctx, name, settings)
}

func musicLabel(path string, err error) string {
	if err != nil {
		return "skipped: " + err.Error()
	}
	if path == "" {
		return "off"
	}
	return path
}

func sameSetting(got any, want string) bool {
	text, ok := got.(string)
	if !ok {
		return false
	}
	if strings.EqualFold(filepath.Clean(text), filepath.Clean(want)) {
		return true
	}
	return text == want
}

func sceneHas(items []sceneItem, source string) bool {
	_, ok := findItem(items, source)
	return ok
}

func findItem(items []sceneItem, source string) (sceneItem, bool) {
	for _, item := range items {
		if item.Source == source {
			return item, true
		}
	}
	return sceneItem{}, false
}
