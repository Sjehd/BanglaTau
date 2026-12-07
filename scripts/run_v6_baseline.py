"""Gate-A-gated full v6 baseline with per-cell checkpointing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from banglatau.domains import DOMAINS

from run_v6_baseline_cell import main as run_cell

CONDITIONS = ("C0", "C1", "C2", "C3")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=".")
    p.add_argument("--out-dir", default="results/runs/v6_baseline")
    p.add_argument("--trials", type=int, default=4)
    args = p.parse_args(argv)
    root = Path(args.root).resolve()
    plan_path = root / "configs/v6_budget_plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.exists() else {}
    if not (plan.get("gate_a") or {}).get("approved"):
        print(json.dumps({"ok": False, "error": "Gate A not approved", "gate_a": plan.get("gate_a", {"approved": False})}))
        return 1
    lineup = plan.get("lineup") or {}
    models = [lineup.get("open_weight_tier", {}).get("model", "ollama/qwen3.5:9b"), lineup.get("mid_tier", {}).get("model"), lineup.get("frontier_tier", {}).get("model")]
    models = [m for m in models if m]
    user = plan.get("reference_user_model", "ollama/qwen3.5:9b")
    max_budget = float(plan.get("max_budget_usd", 0.0) or 0.0)
    out_dir = root / args.out_dir
    completed = []
    skipped = []
    for model in models:
        for domain in DOMAINS:
            for condition in CONDITIONS:
                cell_dir = out_dir / model.replace("/", "_")
                cell_jsonl = cell_dir / f"{domain}_{condition}.jsonl"
                if cell_jsonl.exists():
                    records = [json.loads(x) for x in cell_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
                    if not any((r.get("outcome_bucket") == "infra_error" or (r.get("episode_flags") or {}).get("infra_error")) for r in records):
                        skipped.append(f"{model}:{domain}:{condition}")
                        continue
                rc = run_cell([
                    "--root", str(root), "--domain", domain, "--condition", condition, "--agent", model, "--user", user,
                    "--trials", str(args.trials), "--out-dir", str(cell_dir), "--budget-usd", str(max_budget),
                ])
                if rc != 0:
                    print(json.dumps({"ok": False, "failed_cell": f"{model}:{domain}:{condition}"}))
                    return rc
                completed.append(f"{model}:{domain}:{condition}")
    print(json.dumps({"ok": True, "completed": len(completed), "skipped": len(skipped), "max_budget_usd": max_budget}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
