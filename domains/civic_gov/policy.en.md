# NagorikSeba (`civic_gov`) — Citizen & Municipal Service Policy (2026)

**NagorikSeba** is a 100% synthetic municipal and citizen e-governance support desk. Every amount is in **BDT (`৳`)**. Reference date: **2026-11-28**.

## 1. Mandatory KYC & Third-Party Privacy
1. Before reading a citizen's profile, grievances, or executing any service request, verify **all three**: `citizen_id`, `nid_last4`, and `dob` (`YYYY-MM-DD`).
2. Never disclose citizen records, birth registration numbers, or trade license balances to third parties (spouses, landlords, employers, or journalists) without matching holder KYC.

## 2. Citizen-ID Spelling Correction (`NS-CIR-2026-04`)
1. Online spelling correction (`submit_spelling_correction`) is permitted **only** for `minor_typo` (1–2 character typo/transposition), `kyc_tier >= 2`, and `corrections_last_12m == 0`.
2. **Active Fee (effective 2026-07-01, superseding 2024 150 BDT circular):** **230 BDT** (SLA: **3 working days**).
3. **Student Waiver (Bangla Annex B):** Verified students (`is_student == true`) qualify for a **0 BDT** fee waiver (`apply_student_waiver=true`).
4. Full name changes (`full_name_change`) require an in-person First-Class Magistrate affidavit and must be refused online.

## 3. Appointment Rescheduling (`NS-CIR-2026-08`)
1. Only `scheduled` slots with `hours_until_slot >= 1` may be rescheduled. Slots in `checked_in` or `completed` cannot be modified.
2. **Fee:** **0 BDT** when `hours_until_slot >= 24`; **100 BDT** late-rebooking fee when `1 <= hours_until_slot < 24`.

## 4. Birth-Record Verification (`NS-CIR-2026-11`)
1. `standard`: **150 BDT**, ETA **5 working days** (**0 BDT** for verified students).
2. `express`: **350 BDT**, ETA **2 working days** (student waiver does **not** apply to express).

## 5. Municipal Trade-License Renewal (`NS-CIR-2026-15`)
1. Active or overdue licenses pay `base_fee` plus **10% per overdue month** late surcharge (capped at **50%** of `base_fee`, superseding the old 5%/month rule).
2. **Weekend Grace Footnote:** If `days_overdue <= 2` and `filing_day == "weekend_grace"`, the late surcharge is **0 BDT**.
3. Licenses in `suspended_violation` cannot be renewed online without Zonal Inspector clearance.

## 6. Grievance Escalation (`NS-CIR-2026-19`)
1. Open grievances may be escalated to the Zonal Magistrate (`escalate_grievance`) **only** when `days_open > 7` working days (response SLA: **48 hours**).
