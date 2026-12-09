"""Cryptographic Tamper-Evident Submission Bundles (`banglatau/attest.py`, `v10.0`).

Exports and verifies reproducible evaluation archives (`bundle.tar.gz` + `attestation.json`)
recording SHA-256 digests of:
* `taskset_manifest_sha256` (verified against repository `eval/<ver>/manifest.json`)
* `git_commit_sha` & `package_version`
* `agent_model` + `ollama_digest` (if local) + `simulator_model`
* `results_files` (each raw trajectory JSON SHA-256)
* `quarantine_summary` (non-model fault count & rate)
* `bundle_root_sha256` (canonical Merkle/manifest digest over all attested fields)

Assigns official submission badges:
* `"Verified (Reproduced)"`: Valid cryptographic attestation + verified manifest hash + `reproduced_in_ci=True`
* `"Attested (Community)"`: Valid cryptographic attestation + verified manifest hash + non-mock models
* `"Unverified"`: Tampered digest, unknown/mismatched manifest hash, or mock agent/simulator
"""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from banglatau import __version__
from banglatau.hashing import canonical_json
from banglatau.runner import is_mock_agent, is_mock_simulator
from banglatau.tasksets import _manifest_path, sha256_file

__all__ = [
    "AttestationVerification",
    "BadgeTier",
    "export_attestation_bundle",
    "verify_attestation_bundle",
]

BadgeTier = Literal["Verified (Reproduced)", "Attested (Community)", "Unverified"]


def _bytes_sha256(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


@dataclass(frozen=True)
class AttestationVerification:
    ok: bool
    badge: BadgeTier
    bundle_root_sha256: str
    errors: list[str]

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "badge": self.badge,
            "bundle_root_sha256": self.bundle_root_sha256,
            "errors": list(self.errors),
        }


def export_attestation_bundle(
    result_paths: list[Path],
    out_dir: Path,
    *,
    reproduced_in_ci: bool = False,
) -> tuple[Path, Path]:
    """Create deterministic `bundle.tar.gz` and `attestation.json` in ``out_dir``."""
    if not result_paths:
        raise ValueError("at least one result JSON file is required to export an attestation bundle")
    out_dir.mkdir(parents=True, exist_ok=True)

    file_digests: dict[str, str] = {}
    models_seen: set[str] = set()
    sims_seen: set[str] = set()
    ollama_digests: set[str] = set()
    commits_seen: set[str] = set()
    taskset_versions: set[str] = set()
    quarantine_events = 0
    total_episodes = 0

    raw_blobs: list[tuple[str, bytes]] = []
    for rpath in sorted(result_paths, key=lambda p: p.name):
        raw = rpath.read_bytes()
        obj = json.loads(raw.decode("utf-8"))
        arc_name = f"results/{rpath.name}"
        file_digests[arc_name] = _bytes_sha256(raw)
        raw_blobs.append((arc_name, raw))

        models_seen.add(str(obj.get("agent_model") or obj.get("model") or "unknown"))
        sims_seen.add(str(obj.get("user_model") or obj.get("simulator_model") or "unknown"))
        digest = obj.get("agent_model_digest") or obj.get("ollama_digest")
        if digest:
            ollama_digests.add(str(digest))
        if obj.get("git_commit_sha"):
            commits_seen.add(str(obj["git_commit_sha"]))
        tver = str(obj.get("taskset_version") or "v1.0")
        taskset_versions.add(tver)

        summary = obj.get("summary") or {}
        quarantine_events += int(summary.get("quarantined_episodes", 0) or 0)
        total_episodes += int(summary.get("total_episodes", len(obj.get("tasks") or {})) or 0)

    manifest_hashes: dict[str, str] = {}
    for ver in sorted(taskset_versions):
        mpath = _manifest_path(ver)
        if mpath.exists():
            manifest_hashes[ver] = sha256_file(mpath)

    core_claim: dict[str, Any] = {
        "schema": "banglatau-attestation/v1",
        "package_version": __version__,
        "git_commit_shas": sorted(commits_seen),
        "agent_models": sorted(models_seen),
        "simulator_models": sorted(sims_seen),
        "ollama_digests": sorted(ollama_digests),
        "taskset_manifest_hashes": manifest_hashes,
        "result_file_hashes": file_digests,
        "quarantine_summary": {
            "quarantined_episodes": quarantine_events,
            "total_episodes": total_episodes,
        },
        "reproduced_in_ci": bool(reproduced_in_ci),
    }
    root_digest = _bytes_sha256(canonical_json(core_claim).encode("utf-8"))
    attestation = {
        **core_claim,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_root_sha256": root_digest,
    }
    att_bytes = (json.dumps(attestation, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    att_path = out_dir / "attestation.json"
    att_path.write_bytes(att_bytes)

    bundle_path = out_dir / "bundle.tar.gz"
    with tarfile.open(bundle_path, "w:gz") as tf:
        att_info = tarfile.TarInfo("attestation.json")
        att_info.size = len(att_bytes)
        att_info.mtime = 0
        tf.addfile(att_info, io.BytesIO(att_bytes))
        for arc_name, blob in raw_blobs:
            tinfo = tarfile.TarInfo(arc_name)
            tinfo.size = len(blob)
            tinfo.mtime = 0
            tf.addfile(tinfo, io.BytesIO(blob))

    return bundle_path, att_path


def verify_attestation_bundle(
    bundle_path: Path,
    *,
    reproduced_verified: bool = False,
) -> AttestationVerification:
    """Verify every digest inside `bundle.tar.gz` and assign an official badge."""
    errors: list[str] = []
    if not bundle_path.is_file():
        return AttestationVerification(False, "Unverified", "", [f"missing bundle: {bundle_path}"])

    try:
        with tarfile.open(bundle_path, "r:gz") as tf:
            members = {m.name: tf.extractfile(m).read() for m in tf.getmembers() if m.isfile() and tf.extractfile(m) is not None}  # type: ignore[union-attr]
    except Exception as exc:
        return AttestationVerification(False, "Unverified", "", [f"corrupt tar.gz archive: {exc}"])

    if "attestation.json" not in members:
        return AttestationVerification(False, "Unverified", "", ["bundle missing attestation.json"])

    try:
        att = json.loads(members["attestation.json"].decode("utf-8"))
    except Exception as exc:
        return AttestationVerification(False, "Unverified", "", [f"invalid attestation.json: {exc}"])

    # 1. Recompute canonical root digest
    core_keys = (
        "schema",
        "package_version",
        "git_commit_shas",
        "agent_models",
        "simulator_models",
        "ollama_digests",
        "taskset_manifest_hashes",
        "result_file_hashes",
        "quarantine_summary",
        "reproduced_in_ci",
    )
    core_claim = {k: att.get(k) for k in core_keys}
    expected_root = str(att.get("bundle_root_sha256", ""))
    actual_root = _bytes_sha256(canonical_json(core_claim).encode("utf-8"))
    if actual_root != expected_root:
        errors.append(f"bundle_root_sha256 mismatch: expected {expected_root}, got {actual_root}")

    # 2. Verify every result file SHA-256 inside archive
    r_hashes: dict[str, str] = dict(att.get("result_file_hashes") or {})
    if not r_hashes:
        errors.append("no result_file_hashes declared in attestation")
    for arc_name, exp_sha in sorted(r_hashes.items()):
        if arc_name not in members:
            errors.append(f"missing archived result file {arc_name}")
            continue
        got_sha = _bytes_sha256(members[arc_name])
        if got_sha != exp_sha:
            errors.append(f"tampered result file {arc_name}: expected {exp_sha}, got {got_sha}")

    # 3. Verify taskset manifest SHA-256 against repository manifests
    m_hashes: dict[str, str] = dict(att.get("taskset_manifest_hashes") or {})
    if not m_hashes:
        errors.append("no taskset_manifest_hashes in attestation")
    for ver, exp_msha in sorted(m_hashes.items()):
        mpath = _manifest_path(ver)
        if not mpath.exists():
            errors.append(f"unknown taskset version {ver!r}")
            continue
        if sha256_file(mpath) != exp_msha:
            errors.append(f"manifest hash mismatch for {ver}: bundle used non-canonical manifest")

    # 4. Reject mock agents / mock simulators from verified badges
    has_mock = any(is_mock_agent(str(m)) for m in (att.get("agent_models") or [])) or any(
        is_mock_simulator(str(s)) for s in (att.get("simulator_models") or [])
    )
    if has_mock:
        errors.append("mock agent or simulator runs are ineligible for verified leaderboard badges")

    if errors:
        return AttestationVerification(False, "Unverified", actual_root, errors)

    is_repro = bool(reproduced_verified or att.get("reproduced_in_ci"))
    badge: BadgeTier = "Verified (Reproduced)" if is_repro else "Attested (Community)"
    return AttestationVerification(True, badge, actual_root, [])
