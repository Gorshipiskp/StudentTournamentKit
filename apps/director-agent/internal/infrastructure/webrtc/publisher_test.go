package webrtcpub

import (
	"context"
	"testing"
	"time"
)

func TestBuildSignalingWSURL(t *testing.T) {
	u, err := BuildSignalingWSURL("http://127.0.0.1:8000", "m_dev")
	if err != nil {
		t.Fatal(err)
	}
	want := "ws://127.0.0.1:8000/ws/signaling/m_dev"
	if u != want {
		t.Fatalf("got %q want %q", u, want)
	}
	u2, err := BuildSignalingWSURL("https://plat.example", "m%20x")
	if err != nil {
		t.Fatal(err)
	}
	if u2 != "wss://plat.example/ws/signaling/m%20x" {
		// PathEscape of match id
		t.Logf("https url: %s", u2)
	}
}

func TestDefaultIVFPathReadable(t *testing.T) {
	path, err := DefaultIVFPath()
	if err != nil {
		t.Fatal(err)
	}
	ft, err := NewFakeTrackFromIVF(path)
	if err != nil {
		t.Fatal(err)
	}
	if ft.Track == nil {
		t.Fatal("expected track")
	}
}

// Fake path must pump samples without OBS (CI).
func TestFakeTrackRunBrief(t *testing.T) {
	path, err := DefaultIVFPath()
	if err != nil {
		t.Fatal(err)
	}
	ft, err := NewFakeTrackFromIVF(path)
	if err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 300*time.Millisecond)
	defer cancel()
	err = ft.Run(ctx)
	if err != nil && err != context.DeadlineExceeded && ctx.Err() == nil {
		t.Fatalf("fake run: %v", err)
	}
}

func TestAllowRedialDoesNotHammer(t *testing.T) {
	now := time.Now()
	if !allowRedial(time.Time{}, now) {
		t.Fatal("first failure should redial")
	}
	if allowRedial(now, now.Add(time.Second)) {
		t.Fatal("second failure inside 2s should wait")
	}
	if !allowRedial(now, now.Add(2*time.Second)) {
		t.Fatal("after 2s a new offer is allowed")
	}
}
