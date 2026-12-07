"""Sealed provenance manifests for BanglaTau runs."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from banglatau.trajectory import validate_trajectory_v1


class ProvenanceManifest:
    """Typed provenance manifest capturing run metadata.

    Traces back to Phase 1A's TrajectoryV1 contract and sealed results/ provenance files.
    """

    def __init__(
        self,
        run_id: str,
        created_at_utc: str,
        git_commit: str,
        git_dirty: bool,
        docker_image_digest: str | None,
        python_version: str,
        uv_lock_sha256: str,
        sqlite_schema_sha256: str,
        sql_views_sha256: str,
        artifacts: dict[str, str],
    ):
        self.schema_version = "banglatau.provenance/v1"
        self.run_id = run_id
        self.created_at_utc = created_at_utc
        self.git_commit = git_commit
        self.git_dirty = git_dirty
        self.docker_image_digest = docker_image_digest
        self.python_version = python_version
        self.accel_backend = "python"
        self.uv_lock_sha256 = uv_lock_sha256
        self.sqlite_schema_sha256 = sqlite_schema_sha256
        self.sql_views_sha256 = sql_views_sha256
        self.artifacts = artifacts

    def model_dump(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "created_at_utc": self.created_at_utc,
            "git_commit": self.git_commit,
            "git_dirty": self.git_dirty,
            "docker_image_digest": self.docker_image_digest,
            "python_version": self.python_version,
            "accel_backend": self.accel_backend,
            "uv_lock_sha256": self.uv_lock_sha256,
            "sqlite_schema_sha256": self.sqlite_schema_sha256,
            "sql_views_sha256": self.sql_views_sha256,
            "artifacts": self.artifacts,
        }


def compute_sha256(filepath: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def write_provenance(run_dir: Path, run_id: str) -> Path:
    """Write provenance.json into the run directory.

    Collects: git commit, uv.lock SHA-256, sql/schemas/*.sql SHA-256 digests,
    sql/views/*.sql SHA-256 digests, and every .jsonl trajectory file's hash.
    """
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    # Git commit
    git_result = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True
    )
    git_commit = git_result.stdout.strip()
    git_dirty_result = subprocess.run(
        ["git", "diff-index", "--quiet", "HEAD", "--", "2>/dev/null"],
        capture_output=True,
    )
    git_dirty = git_dirty_result.returncode != 0

    # Docker image digest (if available)
    docker_image_digest = os.environ.get("BANGLATAU_IMAGE_DIGEST", None)

    # Python version
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    # UV lock SHA-256
    uv_lock_path = Path("uv.lock")
    uv_lock_sha256 = compute_sha256(uv_lock_path) if uv_lock_path.exists() else "missing"

    # SQL schemas SHA-256
    schemas_dir = Path("sql/schemas")
    sqlite_schema_sha256 = "_".join(
        sorted(
            [compute_sha256(f) for f in schemas_dir.glob("*.sql")]
            if schemas_dir.exists()
            else []
        )
    ) or "no_schemas"

    # SQL views SHA-256
    views_dir = Path("sql/views")
    sql_views_sha256 = "_".join(
        sorted(
            [compute_sha256(f) for f in views_dir.glob("*.sql")]
            if views_dir.exists()
            else []
        )
    ) or "no_views"

    # Trajectory JSONL artifacts
    artifacts: dict[str, str] = {}
    results_dir = Path("results")
    if results_dir.exists():
        for jsonl_file in results_dir.rglob("*.jsonl"):
            rel = jsonl_file.relative_to("results")
            artifacts[str(rel)] = compute_sha256(jsonl_file)

    # Validate all trajectory files
    valid_trajectories = 0
    total_trajectories = 0
    if results_dir.exists():
        for jsonl_path in results_dir.rglob("*.jsonl"):
            with jsonl_path.open(encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    total_trajectories += 1
                    try:
                        validate_trajectory_v1(line)
                        valid_trajectories += 1
                    except Exception:
                        pass

    manifest = ProvenanceManifest(
        run_id=run_id,
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        git_commit=git_commit,
        git_dirty=git_dirty,
        docker_image_digest=docker_image_digest,
        python_version=python_version,
        uv_lock_sha256=uv_lock_sha256,
        sqlite_schema_sha256=sqlite_schema_sha256,
        sql_views_sha256=sql_views_sha256,
        artifacts=artifacts,
    )

    out_path = run_dir / "provenance.json"
    out_path.write_text(json.dumps(manifest.model_dump(), indent=2, sort_keys=True))
    return out_path


def verify_provenance(run_dir: Path) -> dict[str, object]:
    """Verify a provenance.json file.

    Returns a dict with:
    - valid: bool
    - errors: list of str
    - warnings: list of str
    - valid_trajectories: int
    - total_trajectories: int
    """
    run_dir = Path(run_dir)
    provenance_path = run_dir / "provenance.json"

    if not provenance_path.exists():
        return {
            "valid": False,
            "errors": ["provenance.json not found"],
            "warnings": [],
            "valid_trajectories": 0,
            "total_trajectories": 0,
        }

    try:
        data = json.loads(provenance_path.read_text())
    except json.JSONDecodeError as e:
        return {
            "valid": False,
            "errors": [f"invalid JSON: {e}"],
            "warnings": [],
            "valid_trajectories": 0,
            "total_trajectories": 0,
        }

    errors: list[str] = []
    warnings: list[str] = []

    # Check required fields
    required = [
        "schema_version", "run_id", "created_at_utc", "git_commit",
        "uv_lock_sha256", "sqlite_schema_sha256", "sql_views_sha256", "artifacts"
    ]
    for field in required:
        if field not in data:
            errors.append(f"missing field: {field}")

    # Verify git commit matches
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True
    )
    actual_commit = result.stdout.strip()
    if data.get("git_commit") != actual_commit:
        errors.append(f"git_commit mismatch: expected {actual_commit}, got {data.get('git_commit')}")

    # Verify uv.lock SHA-256
    uv_lock_path = Path("uv.lock")
    if uv_lock_path.exists():
        actual_lock_hash = hashlib.sha256(uv_lock_path.read_bytes()).hexdigest()
        if data.get("uv_lock_sha256") != actual_lock_hash:
            errors.append("uv_lock_sha256 mismatch")

    # Verify trajectory files exist and are valid
    data.get("artifacts", {})
    valid_trajectories = 0
    total_trajectories = 0
    for jsonl_path in Path("results").rglob("*.jsonl") if Path("results").exists() else []:
        with jsonl_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                total_trajectories += 1
                try:
                    validate_trajectory_v1(line)
                    valid_trajectories += 1
                except Exception:
                    errors.append(f"invalid trajectory in {jsonl_path.name}")

    if total_trajectories > 0 and valid_trajectories / total_trajectories < 1.0:
        warnings.append(
            f"{total_trajectories - valid_trajectories}/{total_trajectories} "
            "trajectories failed schema validation"
        )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "valid_trajectories": valid_trajectories,
        "total_trajectories": total_trajectories,
    }
