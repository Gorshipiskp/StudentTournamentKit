// Package domain — production scene types (no OBS protocol details).
package domain

const (
	SceneWaiting = "waiting"
	SceneIntro   = "intro"
	SceneTeams   = "teams"
	SceneIngame  = "ingame"
	SceneBreak   = "break"
	SceneWinner  = "winner"
)

// ProductionScenes is the OBS scene list. Names match Platform desired.scene.
func ProductionScenes() []string {
	return []string{
		SceneWaiting,
		SceneIntro,
		SceneTeams,
		SceneIngame,
		SceneBreak,
		SceneWinner,
	}
}

// MusicBed is background music under the broadcast.
// On during lobby, intro, team cards, pause and winner.
// Off during the live round so game sound and casters stay clear.
func MusicBed(scene string) bool {
	switch scene {
	case SceneWaiting, SceneIntro, SceneTeams, SceneBreak, SceneWinner:
		return true
	default:
		return false
	}
}

// Desired is platform-authoritative production desired state.
type Desired struct {
	Scene               string
	Stream              string
	OverlayDelaySeconds float64
}

// Actual is observed OBS/runtime state.
type Actual struct {
	Scene  string
	Stream string
}
