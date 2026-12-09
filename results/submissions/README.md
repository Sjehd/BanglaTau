# Verified submissions (`v21.0`)

Only real, non-dry-run executions belong here. `uv run banglatau leaderboard build`
re-scans this directory with provenance validation, and `dry_run: true` or mock
runs are rejected.

## 2026-12-09 — local Ollama smoke baseline

| Field | Value |
|---|---|
| Run file | [`v21_lite_baseline_mfs_C1.json`](v21_lite_baseline_mfs_C1.json) |
| Run ID | `run-39ca29b3d3eb` |
| Git commit | `294f71eb371b9f10f36542a58eeb2eab5f72ac87` |
| Agent / user simulator | `ollama/qwen3.5:9b` (`num_ctx=16384`, thinking off) |
| Ollama digest | `d63f830f28d5` |
| Taskset | `eval/v10.0-lite` (`manifest_sha256:2a5b046f...`) |
| Domain / condition | `mfs` / `C1` (`bn-user`) |
| Tasks | `mfs-0001`, `mfs-0023`, `mfs-0058` (1 trial, max 10 steps) |
| Result | `pass^1 = 0.0` (**0/3**); all 3 hit the step limit, 2 called a wrong tool |
| Resources | 290.3 s wall clock · 110,085 local tokens · **$0** paid API cost |
| Integrity | 0 infra errors · 0 rate limits · 0 quarantined episodes |

This is a **3-task smoke baseline**, not a full-suite model ranking. Reproduce with:

```bash
BANGLATAU_OLLAMA_NUM_CTX=16384 uv run python scripts/run_taskset_baseline.py \
  --taskset v10.0-lite --domain mfs --condition C1 --limit 3 \
  --agent ollama/qwen3.5:9b --user ollama/qwen3.5:9b \
  --out results/submissions/v21_lite_baseline_mfs_C1.json
uv run banglatau attest export results/submissions/v21_lite_baseline_mfs_C1.json \
  --out results/attestations/v21_lite_baseline_mfs_C1
uv run banglatau attest verify results/attestations/v21_lite_baseline_mfs_C1/bundle.tar.gz
uv run banglatau leaderboard build
```

Attestation bundle: [`results/attestations/v21_lite_baseline_mfs_C1/`](../attestations/v21_lite_baseline_mfs_C1/).
