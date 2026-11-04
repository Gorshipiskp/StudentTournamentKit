package obs

import (
	"context"
	"os"
	"path/filepath"
	"sort"
	"testing"

	"github.com/bestcstournaments/director-agent/internal/domain"
)

type memStudio struct {
	scenes         map[string][]sceneItem
	inputs         map[string]bool
	settings       map[string]map[string]any
	nextID         int
	creates        int
	settingsWrites int
	enabledWrites  int
	indexWrites    int
}

func newMemStudio() *memStudio {
	return &memStudio{
		scenes:   map[string][]sceneItem{},
		inputs:   map[string]bool{},
		settings: map[string]map[string]any{},
	}
}

func (m *memStudio) listScenes(ctx context.Context) ([]string, error) {
	_ = ctx
	names := make([]string, 0, len(m.scenes))
	for name := range m.scenes {
		names = append(names, name)
	}
	return names, nil
}

func (m *memStudio) createScene(ctx context.Context, name string) error {
	_ = ctx
	if _, ok := m.scenes[name]; ok {
		return errExists
	}
	m.scenes[name] = nil
	m.creates++
	return nil
}

func (m *memStudio) listSceneItems(ctx context.Context, scene string) ([]sceneItem, error) {
	_ = ctx
	return append([]sceneItem(nil), m.scenes[scene]...), nil
}

func (m *memStudio) inputExists(ctx context.Context, name string) (bool, error) {
	_ = ctx
	return m.inputs[name], nil
}

func (m *memStudio) getInputSettings(ctx context.Context, name string) (map[string]any, error) {
	_ = ctx
	if !m.inputs[name] {
		return nil, errMissing
	}
	out := map[string]any{}
	for k, v := range m.settings[name] {
		out[k] = v
	}
	return out, nil
}

func (m *memStudio) createInput(ctx context.Context, scene, name, kind string, settings map[string]any, enabled bool) error {
	_ = ctx
	_ = kind
	_ = settings
	if m.inputs[name] {
		return errExists
	}
	m.inputs[name] = true
	m.settings[name] = copySettings(settings)
	m.addItem(scene, name, enabled)
	return nil
}

func (m *memStudio) setInputSettings(ctx context.Context, name string, settings map[string]any) error {
	_ = ctx
	if !m.inputs[name] {
		return errMissing
	}
	m.settingsWrites++
	m.settings[name] = copySettings(settings)
	return nil
}

func (m *memStudio) createSceneItem(ctx context.Context, scene, source string, enabled bool) error {
	_ = ctx
	if !m.inputs[source] {
		return errMissing
	}
	if _, ok := findItem(m.scenes[scene], source); ok {
		return errExists
	}
	m.addItem(scene, source, enabled)
	return nil
}

func (m *memStudio) removeSceneItem(ctx context.Context, scene string, itemID int) error {
	_ = ctx
	items := m.scenes[scene]
	for i, item := range items {
		if item.ID == itemID {
			m.scenes[scene] = append(items[:i], items[i+1:]...)
			return nil
		}
	}
	return errMissing
}

func (m *memStudio) setSceneItemEnabled(ctx context.Context, scene string, itemID int, enabled bool) error {
	_ = ctx
	items := m.scenes[scene]
	for i := range items {
		if items[i].ID == itemID {
			if items[i].Enabled != enabled {
				m.enabledWrites++
			}
			items[i].Enabled = enabled
			m.scenes[scene] = items
			return nil
		}
	}
	return errMissing
}

func (m *memStudio) setSceneItemIndex(ctx context.Context, scene string, itemID, index int) error {
	_ = ctx
	items := append([]sceneItem(nil), m.scenes[scene]...)
	sort.Slice(items, func(i, j int) bool { return items[i].Index < items[j].Index })
	if index < 0 || index >= len(items) {
		return errString("index out of range")
	}
	from := -1
	for i := range items {
		if items[i].ID == itemID {
			from = i
			break
		}
	}
	if from < 0 {
		return errMissing
	}
	m.indexWrites++
	moving := items[from]
	items = append(items[:from], items[from+1:]...)
	if index > len(items) {
		index = len(items)
	}
	next := make([]sceneItem, 0, len(items)+1)
	next = append(next, items[:index]...)
	next = append(next, moving)
	next = append(next, items[index:]...)
	for i := range next {
		next[i].Index = i
	}
	m.scenes[scene] = next
	return nil
}

func (m *memStudio) setSceneItemTransform(ctx context.Context, scene string, itemID int, transform map[string]any) error {
	_ = ctx
	_ = scene
	_ = itemID
	_ = transform
	return nil
}

func copySettings(in map[string]any) map[string]any {
	out := map[string]any{}
	for k, v := range in {
		out[k] = v
	}
	return out
}

func (m *memStudio) addItem(scene, source string, enabled bool) {
	m.nextID++
	top := -1
	for _, item := range m.scenes[scene] {
		if item.Index > top {
			top = item.Index
		}
	}
	m.scenes[scene] = append(m.scenes[scene], sceneItem{
		ID: m.nextID, Source: source, Enabled: enabled, Index: top + 1,
	})
}

var (
	errExists  = errString("exists")
	errMissing = errString("missing")
)

type errString string

func (e errString) Error() string { return string(e) }

func TestEnsureStudioMusicOffDuringRound(t *testing.T) {
	dir := t.TempDir()
	music := filepath.Join(dir, "bed.mp3")
	if err := os.WriteFile(music, []byte("x"), 0o644); err != nil {
		t.Fatal(err)
	}
	mem := newMemStudio()
	spec := StudioSpec{MatchID: "m_test", MusicFile: music, Capture: "local"}
	if _, err := ensureStudio(context.Background(), mem, spec); err != nil {
		t.Fatal(err)
	}
	settingsAfterFirst := mem.settingsWrites
	enabledAfterFirst := mem.enabledWrites
	if _, err := ensureStudio(context.Background(), mem, spec); err != nil {
		t.Fatal(err)
	}
	if mem.creates != len(domain.ProductionScenes()) {
		t.Fatalf("scenes created twice: %d", mem.creates)
	}
	if mem.settingsWrites != settingsAfterFirst {
		t.Fatalf("second run rewrote source settings: %d -> %d", settingsAfterFirst, mem.settingsWrites)
	}
	if mem.enabledWrites != enabledAfterFirst {
		t.Fatalf("second run toggled visibility: %d -> %d", enabledAfterFirst, mem.enabledWrites)
	}
	for _, scene := range domain.ProductionScenes() {
		items := mem.scenes[scene]
		_, hasMusic := findItem(items, inputMusic)
		if hasMusic != domain.MusicBed(scene) {
			t.Fatalf("scene %s music=%v", scene, hasMusic)
		}
		if _, ok := findItem(items, inputOverlay); !ok {
			t.Fatalf("scene %s missing overlay", scene)
		}
	}
	ingame := mem.scenes[domain.SceneIngame]
	local, ok := findItem(ingame, inputCS2Local)
	if !ok || !local.Enabled {
		t.Fatalf("local capture: %+v", local)
	}
	overlay, _ := findItem(ingame, inputOverlay)
	if overlay.Index <= local.Index {
		t.Fatalf("overlay index %d not above game %d", overlay.Index, local.Index)
	}
}

func TestRemoteWithoutPictureKeepsLocalGame(t *testing.T) {
	mem := newMemStudio()
	report, err := ensureStudio(context.Background(), mem, StudioSpec{
		MatchID: "m_test",
		Capture: "remote",
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(report.Warnings) == 0 {
		t.Fatal("expected a warning instead of a black picture")
	}
	local, ok := findItem(mem.scenes[domain.SceneIngame], inputCS2Local)
	if !ok || !local.Enabled {
		t.Fatalf("local capture disabled: %+v", local)
	}
}

func TestMissingMusicDoesNotFailScenes(t *testing.T) {
	mem := newMemStudio()
	report, err := ensureStudio(context.Background(), mem, StudioSpec{
		MatchID:   "m_test",
		MusicFile: filepath.Join(t.TempDir(), "missing.mp3"),
	})
	if err != nil {
		t.Fatal(err)
	}
	if len(report.Warnings) == 0 {
		t.Fatal("expected music warning")
	}
	if _, ok := findItem(mem.scenes[domain.SceneWaiting], inputOverlay); !ok {
		t.Fatal("overlay missing when music file is absent")
	}
}

func TestResolveMusicFileOneTrackInFolder(t *testing.T) {
	dir := t.TempDir()
	if _, err := ResolveMusicFile("", dir); err == nil {
		t.Fatal("empty folder must fail")
	}
	a := filepath.Join(dir, "a.mp3")
	b := filepath.Join(dir, "b.wav")
	_ = os.WriteFile(a, []byte("a"), 0o644)
	_ = os.WriteFile(b, []byte("b"), 0o644)
	if _, err := ResolveMusicFile("", dir); err == nil {
		t.Fatal("two files must fail")
	}
	if err := os.Remove(b); err != nil {
		t.Fatal(err)
	}
	got, err := ResolveMusicFile("", dir)
	if err != nil || got != a {
		t.Fatalf("got %s err %v", got, err)
	}
}
