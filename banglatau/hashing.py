"""Canonical JSON and database-state hashing.

The benchmark's ground truth is the *final database state*: an episode succeeds
only when the database the agent leaves behind hashes to the task's
``final_db_hash``.  The hash is ``sha256`` over a canonical JSON encoding:
UTF-8, sorted keys, no insignificant whitespace, so that key insertion order
and float formatting can never change the answer.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any

__all__ = [
    "canonical_csv_text",
    "canonical_file_hash",
    "canonical_json",
    "db_hash",
    "joint_state_hash",
    "os_state_hash",
    "verify_hash",
]


def canonical_json(obj: Any) -> str:
    """Serialize ``obj`` to canonical JSON (sorted keys, no whitespace, UTF-8)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def canonical_csv_text(raw: str) -> str:
    """Normalize CSV text: NFC Bangla, CRLF->LF, trimmed cells, sorted data rows."""
    text = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not text:
        return ""
    reader = csv.reader(io.StringIO(text))
    rows = [[unicodedata.normalize("NFC", cell.strip()) for cell in row] for row in reader if row]
    if not rows:
        return ""
    header, body = rows[0], sorted(rows[1:])
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(body)
    return buf.getvalue().strip()


def canonical_file_hash(path: Path) -> str:
    """Return ``sha256:<hex>`` for a file using format-aware canonicalization."""
    suffix = path.suffix.lower()
    if suffix == ".json":
        obj = json.loads(unicodedata.normalize("NFC", path.read_text(encoding="utf-8")))
        payload = canonical_json(obj).encode("utf-8")
    elif suffix == ".csv":
        payload = canonical_csv_text(path.read_text(encoding="utf-8")).encode("utf-8")
    elif suffix in {".sqlite", ".sqlite3", ".db"}:
        conn = sqlite3.connect(str(path))
        try:
            tables = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                ).fetchall()
            ]
            dump: dict[str, list[list[Any]]] = {}
            for tbl in tables:
                rows = conn.execute(f'SELECT * FROM "{tbl}"').fetchall()
                dump[tbl] = [list(r) for r in rows]
        finally:
            conn.close()
        payload = canonical_json(dump).encode("utf-8")
    elif suffix in {".txt", ".md", ".log", ".jsonl"}:
        text = unicodedata.normalize(
            "NFC", path.read_text(encoding="utf-8").replace("\r\n", "\n")
        ).strip()
        payload = text.encode("utf-8")
    else:
        payload = path.read_bytes()
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def os_state_hash(
    backend_db: Any,
    output_files: dict[str, Path] | None = None,
    user_device_state: dict[str, Any] | None = None,
) -> str:
    """Hash ``(backend_db, output_files, user_device_state)`` for v11.0+ OS workflows."""
    file_hashes = {
        rel: canonical_file_hash(p) for rel, p in sorted((output_files or {}).items()) if p.is_file()
    }
    if not file_hashes:
        return joint_state_hash(backend_db, user_device_state)
    payload: dict[str, Any] = {"backend_db": backend_db, "output_files": file_hashes}
    if user_device_state:
        payload["user_device_state"] = user_device_state
    return db_hash(payload)


def db_hash(db: Any) -> str:
    """Return ``sha256:<hex>`` for a database state."""
    digest = hashlib.sha256(canonical_json(db).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def joint_state_hash(backend_db: Any, user_device_state: dict[str, Any] | None = None) -> str:
    """Hash ``(backend_db, user_device_state)`` for dual-control tasks.

    100% backward-compatible with v1/v2 single-control tasks: when
    ``user_device_state`` is ``None`` or empty, returns ``db_hash(backend_db)``.
    """
    if not user_device_state:
        return db_hash(backend_db)
    return db_hash({"backend_db": backend_db, "user_device_state": user_device_state})


def verify_hash(db: Any, expected: str) -> bool:
    """Check a database state against an expected ``sha256:...`` string."""
    if not isinstance(expected, str) or not expected.startswith("sha256:"):
        return False
    return db_hash(db) == expected
