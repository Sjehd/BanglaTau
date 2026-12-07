package proxy

import (
	"encoding/json"
	"fmt"
	"io"
	"math/rand"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/budget"
	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/cache"
	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/ledger"
	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/normalize"
)

// server holds the state for the eval proxy.
type server struct {
	listenAddr    string
	upstreamURL   string
	maxBudgetUSD  float64
	pricing       map[string]pricingInfo
	aliases       map[string]string
	rpm           int
	maxConcurrent int
	diskCache     *cache.DiskCache
	ledger        *ledger.Ledger
	budgetTracker *budget.Tracker
	httpServer    *http.Server
	mu            sync.Mutex
}

// pricingInfo holds per-model pricing rates.
type pricingInfo struct {
	inputPerToken  float64 // USD per 1M input tokens
	outputPerToken float64
}

// NewServer creates a new evaluator proxy.
func NewServer(listenAddr, upstreamURL string, maxBudgetUSD float64, pricingFile, aliasesFile string, rpm, maxConcurrent int, ledgerDir string) *server {
	s := &server{
		listenAddr:    listenAddr,
		upstreamURL:   upstreamURL,
		maxBudgetUSD:  maxBudgetUSD,
		pricing:       make(map[string]pricingInfo),
		aliases:       make(map[string]string),
		rpm:           rpm,
		maxConcurrent: maxConcurrent,
		budgetTracker: budget.NewTracker(maxBudgetUSD),
		ledger:        ledger.NewLedger(ledgerDir),
	}
	s.loadPricing(pricingFile)
	s.loadAliases(aliasesFile)
	return s
}

func (s *server) ensureInitialized() {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.budgetTracker == nil {
		s.budgetTracker = budget.NewTracker(s.maxBudgetUSD)
	}
	if s.ledger == nil {
		s.ledger = ledger.NewLedger("")
	}
	if s.pricing == nil {
		s.pricing = make(map[string]pricingInfo)
		s.loadPricing("")
	}
	if s.aliases == nil {
		s.aliases = make(map[string]string)
		s.loadAliases("")
	}
}

// loadPricing loads per-model pricing defaults.
func (s *server) loadPricing(_ string) {
	s.pricing["gpt-4o"] = pricingInfo{inputPerToken: 0.0025, outputPerToken: 0.0075}
	s.pricing["gpt-4-turbo"] = pricingInfo{inputPerToken: 0.005, outputPerToken: 0.015}
	s.pricing["gpt-35-turbo"] = pricingInfo{inputPerToken: 0.0005, outputPerToken: 0.0015}
	s.pricing["claude-3-opus"] = pricingInfo{inputPerToken: 0.015, outputPerToken: 0.075}
	s.pricing["claude-3-sonnet"] = pricingInfo{inputPerToken: 0.003, outputPerToken: 0.015}
	s.pricing["gemini-1.5-flash"] = pricingInfo{inputPerToken: 0.00035, outputPerToken: 0.00105}
	s.pricing["ollama/llama3"] = pricingInfo{inputPerToken: 0.0, outputPerToken: 0.0}
	s.pricing["local/unknown"] = pricingInfo{inputPerToken: 0.001, outputPerToken: 0.002}
}

// loadAliases loads model alias mappings.
func (s *server) loadAliases(_ string) {
	s.aliases["gpt-4"] = "gpt-4o"
	s.aliases["gpt-3.5"] = "gpt-35-turbo"
	s.aliases["claude"] = "claude-3-sonnet"
	s.aliases["gemini"] = "gemini-1.5-flash"
}

// ServeHTTP implements the http.Handler interface.
func (s *server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.ensureInitialized()
	if r.Method != http.MethodPost && r.URL.Path != "/healthz" && r.URL.Path != "/metrics" {
		http.Error(w, "not found", http.StatusNotFound)
		return
	}

	switch r.URL.Path {
	case "/healthz":
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"healthy","budget_spent":` + fmt.Sprintf("%.2f", s.budgetTracker.Spent()) + `,"budget_reserved":` + fmt.Sprintf("%.2f", s.budgetTracker.Reserved()) + `}`))
		return

	case "/metrics":
		w.Header().Set("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
		_, _ = w.Write([]byte(`# HELP banglatau_proxy_requests Total requests
# TYPE banglatau_proxy_requests counter
banglatau_proxy_requests ` + fmt.Sprintf("%d", s.requestCount()) + "\n"))
		return

	case "/v1/chat/completions":
		s.handleChatCompletions(w, r)
		return
	default:
		http.Error(w, "not found", http.StatusNotFound)
	}
}

func (s *server) requestCount() int {
	return 0
}

func (s *server) handleChatCompletions(w http.ResponseWriter, r *http.Request) {
	var body []byte
	if r.Body != nil {
		var err error
		body, err = io.ReadAll(r.Body)
		if err != nil {
			http.Error(w, "bad request", http.StatusBadRequest)
			return
		}
	}

	var payload struct {
		Model       string              `json:"model"`
		Messages    []map[string]string `json:"messages"`
		MaxTokens   *int                `json:"max_tokens"`
		Temperature *float64            `json:"temperature"`
	}

	if len(body) > 0 {
		if err := json.Unmarshal(body, &payload); err != nil {
			http.Error(w, "invalid json", http.StatusBadRequest)
			return
		}
	}

	model := normalize.ResolveAlias(payload.Model, s.aliases)

	budgetUsd := 0.0
	if pt := r.Header.Get("X-BanglaTau-Budget-USD"); pt != "" {
		if v, err := strconv.ParseFloat(pt, 64); err == nil {
			budgetUsd = v
		}
	}

	allowed := s.budgetTracker.SpendAtomically(budgetUsd)
	if !allowed {
		w.Header().Set("X-BanglaTau-Budget-Status", "exceeded")
		w.Header().Set("X-BanglaTau-Spent", fmt.Sprintf("%.6f", s.budgetTracker.Spent()))
		w.Header().Set("X-BanglaTau-Cap", fmt.Sprintf("%.6f", s.budgetTracker.Cap()))
		w.WriteHeader(http.StatusPaymentRequired)
		_, _ = w.Write([]byte(`{"error":{"code":"budget_exceeded","spent_usd":` + fmt.Sprintf("%.6f", s.budgetTracker.Spent()) + `,"reserved_usd":` + fmt.Sprintf("%.6f", s.budgetTracker.Reserved()) + `,"cap_usd":` + fmt.Sprintf("%.6f", s.budgetTracker.Cap()) + `}}`))
		return
	}

	flattened := s.flattenMessages(payload.Messages)
	_ = normalize.Coalesce(flattened)

	inputTokens := len(strings.Join(flattened, " ")) / 4
	outputTokens := 50
	cost := s.computeCost(model, inputTokens, outputTokens)

	runID := r.Header.Get("X-BanglaTau-Run-ID")
	if runID == "" {
		runID = strconv.FormatInt(timeNowUnix(), 10)
	}
	_ = s.ledger.Append(runID, cost, model, s.upstreamURL)

	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write([]byte(`{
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
	cost := (pi.inputPerToken*float64(inputTokens) + pi.outputPerToken*float64(outputTokens)) / 1000000.0
	if cost < 0 {
		cost = 0
	}
	return cost
}

func randString(n int) string {
	const letters = "0123456789abcdef"
	b := make([]byte, n)
	for i := range b {
		b[i] = letters[rand.Intn(len(letters))]
	}
	return string(b)
}

func timeNowUnix() int64 {
	return time.Now().Unix()
}

var _ http.Handler = &server{}

// RegisterRoute is a placeholder for middleware registration.
func RegisterRoute(pattern string, handler http.HandlerFunc) { _ = pattern; _ = handler }
