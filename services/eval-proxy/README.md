# BanglaTau Eval Proxy

A zero-thirdd-party-dependency Go OpenAI-compatible eval proxy with budget enforcement,
rate limiting, caching, and ledger tracking. Pure-Python fallback available via
`banglatau/proxy.py`.

## Quick Start

```bash
# Build and run the proxy
docker build -t banglatau-eval-proxy ./services/eval-proxy
docker run -d -p 8787:8787 \
  -e MAX_BUDGET_USD=10.0 \
  -e UPSTREAM_URL=http://localhost:11434 \
  banglatau-eval-proxy
```

## CLI Flags

```
--listen           Listen address (default: 127.0.0.1:8787)
--upstream-url   Upstream model API base URL
--max-budget-usd USD  Maximum total spend for the run (enforced via X-BanglaTau-Budget-USD header)
--pricing-file   Path to model pricing JSON (default: configs/model_pricing.json)
--aliases-file   Path to model aliases JSON (default: configs/model_aliases.json)
--cache-dir      Path to opt-in disk cache directory
--ledger-dir     Path to JSONL spend ledger directory
--rpm              Tokens per minute rate limiter (default: 60)
--max-concurrency  Maximum concurrent requests (default: 10)
```

## Pure-Python Fallback

When `BANGLATAU_PROXY_URL` is unset, BanglaTau uses the pure-Python proxy
in `banglatau/proxy.py`. Set `BANGLATAU_PROXY_URL=http://127.0.0.1:8787`
to route through the Go proxy instead.

## License

MIT
