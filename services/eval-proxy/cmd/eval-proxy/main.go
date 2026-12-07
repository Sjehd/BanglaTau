package main

import (
	"flag"
	"log"
	"net/http"
	"time"

	"github.com/nurunnobejisan/BanglaTau/services/eval-proxy/internal/proxy"
)

func main() {
	listen := flag.String("listen", "127.0.0.1:8787", "Address to listen on (host:port)")
	upstreamURL := flag.String("upstream-url", "", "Upstream base URL for model responses")
	maxBudgetUSD := flag.Float64("max-budget-usd", 0.0, "Maximum USD budget cap for the run")
	pricingFile := flag.String("pricing-file", "configs/model_pricing.json", "Path to model pricing JSON file")
	aliasesFile := flag.String("aliases-file", "configs/model_aliases.json", "Path to model aliases JSON file")
	cacheDir := flag.String("cache-dir", "", "Path to cache directory")
	ledgerDir := flag.String("ledger-dir", "", "Path to ledger directory")
	rpm := flag.Int("rpm", 60, "Tokens per minute rate limiter")
	maxConcurrent := flag.Int("max-concurrency", 10, "Maximum concurrent requests")
	flag.Parse()

	_ = cacheDir // reserved for future disk cache wiring
	srv := proxy.NewServer(*listen, *upstreamURL, *maxBudgetUSD, *pricingFile, *aliasesFile, *rpm, *maxConcurrent, *ledgerDir)

	httpSrv := &http.Server{
		Addr:              *listen,
		Handler:           srv,
		ReadHeaderTimeout: 10 * time.Second,
	}

	log.Printf("eval-proxy listening on %s (upstream=%s max_budget_usd=%.2f)", *listen, *upstreamURL, *maxBudgetUSD)
	if err := httpSrv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
		log.Fatalf("server error: %v", err)
	}
}
