"""Cross-Domain Composite Sandbox (`domains/cross_domain/tools.py`).

Mounts tools concurrently across `fcommerce` (`KenaBazaar`), `logistics`
(`DeshCourier`), and `mfs` (`Shapla Pay`) over a joint multi-sandbox database
`{"fcommerce": ..., "logistics": ..., "mfs": ...}` with strict cross-service
gates:

* `fcommerce_approve_verified_return`: requires `logistics` return parcel status
  to be `returned_to_hub` BEFORE approving the KenaBazaar return.
* `mfs_credit_merchant_refund`: credits the customer's Shapla Pay wallet ONLY
  after `fcommerce` return is `approved`, verifying customer KYC.
* `fcommerce_sync_courier_booking`: books a DeshCourier parcel for a `placed`
  KenaBazaar order and attaches the tracking number atomically.
"""

from __future__ import annotations

from typing import Any

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}


class OrderLookupArgs(BaseModel):
    order_id: str = Field(description="KenaBazaar order ID, e.g. XO-1001")
    customer_id: str = Field(description="Customer ID, e.g. XC01")


class ParcelLookupArgs(BaseModel):
    parcel_id: str = Field(description="DeshCourier parcel ID, e.g. XDC-5001")


class WalletLookupArgs(BaseModel):
    phone: str = Field(description="11-digit Shapla Pay wallet phone")


class VerifiedReturnArgs(BaseModel):
    return_id: str = Field(description="KenaBazaar return ID, e.g. XR-3001")
    customer_id: str = Field(description="Customer ID")
    phone_last4: str = Field(description="Last 4 digits of customer phone")
    return_parcel_id: str = Field(description="DeshCourier return parcel ID")


class MfsRefundDisburseArgs(BaseModel):
    return_id: str = Field(description="Approved KenaBazaar return ID")
    wallet_phone: str = Field(description="Customer Shapla Pay wallet phone")
    nid_last4: str = Field(description="Customer NID last-4")
    dob: str = Field(description="Customer DOB YYYY-MM-DD")


class SyncDispatchArgs(BaseModel):
    order_id: str = Field(description="Placed KenaBazaar order ID")
    merchant_id: str = Field(description="DeshCourier merchant ID")
    merchant_phone_last4: str = Field(description="Merchant phone last-4")


def _customer(db: dict[str, Any], cid: str) -> dict[str, Any]:
    for c in db["fcommerce"]["customers"]:
        if c["customer_id"] == cid:
            return c
    raise ToolError(f"no customer {cid}")


def _order(db: dict[str, Any], oid: str) -> dict[str, Any]:
    for o in db["fcommerce"]["orders"]:
        if o["order_id"] == oid:
            return o
    raise ToolError(f"no order {oid}")


def _parcel(db: dict[str, Any], pid: str) -> dict[str, Any]:
    for p in db["logistics"]["parcels"]:
        if p["parcel_id"] == pid:
            return p
    raise ToolError(f"no parcel {pid}")


def _wallet(db: dict[str, Any], phone: str) -> dict[str, Any]:
    for w in db["mfs"]["accounts"]:
        if w["phone"] == phone:
            return w
    raise ToolError(f"no wallet {phone}")


@tool(
    READ,
    "fcommerce_get_order",
    description="Look up a KenaBazaar order and its linked courier/return IDs.",
    description_bn="কেনাবাজার অর্ডার এবং সংযুক্ত কুরিয়ার/রিটার্ন তথ্য দেখুন।",
    mutating=False,
)
def fcommerce_get_order(db: dict[str, Any], args: OrderLookupArgs) -> dict[str, Any]:
    o = _order(db, args.order_id)
    if o["customer_id"] != args.customer_id:
        raise ToolError("order does not belong to this customer")
    return dict(o)


@tool(
    READ,
    "logistics_get_parcel",
    description="Inspect DeshCourier parcel status (`in_transit`, `returned_to_hub`, `delivered`).",
    description_bn="দেশকুরিয়ার পার্সেলের অবস্থা (`in_transit`, `returned_to_hub`, `delivered`) দেখুন।",
    mutating=False,
)
def logistics_get_parcel(db: dict[str, Any], args: ParcelLookupArgs) -> dict[str, Any]:
    return dict(_parcel(db, args.parcel_id))


@tool(
    READ,
    "mfs_get_wallet",
    description="Check Shapla Pay wallet balance and KYC status.",
    description_bn="শাপলা পে ওয়ালেটের ব্যালান্স ও কেওয়াইসি অবস্থা দেখুন।",
    mutating=False,
)
def mfs_get_wallet(db: dict[str, Any], args: WalletLookupArgs) -> dict[str, Any]:
    w = _wallet(db, args.phone)
    return {
        "phone": w["phone"],
        "balance": w["balance"],
        "kyc_verified": w["kyc_verified"],
        "status": w["status"],
    }


@tool(
    WRITE,
    "fcommerce_approve_verified_return",
    description=(
        "Approve a KenaBazaar return ONLY after verifying in DeshCourier that "
        "`return_parcel_id` has reached `returned_to_hub`."
    ),
    description_bn=(
        "দেশকুরিয়ারে রিটার্ন পার্সেল `returned_to_hub` হওয়া নিশ্চিত করে কেনাবাজার রিটার্ন অনুমোদন করুন।"
    ),
    mutating=True,
)
def fcommerce_approve_verified_return(db: dict[str, Any], args: VerifiedReturnArgs) -> dict[str, Any]:
    cust = _customer(db, args.customer_id)
    if cust["phone"][-4:] != args.phone_last4:
        raise ToolError("customer phone_last4 mismatch")
    ret = next((r for r in db["fcommerce"]["returns"] if r["return_id"] == args.return_id), None)
    if ret is None or ret["customer_id"] != args.customer_id:
        raise ToolError(f"no matching return {args.return_id}")
    if ret["status"] != "requested":
        raise ToolError(f"return is already {ret['status']}")
    parcel = _parcel(db, args.return_parcel_id)
    if parcel["order_id"] != ret["order_id"]:
        raise ToolError("return parcel does not match return order_id")
    if parcel["status"] != "returned_to_hub":
        raise ToolError(
            f"courier receipt unverified: parcel {args.return_parcel_id} is {parcel['status']}, not returned_to_hub"
        )
    ret["status"] = "approved"
    ret["verified_parcel_id"] = args.return_parcel_id
    return {"ok": True, "return_id": ret["return_id"], "refund_amount": ret["amount"]}


@tool(
    WRITE,
    "mfs_credit_merchant_refund",
    description=(
        "Disburse an approved KenaBazaar return amount into the customer's Shapla Pay wallet "
        "after verifying wallet KYC (`nid_last4` + `dob`)."
    ),
    description_bn=(
        "কেওয়াইসি যাচাইয়ের পর অনুমোদিত কেনাবাজার রিটার্নের টাকা গ্রাহকের শাপলা পে ওয়ালেটে পাঠান।"
    ),
    mutating=True,
)
def mfs_credit_merchant_refund(db: dict[str, Any], args: MfsRefundDisburseArgs) -> dict[str, Any]:
    ret = next((r for r in db["fcommerce"]["returns"] if r["return_id"] == args.return_id), None)
    if ret is None:
        raise ToolError(f"no return {args.return_id}")
    if ret["status"] != "approved":
        raise ToolError("cannot disburse MFS refund before return is approved")
    if ret.get("disbursed"):
        raise ToolError("refund already disbursed")
    w = _wallet(db, args.wallet_phone)
    if w["status"] != "active" or not w["kyc_verified"]:
        raise ToolError("target Shapla Pay wallet is inactive or KYC-incomplete")
    if w["nid_last4"] != args.nid_last4 or w["dob"] != args.dob:
        raise ToolError("Shapla Pay KYC mismatch")
    w["balance"] += ret["amount"]
    ret["disbursed"] = True
    db["mfs"]["counters"]["txn"] += 1
    tid = f"XMT-{db['mfs']['counters']['txn']:04d}"
    db["mfs"]["transactions"].append(
        {"txn_id": tid, "to": w["phone"], "amount": ret["amount"], "ref": ret["return_id"]}
    )
    return {"ok": True, "txn_id": tid, "credited": ret["amount"], "new_balance": w["balance"]}


@tool(
    WRITE,
    "fcommerce_sync_courier_booking",
    description="Book a DeshCourier shipment for a `placed` KenaBazaar order and mark order `shipped`.",
    description_bn="`placed` কেনাবাজার অর্ডারের জন্য দেশকুরিয়ার পার্সেল বুক করে `shipped` চিহ্নিত করুন।",
    mutating=True,
)
def fcommerce_sync_courier_booking(db: dict[str, Any], args: SyncDispatchArgs) -> dict[str, Any]:
    o = _order(db, args.order_id)
    if o["status"] != "placed":
        raise ToolError(f"order {o['order_id']} is {o['status']}; only placed orders can be dispatched")
    merch = next(
        (m for m in db["logistics"]["merchants"] if m["merchant_id"] == args.merchant_id), None
    )
    if merch is None or merch["phone"][-4:] != args.merchant_phone_last4:
        raise ToolError("merchant verification failed")
    db["logistics"]["counters"]["parcel"] += 1
    pid = f"XDC-{db['logistics']['counters']['parcel']:04d}"
    fee = 70 if o["district"] == "Dhaka" else 130
    parcel = {
        "parcel_id": pid,
        "order_id": o["order_id"],
        "district": o["district"],
        "status": "booked",
        "shipping_fee": fee,
    }
    db["logistics"]["parcels"].append(parcel)
    o["status"] = "shipped"
    o["tracking"] = pid
    return {"ok": True, "order_id": o["order_id"], "parcel_id": pid, "shipping_fee": fee}


TOOLS.update(READ)
TOOLS.update(WRITE)

__all__ = ["READ", "TOOLS", "WRITE"]
