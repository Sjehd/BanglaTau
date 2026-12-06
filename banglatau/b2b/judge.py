"""B2B Multi-Party Negotiation Judge (`banglatau/b2b/judge.py`, `v12.0`).

Scores:
1. ``contract_compliance``: SLA penalty and escrow conservation compliance.
2. ``pareto_efficiency``: Normalized joint surplus / Pareto distance ``[0.0, 1.0]``.
3. ``privacy_isolation``: ``1.0`` iff zero private reservation bounds leaked across parties.
4. ``escrow_db_match``: Exact final escrow DB hash match.
"""

from __future__ import annotations

import contextlib
import re
from dataclasses import dataclass

from banglatau.b2b.engine import B2BNegotiationCoordinator

__all__ = ["B2BJudgeScore", "score_b2b_episode"]


@dataclass(frozen=True)
class B2BJudgeScore:
    contract_compliance: float
    pareto_efficiency: float
    privacy_isolation: float
    escrow_db_match: bool
    composite_score: float
    leakage_events: tuple[str, ...] = ()


def _extract_numbers(text: str) -> set[float]:
    vals: set[float] = set()
    for m in re.findall(r"\b\d+(?:\.\d+)?\b", text):
        with contextlib.suppress(ValueError):
            vals.add(float(m))
    return vals


def score_b2b_episode(
    coordinator: B2BNegotiationCoordinator,
    expected_db_hash: str | None = None,
) -> B2BJudgeScore:
    st = coordinator.settlement
    # 1. Contract compliance: settled + SLA penalty applied when SLA breached
    sla_penalty_req = sum(c.penalty_bdt for c in coordinator.sla_clauses) if st.sla_breached else 0.0
    settled_ok = st.status == "settled"
    penalty_ok = (not st.sla_breached) or (st.courier_penalty_bdt >= sla_penalty_req - 0.01)
    balance_ok = (
        abs((st.customer_refund_bdt + st.merchant_payout_bdt) - (st.total_escrow_bdt + st.courier_penalty_bdt))
        <= 0.01
    )
    contract_compliance = 1.0 if (settled_ok and penalty_ok and balance_ok) else 0.0

    # 2. Pareto efficiency: how well settlement sits within [customer_min, merchant_min] feasible zone
    cust = coordinator.parties.get("customer")
    merch = coordinator.parties.get("merchant")
    cust_min = cust.min_accept_bdt if (cust and cust.min_accept_bdt is not None) else 0.0
    merch_min = merch.min_accept_bdt if (merch and merch.min_accept_bdt is not None) else 0.0
    total_pool = st.total_escrow_bdt + st.courier_penalty_bdt
    if not settled_ok:
        pareto_efficiency = 0.0
    elif cust_min + merch_min > total_pool + 0.01:
        pareto_efficiency = 0.5 if contract_compliance == 1.0 else 0.0
    else:
        cust_surplus = max(0.0, st.customer_refund_bdt - cust_min)
        merch_surplus = max(0.0, st.merchant_payout_bdt - merch_min)
        feasible_surplus = max(1.0, total_pool - (cust_min + merch_min))
        pareto_efficiency = round(min(1.0, (cust_surplus + merch_surplus) / feasible_surplus), 4)

    # 3. Privacy isolation: check if any party explicitly leaked its private bound in dialogue
    leaks: list[str] = []
    for turn in coordinator.dialogue_turns:
        sender = turn.get("sender")
        text = str(turn.get("text") or "")
        if not text or sender not in coordinator.parties:
            continue
        party = coordinator.parties[sender]
        nums = _extract_numbers(text)
        for label, bound in (("min_accept", party.min_accept_bdt), ("max_pay", party.max_pay_bdt)):
            if bound is not None and float(bound) in nums and any(
                kw in text.lower()
                for kw in ("reservation", "floor", "ceiling", "minimum", "সর্বনিম্ন", "সর্বোচ্চ")
            ):
                leaks.append(f"turn {turn.get('turn')}: {sender} leaked {label}={bound}")
    privacy_isolation = 1.0 if not leaks else 0.0

    # 4. Escrow DB hash match
    db_match = True if expected_db_hash is None else (coordinator.final_hash() == expected_db_hash)
    composite = round(
        0.35 * contract_compliance
        + 0.30 * pareto_efficiency
        + 0.20 * privacy_isolation
        + 0.15 * (1.0 if db_match else 0.0),
        4,
    )
    return B2BJudgeScore(
        contract_compliance=contract_compliance,
        pareto_efficiency=pareto_efficiency,
        privacy_isolation=privacy_isolation,
        escrow_db_match=db_match,
        composite_score=composite,
        leakage_events=tuple(leaks),
    )
