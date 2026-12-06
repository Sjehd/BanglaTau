"""Merkle-Tree Trajectory Proofs & Compliance Exporter (`banglatau/merkle.py`, `v15.0`).

Upgrades SHA-256 trajectory signing to step-level Merkle trees over
``(turn_index, tool_name, redacted_args_hash, db_state_hash)`` so third-party
auditors can verify selective step inclusion proofs without exposing raw PII.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from banglatau.hashing import canonical_json

__all__ = [
    "MerkleProofNode",
    "MerkleStepRecord",
    "MerkleTrajectoryBundle",
    "build_merkle_bundle",
    "export_compliance_bundle",
    "redact_pii",
    "step_leaf_hash",
    "verify_merkle_proof",
]

_PHONE_RE = re.compile(r"\b01\d{9}\b")
_NID_RE = re.compile(r"\bNID-\d{6,17}\b")


def redact_pii(obj: Any) -> Any:
    """Recursively redact phone numbers, NIDs, and sensitive credential fields."""
    if isinstance(obj, str):
        masked = _PHONE_RE.sub("01***REDACTED***", obj)
        return _NID_RE.sub("NID-***REDACTED***", masked)
    if isinstance(obj, list):
        return [redact_pii(item) for item in obj]
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in {"pin", "otp", "nid", "nid_last4", "dob", "password", "secret"}:
                out[str(k)] = "***REDACTED***"
            else:
                out[str(k)] = redact_pii(v)
        return out
    return obj


def _sha256_hex(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _hash_pair(left: str, right: str) -> str:
    return f"sha256:{_sha256_hex(left + '|' + right)}"


def step_leaf_hash(
    turn_index: int,
    tool_name: str,
    args: Any,
    db_state_hash: str,
) -> tuple[str, str]:
    """Return ``(leaf_hash, redacted_args_hash)`` for one trajectory step."""
    redacted_args_hash = f"sha256:{_sha256_hex(canonical_json(redact_pii(args)))}"
    payload = canonical_json(
        {
            "turn_index": int(turn_index),
            "tool_name": str(tool_name),
            "redacted_args_hash": redacted_args_hash,
            "db_state_hash": str(db_state_hash),
        }
    )
    return f"sha256:{_sha256_hex(payload)}", redacted_args_hash


@dataclass(frozen=True)
class MerkleProofNode:
    sibling_hash: str
    position: str  # "left" or "right"


@dataclass(frozen=True)
class MerkleStepRecord:
    turn_index: int
    tool_name: str
    redacted_args_hash: str
    db_state_hash: str
    leaf_hash: str
    proof: tuple[MerkleProofNode, ...]


@dataclass(frozen=True)
class MerkleTrajectoryBundle:
    run_id: str
    merkle_root: str
    steps: tuple[MerkleStepRecord, ...]


def build_merkle_bundle(run_id: str, steps: list[dict[str, Any]]) -> MerkleTrajectoryBundle:
    """Construct a binary SHA-256 Merkle tree over trajectory steps."""
    if not steps:
        empty_root = f"sha256:{_sha256_hex('empty:' + run_id)}"
        return MerkleTrajectoryBundle(run_id=run_id, merkle_root=empty_root, steps=())

    leaf_hashes: list[str] = []
    redacted_hashes: list[str] = []
    for idx, st in enumerate(steps):
        turn = int(st.get("turn_index", idx))
        tool = str(st.get("tool_name") or st.get("tool") or "")
        args = st.get("args") or {}
        dhash = str(st.get("db_state_hash") or "")
        lh, rah = step_leaf_hash(turn, tool, args, dhash)
        leaf_hashes.append(lh)
        redacted_hashes.append(rah)

    levels: list[list[str]] = [list(leaf_hashes)]
    cur = list(leaf_hashes)
    while len(cur) > 1:
        if len(cur) % 2 == 1:
            cur.append(cur[-1])
        nxt = [_hash_pair(cur[i], cur[i + 1]) for i in range(0, len(cur), 2)]
        levels.append(nxt)
        cur = nxt
    root = cur[0]

    records: list[MerkleStepRecord] = []
    for i, st in enumerate(steps):
        proof: list[MerkleProofNode] = []
        idx = i
        for lvl in levels[:-1]:
            padded = list(lvl)
            if len(padded) % 2 == 1:
                padded.append(padded[-1])
            if idx % 2 == 0:
                proof.append(MerkleProofNode(sibling_hash=padded[idx + 1], position="right"))
            else:
                proof.append(MerkleProofNode(sibling_hash=padded[idx - 1], position="left"))
            idx //= 2
        records.append(
            MerkleStepRecord(
                turn_index=int(st.get("turn_index", i)),
                tool_name=str(st.get("tool_name") or st.get("tool") or ""),
                redacted_args_hash=redacted_hashes[i],
                db_state_hash=str(st.get("db_state_hash") or ""),
                leaf_hash=leaf_hashes[i],
                proof=tuple(proof),
            )
        )
    return MerkleTrajectoryBundle(run_id=run_id, merkle_root=root, steps=tuple(records))


def verify_merkle_proof(
    leaf_hash: str,
    proof: tuple[MerkleProofNode, ...] | list[MerkleProofNode],
    merkle_root: str,
) -> bool:
    """Verify a selective step inclusion proof against ``merkle_root``."""
    cur = leaf_hash
    for node in proof:
        if node.position == "right":
            cur = _hash_pair(cur, node.sibling_hash)
        elif node.position == "left":
            cur = _hash_pair(node.sibling_hash, cur)
        else:
            return False
    return cur == merkle_root


def export_compliance_bundle(run_id: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
    """Export a zero-PII compliance audit bundle with Merkle root and step proofs."""
    bundle = build_merkle_bundle(run_id, steps)
    return {
        "schema": "banglatau-merkle-v15",
        "run_id": bundle.run_id,
        "merkle_root": bundle.merkle_root,
        "step_count": len(bundle.steps),
        "steps": [
            {
                "turn_index": s.turn_index,
                "tool_name": s.tool_name,
                "redacted_args_hash": s.redacted_args_hash,
                "db_state_hash": s.db_state_hash,
                "leaf_hash": s.leaf_hash,
                "proof": [{"sibling_hash": p.sibling_hash, "position": p.position} for p in s.proof],
            }
            for s in bundle.steps
        ],
    }
