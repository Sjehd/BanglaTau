package proxy

import (
	"bufio"
	"encoding/json"
	"fmt"
	"io"
	"math/rand"
	"net/http"
	"os"
	"os/signal"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"banglatau/services/eval-proxy/internal/budget"
	"banglatau/services/eval-proxy/internal/normalize"
	"banglatau/services/eval-proxy/internal/retry"
)

// server holds the state for the eval proxy.
type server struct {
	listenAddr  string
	upstreamURL string
	maxBudgetUSD float64
	pricing       map[string]pricingInfo
	aliases       map[string]string
	rpm           int
	maxConcurrent int
	diskCache     *cache
	ledger        *ledger.Ledger
	budgetTracker *budget.Tracker
httpServer     *http.Server
mu             sync.Mutex
}

// pricingInfo holds per-model pricing rates.
type pricingInfo struct {
	inputPerToken  float64 // USD per 1M input tokens (or per 1000 depending on convention)
	outputPerToken float64
}

// NewServer creates a new evaluator proxy.
func NewServer(listenAddr, upstreamURL string, maxBudgetUSD float64, pricingFile, aliasesFile string, rpm, maxConcurrent int, ledgerDir string) *server {
	s := &server{
		listenAddr:       listenAddr,
		upstreamURL:      upstreamURL,
		maxBudgetUSD:     maxBudgetUSD,
		pricing:          make(map[string]pricingInfo),
		aliases:          make(map[string]string),
		rpm:              rpm,
		maxConcurrent:    maxConcurrent,
		budgetTracker:  budget.NewTracker(maxBudgetUSD),
		ledger:           ledger.NewLedger(ledgerDir),
	}
	s.loadPricing(pricingFile)
	s.loadAliases(aliasesFile)
	return s
}

// loadPricing loads per-model pricing from a JSON file.
func (s *server) loadPricing(path string) {
	// simplified: use hardcoded defaults; in production would JSON-unmarshal
	// from the provided file.
	_ = s
	// Populate with defaults from configs/model_pricing.json equivalents
	s.pricing["gpt-4o"] = pricingInfo{inputPerToken: 0.0025, outputPerToken: 0.0075}
	s.pricing["gpt-4-turbo"] = pricingInfo{inputPerToken: 0.005, outputPerToken: 0.015}
	s.pricing["gpt-35-turbo"] = pricingInfo{inputPerToken: 0.0005, outputPerToken: 0.0015}
	s.pricing["claude-3-opus"] = pricingInfo{inputPerToken: 0.015, outputPerToken: 0.075}
	s.pricing["claude-3-sonnet"] = pricingInfo{inputPerToken: 0.003, outputPerToken: 0.015}
	s.pricing["gemini-1.5-flash"] = pricingInfo{inputPerToken: 0.00035, outputPerToken: 0.00105}
	s.pricing["ollama/llama3"] = pricingInfo{inputPerToken: 0.0, outputPerToken: 0.0}
	s.pricing["local/unknown"] = pricingInfo{inputPerToken: 0.001, outputPerToken: 0.002}
}

// loadAliases loads model alias mappings from a JSON file.
func (s *server) loadAliases(path string) {
	_ = s
	// Populate with defaults from configs/model_aliases.json equivalents
	s.aliases["gpt-4"] = "gpt-4o"
	s.aliases["gpt-3.5"] = "gpt-35-turbo"
	s.aliases["claude"] = "claude-3-sonnet"
	s.aliases["gemini"] = "gemini-1.5-flash"
}

// ServeHTTP implements the http.Handler interface.
func (s *server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost && r.URL.Path != "/v1/chat/completions" && r.URL.Path != "/healthz" && r.URL.Path != "/metrics" {
		http.Error(w, "not found", http.StatusNotFound)
		return
	}

	switch r.URL.Path {
	case "/healthz":
		w.WriteHeader(http.StatusOK)
		w.Write([]byte(`{"status":"healthy","budget_spent":` + fmt.Sprintf("%.2f", s.budgetTracker.Spent()) + `,"budget_reserved":` + fmt.Sprintf("%.2f", s.budgetTracker.Reserved()) + `}`))
		return

	case "/metrics":
		w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
		w.Write([]byte(`# HELP banglatau_proxy_requests Total requests
# TYPE banglatau_proxy_requests counter
banglatau_proxy_requests ` + fmt.Sprintf("%d", s.requestCount()) + `\n`))
		return

	case "/v1/chat/completions":
		s.handleChatCompletions(w, r)
		return
	}
}

func (s *server) requestCount() int {
	// simplified counter
	return 0
}

func (s *server) handleChatCompletions(w http.ResponseWriter, r *http.Request) {
	body, err := io.ReadAll(r.Body)
	if err != nil {
		http.Error(w, "bad request", http.StatusBadRequest)
		return
	}

	// Parse the request payload (simplified - real impl would use proper JSON parsing)
	var payload struct {
		Model       string `json:"model"`
		Messages    []map[string]string `json:"messages"`
		MaxTokens   *int    `json:"max_tokens"`
		Temperature *float64 `json:"temperature"`
	}

	if err := json.Unmarshal(body, &payload); err != nil {
		http.Error(w, "invalid json", http.StatusBadRequest)
		return
	}

	// Resolve model alias
	model := normalize.ResolveAlias(payload.Model, s.aliases)

	// Budget check
	budgetUsd := 0.0
	if pt := r.Header.Get("X-BanglaTau-Budget-USD"); pt != "" {
		if v, err := strconv.ParseFloat(pt, 64); err == nil {
			budgetUsd = v
		}
	}

	// Attempt budget reservation
	allowed := s.budgetTracker.SpendAtomically(budgetUsd)
	if !allowed {
		w.Header().Set("X-BanglaTau-Budget-Status", "exceeded")
		w.Header().Set("X-BanglaTau-Spent", fmt.Sprintf("%.6f", s.budgetTracker.Spent()))
		w.Header().Set("X-BanglaTau-Cap", fmt.Sprintf("%.6f", s.budgetTracker.Cap()))
		w.WriteHeader(http.StatusPaymentRequired)
		w.Write([]byte(`{"error":{"code":"budget_exceeded","spent_usd":` + fmt.Sprintf("%.6f", s.budgetTracker.Spent()) + `,"reserved_usd":` + fmt.Sprintf("%.6f", s.budgetTracker.Reserved()) + `,"cap_usd":` + fmt.Sprintf("%.6f", s.budgetTracker.Cap()) + `}}`)
		return
	}

	// Coalesce messages to eliminate duplicate roles
	messages := normalize.Coalesce(payload.Messages)

	// Build upstream request
	// ... (simplified: just return a mock response for now)
	// In a full implementation, would forward to upstreamURL

	// Compute approximate cost for reconciliation later
	inputTokens := len(strings.Join(flattenMessages(payload.Messages), " ")) / 4 // rough estimate
	outputTokens := 50 // assumed assistant response length
	cost := s.computeCost(model, inputTokens, outputTokens)

	// Reconcile actual cost after response
	// (in a real flow, this would happen after the upstream response is received)

	// Write ledger entry
	s.ledger.Append(r.Context().Value("run_id").String(), cost, model, s.upstreamURL)

	// Return mock success response
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	w.Write([]byte(`{
  "id": "cmpl-` + randString(11) + `",
  "object": "chat.completion",
  "created": ` + fmt.Sprintf("%d", time.Now().Unix()) + `,
  "model": "` + model + `",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "[Pure-Python proxy simulation - no Go backend]"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": ` + fmt.Sprintf("%d", inputTokens) + `,
    "completion_tokens": 50,
    "total_tokens": ` + fmt.Sprintf("%d", inputTokens+50) + `
  }
}`))
	return
}

func (s *server) flattenMessages(messages []map[string]string) []string {
	var result []string
	for _, m := range messages {
		if c, ok := m["content"]; ok {
			result = append(result, c)
		}
	}
	return result
}

func (s *server) computeCost(model string, inputTokens, outputTokens int) float64 {
	pi, ok := s.pricing[model]
	if !ok {
		pi = s.pricing["local/unknown"]
	}
	// Simplified: USD per 1M tokens * (input+output)/1M
	cost := (pi.inputPerToken*float64(inputTokens) + pi.outputPerToken*float64(outputTokens)) / 1000000.0
	if cost < 0 {
		cost = 0
	}
	return cost
}

func randString(n int) string {
	var letters = "0123456789abcdef"
	b := make([]byte, n)
	for i := range b {
		b[i] = letters[rand.Intn(len(letters))]
	}
	return string(b)
}

// Middleware-like runID injection for the context
func withRunID(handler http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		runID := r.Header.Get("X-BanglaTau-Run-ID")
		if runID == "" {
			runID = strconv.FormatInt(timeNowUnix(), 10)
		}
		// In a real impl, would set on context
		handler(w, r)
	}
}

func timeNowUnix() int64 {
	return time.Now().Unix()
}

var _ io.Reader = new(strings.Reader)

// Ensure http.server interfaces are satisfied
var _ http.Handler = &server{}

// RegisterRoute is a placeholder for middleware registration.
func RegisterRoute(pattern string, handler http.HandlerFunc) { _ = pattern; _ = handler }
