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

__all__ = ["canonical_json", "db_hash", "verify_hash"]


def canonical_json(obj: Any) -> str:
    """Serialize ``obj`` to canonical JSON (sorted keys, no whitespace, UTF-8)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def db_hash(db: Any) -> str:
    """Return ``sha256:<hex>`` for a database state."""
    digest = hashlib.sha256(canonical_json(db).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def verify_hash(db: Any, expected: str) -> bool:
    """Check a database state against an expected ``sha256:...`` string."""
    if not isinstance(expected, str) or not expected.startswith("sha256:"):
        return False
    return db_hash(db) == expected
