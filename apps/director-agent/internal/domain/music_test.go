package domain

import "testing"

func TestMusicBedOnlyOutsideTheRound(t *testing.T) {
	if MusicBed(SceneIngame) {
		t.Fatal("music must be off during the round")
	}
	for _, scene := range []string{SceneWaiting, SceneIntro, SceneTeams, SceneBreak, SceneWinner} {
		if !MusicBed(scene) {
			t.Fatalf("music must be on for %s", scene)
		}
	}
	if MusicBed("ingame-remote") {
		t.Fatal("unknown scene must not get a music bed")
	}
}
