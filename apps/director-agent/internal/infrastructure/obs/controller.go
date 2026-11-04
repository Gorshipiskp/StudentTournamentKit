package obs

import "context"

const (
	// TransitionSTK is the branded OBS transition name (TZ017 F4).
	TransitionSTK = "STK"
	// TransitionFade is the fallback when STK is missing.
	TransitionFade = "Fade"
)

// Controller is the OBS control surface used by the reconciler.
// Real OBS WebSocket v5 or FakeOBS for CI.
type Controller interface {
	Connect(ctx context.Context) error
	Close() error
	GetCurrentProgramScene(ctx context.Context) (string, error)
	SetCurrentProgramScene(ctx context.Context, scene string) error
	Status() string // connected | disconnected

	// SetCurrentSceneTransition selects a transition by name (STK, else Fade).
	SetCurrentSceneTransition(ctx context.Context, name string) error
	SetCurrentSceneTransitionDuration(ctx context.Context, durationMs int) error
	StudioModeEnabled(ctx context.Context) (bool, error)
	SetCurrentPreviewScene(ctx context.Context, scene string) error
	TriggerStudioModeTransition(ctx context.Context) error
}
