"""Re-run one v6 baseline cell after Gate A approval."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from banglatau.conditions import get_condition
from banglatau.domains import load_domain
from banglatau.runner import BudgetGuard, make_agent, make_simulator, run_trials
from banglatau.scoring import SCORING_VERSION


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=".")
    p.add_argument("--domains-root", default="data/heldout/v6.0.0/domains")
    p.add_argument("--domain", required=True)
    p.add_argument("--condition", required=True, choices=["C0", "C1", "C2", "C3"])
    p.add_argument("--agent", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--trials", type=int, default=4)
    p.add_argument("--max-steps", type=int, default=30)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--budget-usd", type=float, default=0.0)
    args = p.parse_args(argv)
    root = Path(args.root).resolve()
    plan = json.loads((root / "configs/v6_budget_plan.json").read_text(encoding="utf-8")) if (root / "configs/v6_budget_plan.json").exists() else {}
    paid = not args.agent.startswith(("ollama/", "ollama_chat/")) or not args.user.startswith(("ollama/", "ollama_chat/"))
    if paid and not (plan.get("gate_a") or {}).get("approved"):
        print(json.dumps({"ok": False, "error": "Gate A not approved; paid baseline cell refused"}))
        return 1
    os.environ.setdefault("BANGLATAU_OLLAMA_NUM_CTX", "16384")
    domains_root = root / args.domains_root
    domain = load_domain(args.domain, root=domains_root)
    condition = get_condition(args.condition)
    agent = make_agent(args.agent, domain, condition, cache=None, max_total_wait_s=300.0)
    simulator = make_simulator(args.user, cache=None, max_total_wait_s=300.0)
    if hasattr(simulator, "temperature"):
        simulator.temperature = 0.0
    guard = BudgetGuard(limit_usd=args.budget_usd)
    records: list[dict] = []
    scores_by_task = {}
    for task in sorted(domain.tasks, key=lambda t: t.id):
        scores, _ = run_trials(task, domain, agent, simulator, condition, trials=args.trials, max_steps=args.max_steps, budget=guard, records=records)
        scores_by_task[task.id] = scores
    out_dir = root / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / f"{args.domain}_{args.condition}"
    jsonl = base.with_suffix(".jsonl")
    with jsonl.open("w", encoding="utf-8") as fh:
        for rec in records:
            rec.update({"agent_model": args.agent, "user_model": args.user, "domain": args.domain, "condition": args.condition, "trials": args.trials, "seed": args.seed, "scorer_version": SCORING_VERSION, "taskset_version": "v6.0.0-heldout", "dry_run": False})
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    result = {"ok": True, "cell": f"{args.domain}_{args.condition}", "n_records": len(records), "trajectory_file": str(jsonl), "cost_usd": guard.spent_usd}
    base.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
