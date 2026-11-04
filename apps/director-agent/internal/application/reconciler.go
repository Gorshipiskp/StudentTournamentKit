package application

import (
	"context"
	"log"
	"math"
	"sync"
	"time"

	"github.com/bestcstournaments/director-agent/internal/domain"
	"github.com/bestcstournaments/director-agent/internal/infrastructure/obs"
)

// SceneShutterCloseMS must stay equal to apps/overlay SCENE_SHUTTER_CLOSE_MS (TZ017 F5).
const SceneShutterCloseMS = 280

const overlayDelayMaxSeconds = 8.0

// cutRetryWait is how long we wait before trying a failed OBS cut again.
const cutRetryWait = time.Second

// cutRetryMax is extra tries after the first cut fails (OBS blip).
const cutRetryMax = 3

// SceneCutWait is overlay_delay_seconds×1000 + 280 ms (F5). delay 0 → 280 ms.
func SceneCutWait(delaySeconds float64) time.Duration {
	if delaySeconds != delaySeconds || delaySeconds < 0 {
		delaySeconds = 0
	}
	if delaySeconds > overlayDelayMaxSeconds {
		delaySeconds = overlayDelayMaxSeconds
	}
	ms := int(math.Round(delaySeconds * 1000))
	return time.Duration(ms+SceneShutterCloseMS) * time.Millisecond
}

// Reporter sends observed actual state to Platform.
type Reporter interface {
	ReportActual(ctx context.Context, actual domain.Actual, obsStatus string) error
}

// Reconciler applies Platform desired.scene to OBS (A12: desired is SoT).
type Reconciler struct {
	obs      obs.Controller
	reporter Reporter
	clock    Clock

	mu          sync.Mutex
	desired     domain.Desired
	cancelTimer func()
	cutGen      uint64
	cutRetries  int
	armedScene  string
	armedDelay  float64
}

func NewReconciler(ctrl obs.Controller, reporter Reporter) *Reconciler {
	return NewReconcilerWithClock(ctrl, reporter, RealClock{})
}

func NewReconcilerWithClock(ctrl obs.Controller, reporter Reporter, clock Clock) *Reconciler {
	if clock == nil {
		clock = RealClock{}
	}
	return &Reconciler{
		obs:      ctrl,
		reporter: reporter,
		clock:    clock,
		desired:  domain.Desired{Scene: domain.SceneWaiting, Stream: "off"},
	}
}

func (r *Reconciler) SetDesired(d domain.Desired) {
	r.mu.Lock()
	r.desired = d
	r.mu.Unlock()
}

func (r *Reconciler) Desired() domain.Desired {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.desired
}

func (r *Reconciler) Stop() {
	r.stopTimer()
}

func (r *Reconciler) CutArmed() bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.cancelTimer != nil
}

func (r *Reconciler) stopTimer() {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.cutGen++
	r.cutRetries = 0
	r.armedScene = ""
	r.armedDelay = 0
	if r.cancelTimer != nil {
		r.cancelTimer()
		r.cancelTimer = nil
	}
}

func (r *Reconciler) armCutTimer() {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.cancelTimer != nil {
		r.cancelTimer()
		r.cancelTimer = nil
	}
	r.cutGen++
	r.cutRetries = 0
	gen := r.cutGen
	r.armedScene = r.desired.Scene
	r.armedDelay = r.desired.OverlayDelaySeconds
	wait := SceneCutWait(r.desired.OverlayDelaySeconds)
	r.cancelTimer = r.clock.AfterFunc(wait, func() {
		if err := r.performCut(context.Background(), gen); err != nil {
			log.Printf("reconcile delayed cut: %v", err)
		}
	})
}

func (r *Reconciler) report(ctx context.Context, scene, stream string) error {
	actual := domain.Actual{Scene: scene, Stream: stream}
	if actual.Stream == "" {
		actual.Stream = "off"
	}
	if r.reporter == nil {
		return nil
	}
	if err := r.reporter.ReportActual(ctx, actual, r.obs.Status()); err != nil {
		log.Printf("report actual failed: %v", err)
		return err
	}
	return nil
}

// ApplyDesired schedules an OBS cut after overlay delay + shutter close (F5).
// On Agent restart the Platform pushes desired again — we never replay a command log.
func (r *Reconciler) ApplyDesired(ctx context.Context) error {
	d := r.Desired()
	if d.Scene == "" {
		d.Scene = domain.SceneWaiting
	}

	current, err := r.obs.GetCurrentProgramScene(ctx)
	if err != nil {
		return err
	}
	if current == d.Scene {
		r.stopTimer()
		log.Printf("reconcile: already at desired scene %q", d.Scene)
		return r.report(ctx, current, d.Stream)
	}

	r.mu.Lock()
	samePending := r.cancelTimer != nil && r.armedScene == d.Scene && r.armedDelay == d.OverlayDelaySeconds
	r.mu.Unlock()
	if samePending {
		log.Printf("reconcile: already waiting for %q", d.Scene)
		return r.report(ctx, current, d.Stream)
	}

	wait := SceneCutWait(d.OverlayDelaySeconds)
	log.Printf("reconcile: OBS scene %q → desired %q in %s", current, d.Scene, wait)
	r.armCutTimer()
	return r.report(ctx, current, d.Stream)
}

func (r *Reconciler) performCut(ctx context.Context, gen uint64) error {
	r.mu.Lock()
	if gen != r.cutGen {
		r.mu.Unlock()
		return nil
	}
	r.cancelTimer = nil
	r.armedScene = ""
	r.mu.Unlock()

	d := r.Desired()
	if d.Scene == "" {
		d.Scene = domain.SceneWaiting
	}
	current, err := r.obs.GetCurrentProgramScene(ctx)
	if err != nil {
		r.scheduleCutRetry(gen)
		return err
	}
	if current == d.Scene {
		r.mu.Lock()
		r.cutRetries = 0
		r.mu.Unlock()
		return r.report(ctx, current, d.Stream)
	}

	r.mu.Lock()
	stale := gen != r.cutGen
	r.mu.Unlock()
	if stale {
		return nil
	}

	r.prepareTransition(ctx)
	if err := r.cutProgram(ctx, d.Scene); err != nil {
		r.scheduleCutRetry(gen)
		return err
	}
	r.mu.Lock()
	r.cutRetries = 0
	r.mu.Unlock()
	log.Printf("reconcile: cut to %q", d.Scene)
	return r.report(ctx, d.Scene, d.Stream)
}

func (r *Reconciler) scheduleCutRetry(failedGen uint64) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if failedGen != r.cutGen {
		return
	}
	if r.cutRetries >= cutRetryMax {
		log.Printf("reconcile: cut to %q failed, giving up after extra tries", r.desired.Scene)
		return
	}
	r.cutRetries++
	n := r.cutRetries
	r.cutGen++
	gen := r.cutGen
	scene := r.desired.Scene
	if r.cancelTimer != nil {
		r.cancelTimer()
		r.cancelTimer = nil
	}
	r.armedScene = scene
	r.cancelTimer = r.clock.AfterFunc(cutRetryWait, func() {
		if err := r.performCut(context.Background(), gen); err != nil {
			log.Printf("reconcile retry %d: %v", n, err)
		}
	})
	log.Printf("reconcile: cut to %q failed, retry %d in %s", scene, n, cutRetryWait)
}

func (r *Reconciler) prepareTransition(ctx context.Context) {
	err := r.obs.SetCurrentSceneTransition(ctx, obs.TransitionSTK)
	if err != nil {
		log.Printf("obs transition %s: %v; trying %s", obs.TransitionSTK, err, obs.TransitionFade)
		err = r.obs.SetCurrentSceneTransition(ctx, obs.TransitionFade)
		if err != nil {
			log.Printf("obs transition %s: %v; hard cut", obs.TransitionFade, err)
			return
		}
	}
	if err := r.obs.SetCurrentSceneTransitionDuration(ctx, SceneShutterCloseMS); err != nil {
		log.Printf("obs transition duration: %v", err)
	}
}

func (r *Reconciler) cutProgram(ctx context.Context, scene string) error {
	studio, err := r.obs.StudioModeEnabled(ctx)
	if err != nil {
		log.Printf("obs studio mode query: %v", err)
		studio = false
	}
	if !studio {
		return r.obs.SetCurrentProgramScene(ctx, scene)
	}
	if err := r.obs.SetCurrentPreviewScene(ctx, scene); err != nil {
		log.Printf("obs preview: %v; program cut", err)
		return r.obs.SetCurrentProgramScene(ctx, scene)
	}
	if err := r.obs.TriggerStudioModeTransition(ctx); err != nil {
		log.Printf("obs studio transition: %v; program cut", err)
		return r.obs.SetCurrentProgramScene(ctx, scene)
	}
	return nil
}
