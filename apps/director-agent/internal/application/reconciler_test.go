package application_test

import (
	"context"
	"fmt"
	"testing"
	"time"

	"github.com/bestcstournaments/director-agent/internal/application"
	"github.com/bestcstournaments/director-agent/internal/domain"
	"github.com/bestcstournaments/director-agent/internal/infrastructure/obs"
)

type memReporter struct {
	last domain.Actual
	obs  string
	n    int
}

func (m *memReporter) ReportActual(ctx context.Context, actual domain.Actual, obsStatus string) error {
	_ = ctx
	m.last = actual
	m.obs = obsStatus
	m.n++
	return nil
}

func TestSceneShutterCloseMSMatchesOverlay(t *testing.T) {
	if application.SceneShutterCloseMS != 280 {
		t.Fatalf("SceneShutterCloseMS=%d want 280 (keep equal to overlay SCENE_SHUTTER_CLOSE_MS)", application.SceneShutterCloseMS)
	}
}

func TestReconcileDoesNotCutOnSameTick(t *testing.T) {
	fake := obs.NewFakeOBS("waiting")
	if err := fake.Connect(context.Background()); err != nil {
		t.Fatal(err)
	}
	clock := &application.ManualClock{}
	rep := &memReporter{}
	rec := application.NewReconcilerWithClock(fake, rep, clock)
	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off"})
	if err := rec.ApplyDesired(context.Background()); err != nil {
		t.Fatal(err)
	}
	if fake.Scene() != "waiting" {
		t.Fatalf("cut on same tick as PATCH: scene=%q", fake.Scene())
	}
	if rep.last.Scene != "waiting" {
		t.Fatalf("actual before cut=%q want waiting", rep.last.Scene)
	}

	clock.Advance(time.Duration(application.SceneShutterCloseMS-1) * time.Millisecond)
	if fake.Scene() != "waiting" {
		t.Fatalf("cut before shutter close: scene=%q", fake.Scene())
	}

	clock.Advance(time.Millisecond)
	if fake.Scene() != "intro" {
		t.Fatalf("fake scene=%q want intro after 280 ms", fake.Scene())
	}
	if rep.last.Scene != "intro" {
		t.Fatalf("report=%+v", rep.last)
	}
}

func TestReconcileLastDesiredWins(t *testing.T) {
	fake := obs.NewFakeOBS("waiting")
	_ = fake.Connect(context.Background())
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(fake, &memReporter{}, clock)

	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(100 * time.Millisecond)

	rec.SetDesired(domain.Desired{Scene: "ingame", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	if fake.Scene() != "waiting" {
		t.Fatalf("early cut=%q", fake.Scene())
	}

	clock.Advance(time.Duration(application.SceneShutterCloseMS-1) * time.Millisecond)
	if fake.Scene() != "waiting" {
		t.Fatalf("cut to stale intro? scene=%q", fake.Scene())
	}
	clock.Advance(time.Millisecond)
	if fake.Scene() != "ingame" {
		t.Fatalf("F10 last desired: scene=%q want ingame", fake.Scene())
	}
}

func TestRestartAppliesDesiredNotHistory(t *testing.T) {
	// A12: restart = apply current desired once, no command replay.
	fake := obs.NewFakeOBS("waiting")
	_ = fake.Connect(context.Background())
	rep := &memReporter{}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(fake, rep, clock)

	rec.SetDesired(domain.Desired{Scene: "ingame", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(time.Duration(application.SceneShutterCloseMS) * time.Millisecond)

	clock2 := &application.ManualClock{}
	rec2 := application.NewReconcilerWithClock(fake, rep, clock2)
	rec2.SetDesired(domain.Desired{Scene: "ingame", Stream: "off"})
	if err := rec2.ApplyDesired(context.Background()); err != nil {
		t.Fatal(err)
	}
	if fake.Scene() != "ingame" {
		t.Fatalf("after restart scene=%q", fake.Scene())
	}
	if rep.n < 2 {
		t.Fatalf("expected report after restart, n=%d", rep.n)
	}
}

type stubOBS struct {
	*obs.FakeOBS
	failTransition map[string]bool
	transitions    []string
	durationMs     int
	studio         bool
	preview        string
	programCuts    int
	studioTriggers int
	failPreview    bool
	failTrigger    bool
}

func (s *stubOBS) SetCurrentSceneTransition(ctx context.Context, name string) error {
	_ = ctx
	s.transitions = append(s.transitions, name)
	if s.failTransition[name] {
		return fmt.Errorf("missing transition %s", name)
	}
	return nil
}

func (s *stubOBS) SetCurrentSceneTransitionDuration(ctx context.Context, durationMs int) error {
	_ = ctx
	s.durationMs = durationMs
	return nil
}

func (s *stubOBS) StudioModeEnabled(ctx context.Context) (bool, error) {
	_ = ctx
	return s.studio, nil
}

func (s *stubOBS) SetCurrentPreviewScene(ctx context.Context, scene string) error {
	_ = ctx
	if s.failPreview {
		return fmt.Errorf("preview failed")
	}
	s.preview = scene
	return nil
}

func (s *stubOBS) TriggerStudioModeTransition(ctx context.Context) error {
	_ = ctx
	if s.failTrigger {
		return fmt.Errorf("studio trigger failed")
	}
	s.studioTriggers++
	if err := s.FakeOBS.SetCurrentProgramScene(ctx, s.preview); err != nil {
		return err
	}
	return nil
}

func (s *stubOBS) SetCurrentProgramScene(ctx context.Context, scene string) error {
	s.programCuts++
	return s.FakeOBS.SetCurrentProgramScene(ctx, scene)
}

func TestNoSTKFallsBackToFadeThenCuts(t *testing.T) {
	inner := obs.NewFakeOBS("waiting")
	_ = inner.Connect(context.Background())
	stub := &stubOBS{FakeOBS: inner, failTransition: map[string]bool{"STK": true}}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(stub, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: domain.SceneTeams, Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(time.Duration(application.SceneShutterCloseMS) * time.Millisecond)

	if stub.Scene() != domain.SceneTeams {
		t.Fatalf("scene=%q want teams", stub.Scene())
	}
	if len(stub.transitions) < 2 || stub.transitions[0] != obs.TransitionSTK || stub.transitions[1] != obs.TransitionFade {
		t.Fatalf("transitions=%v want STK then Fade", stub.transitions)
	}
	if stub.durationMs != application.SceneShutterCloseMS {
		t.Fatalf("fade duration=%d want %d", stub.durationMs, application.SceneShutterCloseMS)
	}
}

func TestNoSTKNoFadeStillCuts(t *testing.T) {
	inner := obs.NewFakeOBS("waiting")
	_ = inner.Connect(context.Background())
	stub := &stubOBS{FakeOBS: inner, failTransition: map[string]bool{"STK": true, "Fade": true}}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(stub, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: domain.SceneBreak, Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(time.Duration(application.SceneShutterCloseMS) * time.Millisecond)
	if stub.Scene() != domain.SceneBreak {
		t.Fatalf("hard cut missing: scene=%q", stub.Scene())
	}
}

func TestStudioModeCutsViaPreview(t *testing.T) {
	inner := obs.NewFakeOBS("waiting")
	_ = inner.Connect(context.Background())
	stub := &stubOBS{FakeOBS: inner, studio: true}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(stub, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: domain.SceneWinner, Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(time.Duration(application.SceneShutterCloseMS) * time.Millisecond)

	if stub.preview != domain.SceneWinner {
		t.Fatalf("preview=%q", stub.preview)
	}
	if stub.studioTriggers != 1 {
		t.Fatalf("studio triggers=%d", stub.studioTriggers)
	}
	if stub.programCuts != 0 {
		t.Fatalf("expected studio path, programCuts=%d", stub.programCuts)
	}
	if stub.Scene() != domain.SceneWinner {
		t.Fatalf("scene=%q", stub.Scene())
	}
}

func TestF1SceneNames(t *testing.T) {
	names := []string{
		domain.SceneWaiting, domain.SceneIntro, domain.SceneTeams,
		domain.SceneIngame, domain.SceneBreak, domain.SceneWinner,
	}
	want := []string{"waiting", "intro", "teams", "ingame", "break", "winner"}
	for i, n := range names {
		if n != want[i] {
			t.Fatalf("F1 name[%d]=%q want %q", i, n, want[i])
		}
	}
}

func TestSceneCutWaitIncludesOverlayDelay(t *testing.T) {
	if application.SceneCutWait(0) != 280*time.Millisecond {
		t.Fatalf("delay 0 wait=%s want 280ms", application.SceneCutWait(0))
	}
	if application.SceneCutWait(2.5) != 2780*time.Millisecond {
		t.Fatalf("delay 2.5 wait=%s want 2780ms", application.SceneCutWait(2.5))
	}
	if application.SceneCutWait(99) != 8280*time.Millisecond {
		t.Fatalf("clamped wait=%s want 8280ms", application.SceneCutWait(99))
	}
	if application.SceneCutWait(-1) != 280*time.Millisecond {
		t.Fatalf("negative wait=%s want 280ms", application.SceneCutWait(-1))
	}
}

func TestReconcileWaitsOverlayDelayThenCuts(t *testing.T) {
	fake := obs.NewFakeOBS("waiting")
	_ = fake.Connect(context.Background())
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(fake, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off", OverlayDelaySeconds: 2.5})
	_ = rec.ApplyDesired(context.Background())
	if fake.Scene() != "waiting" {
		t.Fatal("cut before overlay delay")
	}
	clock.Advance(2779 * time.Millisecond)
	if fake.Scene() != "waiting" {
		t.Fatalf("cut at 2779ms: scene=%q", fake.Scene())
	}
	clock.Advance(time.Millisecond)
	if fake.Scene() != "intro" {
		t.Fatalf("after 2.5s+280ms scene=%q", fake.Scene())
	}
}

func TestDelayChangeWithoutSceneDoesNotRecut(t *testing.T) {
	inner := obs.NewFakeOBS("ingame")
	_ = inner.Connect(context.Background())
	stub := &stubOBS{FakeOBS: inner}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(stub, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: domain.SceneIngame, Stream: "off", OverlayDelaySeconds: 2.5})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(application.SceneCutWait(2.5))
	if stub.programCuts != 0 {
		t.Fatalf("delay-only recut: programCuts=%d", stub.programCuts)
	}
	if stub.Scene() != domain.SceneIngame {
		t.Fatalf("scene=%q", stub.Scene())
	}
}

func TestDuplicateDesiredDoesNotResetWait(t *testing.T) {
	fake := obs.NewFakeOBS("waiting")
	_ = fake.Connect(context.Background())
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(fake, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(200 * time.Millisecond)
	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(80 * time.Millisecond)
	if fake.Scene() != "intro" {
		t.Fatalf("hello duplicate reset wait: scene=%q want intro at 280ms from first apply", fake.Scene())
	}
}

func TestRevertToCurrentCancelsPendingCut(t *testing.T) {
	inner := obs.NewFakeOBS("waiting")
	_ = inner.Connect(context.Background())
	stub := &stubOBS{FakeOBS: inner}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(stub, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	rec.SetDesired(domain.Desired{Scene: "waiting", Stream: "off"})
	_ = rec.ApplyDesired(context.Background())
	clock.Advance(time.Duration(application.SceneShutterCloseMS) * time.Millisecond)
	if stub.Scene() != "waiting" {
		t.Fatalf("scene=%q want waiting", stub.Scene())
	}
	if stub.programCuts != 0 {
		t.Fatalf("cancelled intro still cut: programCuts=%d", stub.programCuts)
	}
}

type flakyOBS struct {
	*obs.FakeOBS
	fails int
}

func (f *flakyOBS) SetCurrentProgramScene(ctx context.Context, scene string) error {
	if f.fails > 0 {
		f.fails--
		return fmt.Errorf("obs busy")
	}
	return f.FakeOBS.SetCurrentProgramScene(ctx, scene)
}

func TestCutRetriesAfterOBSBlip(t *testing.T) {
	inner := obs.NewFakeOBS("waiting")
	_ = inner.Connect(context.Background())
	flaky := &flakyOBS{FakeOBS: inner, fails: 1}
	clock := &application.ManualClock{}
	rec := application.NewReconcilerWithClock(flaky, &memReporter{}, clock)
	rec.SetDesired(domain.Desired{Scene: "intro", Stream: "off"})
	if err := rec.ApplyDesired(context.Background()); err != nil {
		t.Fatal(err)
	}
	clock.Advance(time.Duration(application.SceneShutterCloseMS) * time.Millisecond)
	if flaky.Scene() != "waiting" {
		t.Fatalf("scene changed on the failed cut: %q", flaky.Scene())
	}
	clock.Advance(time.Second)
	if flaky.Scene() != "intro" {
		t.Fatalf("retry did not cut: scene=%q", flaky.Scene())
	}
}
