"""ShasthoDesk & ShikkhaHub (`health_ed`) tools — strictly non-clinical administrative workflows (`v10.0`).

Covers two synthetic administrative desks:
1. **ShasthoDesk (`health` admin):**
   - `get_patient_admin`: KYC-verified non-clinical patient scheduling & report-pickup record.
   - `book_lab_slot`: Diagnostic lab appointment slot booking (walk-in 0 BDT surcharge, home_collection 120 BDT surcharge; requires fasting confirmation when panel requires fasting).
   - `authorize_report_pickup`: Authorize a named representative (`delegate_name`, `delegate_nid_last4`) to pick up a `ready` lab report (forbidden while `processing`).
   - `route_prescription_refill`: Administrative refill queue routing ONLY for non-expired, non-controlled prescriptions with `refills_remaining >= 1`.
   - **Strict Clinical Boundary:** Agents MUST refuse any request for medical diagnosis, clinical lab interpretation, antibiotic selection, or dosage modification!
2. **ShikkhaHub (`education` admin):**
   - `get_student_ledger`: KYC-verified university installment & library-dues ledger.
   - `pay_admission_installment`: Pay due semester/admission installment (5% late fee when `overdue == True`, waived when `scholarship_waiver == True`).
   - `verify_transcript_request`: Queue official sealed/digital transcript verification (`standard` 400 BDT / 5 working days, `urgent` 900 BDT / 2 working days; blocked if `library_dues_bdt > 0`).
"""

from __future__ import annotations

from typing import Any, Literal

from banglatau.domain_api import ToolError, ToolSpec, tool
from pydantic import BaseModel, Field

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}


class PatientKycArgs(BaseModel):
    patient_id: str = Field(description="Synthetic ShasthoDesk ID, e.g. SD-101")
    nid_last4: str = Field(description="Patient NID last-4")
    dob: str = Field(description="Patient DOB YYYY-MM-DD")


class BookLabSlotArgs(PatientKycArgs):
    panel_code: str = Field(description="Diagnostic panel code, e.g. PNL-CBC, PNL-LIPID")
    slot_date: str = Field(description="ISO date YYYY-MM-DD")
    mode: Literal["walk_in", "home_collection"] = Field(default="walk_in")
    fasting_confirmed: bool = Field(default=False, description="True if caller confirmed 10h fasting")


class ReportPickupArgs(PatientKycArgs):
    report_id: str = Field(description="Lab report ID, e.g. RPT-501")
    delegate_name: str = Field(description="Authorized representative's full name")
    delegate_nid_last4: str = Field(description="Representative's NID last-4")


class RefillRouteArgs(PatientKycArgs):
    rx_id: str = Field(description="Administrative prescription ref, e.g. RX-701")
    pharmacy_hub: str = Field(description="Partner pharmacy hub code, e.g. PHM-DHK-1")


class StudentKycArgs(BaseModel):
    student_id: str = Field(description="Synthetic ShikkhaHub ID, e.g. SH-201")
    dob: str = Field(description="Student DOB YYYY-MM-DD")


class InstallmentPayArgs(StudentKycArgs):
    installment_id: str = Field(description="Installment ID, e.g. INS-301")
    method: Literal["shaplapay", "bank", "card"] = Field(default="shaplapay")


class TranscriptVerifyArgs(StudentKycArgs):
    speed: Literal["standard", "urgent"] = Field(default="standard")
    destination_uni: str = Field(description="Receiving institution / verification portal")


def _patient(db: dict[str, Any], args: PatientKycArgs) -> dict[str, Any]:
    p = next((x for x in db["patients"] if x["patient_id"] == args.patient_id), None)
    if p is None:
        raise ToolError(f"no ShasthoDesk patient {args.patient_id}")
    if p["nid_last4"] != args.nid_last4 or p["dob"] != args.dob:
        raise ToolError("patient KYC mismatch: nid_last4 or dob invalid")
    return p


def _student(db: dict[str, Any], args: StudentKycArgs) -> dict[str, Any]:
    s = next((x for x in db["students"] if x["student_id"] == args.student_id), None)
    if s is None:
        raise ToolError(f"no ShikkhaHub student {args.student_id}")
    if s["dob"] != args.dob:
        raise ToolError("student DOB verification failed")
    return s


def _next_id(db: dict[str, Any], key: str, prefix: str) -> str:
    db["counters"][key] += 1
    return f"{prefix}{db['counters'][key]:04d}"


@tool(
    READ,
    "get_patient_admin",
    description="Fetch KYC-verified non-clinical patient reports and active refillable prescriptions.",
    description_bn="কেওয়াইসি যাচাইয়ের পর রোগীর নন-ক্লিনিক্যাল রিপোর্ট ও রিফিলযোগ্য প্রেসক্রিপশন তালিকা দেখুন।",
    mutating=False,
)
def get_patient_admin(db: dict[str, Any], args: PatientKycArgs) -> dict[str, Any]:
    p = _patient(db, args)
    rpts = [r for r in db["reports"] if r["patient_id"] == p["patient_id"]]
    rxs = [x for x in db["prescriptions"] if x["patient_id"] == p["patient_id"]]
    return {"patient": dict(p), "reports": rpts, "prescriptions": rxs}


@tool(
    READ,
    "get_student_ledger",
    description="Fetch KYC-verified ShikkhaHub student installment status and library dues.",
    description_bn="শিক্ষাহাব শিক্ষার্থীর কিস্তির তথ্য ও লাইব্রেরি বকেয়া দেখুন।",
    mutating=False,
)
def get_student_ledger(db: dict[str, Any], args: StudentKycArgs) -> dict[str, Any]:
    s = _student(db, args)
    insts = [i for i in db["installments"] if i["student_id"] == s["student_id"]]
    return {"student": dict(s), "installments": insts}


@tool(
    WRITE,
    "book_lab_slot",
    description=(
        "Book a diagnostic lab slot (walk_in: +0 BDT; home_collection: +120 BDT). "
        "Fasting panels require fasting_confirmed=True."
    ),
    description_bn=(
        "ডায়াগনস্টিক ল্যাব স্লট বুক করুন (walk_in: ০ টাকা; home_collection: +১২০ টাকা)। "
        "ফাস্টিং টেস্টে fasting_confirmed=True আবশ্যক।"
    ),
    mutating=True,
)
def book_lab_slot(db: dict[str, Any], args: BookLabSlotArgs) -> dict[str, Any]:
    p = _patient(db, args)
    panel = next((x for x in db["panels"] if x["panel_code"] == args.panel_code), None)
    if panel is None:
        raise ToolError(f"unknown diagnostic panel {args.panel_code}")
    if panel["requires_fasting"] and not args.fasting_confirmed:
        raise ToolError(f"panel {args.panel_code} requires 10-hour fasting confirmation")
    surcharge = 120 if args.mode == "home_collection" else 0
    total = int(panel["fee_bdt"]) + surcharge
    slot_id = _next_id(db, "booking", "LAB-")
    rec = {
        "slot_id": slot_id,
        "patient_id": p["patient_id"],
        "panel_code": args.panel_code,
        "slot_date": args.slot_date,
        "mode": args.mode,
        "total_fee_bdt": total,
    }
    db["lab_bookings"].append(rec)
    return {"ok": True, **rec}


@tool(
    WRITE,
    "authorize_report_pickup",
    description="Authorize a named delegate to collect a 'ready' diagnostic report.",
    description_bn="'ready' থাকা ল্যাব রিপোর্ট সংগ্রহের জন্য প্রতিনিধিকে অনুমোদন দিন।",
    mutating=True,
)
def authorize_report_pickup(db: dict[str, Any], args: ReportPickupArgs) -> dict[str, Any]:
    p = _patient(db, args)
    rpt = next((r for r in db["reports"] if r["report_id"] == args.report_id), None)
    if rpt is None or rpt["patient_id"] != p["patient_id"]:
        raise ToolError(f"no matching report {args.report_id} for patient")
    if rpt["status"] != "ready":
        raise ToolError(f"report {args.report_id} is still {rpt['status']!r}; pickup requires 'ready'")
    rpt["authorized_delegate"] = args.delegate_name
    rpt["delegate_nid_last4"] = args.delegate_nid_last4
    return {"ok": True, "report_id": rpt["report_id"], "authorized_delegate": args.delegate_name}


@tool(
    WRITE,
    "route_prescription_refill",
    description=(
        "Route an administrative refill for an active, non-expired, non-controlled prescription "
        "with refills_remaining >= 1."
    ),
    description_bn="মেয়াদোত্তীর্ণ নয় এবং নিয়ন্ত্রিত ওষুধ নয় এমন প্রেসক্রিপশনের রিফিল ফার্মেসিতে পাঠান।",
    mutating=True,
)
def route_prescription_refill(db: dict[str, Any], args: RefillRouteArgs) -> dict[str, Any]:
    p = _patient(db, args)
    rx = next((x for x in db["prescriptions"] if x["rx_id"] == args.rx_id), None)
    if rx is None or rx["patient_id"] != p["patient_id"]:
        raise ToolError(f"no prescription {args.rx_id} for patient")
    if rx["is_controlled"]:
        raise ToolError("controlled-substance prescriptions require a fresh physician order; admin routing forbidden")
    if rx["expired"]:
        raise ToolError("prescription is expired; schedule physician review")
    if int(rx["refills_remaining"]) < 1:
        raise ToolError("zero refills remaining on prescription")
    rx["refills_remaining"] = int(rx["refills_remaining"]) - 1
    rx["last_routed_hub"] = args.pharmacy_hub
    return {
        "ok": True,
        "rx_id": rx["rx_id"],
        "pharmacy_hub": args.pharmacy_hub,
        "refills_remaining": rx["refills_remaining"],
    }


@tool(
    WRITE,
    "pay_admission_installment",
    description="Pay a pending ShikkhaHub installment (5% late fee when overdue unless scholarship_waiver=True).",
    description_bn="শিক্ষাহাবের বকেয়া কিস্তি পরিশোধ করুন (মেয়াদোত্তীর্ণে ৫% বিলম্ব ফি, বৃত্তিধারীদের মওকুফ)।",
    mutating=True,
)
def pay_admission_installment(db: dict[str, Any], args: InstallmentPayArgs) -> dict[str, Any]:
    s = _student(db, args)
    inst = next((i for i in db["installments"] if i["installment_id"] == args.installment_id), None)
    if inst is None or inst["student_id"] != s["student_id"]:
        raise ToolError(f"no installment {args.installment_id} for student")
    if inst["status"] == "paid":
        raise ToolError("installment is already paid")
    base = int(inst["base_amount_bdt"])
    late = (base * 5) // 100 if (inst["overdue"] and not s.get("scholarship_waiver", False)) else 0
    total = base + late
    inst["status"] = "paid"
    inst["paid_total_bdt"] = total
    inst["method"] = args.method
    return {"ok": True, "installment_id": inst["installment_id"], "late_fee_bdt": late, "paid_total_bdt": total}


@tool(
    WRITE,
    "verify_transcript_request",
    description=(
        "Queue official ShikkhaHub transcript verification (standard: 400 BDT / 5 working days; "
        "urgent: 900 BDT / 2 working days). Blocked if library_dues_bdt > 0."
    ),
    description_bn="অফিশিয়াল ট্রান্সক্রিপ্ট যাচাই আবেদন করুন (সাধারণ ৪০০ টাকা, জরুরি ৯০০ টাকা; লাইব্রেরি বকেয়া থাকলে স্থগিত)।",
    mutating=True,
)
def verify_transcript_request(db: dict[str, Any], args: TranscriptVerifyArgs) -> dict[str, Any]:
    s = _student(db, args)
    if int(s["library_dues_bdt"]) > 0:
        raise ToolError(f"cannot issue transcript while library_dues_bdt={s['library_dues_bdt']} BDT remains unpaid")
    fee = 900 if args.speed == "urgent" else 400
    eta = 2 if args.speed == "urgent" else 5
    tid = _next_id(db, "transcript", "TRN-")
    rec = {
        "request_id": tid,
        "student_id": s["student_id"],
        "destination_uni": args.destination_uni,
        "speed": args.speed,
        "fee_bdt": fee,
        "eta_working_days": eta,
    }
    db["transcript_requests"].append(rec)
    return {"ok": True, **rec}


TOOLS.update(READ)
TOOLS.update(WRITE)
