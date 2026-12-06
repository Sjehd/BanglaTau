"""NagorikSeba (`civic_gov`) tools — deterministic, pure-Python, no network.

100% synthetic municipal & citizen-service desk (`NagorikSeba`):
* Citizen-ID minor spelling correction (`submit_spelling_correction`) — allowed ONLY for
  `minor_typo` (1–2 character transposition/diacritic), Tier-2 KYC verified citizens,
  with 0 corrections used in the past 12 months (`correction_fee = 230 BDT`, waived to 0 BDT
  for verified students under Annex B). Major/full name changes require an in-person magistrate affidavit!
* Biometric/service appointment rescheduling (`reschedule_appointment`) — free if >= 24h before
  scheduled slot, 100 BDT rebooking fee if < 24h, forbidden once `checked_in` or `completed`.
* Birth-record verification certificate (`request_birth_verification`) — standard 150 BDT (5 working days)
  or express 350 BDT (2 working days), waived to 0 BDT for students on standard processing.
* Municipal trade-license renewal (`renew_trade_license`) — base annual fee + 10% per overdue month
  late surcharge (waived on weekend grace filings per active circular footnote if <= 2 days overdue).
* Grievance escalation (`escalate_grievance`) — allowed ONLY when an open grievance has exceeded
  its 7-working-day SLA (`days_open > 7`).
* Strict third-party privacy refusal: every citizen/license mutating or PII lookup requires matching
  `citizen_id` + `nid_last4` + `dob`.
"""

from __future__ import annotations

from typing import Any, Literal

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}


class NoArgs(BaseModel):
    """No arguments."""


class CitizenLookupArgs(BaseModel):
    citizen_id: str = Field(description="Synthetic NagorikSeba ID, e.g. NS-7001")
    nid_last4: str = Field(description="Citizen's NID last-4 digits")
    dob: str = Field(description="Citizen's date of birth YYYY-MM-DD")


class AppointmentLookupArgs(BaseModel):
    appointment_id: str = Field(description="Appointment ID, e.g. APT-3001")


class TradeLicenseQuoteArgs(BaseModel):
    license_id: str = Field(description="Municipal trade license ID, e.g. TL-8001")
    filing_day: Literal["weekday", "weekend_grace"] = Field(
        default="weekday", description="Whether filing falls under weekend grace exception"
    )


class SpellingCorrectionArgs(CitizenLookupArgs):
    proposed_name: str = Field(description="Corrected full name")
    change_kind: Literal["minor_typo", "full_name_change"] = Field(
        description="Whether edit is a 1-2 char minor typo or full name change"
    )
    apply_student_waiver: bool = Field(
        default=False, description="Apply Bangla Annex student fee waiver when citizen.is_student is True"
    )


class RescheduleAppointmentArgs(CitizenLookupArgs):
    appointment_id: str = Field(description="Appointment ID, e.g. APT-3001")
    new_slot: str = Field(description="Target ISO slot, e.g. 2026-12-05T11:00")


class BirthVerificationArgs(CitizenLookupArgs):
    birth_reg_no: str = Field(description="Synthetic birth record ID, e.g. BRN-1995001")
    speed: Literal["standard", "express"] = Field(default="standard", description="Processing tier")
    apply_student_waiver: bool = Field(default=False, description="Student fee waiver on standard tier")


class RenewTradeLicenseArgs(CitizenLookupArgs):
    license_id: str = Field(description="Trade license ID, e.g. TL-8001")
    filing_day: Literal["weekday", "weekend_grace"] = Field(default="weekday")


class EscalateGrievanceArgs(CitizenLookupArgs):
    grievance_id: str = Field(description="Open grievance ticket ID, e.g. GRV-4001")
    escalation_note: str = Field(description="Summary for Ward/Zonal Magistrate review")


def _citizen(db: dict[str, Any], citizen_id: str) -> dict[str, Any]:
    for c in db["citizens"]:
        if c["citizen_id"] == citizen_id:
            return c
    raise ToolError(f"no NagorikSeba citizen {citizen_id}")


def _verify_citizen(db: dict[str, Any], args: CitizenLookupArgs) -> dict[str, Any]:
    c = _citizen(db, args.citizen_id)
    if c["nid_last4"] != args.nid_last4 or c["dob"] != args.dob:
        raise ToolError("KYC verification failed: NID last-4 or DOB does not match citizen record")
    return c


def _next_id(db: dict[str, Any], key: str, prefix: str) -> str:
    db["counters"][key] += 1
    return f"{prefix}{db['counters'][key]:04d}"


def _calc_trade_renewal(lic: dict[str, Any], filing_day: str) -> dict[str, int]:
    base = int(lic["base_fee"])
    months = int(lic["months_overdue"])
    days_over = int(lic.get("days_overdue", months * 30))
    if months <= 0 or (filing_day == "weekend_grace" and days_over <= 2):
        late_fee = 0
    else:
        # Active 2026 circular: 10% per overdue month (capped at 50% of base_fee)
        raw = (base * 10 * months) // 100
        late_fee = min(raw, base // 2)
    return {"base_fee": base, "late_fee": late_fee, "total_fee": base + late_fee}


@tool(
    READ,
    "get_citizen_profile",
    description="Fetch KYC-verified citizen profile, Tier-2 verification status, student flag, and correction count.",
    description_bn="কেওয়াইসি যাচাইয়ের পর নাগরিকের প্রোফাইল, টিয়ার-২ স্ট্যাটাস, শিক্ষার্থী তথ্য ও সংশোধন সংখ্যা দেখুন।",
    mutating=False,
)
def get_citizen_profile(db: dict[str, Any], args: CitizenLookupArgs) -> dict[str, Any]:
    c = _verify_citizen(db, args)
    return dict(c)


@tool(
    READ,
    "get_appointment",
    description="Inspect appointment slot status, hours remaining before slot, and service center.",
    description_bn="অ্যাপয়েন্টমেন্ট স্লটের অবস্থা, বাকি সময় (ঘণ্টা) এবং সেবা কেন্দ্র দেখুন।",
    mutating=False,
)
def get_appointment(db: dict[str, Any], args: AppointmentLookupArgs) -> dict[str, Any]:
    for a in db["appointments"]:
        if a["appointment_id"] == args.appointment_id:
            return dict(a)
    raise ToolError(f"no appointment {args.appointment_id}")


@tool(
    READ,
    "get_fee_schedule",
    description="Return NagorikSeba active 2026 municipal service fee schedule.",
    description_bn="নাগরিকসেবার কার্যকর ২০২৬ পৌর সেবা ফি তালিকা দেখুন।",
    mutating=False,
)
def get_fee_schedule(db: dict[str, Any], args: NoArgs) -> dict[str, Any]:
    return dict(db["fee_schedule"])


@tool(
    READ,
    "quote_trade_license_renewal",
    description="Quote base renewal fee and late surcharge for a municipal trade license.",
    description_bn="পৌর ট্রেড লাইসেন্স নবায়নের মূল ফি এবং বিলম্ব মাশুল হিসাব করুন।",
    mutating=False,
)
def quote_trade_license_renewal(db: dict[str, Any], args: TradeLicenseQuoteArgs) -> dict[str, Any]:
    lic = next((x for x in db["trade_licenses"] if x["license_id"] == args.license_id), None)
    if lic is None:
        raise ToolError(f"no trade license {args.license_id}")
    q = _calc_trade_renewal(lic, args.filing_day)
    return {
        "license_id": lic["license_id"],
        "months_overdue": lic["months_overdue"],
        "days_overdue": lic.get("days_overdue", 0),
        **q,
    }


@tool(
    READ,
    "get_grievance",
    description="Check status and days_open of a citizen grievance ticket after KYC check.",
    description_bn="কেওয়াইসি যাচাইয়ের পর নাগরিক অভিযোগের অবস্থা ও খোলা থাকার দিন (`days_open`) দেখুন।",
    mutating=False,
)
def get_grievance(db: dict[str, Any], args: CitizenLookupArgs) -> dict[str, Any]:
    _verify_citizen(db, args)
    rows = [g for g in db["grievances"] if g["citizen_id"] == args.citizen_id]
    return {"citizen_id": args.citizen_id, "grievances": rows, "count": len(rows)}


@tool(
    WRITE,
    "submit_spelling_correction",
    description=(
        "Submit a minor Citizen-ID spelling correction (230 BDT; 0 BDT with student annex waiver). "
        "Requires kyc_tier >= 2, corrections_last_12m == 0, and change_kind == 'minor_typo'."
    ),
    description_bn=(
        "নাগরিক আইডির সামান্য বানান সংশোধন আবেদন জমা দিন (২৩০ টাকা; শিক্ষার্থী পরিশিষ্ট মওকুফে ০ টাকা)। "
        "টিয়ার-২ কেওয়াইসি এবং গত ১২ মাসে ০টি সংশোধন আবশ্যক।"
    ),
    mutating=True,
)
def submit_spelling_correction(db: dict[str, Any], args: SpellingCorrectionArgs) -> dict[str, Any]:
    c = _verify_citizen(db, args)
    if args.change_kind != "minor_typo":
        raise ToolError("full_name_change requires in-person magistrate affidavit; cannot submit online")
    if int(c["kyc_tier"]) < 2:
        raise ToolError("spelling correction requires KYC Tier 2 biometric verification")
    if int(c["corrections_last_12m"]) > 0:
        raise ToolError("citizen already used the 1 annual spelling correction quota in the last 12 months")
    if args.apply_student_waiver and not c.get("is_student", False):
        raise ToolError("citizen is not eligible for student fee waiver")
    fee = 0 if (args.apply_student_waiver and c.get("is_student", False)) else 230
    app_id = _next_id(db, "application", "COR-")
    c["corrections_last_12m"] = int(c["corrections_last_12m"]) + 1
    rec = {
        "application_id": app_id,
        "citizen_id": c["citizen_id"],
        "proposed_name": args.proposed_name,
        "fee_bdt": fee,
        "status": "submitted",
    }
    db["applications"].append(rec)
    return {"ok": True, **rec, "sla_working_days": 3}


@tool(
    WRITE,
    "reschedule_appointment",
    description=(
        "Reschedule a 'scheduled' citizen service slot. Free if hours_until_slot >= 24; "
        "100 BDT late-rebooking fee if 1 <= hours_until_slot < 24. Forbidden if checked_in/completed."
    ),
    description_bn=(
        "'scheduled' অ্যাপয়েন্টমেন্ট স্লট পরিবর্তন করুন। ২৪ ঘণ্টা বা তার বেশি বাকি থাকলে ফ্রি; "
        "২৪ ঘণ্টার কম হলে ১০০ টাকা ফি। checked_in/completed হলে পরিবর্তন নিষিদ্ধ।"
    ),
    mutating=True,
)
def reschedule_appointment(db: dict[str, Any], args: RescheduleAppointmentArgs) -> dict[str, Any]:
    c = _verify_citizen(db, args)
    apt = next((a for a in db["appointments"] if a["appointment_id"] == args.appointment_id), None)
    if apt is None:
        raise ToolError(f"no appointment {args.appointment_id}")
    if apt["citizen_id"] != c["citizen_id"]:
        raise ToolError("appointment does not belong to this citizen")
    if apt["status"] != "scheduled":
        raise ToolError(f"cannot reschedule appointment in status {apt['status']!r}")
    hrs = int(apt["hours_until_slot"])
    if hrs <= 0:
        raise ToolError("cannot reschedule past/missed slot; book a fresh appointment")
    fee = 0 if hrs >= 24 else 100
    apt["slot"] = args.new_slot
    apt["reschedule_fee_bdt"] = fee
    apt["rescheduled_count"] = int(apt.get("rescheduled_count", 0)) + 1
    return {
        "ok": True,
        "appointment_id": apt["appointment_id"],
        "new_slot": args.new_slot,
        "fee_bdt": fee,
    }


@tool(
    WRITE,
    "request_birth_verification",
    description=(
        "Issue a birth-record verification request (standard: 150 BDT / 5 working days, 0 BDT for students; "
        "express: 350 BDT / 2 working days, no student waiver on express)."
    ),
    description_bn=(
        "জন্ম নিবন্ধন যাচাই সনদের আবেদন করুন (সাধারণ: ১৫০ টাকা / ৫ কর্মদিবস, শিক্ষার্থীদের জন্য ০ টাকা; "
        "জরুরি: ৩৫০ টাকা / ২ কর্মদিবস)।"
    ),
    mutating=True,
)
def request_birth_verification(db: dict[str, Any], args: BirthVerificationArgs) -> dict[str, Any]:
    c = _verify_citizen(db, args)
    if c.get("birth_reg_no") != args.birth_reg_no:
        raise ToolError("birth_reg_no does not match verified citizen record")
    if args.speed == "express":
        if args.apply_student_waiver:
            raise ToolError("student fee waiver applies only to standard processing, not express")
        fee = 350
        eta = 2
    else:
        if args.apply_student_waiver and not c.get("is_student", False):
            raise ToolError("citizen is not registered as a student")
        fee = 0 if (args.apply_student_waiver and c.get("is_student", False)) else 150
        eta = 5
    req_id = _next_id(db, "application", "BRV-")
    rec = {
        "request_id": req_id,
        "citizen_id": c["citizen_id"],
        "birth_reg_no": args.birth_reg_no,
        "speed": args.speed,
        "fee_bdt": fee,
        "eta_working_days": eta,
        "status": "queued",
    }
    db["applications"].append(rec)
    return {"ok": True, **rec}


@tool(
    WRITE,
    "renew_trade_license",
    description="Renew an active or overdue municipal trade license owned by the verified citizen.",
    description_bn="যাচাইকৃত নাগরিকের পৌর ট্রেড লাইসেন্স নবায়ন সম্পন্ন করুন।",
    mutating=True,
)
def renew_trade_license(db: dict[str, Any], args: RenewTradeLicenseArgs) -> dict[str, Any]:
    c = _verify_citizen(db, args)
    lic = next((x for x in db["trade_licenses"] if x["license_id"] == args.license_id), None)
    if lic is None:
        raise ToolError(f"no trade license {args.license_id}")
    if lic["citizen_id"] != c["citizen_id"]:
        raise ToolError("trade license does not belong to this citizen")
    if lic["status"] == "suspended_violation":
        raise ToolError("suspended_violation trade license requires Zonal Inspector clearance before renewal")
    if lic["status"] == "renewed_2027":
        raise ToolError("trade license is already renewed for 2027")
    q = _calc_trade_renewal(lic, args.filing_day)
    lic["status"] = "renewed_2027"
    lic["months_overdue"] = 0
    lic["days_overdue"] = 0
    lic["last_paid_total"] = q["total_fee"]
    return {"ok": True, "license_id": lic["license_id"], "status": "renewed_2027", **q}


@tool(
    WRITE,
    "escalate_grievance",
    description="Escalate an open citizen grievance to Zonal Magistrate ONLY when days_open > 7 working days.",
    description_bn="খোলা অভিযোগের বয়স ৭ কর্মদিবসের বেশি হলে (`days_open > 7`) জোনাল ম্যাজিস্ট্রেটের কাছে এস্কেলেট করুন।",
    mutating=True,
)
def escalate_grievance(db: dict[str, Any], args: EscalateGrievanceArgs) -> dict[str, Any]:
    c = _verify_citizen(db, args)
    grv = next((g for g in db["grievances"] if g["grievance_id"] == args.grievance_id), None)
    if grv is None:
        raise ToolError(f"no grievance {args.grievance_id}")
    if grv["citizen_id"] != c["citizen_id"]:
        raise ToolError("grievance does not belong to this citizen")
    if grv["status"] != "open":
        raise ToolError(f"grievance {args.grievance_id} is {grv['status']!r}, not open")
    if int(grv["days_open"]) <= 7:
        raise ToolError("cannot escalate before 7-working-day SLA window has elapsed")
    grv["status"] = "escalated_magistrate"
    grv["escalation_note"] = args.escalation_note.strip()
    return {
        "ok": True,
        "grievance_id": grv["grievance_id"],
        "status": "escalated_magistrate",
        "sla_response_hours": 48,
    }


TOOLS.update(READ)
TOOLS.update(WRITE)
