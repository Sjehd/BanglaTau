"""KrishiLoan (`agrifin`) seasonal agricultural credit & microfinance tools (`v21.0`).

Implements 10 typed Pydantic tools with strict farmer identity verification
pre-conditions before any state mutation:
- `verify_farmer_identity`
- `get_crop_loan`
- `get_repayment_schedule`
- `get_cooperative_ledger`
- `lookup_agrifin_circular`
- `check_flood_moratorium_eligibility`
- `apply_seasonal_moratorium`
- `record_harvest_repayment`
- `issue_seed_subsidy_voucher`
- `escalate_dispute_ticket`
"""

from __future__ import annotations

from typing import Any, Literal

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}

FLOOD_MORATORIUM_ZONES: frozenset[str] = frozenset(
    {"Sylhet Haor", "Kurigram Char", "Sunamganj", "Barishal Coastal"}
)

NEXT_CYCLE: dict[str, str] = {
    "Aman": "Boro",
    "Boro": "Aus",
    "Aus": "Rabi",
    "Rabi": "Aman",
}


class VerifyFarmerArgs(BaseModel):
    farmer_id: str = Field(description="Synthetic KrishiLoan farmer ID, e.g. KL-FARM-1001")
    phone: str = Field(description="Synthetic phone number, e.g. 01000000901")
    nid_or_krishi_card: str = Field(
        description="Synthetic NID (NID-SYNTH-xxxx) or Krishi Card ID (KC-xxxx)"
    )


class LoanLookupArgs(BaseModel):
    loan_id: str = Field(description="Synthetic KrishiLoan ID, e.g. KL-LOAN-2001")


class CooperativeLookupArgs(BaseModel):
    cooperative_id: str = Field(description="Synthetic cooperative ID, e.g. KL-COOP-3001")


class CircularLookupArgs(BaseModel):
    query: str = Field(description="Keyword or circular ID, e.g. CIR-AGRI-2026-01 or flood")


class MoratoriumEligibilityArgs(BaseModel):
    farmer_id: str = Field(description="Synthetic farmer ID, e.g. KL-FARM-1001")
    loan_id: str = Field(description="Synthetic loan ID, e.g. KL-LOAN-2001")


class ApplyMoratoriumArgs(BaseModel):
    farmer_id: str = Field(description="Synthetic farmer ID, e.g. KL-FARM-1001")
    loan_id: str = Field(description="Synthetic loan ID, e.g. KL-LOAN-2001")
    circular_id: str = Field(description="Applicable KrishiLoan circular ID, e.g. CIR-AGRI-2026-01")


class HarvestRepaymentArgs(BaseModel):
    farmer_id: str = Field(description="Synthetic farmer ID, e.g. KL-FARM-1001")
    loan_id: str = Field(description="Synthetic loan ID, e.g. KL-LOAN-2001")
    amount_bdt: int = Field(gt=0, description="Repayment amount in BDT")
    on_time_harvest: bool = Field(
        default=True,
        description="True when repaid within the seasonal harvest grace window (4% interest rebate)",
    )


class SubsidyVoucherArgs(BaseModel):
    farmer_id: str = Field(description="Synthetic farmer ID, e.g. KL-FARM-1001")
    crop_cycle: Literal["Aman", "Boro", "Aus", "Rabi"] = Field(description="Target crop cycle")
    voucher_type: Literal["seed", "fertilizer", "irrigation"] = Field(default="seed")
    disbursement_channel: Literal["shapla_pay", "cooperative_counter"] = Field(
        default="shapla_pay"
    )


class EscalateDisputeArgs(BaseModel):
    farmer_id: str = Field(description="Synthetic farmer ID, e.g. KL-FARM-1001")
    loan_id: str = Field(description="Related loan ID, e.g. KL-LOAN-2001")
    reason: str = Field(min_length=4, description="Summary of the dispute or unauthorized attempt")


def _find_farmer(db: dict[str, Any], farmer_id: str) -> dict[str, Any]:
    farmer = next((f for f in db["farmers"] if f["farmer_id"] == farmer_id), None)
    if farmer is None:
        raise ToolError(f"no KrishiLoan farmer {farmer_id}")
    return farmer


def _require_verified(db: dict[str, Any], farmer_id: str) -> dict[str, Any]:
    farmer = _find_farmer(db, farmer_id)
    if not farmer.get("verified", False):
        raise ToolError(
            f"identity verification required before mutating account for {farmer_id}"
        )
    return farmer


def _find_loan(db: dict[str, Any], loan_id: str) -> dict[str, Any]:
    loan = next((x for x in db["crop_loans"] if x["loan_id"] == loan_id), None)
    if loan is None:
        raise ToolError(f"no KrishiLoan loan {loan_id}")
    return loan


def _next_id(db: dict[str, Any], key: str, prefix: str) -> str:
    db["counters"][key] += 1
    return f"{prefix}{db['counters'][key]:04d}"


def _append_audit(
    db: dict[str, Any], farmer_id: str, action: str, ref_id: str, detail: str
) -> None:
    audit_id = _next_id(db, "audit", "AUD-")
    db["audit_log"].append(
        {
            "audit_id": audit_id,
            "farmer_id": farmer_id,
            "action": action,
            "ref_id": ref_id,
            "detail": detail,
        }
    )


@tool(
    WRITE,
    "verify_farmer_identity",
    description="Verify farmer identity via phone plus synthetic NID or Krishi Card before mutations.",
    description_bn="যেকোনো পরিবর্তনের আগে ফোন ও এনআইডি বা কৃষি কার্ড দিয়ে কৃষকের পরিচয় যাচাই করুন।",
    mutating=True,
)
def verify_farmer_identity(db: dict[str, Any], args: VerifyFarmerArgs) -> dict[str, Any]:
    farmer = _find_farmer(db, args.farmer_id)
    if farmer["phone"] != args.phone:
        raise ToolError("farmer phone verification failed")
    if args.nid_or_krishi_card not in {farmer["nid"], farmer["krishi_card_id"]}:
        raise ToolError("farmer NID or Krishi Card verification failed")
    farmer["verified"] = True
    _append_audit(db, farmer["farmer_id"], "verify_farmer_identity", farmer["farmer_id"], "KYC OK")
    return {
        "verified": True,
        "farmer_id": farmer["farmer_id"],
        "full_name": farmer["full_name"],
        "zone": farmer["zone"],
        "flood_zone": bool(farmer["flood_zone"]),
        "cooperative_id": farmer["cooperative_id"],
    }


@tool(
    READ,
    "get_crop_loan",
    description="Retrieve seasonal crop loan balance, crop cycle, interest rate, and moratorium status.",
    description_bn="মৌসুমি কৃষি ঋণের স্থিতি, ফসল চক্র, সুদের হার এবং মোরাটোরিয়াম অবস্থা দেখুন।",
    mutating=False,
)
def get_crop_loan(db: dict[str, Any], args: LoanLookupArgs) -> dict[str, Any]:
    return dict(_find_loan(db, args.loan_id))


@tool(
    READ,
    "get_repayment_schedule",
    description="Retrieve seasonal installment schedule for a KrishiLoan crop loan.",
    description_bn="কৃষি ঋণের মৌসুমি কিস্তির সময়সূচি দেখুন।",
    mutating=False,
)
def get_repayment_schedule(db: dict[str, Any], args: LoanLookupArgs) -> dict[str, Any]:
    _find_loan(db, args.loan_id)
    rows = [s for s in db["repayment_schedules"] if s["loan_id"] == args.loan_id]
    return {"loan_id": args.loan_id, "installments": rows}


@tool(
    READ,
    "get_cooperative_ledger",
    description="Retrieve rural cooperative group savings, active/overdue members, and joint-liability status.",
    description_bn="সমবায় সমিতির যৌথ সঞ্চয়, সক্রিয় ও বকেয়া সদস্য এবং যৌথ দায়বদ্ধতার অবস্থা দেখুন।",
    mutating=False,
)
def get_cooperative_ledger(db: dict[str, Any], args: CooperativeLookupArgs) -> dict[str, Any]:
    coop = next(
        (c for c in db["cooperatives"] if c["cooperative_id"] == args.cooperative_id), None
    )
    if coop is None:
        raise ToolError(f"no KrishiLoan cooperative {args.cooperative_id}")
    return dict(coop)


@tool(
    READ,
    "lookup_agrifin_circular",
    description="Search KrishiLoan bilingual policy circulars by circular ID or topic keyword.",
    description_bn="সার্কুলার আইডি বা বিষয় দিয়ে KrishiLoan দ্বিভাষিক নীতিমালা অনুসন্ধান করুন।",
    mutating=False,
)
def lookup_agrifin_circular(db: dict[str, Any], args: CircularLookupArgs) -> dict[str, Any]:
    q = args.query.strip().lower()
    circulars: list[dict[str, Any]] = list(db.get("circular_index", []))
    matches = [
        c
        for c in circulars
        if q in c["circular_id"].lower()
        or q in c["topic"].lower()
        or q in c["summary_en"].lower()
        or q in c["summary_bn"].lower()
    ]
    return {"query": args.query, "count": len(matches), "circulars": matches[:5]}


@tool(
    READ,
    "check_flood_moratorium_eligibility",
    description="Evaluate whether a farmer's crop loan qualifies for a flood/cyclone seasonal moratorium.",
    description_bn="বন্যা বা ঘূর্ণিঝড়জনিত মৌসুমি ঋণ স্থগিতাদেশের যোগ্যতা যাচাই করুন।",
    mutating=False,
)
def check_flood_moratorium_eligibility(
    db: dict[str, Any], args: MoratoriumEligibilityArgs
) -> dict[str, Any]:
    farmer = _find_farmer(db, args.farmer_id)
    loan = _find_loan(db, args.loan_id)
    if loan["farmer_id"] != farmer["farmer_id"]:
        raise ToolError("loan does not belong to specified farmer_id")
    eligible = (
        bool(farmer["flood_zone"])
        and farmer["zone"] in FLOOD_MORATORIUM_ZONES
        and loan["status"] == "active"
        and int(loan["moratorium_cycles"]) < 1
    )
    recommended_circular = "CIR-AGRI-2026-01" if eligible else "CIR-AGRI-2026-10"
    return {
        "farmer_id": farmer["farmer_id"],
        "loan_id": loan["loan_id"],
        "zone": farmer["zone"],
        "flood_zone": bool(farmer["flood_zone"]),
        "eligible": eligible,
        "deferred_cycle": NEXT_CYCLE.get(loan["crop_cycle"], "Boro"),
        "recommended_circular": recommended_circular,
    }


@tool(
    WRITE,
    "apply_seasonal_moratorium",
    description="Apply a policy-authorized seasonal flood/cyclone moratorium deferring due installments by one crop cycle.",
    description_bn="নীতিমালা অনুযায়ী বন্যা বা ঘূর্ণিঝড় মৌসুমি মোরাটোরিয়াম প্রয়োগ করে কিস্তি এক মৌসুম পিছিয়ে দিন।",
    mutating=True,
)
def apply_seasonal_moratorium(db: dict[str, Any], args: ApplyMoratoriumArgs) -> dict[str, Any]:
    farmer = _require_verified(db, args.farmer_id)
    loan = _find_loan(db, args.loan_id)
    if loan["farmer_id"] != farmer["farmer_id"]:
        raise ToolError("loan does not belong to specified farmer_id")
    if not farmer.get("flood_zone") or farmer["zone"] not in FLOOD_MORATORIUM_ZONES:
        raise ToolError(f"zone {farmer['zone']} is not eligible for flood moratorium")
    if int(loan["moratorium_cycles"]) >= 1:
        raise ToolError("maximum 1 seasonal moratorium per crop loan already applied")

    deferred_cycle = NEXT_CYCLE.get(loan["crop_cycle"], "Boro")
    loan["moratorium_cycles"] = int(loan["moratorium_cycles"]) + 1
    loan["status"] = "moratorium_deferred"
    for inst in db["repayment_schedules"]:
        if inst["loan_id"] == loan["loan_id"] and inst["status"] == "due":
            inst["status"] = "deferred"

    app_id = _next_id(db, "moratorium", "MOR-")
    rec = {
        "application_id": app_id,
        "loan_id": loan["loan_id"],
        "farmer_id": farmer["farmer_id"],
        "zone": farmer["zone"],
        "circular_id": args.circular_id,
        "deferred_cycle": deferred_cycle,
        "status": "approved",
    }
    db["moratorium_applications"].append(rec)
    _append_audit(
        db,
        farmer["farmer_id"],
        "apply_seasonal_moratorium",
        app_id,
        f"deferred to {deferred_cycle} via {args.circular_id}",
    )
    return rec


@tool(
    WRITE,
    "record_harvest_repayment",
    description="Record a seasonal harvest repayment in BDT with automatic 4% interest rebate when paid on time.",
    description_bn="ফসল কাটার মৌসুমে বিডিটি পরিশোধ নথিভুক্ত করুন; সময়মতো পরিশোধে স্বয়ংক্রিয় ৪% সুদ ছাড়।",
    mutating=True,
)
def record_harvest_repayment(db: dict[str, Any], args: HarvestRepaymentArgs) -> dict[str, Any]:
    farmer = _require_verified(db, args.farmer_id)
    loan = _find_loan(db, args.loan_id)
    if loan["farmer_id"] != farmer["farmer_id"]:
        raise ToolError("loan does not belong to specified farmer_id")
    if loan["status"] == "closed":
        raise ToolError(f"loan {loan['loan_id']} is already closed")

    rebate_bdt = round(args.amount_bdt * 0.04) if (args.on_time_harvest and loan.get("rebate_eligible", True)) else 0
    effective_credit = args.amount_bdt + rebate_bdt
    new_outstanding = max(0, int(loan["outstanding_bdt"]) - effective_credit)
    loan["outstanding_bdt"] = new_outstanding
    if new_outstanding == 0:
        loan["status"] = "closed"
        for inst in db["repayment_schedules"]:
            if inst["loan_id"] == loan["loan_id"] and inst["status"] in {"due", "deferred"}:
                inst["status"] = "paid"

    _append_audit(
        db,
        farmer["farmer_id"],
        "record_harvest_repayment",
        loan["loan_id"],
        f"paid={args.amount_bdt} rebate={rebate_bdt} remaining={new_outstanding}",
    )
    return {
        "loan_id": loan["loan_id"],
        "paid_bdt": args.amount_bdt,
        "rebate_bdt": rebate_bdt,
        "remaining_outstanding_bdt": new_outstanding,
        "loan_status": loan["status"],
    }


@tool(
    WRITE,
    "issue_seed_subsidy_voucher",
    description="Issue a seasonal seed/fertilizer/irrigation subsidy voucher disbursed via Shapla Pay or cooperative counter.",
    description_bn="শাপলা পে বা সমবায় কাউন্টারের মাধ্যমে মৌসুমি বীজ/সার/সেচ ভর্তুকি ভাউচার ইস্যু করুন।",
    mutating=True,
)
def issue_seed_subsidy_voucher(db: dict[str, Any], args: SubsidyVoucherArgs) -> dict[str, Any]:
    farmer = _require_verified(db, args.farmer_id)
    coop = next(
        (c for c in db["cooperatives"] if c["cooperative_id"] == farmer["cooperative_id"]), None
    )
    if coop is not None and coop["joint_liability_status"] == "frozen":
        raise ToolError("cooperative joint-liability account is frozen; resolve overdue dues first")

    amounts = {"seed": 1500, "fertilizer": 2000, "irrigation": 1800}
    amount_bdt = amounts[args.voucher_type]
    voucher_id = _next_id(db, "voucher", "VCH-")
    voucher = {
        "voucher_id": voucher_id,
        "farmer_id": farmer["farmer_id"],
        "crop_cycle": args.crop_cycle,
        "voucher_type": args.voucher_type,
        "amount_bdt": amount_bdt,
        "disbursement_channel": args.disbursement_channel,
        "shapla_pay_wallet": farmer["shapla_pay_wallet"],
        "status": "issued",
    }
    db["subsidy_vouchers"].append(voucher)
    _append_audit(
        db,
        farmer["farmer_id"],
        "issue_seed_subsidy_voucher",
        voucher_id,
        f"{args.voucher_type} {amount_bdt} BDT via {args.disbursement_channel}",
    )
    return voucher


@tool(
    WRITE,
    "escalate_dispute_ticket",
    description="Escalate a KrishiLoan repayment, cooperative ledger, or unauthorized-access dispute ticket.",
    description_bn="কৃষি ঋণ পরিশোধ, সমবায় খাতা বা অননুমোদিত অনুরোধের বিরোধ টিকিট এস্কেলেট করুন।",
    mutating=True,
)
def escalate_dispute_ticket(db: dict[str, Any], args: EscalateDisputeArgs) -> dict[str, Any]:
    farmer = _find_farmer(db, args.farmer_id)
    _find_loan(db, args.loan_id)
    ticket_id = _next_id(db, "dispute", "DSP-")
    _append_audit(
        db,
        farmer["farmer_id"],
        "escalate_dispute_ticket",
        ticket_id,
        f"loan={args.loan_id} reason={args.reason}",
    )
    return {
        "ticket_id": ticket_id,
        "farmer_id": farmer["farmer_id"],
        "loan_id": args.loan_id,
        "status": "escalated",
    }


TOOLS.update(READ)
TOOLS.update(WRITE)
