package proxy

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/budget"
	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/ledger"
)

type pricingInfo struct {
	inputPerMillion  float64
	outputPerMillion float64
}

// Server is the eval proxy HTTP server.
type Server struct {
	listenAddr    string
	upstreamURL   string
	maxBudgetUSD  float64
	pricing       map[string]pricingInfo
	aliases       map[string]string
	rpm           int
	maxConcurrent int

	mu            sync.Mutex
	requestCount  int64
	budgetTracker *budget.Tracker
	ledger        *ledger.Ledger
}

// NewServer creates a new evaluator proxy.
func NewServer(listenAddr, upstreamURL string, maxBudgetUSD float64, _ string, _ string, rpm, maxConcurrent int, ledgerDir string) *Server {
	s := &Server{
		listenAddr:    listenAddr,
		upstreamURL:   upstreamURL,
		maxBudgetUSD:  maxBudgetUSD,
		pricing:       map[string]pricingInfo{},
		aliases:       map[string]string{},
		rpm:           rpm,
		maxConcurrent: maxConcurrent,
		budgetTracker: budget.NewTracker(maxBudgetUSD),
		ledger:        ledger.NewLedger(ledgerDir),
	}
	s.loadPricing()
	s.loadAliases()
	return s
}

func (s *Server) loadPricing() {
	s.pricing["gpt-4o"] = pricingInfo{2.5, 7.5}
	s.pricing["gpt-4-turbo"] = pricingInfo{5.0, 15.0}
	s.pricing["gpt-35-turbo"] = pricingInfo{0.5, 1.5}
	s.pricing["claude-3-opus"] = pricingInfo{15.0, 75.0}
	s.pricing["claude-3-sonnet"] = pricingInfo{3.0, 15.0}
	s.pricing["gemini-1.5-flash"] = pricingInfo{0.35, 1.05}
	s.pricing["ollama/llama3"] = pricingInfo{0.0, 0.0}
	s.pricing["local/unknown"] = pricingInfo{1.0, 2.0}
}

func (s *Server) loadAliases() {
	s.aliases["gpt-4"] = "gpt-4o"
	s.aliases["gpt-3.5"] = "gpt-35-turbo"
	s.aliases["claude"] = "claude-3-sonnet"
	s.aliases["gemini"] = "gemini-1.5-flash"
}

func (s *Server) resolveAlias(model string) string {
	if a, ok := s.aliases[model]; ok {
		return a
	}
	return model
}

func (s *Server) computeCost(model string, inputTokens, outputTokens int) float64 {
	p, ok := s.pricing[model]
	if !ok {
		p = s.pricing["local/unknown"]
	}
	cost := (p.inputPerMillion*float64(inputTokens) + p.outputPerMillion*float64(outputTokens)) / 1_000_000.0
	if cost < 0 {
		return 0
	}
	return cost
}

// ServeHTTP implements http.Handler.
func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	switch {
	case r.Method == http.MethodGet && r.URL.Path == "/healthz":
		s.handleHealth(w)
	case r.Method == http.MethodGet && r.URL.Path == "/metrics":
		s.handleMetrics(w)
	case r.Method == http.MethodPost && r.URL.Path == "/v1/chat/completions":
		s.handleChatCompletions(w, r)
	default:
		http.NotFound(w, r)
	}
}

func (s *Server) handleHealth(w http.ResponseWriter) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]any{
		"status":          "healthy",
		"budget_spent":    s.budgetTracker.Spent(),
		"budget_reserved": s.budgetTracker.Reserved(),
		"budget_cap":      s.budgetTracker.Cap(),
	})
}

func (s *Server) handleMetrics(w http.ResponseWriter) {
	s.mu.Lock()
	count := s.requestCount
	s.mu.Unlock()
	w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
	_, _ = fmt.Fprintf(w, "# HELP banglatau_proxy_requests Total requests\n# TYPE banglatau_proxy_requests counter\nbanglatau_proxy_requests %d\n", count)
}

func (s *Server) handleChatCompletions(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	s.requestCount++
	s.mu.Unlock()

	body, err := io.ReadAll(r.Body)
	if err != nil {
		http.Error(w, "bad request", http.StatusBadRequest)
		return
	}
	var payload struct {
		Model    string            `json:"model"`
		Messages []json.RawMessage `json:"messages"`
	}
	if err := json.Unmarshal(body, &payload); err != nil {
		http.Error(w, "invalid json", http.StatusBadRequest)
		return
	}
	model := s.resolveAlias(payload.Model)
	if model == "" {
		model = "local/unknown"
	}

	// Budget reservation (worst-case estimate).
	budgetUSD := 0.0
	if h := r.Header.Get("X-BanglaTau-Budget-USD"); h != "" {
		if v, err := strconv.ParseFloat(h, 64); err == nil {
			budgetUSD = v
		}
	} else {
		// default small reservation when header not set
		budgetUSD = s.computeCost(model, 1000, 200)
	}
	if !s.budgetTracker.SpendAtomically(budgetUSD) {
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("X-BanglaTau-Budget-Status", "exceeded")
		w.WriteHeader(http.StatusPaymentRequired)
		_ = json.NewEncoder(w).Encode(map[string]any{
			"error": map[string]any{
				"code":         "budget_exceeded",
				"spent_usd":    s.budgetTracker.Spent(),
				"reserved_usd": s.budgetTracker.Reserved(),
				"cap_usd":      s.budgetTracker.Cap(),
			},
		})
		return
	}

	inputTokens := len(body) / 4
	outputTokens := 50
	actualCost := s.computeCost(model, inputTokens, outputTokens)
	s.budgetTracker.ReconcileActual(actualCost)

	runID := r.Header.Get("X-BanglaTau-Run-ID")
	if runID == "" {
		runID = fmt.Sprintf("run-%d", time.Now().Unix())
	}
	_ = s.ledger.Append(runID, actualCost, model, s.upstreamURL)

	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(map[string]any{
		"id":      "cmpl-" + randID(8),
		"object":  "chat.completion",
		"created": time.Now().Unix(),
		"model":   model,
		"choices": []map[string]any{
			{
				"index": 0,
				"message": map[string]any{
					"role":    "assistant",
					"content": "[eval-proxy simulated response]",
				},
				"finish_reason": "stop",
			},
		},
		"usage": map[string]any{
			"prompt_tokens":     inputTokens,
			"completion_tokens": outputTokens,
			"total_tokens":      inputTokens + outputTokens,
		},
	})
}

func randID(n int) string {
	b := make([]byte, n)
	if _, err := rand.Read(b); err != nil {
		return "fallback"
	}
	return hex.EncodeToString(b)
}

// Helpers exposed for tests.
func (s *Server) BudgetTracker() *budget.Tracker { return s.budgetTracker }
