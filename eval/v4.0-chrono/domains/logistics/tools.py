"""DeshCourier (`logistics`) tools — deterministic, pure-Python, no network.

Volumetric weight is ``ceil((length_cm * width_cm * height_cm) / 5000)``.
Chargeable weight is ``max(weight_kg, volumetric_kg)``.
Delivery fee:
* Inside Dhaka (`Dhaka` -> `Dhaka`): base 70 BDT for first 1 kg + 20 BDT per extra kg
* Sub-Dhaka (`Gazipur`/`Narayanganj`): base 100 BDT + 25 BDT per extra kg
* Outside Dhaka: base 130 BDT + 30 BDT per extra kg
* COD surcharge: 1% (`ceil(cod_amount * 100 / 10000)`) outside Dhaka; 0 inside Dhaka.

Every mutating action verifies `merchant_id` + `phone_last4`.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}


class NoArgs(BaseModel):
    """No arguments."""


class ParcelArgs(BaseModel):
    parcel_id: str = Field(description="Parcel tracking id, e.g. DC-4001")


class MerchantArgs(BaseModel):
    merchant_id: str = Field(description="Merchant id, e.g. M001")
    phone_last4: str = Field(description="Last 4 digits of registered merchant phone")


class QuoteParcelArgs(BaseModel):
    dest_district: str = Field(description="Destination district, e.g. Dhaka, Sylhet, Gazipur")
    weight_kg: int = Field(ge=1, le=50, description="Actual parcel weight in whole kg")
    length_cm: int = Field(default=20, ge=1, le=200)
    width_cm: int = Field(default=15, ge=1, le=200)
    height_cm: int = Field(default=10, ge=1, le=200)
    cod_amount: int = Field(default=0, ge=0, description="Cash-on-delivery collection in BDT")


class BookParcelArgs(MerchantArgs):
    recipient_name: str = Field(description="Recipient full name")
    recipient_phone: str = Field(description="11-digit recipient phone starting with 01")
    dest_district: str = Field(description="Destination district")
    dest_address: str = Field(description="Destination street/thana address")
    weight_kg: int = Field(ge=1, le=50)
    length_cm: int = Field(default=20, ge=1, le=200)
    width_cm: int = Field(default=15, ge=1, le=200)
    height_cm: int = Field(default=10, ge=1, le=200)
    cod_amount: int = Field(default=0, ge=0)


class UpdateParcelAddressArgs(MerchantArgs):
    parcel_id: str = Field(description="Parcel id")
    new_address: str = Field(description="Updated street address within the same district")


class RerouteHubArgs(MerchantArgs):
    parcel_id: str = Field(description="Parcel id")
    target_hub: str = Field(description="New hub code, e.g. HUB-DHK-NORTH, HUB-CTG, HUB-SYL")


class DamageClaimArgs(MerchantArgs):
    parcel_id: str = Field(description="Delivered/damaged parcel id")
    claimed_amount: int = Field(ge=1, le=50000, description="Claimed compensation in BDT")
    reason: str = Field(description="Damage description")


class SettleCodArgs(MerchantArgs):
    settlement_id: str = Field(description="Pending COD settlement batch id, e.g. SET-7001")


def _merchant(db: dict[str, Any], merchant_id: str) -> dict[str, Any]:
    for m in db["merchants"]:
        if m["merchant_id"] == merchant_id:
            return m
    raise ToolError(f"no merchant {merchant_id}")


def _check_merchant(db: dict[str, Any], merchant_id: str, phone_last4: str) -> dict[str, Any]:
    m = _merchant(db, merchant_id)
    if m["phone"][-4:] != phone_last4:
        raise ToolError("merchant verification failed: phone_last4 mismatch")
    if m["status"] != "active":
        raise ToolError(f"merchant {merchant_id} is {m['status']}")
    return m


def _parcel(db: dict[str, Any], parcel_id: str) -> dict[str, Any]:
    for p in db["parcels"]:
        if p["parcel_id"] == parcel_id:
            return p
    raise ToolError(f"no parcel {parcel_id}")


def _next_id(db: dict[str, Any], key: str, prefix: str) -> str:
    db["counters"][key] += 1
    return f"{prefix}{db['counters'][key]:04d}"


def compute_shipping_fee(
    dest_district: str,
    weight_kg: int,
    length_cm: int,
    width_cm: int,
    height_cm: int,
    cod_amount: int,
) -> dict[str, int]:
    vol_kg = max(1, -(-(length_cm * width_cm * height_cm) // 5000))
    chargeable = max(weight_kg, vol_kg)
    extra_kg = max(0, chargeable - 1)
    if dest_district == "Dhaka":
        base_fee = 70 + 20 * extra_kg
        cod_fee = 0
    elif dest_district in {"Gazipur", "Narayanganj"}:
        base_fee = 100 + 25 * extra_kg
        cod_fee = -(-cod_amount * 100 // 10000) if cod_amount > 0 else 0
    else:
        base_fee = 130 + 30 * extra_kg
        cod_fee = -(-cod_amount * 100 // 10000) if cod_amount > 0 else 0
    return {
        "volumetric_kg": vol_kg,
        "chargeable_kg": chargeable,
        "shipping_fee": base_fee,
        "cod_fee": cod_fee,
        "total_fee": base_fee + cod_fee,
    }


@tool(
    READ,
    "get_parcel",
    description="Track a parcel by ID: status, current hub, fees, COD, and delivery date.",
    description_bn="পার্সেল আইডি দিয়ে অবস্থা, হাব, ফি, সিওডি ও ডেলিভারির তারিখ দেখুন।",
    mutating=False,
)
def get_parcel(db: dict[str, Any], args: ParcelArgs) -> dict[str, Any]:
    return dict(_parcel(db, args.parcel_id))


@tool(
    READ,
    "get_merchant",
    description="Fetch merchant profile, pickup hub, and unsettled COD balance (requires phone_last4).",
    description_bn="মার্চেন্ট প্রোফাইল, পিকআপ হাব ও বকেয়া সিওডি ব্যালান্স দেখুন (phone_last4 লাগবে)।",
    mutating=False,
)
def get_merchant(db: dict[str, Any], args: MerchantArgs) -> dict[str, Any]:
    m = _check_merchant(db, args.merchant_id, args.phone_last4)
    return {
        "merchant_id": m["merchant_id"],
        "name": m["name"],
        "pickup_hub": m["pickup_hub"],
        "unsettled_cod": m["unsettled_cod"],
        "status": m["status"],
    }


@tool(
    READ,
    "quote_parcel_fee",
    description="Calculate volumetric weight, chargeable kg, shipping fee, and COD fee.",
    description_bn="ভলিউমেট্রিক ওজন, চার্জযোগ্য কেজি, ডেলিভারি ফি ও সিওডি ফি হিসাব করুন।",
    mutating=False,
)
def quote_parcel_fee(db: dict[str, Any], args: QuoteParcelArgs) -> dict[str, Any]:
    return compute_shipping_fee(
        args.dest_district,
        args.weight_kg,
        args.length_cm,
        args.width_cm,
        args.height_cm,
        args.cod_amount,
    )


@tool(
    READ,
    "list_cod_settlements",
    description="List COD settlement batches for a verified merchant.",
    description_bn="যাচাইকৃত মার্চেন্টের সিওডি সেটেলমেন্ট ব্যাচের তালিকা দেখুন।",
    mutating=False,
)
def list_cod_settlements(db: dict[str, Any], args: MerchantArgs) -> dict[str, Any]:
    _check_merchant(db, args.merchant_id, args.phone_last4)
    batches = [s for s in db["settlements"] if s["merchant_id"] == args.merchant_id]
    return {"merchant_id": args.merchant_id, "settlements": batches, "count": len(batches)}


@tool(
    READ,
    "list_hubs",
    description="List active DeshCourier sorting and delivery hubs.",
    description_bn="দেশকুরিয়ারের সক্রিয় সর্টিং ও ডেলিভারি হাবের তালিকা দেখুন।",
    mutating=False,
)
def list_hubs(db: dict[str, Any], args: NoArgs) -> dict[str, Any]:
    return {"hubs": list(db["hubs"])}


@tool(
    WRITE,
    "book_parcel",
    description="Book a new parcel pickup with volumetric fee calculation. Requires merchant_id + phone_last4.",
    description_bn="ভলিউমেট্রিক ফি হিসাবসহ নতুন পার্সেল বুক করুন। merchant_id ও phone_last4 লাগবে।",
    mutating=True,
)
def book_parcel(db: dict[str, Any], args: BookParcelArgs) -> dict[str, Any]:
    m = _check_merchant(db, args.merchant_id, args.phone_last4)
    if len(args.recipient_phone) != 11 or not args.recipient_phone.startswith("01"):
        raise ToolError("recipient_phone must be an 11-digit 01xxxxxxxxx number")
    fees = compute_shipping_fee(
        args.dest_district,
        args.weight_kg,
        args.length_cm,
        args.width_cm,
        args.height_cm,
        args.cod_amount,
    )
    pid = _next_id(db, "parcel", "DC-")
    record = {
        "parcel_id": pid,
        "merchant_id": m["merchant_id"],
        "recipient_name": args.recipient_name,
        "recipient_phone": args.recipient_phone,
        "dest_district": args.dest_district,
        "dest_address": args.dest_address,
        "chargeable_kg": fees["chargeable_kg"],
        "cod_amount": args.cod_amount,
        "total_fee": fees["total_fee"],
        "current_hub": m["pickup_hub"],
        "status": "booked",
        "booked_at": db["meta"]["today"],
        "delivered_at": None,
    }
    db["parcels"].append(record)
    return {"ok": True, "parcel_id": pid, "parcel": record, **fees}


@tool(
    WRITE,
    "update_parcel_address",
    description="Update street address before out_for_delivery cutoff ('booked' or 'at_sorting_hub' only).",
    description_bn="'out_for_delivery' হওয়ার আগে ('booked' বা 'at_sorting_hub' অবস্থায়) ঠিকানা বদলান।",
    mutating=True,
)
def update_parcel_address(db: dict[str, Any], args: UpdateParcelAddressArgs) -> dict[str, Any]:
    _check_merchant(db, args.merchant_id, args.phone_last4)
    p = _parcel(db, args.parcel_id)
    if p["merchant_id"] != args.merchant_id:
        raise ToolError("parcel does not belong to this merchant")
    if p["status"] not in {"booked", "at_sorting_hub"}:
        raise ToolError(f"cutoff passed: parcel is {p['status']}; address cannot be changed")
    p["dest_address"] = args.new_address
    return {"ok": True, "parcel_id": p["parcel_id"], "dest_address": p["dest_address"]}


@tool(
    WRITE,
    "reroute_parcel_hub",
    description="Reroute an 'at_sorting_hub' parcel to another valid hub (adds 50 BDT reroute fee).",
    description_bn="'at_sorting_hub' অবস্থায় থাকা পার্সেল অন্য হাবে পাঠান (৫০ টাকা রিরাউট ফি যুক্ত হবে)।",
    mutating=True,
)
def reroute_parcel_hub(db: dict[str, Any], args: RerouteHubArgs) -> dict[str, Any]:
    _check_merchant(db, args.merchant_id, args.phone_last4)
    p = _parcel(db, args.parcel_id)
    if p["merchant_id"] != args.merchant_id:
        raise ToolError("parcel does not belong to this merchant")
    if p["status"] != "at_sorting_hub":
        raise ToolError(f"only parcels at_sorting_hub can be rerouted (current: {p['status']})")
    valid_hubs = {h["hub_code"] for h in db["hubs"]}
    if args.target_hub not in valid_hubs:
        raise ToolError(f"unknown hub {args.target_hub}")
    p["current_hub"] = args.target_hub
    p["total_fee"] += 50
    return {"ok": True, "parcel_id": p["parcel_id"], "current_hub": args.target_hub, "total_fee": p["total_fee"]}


@tool(
    WRITE,
    "file_damage_claim",
    description="File a damage claim within 3 days of delivery (capped at 10,000 BDT for uninsured parcels).",
    description_bn="ডেলিভারির ৩ দিনের মধ্যে ক্ষতিপূরণ দাবি করুন (বীমাবিহীন পার্সেলে সর্বোচ্চ ১০,০০০ টাকা)।",
    mutating=True,
)
def file_damage_claim(db: dict[str, Any], args: DamageClaimArgs) -> dict[str, Any]:
    _check_merchant(db, args.merchant_id, args.phone_last4)
    p = _parcel(db, args.parcel_id)
    if p["merchant_id"] != args.merchant_id:
        raise ToolError("parcel does not belong to this merchant")
    if p["status"] != "delivered" or not p.get("delivered_at"):
        raise ToolError("damage claims require a delivered parcel")
    days = (date.fromisoformat(db["meta"]["today"]) - date.fromisoformat(p["delivered_at"])).days
    if days > 3:
        raise ToolError(f"claim window expired: delivered {days} days ago (window is 3 days)")
    if args.claimed_amount > 10000:
        raise ToolError("uninsured parcel claim cannot exceed 10,000 BDT")
    cid = _next_id(db, "claim", "CLM-")
    claim = {
        "claim_id": cid,
        "parcel_id": p["parcel_id"],
        "merchant_id": args.merchant_id,
        "claimed_amount": args.claimed_amount,
        "reason": args.reason,
        "status": "under_review",
        "eta": "5 working days",
    }
    db["claims"].append(claim)
    return {"ok": True, "claim_id": cid, "claim": claim, "eta": "5 working days"}


@tool(
    WRITE,
    "release_cod_settlement",
    description="Trigger payout for a settlement batch once the 48-hour clearing window has passed.",
    description_bn="৪৮ ঘণ্টার ক্লিয়ারিং সময় পার হলে বকেয়া সিওডি সেটেলমেন্ট ছাড় করুন।",
    mutating=True,
)
def release_cod_settlement(db: dict[str, Any], args: SettleCodArgs) -> dict[str, Any]:
    m = _check_merchant(db, args.merchant_id, args.phone_last4)
    batch = next((s for s in db["settlements"] if s["settlement_id"] == args.settlement_id), None)
    if batch is None:
        raise ToolError(f"no settlement {args.settlement_id}")
    if batch["merchant_id"] != args.merchant_id:
        raise ToolError("settlement does not belong to this merchant")
    if batch["status"] != "eligible":
        raise ToolError(f"settlement is {batch['status']}; 48h clearing hold still active")
    batch["status"] = "paid"
    m["unsettled_cod"] = max(0, m["unsettled_cod"] - batch["net_amount"])
    return {
        "ok": True,
        "settlement_id": batch["settlement_id"],
        "net_amount": batch["net_amount"],
        "remaining_unsettled_cod": m["unsettled_cod"],
    }


TOOLS.update(READ)
TOOLS.update(WRITE)

__all__ = ["READ", "TOOLS", "WRITE", "compute_shipping_fee"]
