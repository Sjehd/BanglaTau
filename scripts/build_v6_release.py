"""Build/verify BanglaTau v6.0.0 release from saved artifacts only."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path

from banglatau.scoring import SCORING_VERSION

ROOT = Path(__file__).resolve().parents[1]
BUCKETS = ("pass", "task_failure", "fidelity_failure", "infra_error")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def jsonl(path: Path):
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def pk(c: int, n: int, k: int):
    return None if n < k else (math.comb(c, k) / math.comb(n, k) if c >= k else 0.0)


def git_sha() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def reward(rec):
    return (rec.get("score") or {}).get("reward", rec.get("reward"))


def bucket(rec):
    return rec.get("outcome_bucket") or ((rec.get("score") or {}).get("detail") or {}).get("outcome_bucket") or "unknown"


def model_tier(name: str, plan: dict) -> str:
    low = name.lower()
    if low.startswith(("ollama/", "ollama_chat/")) or "qwen" in low:
        return "open_weight"
    lin = plan.get("lineup") or {}
    if low == str((lin.get("mid_tier") or {}).get("model", "")).lower():
        return "mid_tier"
    if low == str((lin.get("frontier_tier") or {}).get("model", "")).lower():
        return "frontier"
    return "unknown"


def summarize(records: list[dict], plan: dict) -> tuple[list[dict], list[dict]]:
    groups = defaultdict(list)
    for rec in records:
        model = str(rec.get("agent_model") or "unknown")
        groups[(model, rec.get("condition", "unknown"), rec.get("domain", "unknown"))].append(rec)
    rows = []
    for (model, condition, domain), rs in sorted(groups.items()):
        def tele(key: str, rs=rs) -> float:
            return sum(float((r.get("telemetry") or {}).get(key, 0) or 0) for r in rs)

        counts = {b: sum(1 for r in rs if bucket(r) == b) for b in BUCKETS}
        by_task = defaultdict(list)
        for r in rs:
            if bucket(r) != "infra_error":
                by_task[str(r.get("task_id"))].append(1 if reward(r) == 1 else 0)
        n_trials = len(rs)
        n_completed = sum(len(v) for v in by_task.values())
        kvals = {k: [] for k in (1, 2, 3, 4)}
        for vals in by_task.values():
            c = sum(vals)
            n = len(vals)
            for k in kvals:
                value = pk(c, n, k)
                if value is not None:
                    kvals[k].append(value)
        successes = sum(sum(v) for v in by_task.values())
        rows.append({
            "model_tier": model_tier(model, plan), "agent_model": model,
            "agent_model_digest": next((r.get("agent_model_digest") for r in rs if r.get("agent_model_digest")), None),
            "condition": condition, "domain": domain, "n_tasks": len(by_task), "n_trials": n_trials,
            "n_completed_trials": n_completed, "n_infra_error": counts["infra_error"],
            "pass@1": successes / n_completed if n_completed else None, "pass^1": pk(successes, n_completed, 1),
            **{f"pass^{k}": (sum(kvals[k]) / len(kvals[k]) if kvals[k] else None) for k in (1, 2, 3, 4) if k != 1},
            "task_failure": counts["task_failure"], "fidelity_failure": counts["fidelity_failure"], "infra_error": counts["infra_error"],
            "tokens_in": int(tele("tokens_in")), "tokens_out": int(tele("tokens_out")), "cost_usd": round(tele("cost_usd"), 6),
            "runtime_s": round(tele("latency_s"), 6),
        })
    per_model = []
    models = sorted({r["agent_model"] for r in rows})
    for model in models:
        selected = [r for r in rows if r["agent_model"] == model]
        n = sum(r["n_trials"] for r in selected)
        comp = sum(r["n_completed_trials"] for r in selected)
        # Recompute from raw rows for honest model-level pass^k.
        raw = [rec for rec in records if str(rec.get("agent_model") or "unknown") == model]
        by_task = defaultdict(list)
        for rec in raw:
            if bucket(rec) != "infra_error":
                key = (str(rec.get("domain")), str(rec.get("condition")), str(rec.get("task_id")))
                by_task[key].append(1 if reward(rec) == 1 else 0)
        kvals = {k: [] for k in (1, 2, 3, 4)}
        for vals in by_task.values():
            for k in kvals:
                value = pk(sum(vals), len(vals), k)
                if value is not None:
                    kvals[k].append(value)
        successes = sum(sum(v) for v in by_task.values())
        per_model.append({
            "model_tier": model_tier(model, plan), "agent_model": model, "n_trials": n, "n_completed_trials": comp,
            "n_infra_error": sum(r["n_infra_error"] for r in selected), "pass@1": successes / comp if comp else None,
            "pass^1": pk(successes, comp, 1), **{f"pass^{k}": (sum(kvals[k]) / len(kvals[k]) if kvals[k] else None) for k in (1, 2, 3, 4) if k != 1},
            "task_failure": sum(r["task_failure"] for r in selected), "fidelity_failure": sum(r["fidelity_failure"] for r in selected),
            "infra_error": sum(r["infra_error"] for r in selected), "tokens_in": sum(r["tokens_in"] for r in selected),
            "tokens_out": sum(r["tokens_out"] for r in selected), "cost_usd": round(sum(r["cost_usd"] for r in selected), 6),
            "runtime_s": round(sum(r["runtime_s"] for r in selected), 6),
        })
    return rows, per_model


def verify_pins(root: Path) -> list[str]:
    freeze = load_json(root / "configs/v6_eval_freeze.json", {}) or {}
    errors = []
    for rel, info in (freeze.get("scorer_files") or {}).items():
        path = root / rel
        if not path.exists():
            errors.append(f"missing {rel}")
        elif sha(path) != info.get("sha256"):
            errors.append(f"hash drift {rel}")
    return errors


def reproduce_sh() -> str:
    return """#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"
PY=(uv run --offline python)
if command -v uv >/dev/null 2>&1; then PY=(uv run --offline python); else PY=(python); fi

# 1. Verify frozen SHA-256 pins and held-out split integrity.
"${PY[@]}" scripts/build_v6_release.py --root "$ROOT" --verify-only
uv run --offline banglatau oracle --all --root data/heldout/v6.0.0/domains || "${PY[@]}" -m banglatau.cli oracle --all --root data/heldout/v6.0.0/domains

# 2. Re-score saved raw trajectories offline; no model/network calls.
if command -v uv >/dev/null 2>&1; then
  uv run --offline banglatau rescore results/runs/v6_baseline results/runs/v6_pilot_c0_c2
else
  "${PY[@]}" -m banglatau.cli rescore results/runs/v6_baseline results/runs/v6_pilot_c0_c2
fi

# 3. Rebuild leaderboard/release metrics from artifacts.
"${PY[@]}" scripts/build_v6_release.py --root "$ROOT" --out-dir results/releases/v6.0.0

# Re-run ONE baseline cell (example; replace model with approved Gate A model):
# uv run --offline python scripts/run_v6_baseline_cell.py --domain mfs --condition C0 --agent ollama/qwen3.5:9b --user ollama/qwen3.5:9b --trials 4 --out-dir results/runs/v6_baseline
"""


def render_leaderboard(summary: dict) -> str:
    lines = ["# BanglaTau v6.0.0 Leaderboard", "", "Generated from `summary_metrics.json`; no placeholders. `null`/unmeasured means not measured. `infra_error` is separate from model failures.", "", "| Tier | Model | pass@1 | pass^1 | pass^2 | pass^3 | pass^4 | task_failure | fidelity_failure | infra_error | tokens_in | tokens_out | cost_usd | runtime_s |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    if not summary["per_model"]:
        lines += ["| unmeasured | unmeasured | null | null | null | null | null | null | null | null | null | null | null | null |", "", "**Status: PENDING — no verified v6 full-baseline artifacts.**"]
    for r in summary["per_model"]:
        vals = [r["model_tier"], r["agent_model"], *[r.get(k) for k in ("pass@1", "pass^1", "pass^2", "pass^3", "pass^4", "task_failure", "fidelity_failure", "infra_error", "tokens_in", "tokens_out", "cost_usd", "runtime_s")]]
        lines.append("| " + " | ".join("null" if v is None else str(v) for v in vals) + " |")
    lines += ["", "CSV: `summary_metrics.csv`. Raw artifacts are pinned in `manifest.json`."]
    return "\n".join(lines) + "\n"


def sync_docs(root: Path, leaderboard: str) -> None:
    block = "<!-- V6_RESULTS_BEGIN -->\n" + leaderboard + "\n<!-- V6_RESULTS_END -->\n"
    for rel in ("paper/paper.md", "hf/README.md", "DATASET_CARD.md", "README.md"):
        path = root / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        if "<!-- V6_RESULTS_BEGIN -->" in text:
            pre = text.split("<!-- V6_RESULTS_BEGIN -->", 1)[0]
            post = text.split("<!-- V6_RESULTS_END -->", 1)[1] if "<!-- V6_RESULTS_END -->" in text else ""
            text = pre + block + post
        else:
            text += "\n\n## BanglaTau v6.0.0 results\n\n" + block
        path.write_text(text, encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=str(ROOT))
    p.add_argument("--runs-dir", default="results/runs/v6_baseline")
    p.add_argument("--out-dir", default="results/releases/v6.0.0")
    p.add_argument("--allow-pending", action="store_true")
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--no-sync-docs", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.root).resolve()
    errors = verify_pins(root)
    if args.verify_only:
        print(json.dumps({"ok": not errors, "errors": errors}))
        return 0 if not errors else 1
    records = jsonl(root / args.runs_dir.rstrip("/")) if (root / args.runs_dir).is_file() else [r for path in (root / args.runs_dir).rglob("*.jsonl") for r in jsonl(path)]
    plan = load_json(root / "configs/v6_budget_plan.json", {}) or {}
    rows, per_model = summarize(records, plan)
    if not records and not args.allow_pending:
        print(json.dumps({"ok": False, "error": "no verified full-baseline trajectories", "pin_errors": errors}))
        return 1
    summary = {"schema": "banglatau.v6.summary_metrics/v1", "release_version": "v6.0.0", "scorer_version": SCORING_VERSION, "status": "measured" if records else "pending", "n_records": len(records), "pin_errors": errors, "rows": rows, "per_model": per_model}
    out = root / args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary_metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    fields = ["model_tier", "agent_model", "agent_model_digest", "condition", "domain", "n_tasks", "n_trials", "n_completed_trials", "n_infra_error", "pass@1", "pass^1", "pass^2", "pass^3", "pass^4", "task_failure", "fidelity_failure", "infra_error", "tokens_in", "tokens_out", "cost_usd", "runtime_s"]
    with (out / "summary_metrics.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    leaderboard = render_leaderboard(summary)
    (root / "results/LEADERBOARD.md").write_text(leaderboard, encoding="utf-8")
    (out / "LEADERBOARD.md").write_text(leaderboard, encoding="utf-8")
    (out / "reproduce.sh").write_text(reproduce_sh(), encoding="utf-8")
    (out / "reproduce.sh").chmod(0o755)
    checks = {}
    for rel in ("configs/v6_eval_freeze.json", "data/heldout/v6.0.0/manifest.json", "judges.py", "banglatau/scoring.py", "tests/data/cmi_gold.manifest.json", "results/audits/human_vs_auto_agreement.json"):
        path = root / rel
        if path.exists():
            checks[rel] = sha(path)
    held = load_json(root / "data/heldout/v6.0.0/manifest.json", {}) or {}
    for item in held.get("heldout_task_files", []):
        path = root / item["task_file"]
        if path.exists():
            checks[item["task_file"]] = sha(path)
    artifact_checks = {path.relative_to(root).as_posix(): sha(path) for path in (root / args.runs_dir).rglob("*") if path.is_file()} if (root / args.runs_dir).exists() else {}
    model_digests = sorted({r.get("agent_model_digest") for r in records if r.get("agent_model_digest")})
    manifest = {"schema": "banglatau.v6.release_manifest/v1", "release_version": "v6.0.0", "git_commit": git_sha(), "scorer_version": SCORING_VERSION, "sha256": checks, "artifact_sha256": artifact_checks, "model_digests": model_digests, "gate_a_approved": bool(plan.get("gate_a", {}).get("approved")), "gate_b_publishing": "not_executed", "publishing_gated": True}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.no_sync_docs:
        sync_docs(root, leaderboard)
    print(json.dumps({"ok": not errors, "n_records": len(records), "out": str(out), "pin_errors": errors}))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
