package control

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestShutdownRequiresSecretAndCancels(t *testing.T) {
	stopped := false
	s := &Server{
		Secret:   "local-secret",
		Shutdown: func() { stopped = true },
	}
	req := httptest.NewRequest(http.MethodPost, "/v1/shutdown", nil)
	rec := httptest.NewRecorder()
	s.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusForbidden || stopped {
		t.Fatalf("open shutdown code=%d stopped=%v", rec.Code, stopped)
	}
	req = httptest.NewRequest(http.MethodPost, "/v1/shutdown", nil)
	req.Header.Set("X-STK-Control", "local-secret")
	rec = httptest.NewRecorder()
	s.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK || !stopped {
		t.Fatalf("shutdown code=%d stopped=%v", rec.Code, stopped)
	}
}

func TestRefreshWaitsWhileCutIsArmed(t *testing.T) {
	refreshed := 0
	s := &Server{
		Secret:   "local-secret",
		Scene:    func(context.Context) (string, error) { return "break", nil },
		CutArmed: func() bool { return true },
		Refresh:  func(context.Context) error { refreshed++; return nil },
	}
	req := httptest.NewRequest(http.MethodPost, "/v1/overlay/refresh", nil)
	req.Header.Set("X-STK-Control", "local-secret")
	rec := httptest.NewRecorder()
	s.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusConflict || refreshed != 0 {
		t.Fatalf("code=%d refreshed=%d", rec.Code, refreshed)
	}
}

func TestRefreshRunsOffIngame(t *testing.T) {
	refreshed := 0
	s := &Server{
		Secret:   "local-secret",
		Scene:    func(context.Context) (string, error) { return "waiting", nil },
		CutArmed: func() bool { return false },
		Refresh:  func(context.Context) error { refreshed++; return nil },
	}
	req := httptest.NewRequest(http.MethodPost, "/v1/overlay/refresh", nil)
	req.Header.Set("X-STK-Control", "local-secret")
	rec := httptest.NewRecorder()
	s.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK || refreshed != 1 {
		t.Fatalf("code=%d refreshed=%d body=%s", rec.Code, refreshed, rec.Body.String())
	}
}

func TestServeRejectsAPublicBind(t *testing.T) {
	s := &Server{Addr: "0.0.0.0:0", Secret: "x"}
	err := s.Serve(context.Background())
	if err == nil {
		t.Fatal("public bind was accepted")
	}
}
