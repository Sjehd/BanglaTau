"""Run the zero-cost local Ollama C0/C2 v6 pilot on sealed held-out tasks.

This script refuses paid providers.  It writes one raw JSONL trajectory file
and one checkpointed result JSON per cell.  It never uses human labels, never
rescores from scratch online, and never edits held-out tasks or judges.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from banglatau import __version__
from banglatau.agent import ollama_model_digest
from banglatau.conditions import get_condition
from banglatau.domains import DOMAINS, load_domain
from banglatau.metrics import aggregate
from banglatau.runner import BudgetGuard, make_agent, make_simulator, run_trials
from banglatau.scoring import SCORING_VERSION
from banglatau.tasksets import sha256_file

RELEASE_VERSION = "v6.0.0"
TASKSET_VERSION = "v6.0.0-heldout"
LOCAL_MODEL = "ollama/qwen3.5:9b"
PILOT_CONDITIONS = ("C0", "C2")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _telemetry_totals(records: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "tokens_in": int(sum(int((r.get("telemetry") or {}).get("tokens_in", 0) or 0) for r in records)),
        "tokens_out": int(sum(int((r.get("telemetry") or {}).get("tokens_out", 0) or 0) for r in records)),
        "cost_usd": round(sum(float((r.get("telemetry") or {}).get("cost_usd", 0.0) or 0.0) for r in records), 6),
        "latency_s": round(sum(float((r.get("telemetry") or {}).get("latency_s", 0.0) or 0.0) for r in records), 6),
    }


def _outcome_counts(records: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(str(r.get("outcome_bucket") or "unknown") for r in records)
    return {
        "pass": int(counts.get("pass", 0)),
        "task_failure": int(counts.get("task_failure", 0)),
        "fidelity_failure": int(counts.get("fidelity_failure", 0)),
        "infra_error": int(counts.get("infra_error", 0)),
        "unknown": int(counts.get("unknown", 0)),
        "n_trials": len(records),
    }


def _no_paid_model(spec: str) -> None:
    lowered = spec.lower()
    allowed_prefixes = ("ollama/", "ollama_chat/")
    if not lowered.startswith(allowed_prefixes):
        raise ValueError(f"v6 pilot is zero-cost local Ollama only; refusing paid provider {spec!r}")
    if lowered.split("/", 1)[1] not in {"qwen3.5:9b", "qwen2.5:7b"}:
        raise ValueError(f"v6 pilot requires local qwen3.5:9b or qwen2.5:7b; got {spec!r}")


def run_cell(
    *,
    root: Path,
    heldout_domains: Path,
    out_dir: Path,
    domain: str,
    condition_id: str,
    agent_model: str = LOCAL_MODEL,
    user_model: str = LOCAL_MODEL,
    trials: int = 1,
    max_steps: int = 30,
    seed: int = 0,
    resume: bool = True,
    task_limit: int | None = None,
) -> dict[str, Any]:
    _no_paid_model(agent_model)
    _no_paid_model(user_model)
    condition = get_condition(condition_id)
    domain_obj = load_domain(domain, root=heldout_domains)
    tasks = sorted(domain_obj.tasks, key=lambda t: t.id)
    if task_limit is not None:
        tasks = tasks[:task_limit]
    cell_name = f"{domain}_{condition.id}"
    cell_json = out_dir / f"{cell_name}.json"
    trajectory_jsonl = out_dir / f"{cell_name}.jsonl"
    if resume and cell_json.exists() and trajectory_jsonl.exists():
        try:
            prev = json.loads(cell_json.read_text(encoding="utf-8"))
            if int(prev.get("infra_error_count", prev.get("infra_errors", 0)) or 0) == 0:
                return {"status": "skipped", "cell": cell_name, "checkpoint": str(cell_json)}
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass

    os.environ.setdefault("BANGLATAU_OLLAMA_NUM_CTX", "16384")
    agent = make_agent(agent_model, domain_obj, condition, cache=None, max_total_wait_s=300.0)
    simulator = make_simulator(user_model, cache=None, max_total_wait_s=300.0)
    # v6 reference user is pinned: no sampling temperature.
    if hasattr(simulator, "temperature"):
        simulator.temperature = 0.0  # type: ignore[attr-defined]

    guard = BudgetGuard(limit_usd=0.0)
    records: list[dict[str, Any]] = []
    scores_by_task = {}
    replies: list[tuple[str, str, str]] = []
    started = time.perf_counter()
    for task in tasks:
        scores, task_replies = run_trials(
            task,
            domain_obj,
            agent,
            simulator,
            condition,
            trials=trials,
            max_steps=max_steps,
            budget=guard,
            records=records,
        )
        scores_by_task[task.id] = scores
        replies.extend(task_replies)
    runtime_s = time.perf_counter() - started

    condition_obj = condition
    manifest_path = heldout_domains / domain / "tasks.jsonl"
    agent_digest = ollama_model_digest(agent_model)
    user_digest = ollama_model_digest(user_model)
    run_id = f"v6-pilot-{uuid.uuid4().hex[:12]}"
    created_at = datetime.now(timezone.utc).isoformat()
    common = {
        "run_id": run_id,
        "created_at": created_at,
        "release_version": RELEASE_VERSION,
        "taskset_version": TASKSET_VERSION,
        "scorer_version": SCORING_VERSION,
        "schema": "banglatau.trajectory/v1",
        "banglatau_version": __version__,
        "agent_model": agent_model,
        "agent_model_digest": agent_digest,
        "user_model": user_model,
        "user_model_digest": user_digest,
        "condition": condition_obj.id,
        "condition_key": condition_obj.key,
        "domain": domain,
        "seed": seed,
        "trials": trials,
        "max_steps": max_steps,
        "agent_temperature": 0.0,
        "user_temperature": 0.0,
        "dry_run": False,
        "budget_usd": 0.0,
        "cost_usd": 0.0,
        "infra_error_separate": True,
        "tuned_on_evaluated_models": False,
        "manifest_sha256": sha256_file(manifest_path) if manifest_path.exists() else None,
        "prompt_hashes": {
            "policy_en": _sha256_text(domain_obj.policy_en),
            "policy_bn": _sha256_text(domain_obj.policy_bn),
        },
    }
    for record in records:
        record.update(common)

    trajectory_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with trajectory_jsonl.open("w", encoding="utf-8") as fh:
        for record in sorted(records, key=lambda r: (r["task_id"], r["trial"], r["domain"], r["condition"])):
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    agg = aggregate(condition_obj.key, domain, scores_by_task, replies).as_dict()
    outcome_counts = _outcome_counts(records)
    totals = _telemetry_totals(records)
    result = {
        **common,
        "schema": "banglatau.run-result/v6",
        "n_tasks": len(tasks),
        "n_trials": len(records),
        "trials_per_task": trials,
        "outcome_buckets": outcome_counts,
        "outcome_buckets_detailed": dict(Counter(str(r.get("outcome_bucket") or "unknown") for r in records)),
        "task_failure_count": outcome_counts["task_failure"],
        "fidelity_failure_count": outcome_counts["fidelity_failure"],
        "infra_error_count": outcome_counts["infra_error"],
        "infra_errors": outcome_counts["infra_error"],
        "tokens_in": totals["tokens_in"],
        "tokens_out": totals["tokens_out"],
        "telemetry": totals,
        "cost_usd": totals["cost_usd"],
        "runtime_s": round(runtime_s, 6),
        "trajectory_file": str(trajectory_jsonl),
        "trajectory_sha256": sha256_file(trajectory_jsonl),
        "aggregate": agg,
        "pass@1": agg.get("pass_hat", {}).get("pass^1"),
        "pass^1": agg.get("pass_hat", {}).get("pass^1"),
        "pass^2": agg.get("pass_hat", {}).get("pass^2"),
        "pass^3": agg.get("pass_hat", {}).get("pass^3"),
        "pass^4": agg.get("pass_hat", {}).get("pass^4"),
        "tasks": {task_id: [s.as_dict() for s in scores] for task_id, scores in scores_by_task.items()},
    }
    _write_json(cell_json, result)
    return {
        "status": "completed",
        "cell": cell_name,
        "checkpoint": str(cell_json),
        "trajectory_file": str(trajectory_jsonl),
        **outcome_counts,
        **totals,
        "runtime_s": result["runtime_s"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run zero-cost BanglaTau v6 C0/C2 local pilot.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--heldout-domains", default="data/heldout/v6.0.0/domains")
    parser.add_argument("--out-dir", default="results/runs/v6_pilot_c0_c2")
    parser.add_argument("--agent", default=LOCAL_MODEL)
    parser.add_argument("--user", default=LOCAL_MODEL)
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--max-steps", type=int, default=30)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--conditions", default="C0,C2")
    parser.add_argument("--domains", default=",".join(DOMAINS))
    parser.add_argument("--no-resume", action="store_true")
    parser.add_argument("--task-limit", type=int, default=None)
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    heldout_domains = (root / args.heldout_domains).resolve() if not Path(args.heldout_domains).is_absolute() else Path(args.heldout_domains)
    out_dir = (root / args.out_dir).resolve() if not Path(args.out_dir).is_absolute() else Path(args.out_dir)
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    domains = [d.strip() for d in args.domains.split(",") if d.strip()]
    summaries: list[dict[str, Any]] = []
    for domain in domains:
        for condition in conditions:
            summary = run_cell(
                root=root,
                heldout_domains=heldout_domains,
                out_dir=out_dir,
                domain=domain,
                condition_id=condition,
                agent_model=args.agent,
                user_model=args.user,
                trials=args.trials,
                max_steps=args.max_steps,
                seed=args.seed,
                resume=not args.no_resume,
                task_limit=args.task_limit,
            )
            summaries.append(summary)
            print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    totals = Counter()
    for s in summaries:
        totals.update({k: int(v) for k, v in s.items() if isinstance(v, int)})
    print(json.dumps({"pilot_summary": summaries, "totals": dict(totals)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
