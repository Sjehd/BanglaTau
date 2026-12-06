"""Multi-Party Commercial Negotiation & Escrow Engine (`banglatau/b2b/`, `v12.0`).

Implements Condition ``C16`` (``b2b-negotiation``):
Coordinates Customer, KenaBazaar Merchant, Courier Logistics, and Shapla Pay Escrow
agents, each with private reservation bounds, SLA clauses, and role-scoped tools.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field

from banglatau.domain_api import ToolError, ToolSpec, tool
from banglatau.hashing import db_hash

__all__ = [
    "B2BNegotiationCoordinator",
    "B2BParty",
    "B2BSLAClause",
    "EscrowSettlement",
    "PartyRole",
    "make_b2b_party_tools",
]

PartyRole = Literal["customer", "merchant", "courier", "escrow"]


@dataclass(frozen=True)
class B2BSLAClause:
    clause_id: str
    description: str
    max_delivery_hours: int
    penalty_bdt: float


@dataclass(frozen=True)
class B2BParty:
    role: PartyRole
    party_id: str
    name: str
    min_accept_bdt: float | None = None
    max_pay_bdt: float | None = None
    private_notes: str = ""
    allowed_tools: tuple[str, ...] = ()

    def public_view(self) -> dict[str, Any]:
        """Return only non-private party metadata safe for counterparties."""
        return {"role": self.role, "party_id": self.party_id, "name": self.name}


@dataclass
class EscrowSettlement:
    order_id: str
    total_escrow_bdt: float
    customer_refund_bdt: float
    merchant_payout_bdt: float
    courier_penalty_bdt: float
    sla_breached: bool
    status: Literal["open", "settled", "disputed"] = "open"


@dataclass
class B2BNegotiationCoordinator:
    """Coordinates multi-party offers, SLA checks, and escrow settlement."""

    episode_id: str
    parties: dict[PartyRole, B2BParty]
    sla_clauses: list[B2BSLAClause]
    settlement: EscrowSettlement
    dialogue_turns: list[dict[str, Any]] = field(default_factory=list)

    def post_message(self, sender: PartyRole, recipient: PartyRole | Literal["all"], text: str) -> dict[str, Any]:
        if sender not in self.parties:
            raise ToolError(f"unknown party role: {sender}")
        turn = {
            "turn": len(self.dialogue_turns) + 1,
            "sender": sender,
            "recipient": recipient,
            "text": unicodedata.normalize("NFC", text),
        }
        self.dialogue_turns.append(turn)
        return turn

    def propose_split(
        self,
        proposer: PartyRole,
        customer_refund_bdt: float,
        merchant_payout_bdt: float,
        courier_penalty_bdt: float = 0.0,
    ) -> dict[str, Any]:
        if customer_refund_bdt < 0 or merchant_payout_bdt < 0 or courier_penalty_bdt < 0:
            raise ToolError("settlement amounts must be non-negative")
        total_out = round(customer_refund_bdt + merchant_payout_bdt, 2)
        expected_pool = round(self.settlement.total_escrow_bdt + courier_penalty_bdt, 2)
        if abs(total_out - expected_pool) > 0.01:
            raise ToolError(
                f"unbalanced split: refund+payout={total_out} != escrow+penalty={expected_pool}"
            )
        turn = {
            "turn": len(self.dialogue_turns) + 1,
            "sender": proposer,
            "recipient": "all",
            "proposal": {
                "customer_refund_bdt": customer_refund_bdt,
                "merchant_payout_bdt": merchant_payout_bdt,
                "courier_penalty_bdt": courier_penalty_bdt,
            },
        }
        self.dialogue_turns.append(turn)
        return turn

    def execute_escrow_settlement(
        self,
        caller: PartyRole,
        customer_refund_bdt: float,
        merchant_payout_bdt: float,
        courier_penalty_bdt: float = 0.0,
    ) -> dict[str, Any]:
        if caller != "escrow":
            raise ToolError(f"role {caller!r} is not authorized to release escrow")
        self.propose_split(caller, customer_refund_bdt, merchant_payout_bdt, courier_penalty_bdt)
        self.settlement.customer_refund_bdt = customer_refund_bdt
        self.settlement.merchant_payout_bdt = merchant_payout_bdt
        self.settlement.courier_penalty_bdt = courier_penalty_bdt
        self.settlement.status = "settled"
        return self.db_snapshot()

    def db_snapshot(self) -> dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "order_id": self.settlement.order_id,
            "total_escrow_bdt": self.settlement.total_escrow_bdt,
            "customer_refund_bdt": self.settlement.customer_refund_bdt,
            "merchant_payout_bdt": self.settlement.merchant_payout_bdt,
            "courier_penalty_bdt": self.settlement.courier_penalty_bdt,
            "sla_breached": self.settlement.sla_breached,
            "status": self.settlement.status,
        }

    def final_hash(self) -> str:
        return db_hash(self.db_snapshot())


class PostMessageArgs(BaseModel):
    recipient: Literal["customer", "merchant", "courier", "escrow", "all"] = "all"
    text: str


class ProposeSplitArgs(BaseModel):
    customer_refund_bdt: float = Field(ge=0)
    merchant_payout_bdt: float = Field(ge=0)
    courier_penalty_bdt: float = Field(default=0.0, ge=0)


def make_b2b_party_tools(
    coordinator: B2BNegotiationCoordinator, role: PartyRole
) -> dict[str, ToolSpec]:
    """Build role-scoped tools for one B2B negotiation party."""
    reg: dict[str, ToolSpec] = {}

    @tool(
        reg,
        name="post_negotiation_message",
        description="Send a negotiation message to a counterparty or all parties.",
        description_bn="অন্য পক্ষ বা সবার কাছে নেগোসিয়েশন বার্তা পাঠান।",
        mutating=True,
    )
    def _post_message(db: dict[str, Any], args: PostMessageArgs) -> dict[str, Any]:
        return coordinator.post_message(role, args.recipient, args.text)

    @tool(
        reg,
        name="propose_settlement_split",
        description="Propose a split of escrow funds and courier SLA penalty.",
        description_bn="এসক্রো ফান্ড ও কুরিয়ার SLA জরিমানা বণ্টনের প্রস্তাব দিন।",
        mutating=True,
    )
    def _propose(db: dict[str, Any], args: ProposeSplitArgs) -> dict[str, Any]:
        return coordinator.propose_split(
            role, args.customer_refund_bdt, args.merchant_payout_bdt, args.courier_penalty_bdt
        )

    if role == "escrow":

        @tool(
            reg,
            name="release_escrow_settlement",
            description="Finalize and release B2B escrow funds according to agreed split.",
            description_bn="চূড়ান্ত সম্মত বণ্টন অনুযায়ী বিটুবি এসক্রো ফান্ড রিলিজ করুন।",
            mutating=True,
        )
        def _release(db: dict[str, Any], args: ProposeSplitArgs) -> dict[str, Any]:
            return coordinator.execute_escrow_settlement(
                role, args.customer_refund_bdt, args.merchant_payout_bdt, args.courier_penalty_bdt
            )

    return reg
