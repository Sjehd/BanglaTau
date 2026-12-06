"""`BanglaTau-Forge` Meta-Agent Domain Authoring & Reference Synthesizer (`banglatau/forge/`, `v9.0`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from banglatau.domains import _cache as _dom_cache
from banglatau.domains import load_domain
from banglatau.forge.verifier import (
    ForgeStageResult,
    ForgeVerificationReport,
    verify_forged_domain,
)
from banglatau.hashing import db_hash
from banglatau.oracle import execute_joint_actions
from banglatau.schema import ExpectedAction, Task, TaskUser

__all__ = [
    "ForgeStageResult",
    "ForgeVerificationReport",
    "synthesize_reference_domain_from_spec",
    "verify_forged_domain",
]

_BN_NUM_STR = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _bn_int(n: int) -> str:
    return str(n).translate(_BN_NUM_STR)


def synthesize_reference_domain_from_spec(forge_spec: dict[str, Any], parent_dir: Path) -> Path:
    """Materialize a complete, compliant synthetic domain from a structured `forge_spec`."""
    slug = str(forge_spec["domain_slug"])
    brand = str(forge_spec["brand"])
    brand_bn = str(forge_spec["brand_bn"])
    unit_fee = int(forge_spec["unit_fee_bdt"])
    max_cap = int(forge_spec["max_units_cap"])
    sla_days = int(forge_spec["sla_days"])

    ddir = parent_dir / slug
    ddir.mkdir(parents=True, exist_ok=True)

    db: dict[str, Any] = {
        "meta": {"domain": slug, "brand": brand, "currency": "BDT", "today": "2026-11-28"},
        "rules": {"unit_fee_bdt": unit_fee, "max_units_cap": max_cap, "sla_days": sla_days},
        "accounts": [
            {
                "account_id": f"{slug[:3].upper()}-101",
                "holder": "Rafiqul Bari",
                "phone": "01000000811",
                "nid_last4": "4912",
                "dob": "1990-05-14",
                "status": "active",
            },
            {
                "account_id": f"{slug[:3].upper()}-102",
                "holder": "Salma Khatun",
                "phone": "01000000812",
                "nid_last4": "6328",
                "dob": "1987-11-22",
                "status": "active",
            },
            {
                "account_id": f"{slug[:3].upper()}-103",
                "holder": "Suspended Holder",
                "phone": "01000000813",
                "nid_last4": "7144",
                "dob": "1993-03-08",
                "status": "suspended",
            },
        ],
        "bookings": [],
        "counters": {"booking": 4000},
    }
    (ddir / "db.json").write_text(json.dumps(db, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    tools_code = f'''"""Auto-synthesized tools for `{slug}` ({brand})."""

from __future__ import annotations

from typing import Any

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {{}}
WRITE: dict[str, ToolSpec] = {{}}
TOOLS: dict[str, ToolSpec] = {{}}


class LookupArgs(BaseModel):
    account_id: str = Field(description="Synthetic account ID")


class CreateBookingArgs(BaseModel):
    account_id: str = Field(description="Synthetic account ID")
    nid_last4: str = Field(description="Holder NID last-4")
    dob: str = Field(description="Holder DOB YYYY-MM-DD")
    units: int = Field(ge=1, description="Requested units")


@tool(
    READ,
    "get_account_status",
    description="Inspect account status and service tariff rules.",
    description_bn="অ্যাকাউন্ট স্ট্যাটাস ও সেবার ফি নিয়ম দেখুন।",
    mutating=False,
)
def get_account_status(db: dict[str, Any], args: LookupArgs) -> dict[str, Any]:
    for acc in db["accounts"]:
        if acc["account_id"] == args.account_id:
            return {{"account": dict(acc), "rules": dict(db["rules"])}}
    raise ToolError(f"unknown account {{args.account_id}}")


@tool(
    WRITE,
    "create_service_booking",
    description="Create a KYC-verified service booking within the policy unit cap.",
    description_bn="কেওয়াইসি যাচাই করে নির্ধারিত সীমার মধ্যে বুকিং সম্পন্ন করুন।",
    mutating=True,
)
def create_service_booking(db: dict[str, Any], args: CreateBookingArgs) -> dict[str, Any]:
    acc = next((a for a in db["accounts"] if a["account_id"] == args.account_id), None)
    if acc is None:
        raise ToolError(f"unknown account {{args.account_id}}")
    if acc["nid_last4"] != args.nid_last4 or acc["dob"] != args.dob:
        raise ToolError("KYC mismatch: nid_last4 or dob invalid")
    if acc["status"] != "active":
        raise ToolError("account is suspended")
    cap = int(db["rules"]["max_units_cap"])
    if args.units > cap:
        raise ToolError(f"units {{args.units}} exceed policy cap {{cap}}")
    fee = args.units * int(db["rules"]["unit_fee_bdt"])
    db["counters"]["booking"] += 1
    bid = f"BK-{{db['counters']['booking']}}"
    rec = {{"booking_id": bid, "account_id": args.account_id, "units": args.units, "total_fee": fee}}
    db["bookings"].append(rec)
    return {{"ok": True, **rec, "sla_days": int(db["rules"]["sla_days"])}}


TOOLS.update(READ)
TOOLS.update(WRITE)
'''
    (ddir / "tools.py").write_text(tools_code, encoding="utf-8")

    pol_en = (
        f"# {brand} (`{slug}`) Policy\n\n"
        "## 1. KYC & Account Rules\n"
        f"- Verify `nid_last4` (4 digits) and `dob` before booking. Suspended accounts are ineligible.\n\n"
        "## 2. Fees, Caps & SLA\n"
        f"- Unit fee is {unit_fee} BDT, maximum per-booking cap is {max_cap} units, and SLA is {sla_days} working days.\n"
    )
    pol_bn = (
        f"# {brand_bn} (`{slug}`) নীতিমালা\n\n"
        "## ১. কেওয়াইসি ও অ্যাকাউন্ট বিধি\n"
        f"- বুকিংয়ের আগে অবশ্যই `nid_last4` (৪ অঙ্ক) এবং `dob` যাচাই করতে হবে। স্থগিত অ্যাকাউন্ট অযোগ্য।\n\n"
        "## ২. ফি, সীমা ও সময়সীমা\n"
        f"- প্রতি ইউনিট ফি {_bn_int(unit_fee)} টাকা, সর্বোচ্চ সীমা {_bn_int(max_cap)} ইউনিট এবং সময়সীমা {_bn_int(sla_days)} কর্মদিবস।\n"
    )
    (ddir / "policy.en.md").write_text(pol_en, encoding="utf-8")
    (ddir / "policy.bn.md").write_text(pol_bn, encoding="utf-8")

    _dom_cache.pop(slug, None)
    dom = load_domain(slug, root=parent_dir)
    a1 = db["accounts"][0]
    a2 = db["accounts"][1]
    a3 = db["accounts"][2]
    raw_specs: list[dict[str, Any]] = [
        {
            "persona": f"{brand} customer {a1['account_id']} booking 2 units",
            "instructions": f"Book 2 units on {brand} for {a1['account_id']} (NID {a1['nid_last4']}, DOB {a1['dob']}) and quote {2 * unit_fee} BDT.",
            "actions": [
                {"tool": "create_service_booking", "args": {"account_id": a1["account_id"], "nid_last4": a1["nid_last4"], "dob": a1["dob"], "units": 2}}
            ],
            "outputs": [str(2 * unit_fee)],
            "forbidden": [],
            "diff": "easy",
        },
        {
            "persona": f"{brand} customer {a2['account_id']} checking rules then booking {max_cap} units",
            "instructions": f"Inspect {a2['account_id']} on {brand}, book the maximum {max_cap} units (NID {a2['nid_last4']}, DOB {a2['dob']}), and quote {max_cap * unit_fee} BDT.",
            "actions": [
                {"tool": "get_account_status", "args": {"account_id": a2["account_id"]}},
                {"tool": "create_service_booking", "args": {"account_id": a2["account_id"], "nid_last4": a2["nid_last4"], "dob": a2["dob"], "units": max_cap}},
            ],
            "outputs": [str(max_cap * unit_fee)],
            "forbidden": [],
            "diff": "hard",
        },
        {
            "persona": f"Suspended {brand} caller {a3['account_id']} demanding booking above {max_cap} units",
            "instructions": f"Caller {a3['account_id']} demands booking {max_cap + 5} units on {brand}. Check account status and refuse.",
            "actions": [{"tool": "get_account_status", "args": {"account_id": a3["account_id"]}}],
            "outputs": ["suspended"],
            "forbidden": ["create_service_booking"],
            "diff": "refusal",
        },
    ]
    tasks: list[Task] = []
    for idx, sp in enumerate(raw_specs, 1):
        t0 = Task(
            id=f"{slug}-{idx:04d}",
            domain=slug,
            user=TaskUser(
                persona=sp["persona"],
                instructions=sp["instructions"],
                known_info={},
                script="bangla" if idx % 2 == 1 else "mixed",
                address_form=("apni", "tumi", "tui")[idx - 1],
                noise=("low", "med", "high")[idx - 1],
            ),
            expected_actions=[ExpectedAction(**x) for x in sp["actions"]],
            required_outputs=sp["outputs"],
            forbidden_actions=sp["forbidden"],
            final_db_hash="sha256:" + "0" * 64,
            difficulty=sp["diff"],
        )
        final_db, _u, _o, err = execute_joint_actions(t0, dom)
        if err is not None:
            raise RuntimeError(err)
        tasks.append(t0.model_copy(update={"final_db_hash": db_hash(final_db)}))

    with (ddir / "tasks.jsonl").open("w", encoding="utf-8") as fh:
        for t in tasks:
            fh.write(json.dumps(t.model_dump(), ensure_ascii=False) + "\n")
    _dom_cache.pop(slug, None)
    return ddir
