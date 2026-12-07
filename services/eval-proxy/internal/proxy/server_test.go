package proxy

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestServerHealthz(t *testing.T) {
	s := NewServer("127.0.0.1:0", "", 10.0, "", "", 60, 10, t.TempDir())
	req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 healthz, got %d: %s", w.Code, w.Body.String())
	}
}

func TestServerMetrics(t *testing.T) {
	s := NewServer("127.0.0.1:0", "", 10.0, "", "", 60, 10, t.TempDir())
	req := httptest.NewRequest(http.MethodGet, "/metrics", nil)
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 metrics, got %d", w.Code)
	}
}

func TestServerBudgetExceeded(t *testing.T) {
	s := NewServer("127.0.0.1:0", "", 0.0, "", "", 60, 10, t.TempDir())
	req := httptest.NewRequest(http.MethodPost, "/v1/chat/completions", strings.NewReader(`{"model":"gpt-4o","messages":[{"role":"user","content":"hi"}]}`))
	req.Header.Set("X-BanglaTau-Budget-USD", "0.01")
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusPaymentRequired {
		t.Fatalf("expected 402 budget exceeded, got %d body=%s", w.Code, w.Body.String())
	}
	var resp map[string]any
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
		t.Fatalf("expected JSON body: %v", err)
	}
	if _, ok := resp["error"]; !ok {
		t.Fatalf("expected error field in response")
	}
}

func TestServerAliasResolution(t *testing.T) {
	s := NewServer("127.0.0.1:0", "", 10.0, "", "", 60, 10, t.TempDir())
	req := httptest.NewRequest(http.MethodPost, "/v1/chat/completions", strings.NewReader(`{"model":"gpt-4","messages":[{"role":"user","content":"hi"}]}`))
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d body=%s", w.Code, w.Body.String())
	}
	var resp map[string]any
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
		t.Fatalf("invalid json: %v", err)
	}
	if resp["model"] != "gpt-4o" {
		t.Fatalf("expected aliased model gpt-4o, got %v", resp["model"])
	}
}
