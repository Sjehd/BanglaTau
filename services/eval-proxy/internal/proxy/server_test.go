package proxy

import (
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestServerHealthz(t *testing.T) {
	s := newTestServer()
	req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 healthz, got %d", w.Code)
	}
}

func TestServerMetrics(t *testing.T) {
	s := newTestServer()
	req := httptest.NewRequest(http.MethodGet, "/metrics", nil)
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected 200 metrics, got %d", w.Code)
	}
}

func TestServerBudgetExceeded(t *testing.T) {
	s := newTestServerWithBudget(0.0) // no budget allowed
	req := httptest.NewRequest(http.MethodPost, "/v1/chat/completions", nil)
	req.Header.Set("X-BanglaTau-Budget-USD", "0.01") // over cap
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusPaymentRequired {
		t.Fatalf("expected 402 budget exceeded, got %d", w.Code)
	}
	var resp map[string]interface{}
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
		t.Fatalf("expected JSON body, error: %v", err)
	}
	if _, ok := resp["error"]; !ok {
		t.Fatal("expected error field in response")
	}
}

func TestServerAliasResolution(t *testing.T) {
	s := newTestServer()
	req := httptest.NewRequest(http.MethodPost, "/v1/chat/completions", nil)
	req.Body = io.NopCloser(strings.NewReader(`{"model":"gpt-4","messages":[{"role":"user","content":"hi"}]}`))
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	if w.Code != http.StatusOK {
		t.Fatalf("expected status 200 with model gpt-4, got %d", w.Code)
	}
	var resp map[string]interface{}
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
		t.Fatalf("expected JSON body, error: %v", err)
	}
	if resp["model"] != "gpt-4o" {
		t.Fatalf("expected resolved model gpt-4o, got %v", resp["model"])
	}
}

func newTestServer() *server {
	return NewServer("127.0.0.1:0", "http://localhost:11434", 100.0, "", "", 60, 10, "")
}

func newTestServerWithBudget(capUSD float64) *server {
	return NewServer("127.0.0.1:0", "http://localhost:11434", capUSD, "", "", 60, 10, "")
}
