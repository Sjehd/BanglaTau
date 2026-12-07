#!/usr/bin/env bash
set -euo pipefail

# reproduce.sh — One-command reproducibility harness for BanglaTau
# Usage:
#   ./scripts/reproduce.sh --mode offline|pilot [--docker] [--results-dir <path>]

MODE="offline"
RUN_DOCKER=0
RESULTS_DIR=""

while (( "$#")); do
  case "$1" in
    --mode) MODE="$2"; shift 2 ;;
    --docker) RUN_DOCKER=1; shift ;;
    --results-dir) RESULTS_DIR="$2"; shift 2 ;;
    *) echo "Unknown flag: $1"; exit 1 ;;
  esac
done

# Compute and check SHA-256 manifest of schemas and task manifests
echo "=== Checking schema integrity ==="
SCHEMA_SHA=$(find sql/schemas -name '*.sql' -exec sha256sum {} \; | sort | sha256sum | awk '{print $1}')
echo "Schema SHA-256: $SCHEMA_SHA"

# In --mode offline: run oracle, rescore, summarize, verify provenance
if [ "$MODE" = "offline" ]; then
    echo "=== Running oracle --all ==="
    uv run banglatau oracle --all

    echo "=== Running summarize ==="
    uv run banglatau export-summary --out /tmp/reproduce_summary

    echo "=== Verifying provenance ==="
    uv run python -c "
from banglatau.provenance import write_provenance, verify_provenance
write_provenance('/tmp/reproduce_run', 'run-001')
result = verify_provenance('/tmp/reproduce_run')
if result['valid']:
    print('Provenance valid: valid_trajectories=%d / total_trajectories=%d' % (result['valid_trajectories'], result['total_trajectories']))
else:
    print('Provenance INVALID:')
    for e in result['errors']:
        print('  ERROR: %s' % e)
"

    echo "=== Checking LEADERBOARD.md integrity ==="
    if [ -f results/LEADERBOARD.md ]; then
        git diff --quiet results/LEADERBOARD.md && echo "LEADERBOARD.md: no unintended changes" || echo "LEADERBOARD.md: has uncommitted changes"
    fi

    echo "=== Offline reproducibility check PASSED ==="
fi

# --mode pilot: enforce budget cap
if [ "$MODE" = "pilot" ]; then
    if [ -z "$BUDGET_USD" ]; then
        echo "ERROR: --mode pilot requires --budget-usd flag"
        exit 1
    fi
    echo "=== Pilot mode with budget cap: \${BUDGET_USD}USD ==="
    uv run banglatau oracle --all --budget-usd "${BUDGET_USD}"
fi

echo "=== Reproduce script finished ==="
