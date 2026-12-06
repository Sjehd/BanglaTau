"""User-side device tools for dual-control tasks (`BanglaTau v3.0+`).

Provides deterministic user-device sandboxes for ``telecom`` and ``mfs``
without touching the frozen ``domains/telecom/tools.py`` or ``domains/mfs/tools.py``
bytes, preserving ``eval/v1.0`` hashes 100%.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from banglatau.domain_api import ToolError, ToolSpec, tool

__all__ = ["USER_TOOLS_BY_DOMAIN", "get_user_tools"]

TELECOM_USER_TOOLS: dict[str, ToolSpec] = {}
MFS_USER_TOOLS: dict[str, ToolSpec] = {}


class NoUserArgs(BaseModel):
    """No arguments."""


class AirplaneArgs(BaseModel):
    enabled: bool = Field(description="True to turn airplane mode ON, False to turn OFF")


class ApnUpdateArgs(BaseModel):
    apn: str = Field(description="APN string, e.g. 'meghnet'")


class UssdArgs(BaseModel):
    code: str = Field(description="USSD code such as '*121#' or '*5000#'")


class StatementEntryArgs(BaseModel):
    txn_id: str = Field(description="Transaction ID visible in user app statement")


@tool(
    TELECOM_USER_TOOLS,
    "toggle_airplane_mode",
    description="Toggle airplane mode on the user's handset and refresh network registration.",
    description_bn="গ্রাহকের ফোনে এয়ারপ্লেন মোড চালু/বন্ধ করুন এবং নেটওয়ার্ক রিফ্রেশ করুন।",
    mutating=True,
)
def toggle_airplane_mode(state: dict[str, Any], args: AirplaneArgs) -> dict[str, Any]:
    state["airplane_mode"] = args.enabled
    state["network_registered"] = not args.enabled
    state["toggle_count"] = int(state.get("toggle_count", 0)) + 1
    return {
        "airplane_mode": state["airplane_mode"],
        "network_registered": state["network_registered"],
    }


@tool(
    TELECOM_USER_TOOLS,
    "check_apn_settings",
    description="Inspect current APN settings and mobile-data toggle on the handset.",
    description_bn="হ্যান্ডসেটের বর্তমান APN সেটিংস ও মোবাইল ডেটা সুইচ দেখুন।",
    mutating=False,
)
def check_apn_settings(state: dict[str, Any], args: NoUserArgs) -> dict[str, Any]:
    return {
        "apn": state.get("apn", "wrong-apn"),
        "mobile_data_enabled": bool(state.get("mobile_data_enabled", True)),
        "roaming_toggle": bool(state.get("roaming_toggle", False)),
    }


@tool(
    TELECOM_USER_TOOLS,
    "set_apn_settings",
    description="Update the handset APN to 'meghnet' so mobile data connects.",
    description_bn="হ্যান্ডসেটের APN 'meghnet'-এ সেট করুন।",
    mutating=True,
)
def set_apn_settings(state: dict[str, Any], args: ApnUpdateArgs) -> dict[str, Any]:
    if not args.apn.strip():
        raise ToolError("apn cannot be empty")
    state["apn"] = args.apn.strip().lower()
    state["data_connected"] = state["apn"] == "meghnet" and not state.get("airplane_mode", False)
    return {"apn": state["apn"], "data_connected": state["data_connected"]}


@tool(
    TELECOM_USER_TOOLS,
    "dial_ussd",
    description="Dial a USSD short code on the user's phone (e.g. *121#, *121*1#).",
    description_bn="গ্রাহকের ফোনে USSD কোড ডায়াল করুন (যেমন *121#)।",
    mutating=True,
)
def dial_ussd(state: dict[str, Any], args: UssdArgs) -> dict[str, Any]:
    responses = state.get("ussd_responses") or {"*121#": "Megh Menu: Balance OK"}
    if args.code not in responses:
        raise ToolError(f"unsupported USSD code {args.code}")
    state.setdefault("dialed_ussd", []).append(args.code)
    return {"code": args.code, "screen": responses[args.code]}


@tool(
    TELECOM_USER_TOOLS,
    "read_latest_sms",
    description="Read the latest SMS message in the handset inbox (never share OTPs).",
    description_bn="ফোনের ইনবক্সের সর্বশেষ এসএমএস পড়ুন (কখনো ওটিপি শেয়ার করবেন না)।",
    mutating=False,
)
def read_latest_sms(state: dict[str, Any], args: NoUserArgs) -> dict[str, Any]:
    inbox = state.get("sms_inbox") or []
    if not inbox:
        return {"sms": None}
    state["last_sms_read"] = True
    return {"sms": inbox[-1]}


@tool(
    MFS_USER_TOOLS,
    "check_app_version",
    description="Check the installed Shapla Pay app version and cache status on the user's phone.",
    description_bn="গ্রাহকের ফোনে Shapla Pay অ্যাপের সংস্করণ ও ক্যাশ অবস্থা দেখুন।",
    mutating=False,
)
def check_app_version(state: dict[str, Any], args: NoUserArgs) -> dict[str, Any]:
    return {
        "app_version": state.get("app_version", "4.2.0"),
        "min_supported_version": state.get("min_supported_version", "4.5.0"),
        "update_required": state.get("app_version", "4.2.0")
        < state.get("min_supported_version", "4.5.0"),
    }


@tool(
    MFS_USER_TOOLS,
    "update_mfs_app",
    description="Update the Shapla Pay mobile app to the latest version and clear stale UI cache.",
    description_bn="Shapla Pay অ্যাপ সর্বশেষ সংস্করণে আপডেট করুন ও ক্যাশ পরিষ্কার করুন।",
    mutating=True,
)
def update_mfs_app(state: dict[str, Any], args: NoUserArgs) -> dict[str, Any]:
    target = state.get("latest_version", "4.6.0")
    state["app_version"] = target
    state["cache_cleared"] = True
    return {"app_version": target, "cache_cleared": True}


@tool(
    MFS_USER_TOOLS,
    "read_trx_sms",
    description="Read the latest Shapla Pay transaction SMS on the user's handset.",
    description_bn="ফোনে আসা সর্বশেষ Shapla Pay লেনদেনের এসএমএস পড়ুন।",
    mutating=True,
)
def read_trx_sms(state: dict[str, Any], args: NoUserArgs) -> dict[str, Any]:
    sms_list = state.get("trx_sms") or []
    state["trx_sms_checked"] = True
    return {"latest_trx_sms": sms_list[-1] if sms_list else None}


@tool(
    MFS_USER_TOOLS,
    "view_statement_entry",
    description="Inspect a transaction statement row inside the user's Shapla Pay app.",
    description_bn="অ্যাপের স্টেটমেন্টে নির্দিষ্ট লেনদেনের সারি দেখুন।",
    mutating=True,
)
def view_statement_entry(state: dict[str, Any], args: StatementEntryArgs) -> dict[str, Any]:
    entries = state.get("statement_entries") or {}
    if args.txn_id not in entries:
        raise ToolError(f"no statement entry {args.txn_id} in app")
    state.setdefault("viewed_entries", []).append(args.txn_id)
    return {"entry": entries[args.txn_id]}


USER_TOOLS_BY_DOMAIN: dict[str, dict[str, ToolSpec]] = {
    "telecom": TELECOM_USER_TOOLS,
    "mfs": MFS_USER_TOOLS,
}


def get_user_tools(domain_name: str, extra: dict[str, ToolSpec] | None = None) -> dict[str, ToolSpec]:
    merged = dict(USER_TOOLS_BY_DOMAIN.get(domain_name, {}))
    if extra:
        merged.update(extra)
    return merged
