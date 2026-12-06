"""Causal Attribution & Counterfactual Fault Diagnosis (`banglatau/verify/causal.py`, `v17.0`).

Isolates trial failures across 4 deterministic causal categories:
1. ``model_reasoning``: wrong business logic, skipped invariant preconditions, or wrong DB state.
2. ``prompt_scaffold``: max-steps exhaustion, address-form/script formatting, or empty tool output.
3. ``tool_schema_mismatch``: unknown tool name or Pydantic argument validation failure.
4. ``language_dialect_parsing``: Bangla/Banglish numeral, entity, or dialect misparse.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from banglatau.verify.invariants import verify_trajectory_invariants

__all__ = [
    "CausalReport",
    "classify_trial_fault",
    "diagnose_run_artifact",
    "diagnose_run_file",
]

CAUSAL_BUCKETS = (
    "model_reasoning",
    "prompt_scaffold",
    "tool_schema_mismatch",
    "language_dialect_parsing",
)


@dataclass(frozen=True)
class CausalReport:
    domain: str
    condition: str
    total_trials: int
    outcome_pass_rate: float
    trajectory_pass_rate: float
    scrappy_win_rate: float
    fault_counts: dict[str, int]
    fault_shares: dict[str, float]

    def as_dict(self) -> dict[str, Any]:
        return {
            "domain": self.domain,
            "condition": self.condition,
            "total_trials": self.total_trials,
            "outcome_pass_rate": self.outcome_pass_rate,
            "trajectory_pass_rate": self.trajectory_pass_rate,
            "scrappy_win_rate": self.scrappy_win_rate,
            "outcome_vs_trajectory_gap": round(self.outcome_pass_rate - self.trajectory_pass_rate, 4),
            "fault_counts": self.fault_counts,
            "fault_shares": self.fault_shares,
        }


def classify_trial_fault(trial: dict[str, Any], has_invariant_violation: bool = False) -> str:
    """Deterministically attribute a failed or scrappy trial to its primary causal root."""
    labels = {str(lbl) for lbl in (trial.get("failure_labels") or [])}
    err_text = str(trial.get("error") or "").lower()

    if (
        {"bad_tool_args", "unknown_tool", "tool_error"} & labels
        or "validation error" in err_text
        or "unknown tool" in err_text
    ):
        return "tool_schema_mismatch"

    if (
        {"numeral_mismatch", "entity_misparse", "dialect_error"} & labels
        or "banglish" in err_text
        or "numeral" in err_text
    ):
        return "language_dialect_parsing"

    if (
        {"max_steps", "address_violation", "script_mismatch", "format_error"} & labels
        or "max_steps" in err_text
    ):
        return "prompt_scaffold"

    if has_invariant_violation or not bool(trial.get("reward", 0)):
        return "model_reasoning"

    return "model_reasoning"


def diagnose_run_artifact(data: dict[str, Any]) -> CausalReport:
    """Perform trajectory invariant verification and causal attribution on a run JSON payload."""
    domain = str(data.get("domain") or "mfs")
    condition = str(data.get("condition_id") or data.get("condition") or "C0")
    tasks_map = data.get("tasks") or {}

    total = 0
    outcome_ok = 0
    traj_ok = 0
    scrappy = 0
    faults: Counter[str] = Counter()

    for _task_id, trials in sorted(tasks_map.items()):
        if not isinstance(trials, list):
            continue
        for trial in trials:
            total += 1
            out_pass = bool(trial.get("reward", 0) == 1 or trial.get("db_match", False))
            calls = trial.get("tool_calls") or trial.get("actions") or []
            verdict = verify_trajectory_invariants(
                domain,
                calls,
                outcome_pass=out_pass,
                forbidden_actions=trial.get("forbidden_actions") or (),
            )
            if verdict.outcome_pass:
                outcome_ok += 1
            if verdict.trajectory_pass:
                traj_ok += 1
            if verdict.scrappy_win:
                scrappy += 1
            if not verdict.trajectory_pass:
                bucket = classify_trial_fault(trial, has_invariant_violation=not verdict.invariants_ok)
                faults[bucket] += 1

    denom = max(1, total)
    total_faults = sum(faults.values())
    fault_counts = {b: int(faults.get(b, 0)) for b in CAUSAL_BUCKETS}
    fault_shares = {
        b: (round(fault_counts[b] / total_faults, 4) if total_faults else 0.0)
        for b in CAUSAL_BUCKETS
    }
    return CausalReport(
        domain=domain,
        condition=condition,
        total_trials=total,
        outcome_pass_rate=round(outcome_ok / denom, 4) if total else 0.0,
        trajectory_pass_rate=round(traj_ok / denom, 4) if total else 0.0,
        scrappy_win_rate=round(scrappy / denom, 4) if total else 0.0,
        fault_counts=fault_counts,
        fault_shares=fault_shares,
    )


def diagnose_run_file(path: str | Path) -> dict[str, Any]:
    """Load ``path`` and return a serialized ``CausalReport`` dictionary."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return diagnose_run_artifact(raw).as_dict()
