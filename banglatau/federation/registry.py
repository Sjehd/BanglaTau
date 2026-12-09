"""Federated Benchmark Registry & Attestation Verifier (`banglatau/federation/`, `v20.0+`).

Implements the ``BanglaTau-2000`` Federated Living Standard governance layer:
- ``FederatedNodeEntry``: cryptographically signed contributor / institution testbed
  declaration publishing Merkle-attested holdout metadata alongside public splits.
- ``FederationManifest``: registry manifest with deterministic SHA-256 digest and
  HMAC/Merkle signature verification.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from banglatau.hashing import canonical_json
from banglatau.tasksets import verify_taskset

__all__ = [
    "FederatedNodeEntry",
    "FederationVerdict",
    "build_federation_manifest",
    "sign_federated_node",
    "verify_federation_file",
    "verify_federation_manifest",
]

_DEFAULT_FEDERATION_KEY = "banglatau-v20-federation-anchor"
_SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass(frozen=True)
class FederatedNodeEntry:
    node_id: str
    organization: str
    public_split_version: str
    private_holdout_tasks: int
    merkle_root: str
    rotating_window: str
    signature: str = ""

    def unsigned_payload(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "organization": self.organization,
            "public_split_version": self.public_split_version,
            "private_holdout_tasks": int(self.private_holdout_tasks),
            "merkle_root": self.merkle_root,
            "rotating_window": self.rotating_window,
        }

    def as_dict(self) -> dict[str, Any]:
        d = self.unsigned_payload()
        d["signature"] = self.signature
        return d


def sign_federated_node(
    node: FederatedNodeEntry,
    signing_key: str = _DEFAULT_FEDERATION_KEY,
) -> FederatedNodeEntry:
    """Sign a ``FederatedNodeEntry`` with HMAC-SHA256."""
    msg = canonical_json(node.unsigned_payload()).encode("utf-8")
    sig = hmac.new(signing_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return FederatedNodeEntry(
        node_id=node.node_id,
        organization=node.organization,
        public_split_version=node.public_split_version,
        private_holdout_tasks=node.private_holdout_tasks,
        merkle_root=node.merkle_root,
        rotating_window=node.rotating_window,
        signature=f"hmac-sha256:{sig}",
    )


def build_federation_manifest(
    *,
    banglatau_version: str,
    canonical_public_tasks: int,
    nodes: list[FederatedNodeEntry],
) -> dict[str, Any]:
    """Construct a deterministic ``federation_manifest.json`` dictionary."""
    node_dicts = [n.as_dict() for n in nodes]
    core = {
        "schema": "banglatau-federation-v20",
        "banglatau_version": banglatau_version,
        "canonical_public_tasks": int(canonical_public_tasks),
        "nodes": node_dicts,
    }
    digest = hashlib.sha256(canonical_json(core).encode("utf-8")).hexdigest()
    return {**core, "registry_digest": f"sha256:{digest}"}


@dataclass(frozen=True)
class FederationVerdict:
    ok: bool
    node_count: int
    canonical_public_tasks: int
    errors: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "node_count": self.node_count,
            "canonical_public_tasks": self.canonical_public_tasks,
            "errors": list(self.errors),
        }


def verify_federation_manifest(
    manifest: dict[str, Any],
    *,
    signing_key: str = _DEFAULT_FEDERATION_KEY,
    verify_public_splits: bool = True,
) -> FederationVerdict:
    """Verify schema, registry digest, Merkle roots, node signatures, and public splits."""
    errors: list[str] = []
    if manifest.get("schema") != "banglatau-federation-v20":
        errors.append(f"unexpected schema: {manifest.get('schema')!r}")

    pub_tasks = int(manifest.get("canonical_public_tasks") or 0)
    if pub_tasks < 2000:
        errors.append(f"canonical_public_tasks={pub_tasks} (< 2000)")

    raw_nodes = manifest.get("nodes") or []
    seen_ids: set[str] = set()
    for raw in raw_nodes:
        node = FederatedNodeEntry(
            node_id=str(raw.get("node_id", "")),
            organization=str(raw.get("organization", "")),
            public_split_version=str(raw.get("public_split_version", "")),
            private_holdout_tasks=int(raw.get("private_holdout_tasks", 0)),
            merkle_root=str(raw.get("merkle_root", "")),
            rotating_window=str(raw.get("rotating_window", "")),
            signature=str(raw.get("signature", "")),
        )
        if node.node_id in seen_ids:
            errors.append(f"duplicate node_id: {node.node_id}")
        seen_ids.add(node.node_id)

        if not _SHA256_RE.match(node.merkle_root):
            errors.append(f"node {node.node_id}: invalid merkle_root {node.merkle_root!r}")

        expected_sig = sign_federated_node(node, signing_key=signing_key).signature
        if not node.signature or not hmac.compare_digest(node.signature, expected_sig):
            errors.append(f"node {node.node_id}: invalid HMAC signature")

        if verify_public_splits and node.public_split_version:
            split_res = verify_taskset(node.public_split_version)
            if not split_res.get("ok"):
                errors.append(
                    f"node {node.node_id}: public split {node.public_split_version} failed verify_taskset"
                )

    core = {
        "schema": manifest.get("schema"),
        "banglatau_version": manifest.get("banglatau_version"),
        "canonical_public_tasks": manifest.get("canonical_public_tasks"),
        "nodes": raw_nodes,
    }
    expected_digest = "sha256:" + hashlib.sha256(canonical_json(core).encode("utf-8")).hexdigest()
    if manifest.get("registry_digest") != expected_digest:
        errors.append(
            f"registry_digest mismatch: expected {expected_digest}, got {manifest.get('registry_digest')!r}"
        )

    return FederationVerdict(
        ok=(len(errors) == 0),
        node_count=len(raw_nodes),
        canonical_public_tasks=pub_tasks,
        errors=tuple(errors),
    )


def verify_federation_file(
    path: str | Path,
    *,
    signing_key: str = _DEFAULT_FEDERATION_KEY,
    verify_public_splits: bool = True,
) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return verify_federation_manifest(
        data,
        signing_key=signing_key,
        verify_public_splits=verify_public_splits,
    ).as_dict()
