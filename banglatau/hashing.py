"""Canonical JSON and database-state hashing.

The benchmark's ground truth is the *final database state*: an episode succeeds
only when the database the agent leaves behind hashes to the task's
``final_db_hash``.  The hash is ``sha256`` over a canonical JSON encoding:
UTF-8, sorted keys, no insignificant whitespace, so that key insertion order
and float formatting can never change the answer.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

__all__ = ["canonical_json", "db_hash", "joint_state_hash", "verify_hash"]


def canonical_json(obj: Any) -> str:
    """Serialize ``obj`` to canonical JSON (sorted keys, no whitespace, UTF-8)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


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
