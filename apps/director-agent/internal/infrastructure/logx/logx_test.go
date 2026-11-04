package logx

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPublicURLStripsToken(t *testing.T) {
	got := PublicURL("ws://127.0.0.1:8000/ws/agent/m1?token=secret-token")
	if strings.Contains(got, "secret") || strings.Contains(got, "token") {
		t.Fatalf("token leaked: %s", got)
	}
	if !strings.Contains(got, "/ws/agent/m1") {
		t.Fatalf("path lost: %s", got)
	}
}

func TestSetupWritesFile(t *testing.T) {
	dir := t.TempDir()
	t.Setenv("STK_LOG_DIR", dir)
	closer, err := Setup("director-agent")
	if err != nil {
		t.Fatal(err)
	}
	defer closer.Close()
	path := filepath.Join(dir, "director-agent.log")
	body, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(body), "log file") {
		t.Fatalf("body %s", body)
	}
}
