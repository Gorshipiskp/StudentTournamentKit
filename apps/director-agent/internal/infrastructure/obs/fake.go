package obs

import (
	"context"
	"sync"
)

// FakeOBS in-memory scene store for CI / GATE without OBS Studio.
type FakeOBS struct {
	mu        sync.Mutex
	scene     string
	status    string
	refreshes int
}

func NewFakeOBS(initialScene string) *FakeOBS {
	if initialScene == "" {
		initialScene = "waiting"
	}
	return &FakeOBS{scene: initialScene, status: "disconnected"}
}

func (f *FakeOBS) Connect(ctx context.Context) error {
	_ = ctx
	f.mu.Lock()
	defer f.mu.Unlock()
	f.status = "connected"
	return nil
}

func (f *FakeOBS) Close() error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.status = "disconnected"
	return nil
}

func (f *FakeOBS) RefreshOverlay(ctx context.Context) error {
	_ = ctx
	f.mu.Lock()
	f.refreshes++
	f.mu.Unlock()
	return nil
}

func (f *FakeOBS) GetCurrentProgramScene(ctx context.Context) (string, error) {
	_ = ctx
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.scene, nil
}

func (f *FakeOBS) SetCurrentProgramScene(ctx context.Context, scene string) error {
	_ = ctx
	f.mu.Lock()
	defer f.mu.Unlock()
	f.scene = scene
	return nil
}

// Transition / studio ops are no-ops: GATE and --fake-obs have no OBS Studio (F7).
func (f *FakeOBS) SetCurrentSceneTransition(ctx context.Context, name string) error {
	_ = ctx
	_ = name
	return nil
}

func (f *FakeOBS) SetCurrentSceneTransitionDuration(ctx context.Context, durationMs int) error {
	_ = ctx
	_ = durationMs
	return nil
}

func (f *FakeOBS) StudioModeEnabled(ctx context.Context) (bool, error) {
	_ = ctx
	return false, nil
}

func (f *FakeOBS) SetCurrentPreviewScene(ctx context.Context, scene string) error {
	_ = ctx
	_ = scene
	return nil
}

func (f *FakeOBS) TriggerStudioModeTransition(ctx context.Context) error {
	_ = ctx
	return nil
}

func (f *FakeOBS) Status() string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.status
}

// Scene returns current scene (test helper).
func (f *FakeOBS) Scene() string {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.scene
}
