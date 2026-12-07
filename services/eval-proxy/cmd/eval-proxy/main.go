package main

import (
	"flag"
	"fmt"
	"log"
	"net/http"
)

// These will be set via linker flags or compile-time constants
var (
	listenAddr    = "127.0.0.1:8787"
	upstreamURL   = ""
	maxBudgetUSD  = 0.0
	pricingFile   = "configs/model_pricing.json"
	aliasesFile   = "configs/model_aliases.json"
	cacheDir      = ""
	ledgerDir     = ""
	rpm           = 60
	maxConcurrent = 10
)

func main() {
	listenFlag := flag.String("listen", listenAddr, "Address to listen on (host:port)")
	upstreamFlag := flag.String("upstream-url", upstreamURL, "Upstream base URL for model responses")
	budgetFlag := flag.Float64("max-budget-usd", maxBudgetUSD, "Maximum USD budget cap for the run")
	pricingFlag := flag.String("pricing-file", pricingFile, "Path to model pricing JSON file")
	aliasesFlag := flag.String("aliases-file", aliasesFile, "Path to model aliases JSON file")
	cacheFlag := flag.String("cache-dir", cacheDir, "Path to cache directory")
	ledgerFlag := flag.String("ledger-dir", ledgerDir, "Path to ledger directory")
	rpmFlag := flag.Int("rpm", rpm, "Tokens per minute rate limiter")
	maxConcFlag := flag.Int("max-concurrency", maxConcurrent, "Maximum concurrent requests")

	flag.Parse()

	listenAddr = *listenFlag
	upstreamURL = *upstreamFlag
	maxBudgetUSD = *budgetFlag
	pricingFile = *pricingFlag
	aliasesFile = *aliasesFlag
	if *cacheFlag != "" {
		cacheDir = *cacheFlag
	}
	if *ledgerFlag != "" {
		ledgerDir = *ledgerFlag
	}
	rpm = *rpmFlag
	maxConcurrent = *maxConcFlag

	// Initialize components
	// simplified: just log and start HTTP server
	log.Printf("eval-proxy starting:")
	log.Printf("  listen: %s", listenAddr)
	log.Printf("  upstream-url: %s", upstreamURL)
	log.Printf("  max-budget-usd: %.2f", maxBudgetUSD)
	log.Printf("  rpm: %d, max-concurrency: %d", rpm, maxConcurrent)

	// In a full implementation, would initialize:
	// - budget.Tracker
	// - cache.DiskCache
	// - ledger.Ledger
	// - http.Server with middleware

	// For now, just start a basic HTTP handler
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprintln(w, "eval-proxy placeholder - implement full ServeHTTP")
	})

	if err := http.ListenAndServe(listenAddr, nil); err != nil {
		log.Fatalf("failed to start server: %v", err)
	}
}
