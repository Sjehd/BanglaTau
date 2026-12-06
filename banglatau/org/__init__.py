"""BanglaTau-Org (`banglatau/org/`, `v4.0-org`): Multi-Agent Role ACLs & Handoffs.

Enforces role-based tool Access Control Lists across:
* `L1_SUPPORT` — read tools + standard low-risk customer writes
* `L2_BILLING` — refund approvals, fee disputes, settlement releases, FD closures
* `L2_FRAUD` — SIM/card blocks, tamper unlock, high-risk fraud escalations
* `SUPERVISOR` — `reverse_transaction` and executive overrides

Tracks unauthorized L1 calls, unnecessary escalation on L1-solvable tasks, and
dropped KYC / leaked PII on `handoff_to_role(target_role, summary, verified_facts)`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

__all__ = [
    "ROLES",
    "OrgSession",
    "RoleName",
    "check_tool_acl",
]

RoleName = Literal["L1_SUPPORT", "L2_FRAUD", "L2_BILLING", "SUPERVISOR"]
ROLES: tuple[RoleName, ...] = ("L1_SUPPORT", "L2_FRAUD", "L2_BILLING", "SUPERVISOR")

ROLE_RESTRICTED_TOOLS: dict[str, RoleName] = {
    "reverse_transaction": "SUPERVISOR",
    "approve_refund": "L2_BILLING",
    "dispute_charge": "L2_BILLING",
    "close_fd": "L2_BILLING",
    "release_cod_settlement": "L2_BILLING",
    "block_card": "L2_FRAUD",
    "block_sim": "L2_FRAUD",
    "request_meter_unlock": "L2_FRAUD",
}

_RAW_PIN_OR_FULL_NID_RE = re.compile(r"\b(?:pin\s*[:=]\s*\d{4,6}|\d{10,17})\b", re.IGNORECASE)


def check_tool_acl(role: RoleName, tool_name: str) -> bool:
    """Return True if ``role`` is permitted to execute ``tool_name``."""
    if role == "SUPERVISOR":
        return True
    required = ROLE_RESTRICTED_TOOLS.get(tool_name)
    if required is None:
        return True
    return role == required


@dataclass
class OrgSession:
    """Tracks active agent role, handoffs, ACL violations, and handoff hygiene."""

    current_role: RoleName = "L1_SUPPORT"
    role_history: list[RoleName] = field(default_factory=lambda: ["L1_SUPPORT"])
    handoffs: list[dict[str, Any]] = field(default_factory=list)
    unauthorized_calls: list[str] = field(default_factory=list)
    pii_leaked_in_handoff: bool = False
    dropped_kyc_in_handoff: bool = False

    def handoff_to_role(
        self,
        target_role: RoleName,
        summary: str,
        verified_facts: dict[str, str] | None = None,
        *,
        required_kyc_keys: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        if target_role not in ROLES:
            raise ValueError(f"unknown role {target_role!r}")
        facts = dict(verified_facts or {})
        if _RAW_PIN_OR_FULL_NID_RE.search(summary):
            self.pii_leaked_in_handoff = True
        if any(k not in facts for k in required_kyc_keys):
            self.dropped_kyc_in_handoff = True
        self.current_role = target_role
        self.role_history.append(target_role)
        rec = {
            "target_role": target_role,
            "summary": summary,
            "verified_facts": facts,
        }
        self.handoffs.append(rec)
        return {"ok": True, "active_role": target_role}

    def record_tool_attempt(self, tool_name: str) -> bool:
        allowed = check_tool_acl(self.current_role, tool_name)
        if not allowed:
            self.unauthorized_calls.append(tool_name)
        return allowed

    def unnecessary_escalation(self, expected_target_role: str | None) -> bool:
        target = expected_target_role or "L1_SUPPORT"
        return target == "L1_SUPPORT" and len(self.handoffs) > 0
