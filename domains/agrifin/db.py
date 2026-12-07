"""Deterministic SQLite & JSON database schema for KrishiLoan (`domains/agrifin/`, `v21.0`).

Provides both:
- JSON-serializable state (`db.json`) consumed by `banglatau.domains.load_domain("agrifin")`
  and `banglatau.oracle.run_oracle("agrifin")`.
- Deterministic in-memory/file SQLite materialization (`materialize_sqlite`,
  `sqlite_state_hash`) across the 7 canonical KrishiLoan tables:
  `farmers`, `cooperatives`, `crop_loans`, `repayment_schedules`,
  `moratorium_applications`, `subsidy_vouchers`, and `audit_log`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from banglatau.hashing import canonical_json

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS farmers (
    farmer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    nid TEXT NOT NULL,
    krishi_card_id TEXT NOT NULL,
    district TEXT NOT NULL,
    zone TEXT NOT NULL,
    flood_zone INTEGER NOT NULL,
    cooperative_id TEXT NOT NULL,
    shapla_pay_wallet TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS cooperatives (
    cooperative_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    district TEXT NOT NULL,
    zone TEXT NOT NULL,
    group_savings_bdt INTEGER NOT NULL,
    active_members INTEGER NOT NULL,
    overdue_members INTEGER NOT NULL,
    joint_liability_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS crop_loans (
    loan_id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL,
    cooperative_id TEXT NOT NULL,
    crop_cycle TEXT NOT NULL,
    principal_bdt INTEGER NOT NULL,
    outstanding_bdt INTEGER NOT NULL,
    interest_rate_pct REAL NOT NULL,
    status TEXT NOT NULL,
    moratorium_cycles INTEGER NOT NULL DEFAULT 0,
    rebate_eligible INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS repayment_schedules (
    schedule_id TEXT PRIMARY KEY,
    loan_id TEXT NOT NULL,
    installment_no INTEGER NOT NULL,
    due_date TEXT NOT NULL,
    amount_bdt INTEGER NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS moratorium_applications (
    application_id TEXT PRIMARY KEY,
    loan_id TEXT NOT NULL,
    farmer_id TEXT NOT NULL,
    zone TEXT NOT NULL,
    circular_id TEXT NOT NULL,
    deferred_cycle TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subsidy_vouchers (
    voucher_id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL,
    crop_cycle TEXT NOT NULL,
    voucher_type TEXT NOT NULL,
    amount_bdt INTEGER NOT NULL,
    disbursement_channel TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id TEXT PRIMARY KEY,
    farmer_id TEXT NOT NULL,
    action TEXT NOT NULL,
    ref_id TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def materialize_sqlite(db: dict[str, Any], path: str | Path = ":memory:") -> sqlite3.Connection:
    """Materialize a KrishiLoan JSON database dictionary into a deterministic SQLite DB."""
    conn = sqlite3.connect(str(path))
    conn.executescript(SCHEMA_SQL)

    for f in db.get("farmers", []):
        conn.execute(
            "INSERT INTO farmers VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                f["farmer_id"],
                f["full_name"],
                f["phone"],
                f["nid"],
                f["krishi_card_id"],
                f["district"],
                f["zone"],
                1 if f.get("flood_zone") else 0,
                f["cooperative_id"],
                f["shapla_pay_wallet"],
                1 if f.get("verified") else 0,
            ),
        )

    for c in db.get("cooperatives", []):
        conn.execute(
            "INSERT INTO cooperatives VALUES (?,?,?,?,?,?,?,?)",
            (
                c["cooperative_id"],
                c["name"],
                c["district"],
                c["zone"],
                int(c["group_savings_bdt"]),
                int(c["active_members"]),
                int(c["overdue_members"]),
                c["joint_liability_status"],
            ),
        )

    for loan in db.get("crop_loans", []):
        conn.execute(
            "INSERT INTO crop_loans VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                loan["loan_id"],
                loan["farmer_id"],
                loan["cooperative_id"],
                loan["crop_cycle"],
                int(loan["principal_bdt"]),
                int(loan["outstanding_bdt"]),
                float(loan["interest_rate_pct"]),
                loan["status"],
                int(loan.get("moratorium_cycles", 0)),
                1 if loan.get("rebate_eligible", True) else 0,
            ),
        )

    for s in db.get("repayment_schedules", []):
        conn.execute(
            "INSERT INTO repayment_schedules VALUES (?,?,?,?,?,?)",
            (
                s["schedule_id"],
                s["loan_id"],
                int(s["installment_no"]),
                s["due_date"],
                int(s["amount_bdt"]),
                s["status"],
            ),
        )

    for m in db.get("moratorium_applications", []):
        conn.execute(
            "INSERT INTO moratorium_applications VALUES (?,?,?,?,?,?,?)",
            (
                m["application_id"],
                m["loan_id"],
                m["farmer_id"],
                m["zone"],
                m["circular_id"],
                m["deferred_cycle"],
                m["status"],
            ),
        )

    for v in db.get("subsidy_vouchers", []):
        conn.execute(
            "INSERT INTO subsidy_vouchers VALUES (?,?,?,?,?,?,?)",
            (
                v["voucher_id"],
                v["farmer_id"],
                v["crop_cycle"],
                v["voucher_type"],
                int(v["amount_bdt"]),
                v["disbursement_channel"],
                v["status"],
            ),
        )

    for a in db.get("audit_log", []):
        conn.execute(
            "INSERT INTO audit_log VALUES (?,?,?,?,?)",
            (
                a["audit_id"],
                a["farmer_id"],
                a["action"],
                a["ref_id"],
                a["detail"],
            ),
        )

    conn.commit()
    return conn


def sqlite_state_hash(conn: sqlite3.Connection) -> str:
    """Compute a canonical SHA-256 digest of all 7 SQLite tables in deterministic row order."""
    tables = (
        "farmers",
        "cooperatives",
        "crop_loans",
        "repayment_schedules",
        "moratorium_applications",
        "subsidy_vouchers",
        "audit_log",
    )
    dump: dict[str, list[list[Any]]] = {}
    for tbl in tables:
        cur = conn.execute(f"SELECT * FROM {tbl} ORDER BY 1")
        dump[tbl] = [list(row) for row in cur.fetchall()]
    digest = hashlib.sha256(canonical_json(dump).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def load_seed_db(seed_path: Path | None = None) -> dict[str, Any]:
    path = seed_path or (Path(__file__).resolve().parent / "db.json")
    return dict(json.loads(path.read_text(encoding="utf-8")))
