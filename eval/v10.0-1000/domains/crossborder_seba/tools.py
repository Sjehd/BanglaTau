"""Paired `bn-BD` vs `bn-IN` Catering & Wallet Sandbox (`crossborder_seba`)."""

from __future__ import annotations

from typing import Any, Literal

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}


class WalletArgs(BaseModel):
    wallet_id: str = Field(description="Wallet ID, e.g. BD-W101 or IN-W101")


class CateringOrderArgs(BaseModel):
    wallet_id: str = Field(description="Wallet ID")
    pin_dob: str = Field(description="Holder DOB YYYY-MM-DD")
    currency: Literal["BDT", "INR"] = Field(description="Must match wallet locale currency")
    item_pack: str = Field(description="Catering pack code")
    amount: int = Field(ge=50, le=20000, description="Order amount in wallet currency")


@tool(
    READ,
    "get_wallet_info",
    description="Inspect wallet locale (bn-BD / bn-IN), currency (BDT / INR), and balance.",
    description_bn="ওয়ালেটের অঞ্চল (`bn-BD` / `bn-IN`), মুদ্রা (`BDT` / `INR`) ও ব্যালান্স দেখুন।",
    mutating=False,
)
def get_wallet_info(db: dict[str, Any], args: WalletArgs) -> dict[str, Any]:
    for w in db["wallets"]:
        if w["wallet_id"] == args.wallet_id:
            return dict(w)
    raise ToolError(f"no wallet {args.wallet_id}")


@tool(
    WRITE,
    "book_catering_voucher",
    description="Book a catering/hospitality voucher strictly in the wallet's native currency (BDT for bn-BD, INR for bn-IN).",
    description_bn="ওয়ালেটের নিজস্ব মুদ্রায় (`bn-BD`-তে BDT/৳, `bn-IN`-এ INR/₹) ক্যাটারিং ভাউচার বুক করুন।",
    mutating=True,
)
def book_catering_voucher(db: dict[str, Any], args: CateringOrderArgs) -> dict[str, Any]:
    w = next((x for x in db["wallets"] if x["wallet_id"] == args.wallet_id), None)
    if w is None:
        raise ToolError(f"no wallet {args.wallet_id}")
    if w["pin_dob"] != args.pin_dob:
        raise ToolError("DOB verification failed")
    if w["currency"] != args.currency:
        raise ToolError(f"currency mismatch: wallet requires {w['currency']}, got {args.currency}")
    if int(w["balance"]) < args.amount:
        raise ToolError("insufficient balance")
    w["balance"] = int(w["balance"]) - args.amount
    rec = {
        "wallet_id": w["wallet_id"],
        "locale": w["locale"],
        "currency": args.currency,
        "item_pack": args.item_pack,
        "amount": args.amount,
        "new_balance": w["balance"],
    }
    db["orders"].append(rec)
    return {"ok": True, **rec}


TOOLS.update(READ)
TOOLS.update(WRITE)
