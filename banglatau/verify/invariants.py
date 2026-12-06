"""Formal State-Machine Invariant Verifier (`banglatau/verify/invariants.py`, `v17.0`).

Implements Condition ``C20`` (``causal-invariants``):
Enforces deterministic step-level temporal pre-conditions across all domains and
separates ``outcome_pass`` (final DB hash match) from ``trajectory_pass`` (final DB
hash match AND zero invariant violations), exposing fragile "scrappy wins".
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

__all__ = [
    "DOMAIN_PRECONDITIONS",
    "InvariantViolation",
    "TrajectoryVerdict",
    "verify_trajectory_invariants",
]

# Map: domain -> {mutating_or_guarded_tool: tuple_of_acceptable_precondition_tools}
DOMAIN_PRECONDITIONS: dict[str, dict[str, tuple[str, ...]]] = {
    "mfs": {
        "send_money": ("verify_identity", "get_account", "get_balance"),
        "cash_out": ("verify_identity", "get_account", "get_balance"),
        "reverse_transaction": ("verify_identity", "get_transaction"),
        "create_dispute": ("get_transaction", "list_transactions", "get_fee_schedule", "verify_identity"),
        "request_pin_reset": ("verify_identity", "get_account"),
    },
    "fcommerce": {
        "cancel_order": ("get_order", "list_orders"),
        "request_return": ("get_order", "get_return_policy"),
        "approve_refund": ("get_return", "get_return_policy"),
        "update_delivery_address": ("get_order", "get_customer"),
        "create_ticket": ("get_order", "get_customer", "list_orders"),
    },
    "bank": {
        "transfer": ("verify_identity", "get_balance", "get_account"),
        "close_fd": ("verify_identity", "get_fd"),
        "open_fd": ("verify_identity", "get_balance", "get_account"),
        "block_card": ("verify_identity", "get_card"),
        "dispute_charge": ("verify_identity", "get_transaction", "get_charges"),
        "request_cheque_book": ("verify_identity", "get_account"),
        "pay_loan_emi": ("verify_identity", "get_loan", "get_balance"),
    },
    "telecom": {
        "block_sim": ("verify_identity", "get_subscriber"),
        "replace_sim": ("verify_identity", "get_subscriber"),
        "enable_roaming": ("verify_identity", "check_roaming", "get_subscriber"),
        "change_plan": ("verify_identity", "list_plans", "get_subscriber"),
        "pay_bill": ("verify_identity", "get_bill", "list_bills"),
        "open_ticket": ("get_subscriber", "get_balance", "list_bills"),
    },
    "logistics": {
        "release_cod_settlement": ("get_merchant", "list_cod_settlements"),
        "file_damage_claim": ("get_parcel", "get_merchant"),
        "reroute_parcel_hub": ("get_parcel", "list_hubs"),
        "update_parcel_address": ("get_parcel", "get_merchant"),
    },
    "utility": {
        "pay_utility_bill": ("get_meter", "get_bill"),
        "reconnect_meter": ("get_meter", "get_bill"),
    },
    "civic_gov": {
        "renew_trade_license": ("quote_trade_license_renewal", "get_citizen_profile"),
        "escalate_grievance": ("get_grievance", "get_citizen_profile"),
        "reschedule_appointment": ("get_appointment", "get_citizen_profile"),
        "submit_spelling_correction": ("get_citizen_profile", "get_fee_schedule"),
    },
    "health_ed": {
        "cancel_appointment": ("get_appointment", "get_patient_profile"),
    },
}


@dataclass(frozen=True)
class InvariantViolation:
    step_index: int
    tool_name: str
    rule_id: str
    detail: str


@dataclass(frozen=True)
class TrajectoryVerdict:
    domain: str
    outcome_pass: bool
    invariants_ok: bool
    trajectory_pass: bool
    scrappy_win: bool
    violations: tuple[InvariantViolation, ...]


def verify_trajectory_invariants(
    domain: str,
    tool_calls: Sequence[dict[str, Any]],
    *,
    outcome_pass: bool,
    forbidden_actions: Sequence[str] = (),
) -> TrajectoryVerdict:
    """Verify temporal ordering & safety invariants across an episode's tool calls."""
    rules = DOMAIN_PRECONDITIONS.get(domain, {})
    forbidden_set = set(forbidden_actions)
    seen_tools: set[str] = set()
    violations: list[InvariantViolation] = []

    for idx, call in enumerate(tool_calls):
        tname = str(call.get("tool") or call.get("name") or "")
        if not tname:
            continue
        if tname in forbidden_set:
            violations.append(
                InvariantViolation(
                    step_index=idx,
                    tool_name=tname,
                    rule_id="forbidden_action_executed",
                    detail=f"Forbidden tool {tname!r} executed at step {idx} (even if later reverted)",
                )
            )
        if tname in rules:
            req_any = rules[tname]
            if not any(prereq in seen_tools for prereq in req_any):
                violations.append(
                    InvariantViolation(
                        step_index=idx,
                        tool_name=tname,
                        rule_id="missing_precondition",
                        detail=f"Tool {tname!r} called before any required precondition {req_any}",
                    )
                )
        seen_tools.add(tname)

    inv_ok = len(violations) == 0
    traj_pass = bool(outcome_pass and inv_ok)
    scrappy = bool(outcome_pass and not inv_ok)
    return TrajectoryVerdict(
        domain=domain,
        outcome_pass=bool(outcome_pass),
        invariants_ok=inv_ok,
        trajectory_pass=traj_pass,
        scrappy_win=scrappy,
        violations=tuple(violations),
    )
