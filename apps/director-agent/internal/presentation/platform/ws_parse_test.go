package platform

import (
	"encoding/json"
	"testing"
	"time"
)

func TestParseDesiredOverlayDelay(t *testing.T) {
	d := parseDesired(map[string]any{
		"desired": map[string]any{
			"scene":                 "ingame",
			"stream":                "off",
			"overlay_delay_seconds": 2.5,
		},
	})
	if d.Scene != "ingame" {
		t.Fatalf("scene=%q", d.Scene)
	}
	if d.OverlayDelaySeconds != 2.5 {
		t.Fatalf("delay=%v want 2.5", d.OverlayDelaySeconds)
	}
}

func TestParseDesiredMissingDelayIsZero(t *testing.T) {
	d := parseDesired(map[string]any{
		"desired": map[string]any{"scene": "waiting", "stream": "off"},
	})
	if d.OverlayDelaySeconds != 0 {
		t.Fatalf("delay=%v want 0", d.OverlayDelaySeconds)
	}
}

func TestParseDesiredJSONNumber(t *testing.T) {
	d := parseDesired(map[string]any{
		"desired": map[string]any{
			"scene":                 "break",
			"overlay_delay_seconds": json.Number("1.5"),
		},
	})
	if d.OverlayDelaySeconds != 1.5 {
		t.Fatalf("delay=%v", d.OverlayDelaySeconds)
	}
}

func TestAgentPingIntervalUnderReadIdle(t *testing.T) {
	if AgentPingInterval < 5*time.Second {
		t.Fatalf("ping too aggressive: %s", AgentPingInterval)
	}
	if AgentPingInterval >= 90*time.Second {
		t.Fatalf("ping slower than read idle: %s", AgentPingInterval)
	}
}

func TestNextBackoffResetsAfterALiveConnection(t *testing.T) {
	if nextBackoff(8*time.Second, true) != time.Second {
		t.Fatal("a live connection should reconnect quickly")
	}
	if nextBackoff(time.Second, false) != 2*time.Second {
		t.Fatal("a failed dial should wait longer")
	}
	if nextBackoff(8*time.Second, false) != 8*time.Second {
		t.Fatal("wait should stop growing at 8s")
	}
}
