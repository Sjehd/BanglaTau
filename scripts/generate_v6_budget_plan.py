"""Generate a Gate-A budget plan from C0/C2 pilot JSONL telemetry."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

DOMAINS = ("mfs", "fcommerce", "bank", "telecom")


def jsonl(path: Path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def bucket(rec):
    return rec.get("outcome_bucket") or "unknown"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=".")
    p.add_argument("--pilot-dir", default="results/runs/v6_pilot_c0_c2")
    p.add_argument("--out", default="configs/v6_budget_plan.json")
    p.add_argument("--max-budget-usd", type=float, default=50.0)
    p.add_argument("--trials-per-task", type=int, default=4)
    args = p.parse_args(argv)
    root = Path(args.root).resolve()
    pilot_dir = root / args.pilot_dir
    records = [r for path in pilot_dir.rglob("*.jsonl") for r in jsonl(path)] if pilot_dir.exists() else []
    heldout_manifest = json.loads((root / "data/heldout/v6.0.0/manifest.json").read_text(encoding="utf-8"))
    n_heldout = int(heldout_manifest["heldout_total_tasks"])
    pilot_conditions = sorted({r.get("condition") for r in records if r.get("condition")})
    n_pilot_episodes = len(records)
    n_pilot_tasks = len({(r.get("domain"), r.get("task_id")) for r in records})
    tokens_in = sum(int((r.get("telemetry") or {}).get("tokens_in", 0) or 0) for r in records)
    tokens_out = sum(int((r.get("telemetry") or {}).get("tokens_out", 0) or 0) for r in records)
    cost = sum(float((r.get("telemetry") or {}).get("cost_usd", 0.0) or 0.0) for r in records)
    latency = sum(float((r.get("telemetry") or {}).get("latency_s", 0.0) or 0.0) for r in records)
    per_episode_in = tokens_in / n_pilot_episodes if n_pilot_episodes else None
    per_episode_out = tokens_out / n_pilot_episodes if n_pilot_episodes else None
    counts = {b: sum(1 for r in records if bucket(r) == b) for b in ("pass", "task_failure", "fidelity_failure", "infra_error", "unknown")}
    full_episodes_per_model = n_heldout * 4 * args.trials_per_task
    projected_total_in = (per_episode_in or 0.0) * full_episodes_per_model
    projected_total_out = (per_episode_out or 0.0) * full_episodes_per_model

    def tier(name, model, key_env, input_price, output_price):
        projected_cost = projected_total_in / 1_000_000 * input_price + projected_total_out / 1_000_000 * output_price
        return {
            "tier": name, "model": model, "api_key_env": key_env, "api_key_present_at_generation": bool(os.environ.get(key_env)),
            "pricing_per_1m_tokens": {"input_usd": input_price, "output_usd": output_price, "basis": "standard December 2026 reference; projection only, not actual spend"},
            "projected_tokens_in": round(projected_total_in), "projected_tokens_out": round(projected_total_out),
            "projected_full_baseline_episodes_per_model": full_episodes_per_model, "projected_cost_usd": round(projected_cost, 6),
            "actual_cost_usd": None, "not_executed": True,
        }

    plan = {
        "schema": "banglatau.v6-budget-plan/v1", "release_version": "v6.0.0", "generated_from": "C0/C2 local Ollama pilot raw JSONL telemetry",
        "gate_a": {"approved": False, "requires_explicit_human_approval": True, "paid_models_locked": True, "approval_file": None},
        "gate_b": {"publishing_approved": False, "pypi_upload_executed": False, "huggingface_push_executed": False, "public_release_tag_executed": False},
        "max_budget_usd": args.max_budget_usd, "circuit_breaker": {"hard_max_budget_usd": args.max_budget_usd, "on_exceed": "stop_before_next_paid_call"},
        "reference_user_model": "ollama/qwen3.5:9b", "reference_user_paid": False,
        "trials_per_task": args.trials_per_task, "conditions": ["C0", "C1", "C2", "C3"], "domains": list(DOMAINS),
        "n_heldout_tasks": n_heldout,
        "pilot": {"conditions": pilot_conditions, "n_episodes": n_pilot_episodes, "n_tasks": n_pilot_tasks, "n_heldout_tasks": n_heldout,
                  "tokens_in": tokens_in, "tokens_out": tokens_out, "tokens_per_episode_in": per_episode_in, "tokens_per_episode_out": per_episode_out,
                  "tokens_per_task_in": tokens_in / n_pilot_tasks if n_pilot_tasks else None, "tokens_per_task_out": tokens_out / n_pilot_tasks if n_pilot_tasks else None,
                  "empirical_tokens_per_task": (tokens_in + tokens_out) / n_pilot_tasks if n_pilot_tasks else None,
                  "cost_usd": round(cost, 6), "runtime_s": round(latency, 6), **counts, "raw_dir": str(pilot_dir)},
        "lineup": {
            "open_weight_tier": {"model": "ollama/qwen3.5:9b", "model_tag": "qwen3.5:9b", "budget_usd": 0.0, "cost_usd": 0.0, "local": True, "projected_cost_usd": 0.0},
            "mid_tier": tier("mid_tier", "openai/gpt-6-luna", "OPENAI_API_KEY", 0.10, 0.50),
            "frontier_tier": tier("frontier_tier", "openai/gpt-6.2-sol", "OPENAI_API_KEY", 2.00, 10.00),
        },
        "detected_api_env_vars": sorted(k for k in os.environ if k.endswith(("API_KEY", "AUTH_TOKEN", "BASE_URL", "API_BASE"))),
        "ollama_list_note": "Check `ollama list`; qwen3.5:9b local digest recorded in trajectories when available; no secrets recorded.",
        "no_scope_expansion": True, "no_synthetic_labels": True, "no_paid_runs_without_gate_a": True,
    }
    out = root / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"ok": bool(records), "n_pilot_episodes": n_pilot_episodes, "n_pilot_tasks": n_pilot_tasks, "tokens_in": tokens_in, "tokens_out": tokens_out, "out": str(out)}))
    return 0 if records else 1


if __name__ == "__main__":
    raise SystemExit(main())
