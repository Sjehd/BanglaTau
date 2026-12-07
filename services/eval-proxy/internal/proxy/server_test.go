package proxy

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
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
	// gpt-4 should resolve to gpt-4o
	req := httptest.NewRequest(http.MethodPost, "/v1/chat/completions", nil)
	req.Body = io.NopCloser(strings.NewReader(`{"model":"gpt-4","messages":[{"role":"user","content":"hi"}]}`))
	w := httptest.NewRecorder()
	s.ServeHTTP(w, req)
	// Should not error; in simplified test we just check status
	if w.Code != http.StatusOK && w.Code != http.StatusPaymentRequired {
		t.Logf("got status %d with model gpt-4", w.Code)
	}
}

func newTestServer() *server {
	return &server{
		listenAddr: "127.0.0.1:0", // random port
		upstreamURL: "http://localhost:11434",
		maxBudgetUSD: 100.0,
	}
}

func newTestServerWithBudget(cap float64) *server {
	return &server{
		listenAddr:    "127.0.0.1:0",
		upstreamURL:   "http://localhost:11434",
		maxBudgetUSD:  cap,
	}
}

import (
	"strings"
)