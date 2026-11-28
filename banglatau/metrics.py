"""Metrics: pass^k reliability, language fidelity, and aggregation.

``pass^k`` follows τ-bench: with ``c`` successes out of ``n`` i.i.d. trials,
the unbiased estimate that *all k* trials succeed is::

    pass^k = C(c, k) / C(n, k)

Language fidelity is BanglaTau's novel metric family: does the agent answer in
the user's script, mirror the address form (and never say তুই to a customer),
and keep numerals/currency consistent?
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from banglatau.realism import address_form_of, detect_script
from banglatau.scoring import ScoreResult

__all__ = [
    "FidelityResult",
    "address_form_match",
    "aggregate",
    "numeral_consistency",
    "pass_hat_k",
    "script_match",
]


def pass_hat_k(successes: int, trials: int, k: int) -> float:
    """Unbiased pass^k estimate (0.0 when there are fewer than ``k`` successes)."""
    if trials <= 0 or k <= 0:
        raise ValueError("trials and k must be positive")
    if successes < 0 or successes > trials:
        raise ValueError("successes must be between 0 and trials")
    if k > trials:
        raise ValueError("k cannot exceed the number of trials")
    if successes < k:
        return 0.0
    return math.comb(successes, k) / math.comb(trials, k)


def script_match(expected: str, reply: str) -> bool:
    """Does ``reply`` use the script the user is speaking?

    ``mixed`` replies count as matching either Bangla or Banglish, because real
    agents code-switch; an English-only reply never matches a Bangla user.
    """
    actual = detect_script(reply)
    if expected in {"bangla", "banglish"}:
        return actual in {expected, "mixed"}
    if expected == "mixed":
        return actual in {"bangla", "banglish", "mixed"}
    return actual == expected


def address_form_match(expected: str, reply: str) -> bool:
    """Mirror the address form — and never address a customer as তুই."""
    actual = address_form_of(reply)
    if actual is None:
        return True  # neutral reply, nothing to mirror
    if actual == "tui":
        return False  # never acceptable towards a customer
    return actual == expected


def numeral_consistency(reply: str) -> bool:
    """Reject numbers that mix Bangla and ASCII digits inside one token."""
    tokens = reply.split()
    for token in tokens:
        has_bn = any("\u09e6" <= ch <= "\u09ef" for ch in token)
        has_ascii = any(ch.isdigit() and ch.isascii() for ch in token)
        if has_bn and has_ascii:
            return False
    return True


@dataclass
class FidelityResult:
    script_ok: int = 0
    address_ok: int = 0
    numeral_ok: int = 0
    total: int = 0

    @property
    def script_rate(self) -> float:
        return self.script_ok / self.total if self.total else 0.0

    @property
    def address_rate(self) -> float:
        return self.address_ok / self.total if self.total else 0.0

    @property
    def numeral_rate(self) -> float:
        return self.numeral_ok / self.total if self.total else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "n": self.total,
            "script_match": round(self.script_rate, 4),
            "address_form_match": round(self.address_rate, 4),
            "numeral_consistency": round(self.numeral_rate, 4),
        }


@dataclass
class Aggregate:
    condition: str
    domain: str
    n_tasks: int
    rewards: dict[str, list[int]] = field(default_factory=dict)  # task_id -> rewards
    failures: Counter[str] = field(default_factory=Counter)
    fidelity: FidelityResult = field(default_factory=FidelityResult)

    def pass_at(self, k: int) -> float:
        if not self.rewards:
            return 0.0
        values = [
            pass_hat_k(sum(rs), len(rs), k)
            for rs in self.rewards.values()
            if len(rs) >= k
        ]
        return sum(values) / len(values) if values else 0.0

    def as_dict(self) -> dict[str, Any]:
        n_trials = min((len(v) for v in self.rewards.values()), default=0)
        ks = [k for k in (1, 2, 3, 4) if k <= n_trials]
        return {
            "condition": self.condition,
            "domain": self.domain,
            "n_tasks": self.n_tasks,
            "n_trials": n_trials,
            "pass_hat": {f"pass^{k}": round(self.pass_at(k), 4) for k in ks},
            "mean_reward": round(
                sum(sum(v) for v in self.rewards.values())
                / max(1, sum(len(v) for v in self.rewards.values())),
                4,
            ),
            "failures": dict(self.failures),
            "fidelity": self.fidelity.as_dict(),
        }


def aggregate(
    condition: str,
    domain: str,
    scores_by_task: dict[str, list[ScoreResult]],
    replies: Sequence[tuple[str, str, str]] = (),
) -> Aggregate:
    """Aggregate per-task score lists (one list per trial) plus fidelity labels.

    ``replies`` is a sequence of ``(expected_script, expected_address_form,
    reply_text)`` triples collected from agent turns.
    """
    agg = Aggregate(condition=condition, domain=domain, n_tasks=len(scores_by_task))
    for task_id, results in scores_by_task.items():
        agg.rewards[task_id] = [r.reward for r in results]
        for result in results:
            agg.failures.update(result.failure_labels)
    for expected_script, expected_form, reply in replies:
        agg.fidelity.total += 1
        agg.fidelity.script_ok += int(script_match(expected_script, reply))
        agg.fidelity.address_ok += int(address_form_match(expected_form, reply))
        agg.fidelity.numeral_ok += int(numeral_consistency(reply))
    return agg


def aggregate_many(aggregates: Iterable[Aggregate]) -> list[dict[str, Any]]:
    return [a.as_dict() for a in aggregates]
