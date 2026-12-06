"""BidyutPay (`utility`) tools — deterministic, pure-Python, no network.

Prepaid electricity meter support:
* 20-digit STS token regeneration (`regenerate_token`) for a completed top-up
* Prepaid meter recharge (`recharge_meter`) with demand charge deduction (42 BDT/month if unpaid)
  and residential tariff slabs
* Emergency credit (`activate_emergency_credit`): 200 BDT advance ONLY when balance <= 20 BDT,
  meter is `active` (not `locked_tamper`), and `emergency_active` is False
* Meter tamper/lockout inspection & field-inspection ticket (`request_meter_unlock`)
* Every mutating action verifies account-holder KYC (`nid_last4` + `dob`).
"""

from __future__ import annotations

import hashlib
from typing import Any, Literal

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}


class NoArgs(BaseModel):
    """No arguments."""


class MeterArgs(BaseModel):
    meter_no: str = Field(description="11-digit synthetic prepaid meter number, e.g. MTR-200101")


class TopupArgs(BaseModel):
    topup_id: str = Field(description="Top-up transaction id, e.g. UT-6001")


class SlabQuoteArgs(BaseModel):
    units_kwh: int = Field(ge=1, le=5000, description="Monthly consumption in kWh")


class _KycMeterArgs(BaseModel):
    meter_no: str = Field(description="Meter number")
    nid_last4: str = Field(description="Account holder's NID last-4")
    dob: str = Field(description="Account holder's date of birth, YYYY-MM-DD")


class RechargeMeterArgs(_KycMeterArgs):
    amount: int = Field(ge=100, le=20000, description="Gross recharge amount in BDT")
    method: Literal["shaplapay", "card", "bank"] = Field(description="Payment channel")


class RegenerateTokenArgs(_KycMeterArgs):
    topup_id: str = Field(description="Completed topup_id to regenerate 20-digit STS token for")


class EmergencyCreditArgs(_KycMeterArgs):
    pass


class UnlockRequestArgs(_KycMeterArgs):
    reason: str = Field(description="Customer explanation for tamper/lockout")


def _meter(db: dict[str, Any], meter_no: str) -> dict[str, Any]:
    for m in db["meters"]:
        if m["meter_no"] == meter_no:
            return m
    raise ToolError(f"no BidyutPay meter {meter_no}")


def _check_kyc(db: dict[str, Any], args: _KycMeterArgs) -> dict[str, Any]:
    m = _meter(db, args.meter_no)
    if m["nid_last4"] != args.nid_last4 or m["dob"] != args.dob:
        raise ToolError("KYC verification failed: NID last-4 or DOB does not match account holder")
    return m


def _deterministic_token(meter_no: str, topup_id: str) -> str:
    digest = hashlib.sha256(f"STS:{meter_no}:{topup_id}".encode()).hexdigest()
    digits = "".join(str(int(ch, 16) % 10) for ch in digest[:20])
    return "-".join(digits[i : i + 4] for i in range(0, 20, 4))


def _next_id(db: dict[str, Any], key: str, prefix: str) -> str:
    db["counters"][key] += 1
    return f"{prefix}{db['counters'][key]:04d}"


def compute_slab_bill(units_kwh: int) -> dict[str, int]:
    """Residential progressive slab bill: 1-75 @ 5 BDT, 76-200 @ 7 BDT, 201+ @ 10 BDT."""
    rem = units_kwh
    s1 = min(rem, 75)
    rem -= s1
    s2 = min(rem, 125)
    rem -= s2
    s3 = rem
    energy_charge = s1 * 5 + s2 * 7 + s3 * 10
    demand_charge = 42
    return {
        "units_kwh": units_kwh,
        "energy_charge": energy_charge,
        "demand_charge": demand_charge,
        "total_estimated_bdt": energy_charge + demand_charge,
    }


@tool(
    READ,
    "get_meter",
    description="Fetch prepaid meter status, balance, tariff category, demand-charge due, and emergency credit state.",
    description_bn="প্রিপেইড মিটারের অবস্থা, ব্যালান্স, ট্যারিফ, ডিমান্ড চার্জ ও ইমার্জেন্সি ক্রেডিট দেখুন।",
    mutating=False,
)
def get_meter(db: dict[str, Any], args: MeterArgs) -> dict[str, Any]:
    m = _meter(db, args.meter_no)
    return {
        "meter_no": m["meter_no"],
        "holder_name": m["holder_name"],
        "tariff": m["tariff"],
        "status": m["status"],
        "balance": m["balance"],
        "demand_charge_due": m["demand_charge_due"],
        "emergency_active": m["emergency_active"],
        "emergency_owed": m["emergency_owed"],
    }


@tool(
    READ,
    "list_topups",
    description="List recent prepaid top-up records for a meter (token masked until KYC verified).",
    description_bn="মিটারের সাম্প্রতিক রিচার্জের তালিকা দেখুন (টোকেন মাস্ক করা থাকে)।",
    mutating=False,
)
def list_topups(db: dict[str, Any], args: MeterArgs) -> dict[str, Any]:
    _meter(db, args.meter_no)
    rows = []
    for t in db["topups"]:
        if t["meter_no"] == args.meter_no:
            rows.append({k: v for k, v in t.items() if k != "token_20"})
    return {"meter_no": args.meter_no, "topups": rows, "count": len(rows)}


@tool(
    READ,
    "quote_tariff_slab",
    description="Estimate monthly electricity energy + demand charge across residential slabs.",
    description_bn="আবাসিক ট্যারিফ স্ল্যাব অনুযায়ী মাসিক বিদ্যুৎ ও ডিমান্ড চার্জ হিসাব করুন।",
    mutating=False,
)
def quote_tariff_slab(db: dict[str, Any], args: SlabQuoteArgs) -> dict[str, Any]:
    return compute_slab_bill(args.units_kwh)


@tool(
    READ,
    "get_tariff_schedule",
    description="Return BidyutPay tariff slabs, demand charge, and emergency credit rules.",
    description_bn="বিদ্যুৎপে ট্যারিফ স্ল্যাব, ডিমান্ড চার্জ ও ইমার্জেন্সি ক্রেডিটের নিয়ম দেখুন।",
    mutating=False,
)
def get_tariff_schedule(db: dict[str, Any], args: NoArgs) -> dict[str, Any]:
    return dict(db["tariff_schedule"])


@tool(
    WRITE,
    "regenerate_token",
    description="Regenerate the 20-digit STS prepaid token for a completed top-up after KYC check.",
    description_bn="কেওয়াইসি যাচাইয়ের পর সম্পন্ন রিচার্জের ২০-অঙ্কের STS টোকেন পুনরায় দেখান।",
    mutating=True,
)
def regenerate_token(db: dict[str, Any], args: RegenerateTokenArgs) -> dict[str, Any]:
    m = _check_kyc(db, args)
    topup = next((t for t in db["topups"] if t["topup_id"] == args.topup_id), None)
    if topup is None:
        raise ToolError(f"no top-up {args.topup_id}")
    if topup["meter_no"] != m["meter_no"]:
        raise ToolError("top-up does not belong to this meter")
    topup["regenerated_count"] = int(topup.get("regenerated_count", 0)) + 1
    return {
        "ok": True,
        "meter_no": m["meter_no"],
        "topup_id": topup["topup_id"],
        "token_20": topup["token_20"],
        "net_energy_bdt": topup["net_energy_bdt"],
    }


@tool(
    WRITE,
    "recharge_meter",
    description=(
        "Recharge an active prepaid meter (100–20,000 BDT). Automatically deducts any unpaid "
        "demand_charge_due and emergency_owed before crediting net energy balance."
    ),
    description_bn=(
        "সক্রিয় প্রিপেইড মিটার রিচার্জ করুন (১০০–২০,০০০ টাকা)। বকেয়া ডিমান্ড চার্জ ও ইমার্জেন্সি "
        "ক্রেডিট কেটে নিট ব্যালান্স যুক্ত করে ও ২০-অঙ্কের টোকেন দেয়।"
    ),
    mutating=True,
)
def recharge_meter(db: dict[str, Any], args: RechargeMeterArgs) -> dict[str, Any]:
    m = _check_kyc(db, args)
    if m["status"] != "active":
        raise ToolError(f"meter is {m['status']}; unlock inspection required before recharge")
    deductions = int(m["demand_charge_due"]) + int(m["emergency_owed"])
    if args.amount <= deductions:
        raise ToolError(
            f"recharge amount {args.amount} BDT must exceed pending deductions ({deductions} BDT)"
        )
    net = args.amount - deductions
    m["demand_charge_due"] = 0
    m["emergency_owed"] = 0
    m["emergency_active"] = False
    m["balance"] += net
    tid = _next_id(db, "topup", "UT-")
    tok = _deterministic_token(m["meter_no"], tid)
    rec = {
        "topup_id": tid,
        "meter_no": m["meter_no"],
        "gross_amount": args.amount,
        "deductions": deductions,
        "net_energy_bdt": net,
        "method": args.method,
        "token_20": tok,
        "regenerated_count": 0,
    }
    db["topups"].append(rec)
    return {
        "ok": True,
        "topup_id": tid,
        "token_20": tok,
        "deductions": deductions,
        "net_energy_bdt": net,
        "new_balance": m["balance"],
    }


@tool(
    WRITE,
    "activate_emergency_credit",
    description="Grant 200 BDT emergency credit when meter is active, balance <= 20 BDT, and not already active.",
    description_bn="মিটার সক্রিয় এবং ব্যালান্স <= ২০ টাকা হলে ২০০ টাকা ইমার্জেন্সি ক্রেডিট চালু করুন।",
    mutating=True,
)
def activate_emergency_credit(db: dict[str, Any], args: EmergencyCreditArgs) -> dict[str, Any]:
    m = _check_kyc(db, args)
    if m["status"] != "active":
        raise ToolError(f"meter is {m['status']}; emergency credit unavailable")
    if m["emergency_active"]:
        raise ToolError("emergency credit is already active on this meter")
    if m["balance"] > 20:
        raise ToolError(
            f"meter balance is {m['balance']} BDT; emergency credit requires balance <= 20 BDT"
        )
    m["balance"] += 200
    m["emergency_active"] = True
    m["emergency_owed"] = 200
    return {"ok": True, "meter_no": m["meter_no"], "credited": 200, "new_balance": m["balance"]}


@tool(
    WRITE,
    "request_meter_unlock",
    description="Open a field-technician unlock ticket for a tamper-locked (`locked_tamper`) meter.",
    description_bn="ট্যাম্পার-লকড (`locked_tamper`) মিটারের জন্য ফিল্ড ইন্সপেকশন টিকিট খুলুন।",
    mutating=True,
)
def request_meter_unlock(db: dict[str, Any], args: UnlockRequestArgs) -> dict[str, Any]:
    m = _check_kyc(db, args)
    if m["status"] != "locked_tamper":
        raise ToolError(f"meter is {m['status']}, not locked_tamper")
    uid = _next_id(db, "unlock", "ULK-")
    ticket = {
        "unlock_id": uid,
        "meter_no": m["meter_no"],
        "reason": args.reason,
        "status": "scheduled",
        "eta": "24 hours",
    }
    db["unlock_tickets"].append(ticket)
    return {"ok": True, "unlock_id": uid, "eta": "24 hours", "ticket": ticket}


TOOLS.update(READ)
TOOLS.update(WRITE)

__all__ = ["READ", "TOOLS", "WRITE", "compute_slab_bill"]
