"""Optional Observatory DB publisher (Supabase/Postgres RPC) with local dry-run fallback.

This module is intentionally optional: the benchmark core remains fully offline.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from banglatau.provenance import verify_provenance
from banglatau.trajectory import validate_trajectory_v1


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def _load_run_episodes(run_dir: Path) -> list[dict[str, Any]]:
    episodes: list[dict[str, Any]] = []
    for jsonl_path in sorted(run_dir.glob("*.jsonl")):
        with jsonl_path.open(encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, start=1):
                raw = line.strip()
                if not raw:
                    continue
                try:
                    rec = validate_trajectory_v1(raw)
                except ValueError as exc:
                    raise ValueError(f"Invalid TrajectoryV1 in {jsonl_path}:{line_no}: {exc}") from exc

                judge_verdicts = rec.get("judge_verdicts") or []
                failure_category = None
                if isinstance(judge_verdicts, list) and judge_verdicts:
                    failure_category = str(judge_verdicts[0])

                episodes.append(
                    {
                        "domain": rec.get("domain"),
                        "condition": rec.get("condition"),
                        "task_id": rec.get("task_id"),
                        "trial": int(rec.get("trial") or 0),
                        "passed": rec.get("passed"),
                        "cost_usd": float(rec.get("cost_usd") or 0.0),
                        "latency_ms": int(rec.get("latency_ms") or 0),
                        "cmi_score": float(rec.get("cmi_score") or 0.0),
                        "final_state_sha256": rec.get("final_state_sha256"),
                        "failure_category": failure_category,
                        "trajectory": rec,
                    }
                )
    return episodes


@dataclass
class PublishResult:
    ok: bool
    mode: str  # "dry-run" | "supabase"
    run_dir: str
    payload_path: str | None
    response: dict[str, Any] | None
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "mode": self.mode,
            "run_dir": self.run_dir,
            "payload_path": self.payload_path,
            "response": self.response,
            "error": self.error,
        }


class ObservatoryPublisher:
    """Publishes a verified run to Supabase RPC or local dry-run payload."""

    def __init__(
        self,
        *,
        supabase_url: str | None = None,
        supabase_key: str | None = None,
        timeout_s: float = 30.0,
    ) -> None:
        self.supabase_url = (supabase_url or os.environ.get("BANGLATAU_SUPABASE_URL") or "").rstrip("/")
        self.supabase_key = supabase_key or os.environ.get("BANGLATAU_SUPABASE_KEY") or ""
        self.timeout_s = timeout_s

    @property
    def configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_key)

    def build_payload(self, run_dir: Path) -> dict[str, Any]:
        run_dir = Path(run_dir)
        provenance_path = run_dir / "provenance.json"
        if not provenance_path.exists():
            raise FileNotFoundError(f"provenance.json not found in {run_dir}")

        verification = verify_provenance(run_dir)
        if not verification.get("valid", False):
            errors = verification.get("errors") or []
            raise ValueError(f"Refusing to publish unverified/tampered run: {errors}")

        provenance_bytes = provenance_path.read_bytes()
        provenance = json.loads(provenance_bytes.decode("utf-8"))
        if not isinstance(provenance, dict):
            raise ValueError("provenance.json must be a JSON object")

        # Deterministic hash of the sealed manifest bytes.
        provenance["provenance_sha256"] = _sha256_bytes(provenance_bytes)

        # Prefer a run-local model if present in trajectories; keep existing field otherwise.
        episodes = _load_run_episodes(run_dir)
        if episodes and not provenance.get("model"):
            first_model = episodes[0].get("trajectory", {}).get("model")
            if isinstance(first_model, str) and first_model:
                provenance["model"] = first_model

        return {
            "p_provenance": provenance,
            "p_episodes": episodes,
            "meta": {
                "run_dir": str(run_dir),
                "episode_count": len(episodes),
                "verification": verification,
            },
        }

    def publish_run(self, run_dir: Path, dry_run: bool = False) -> PublishResult:
        run_dir = Path(run_dir)
        payload = self.build_payload(run_dir)
        payload_path = run_dir / "observatory_publish_payload.json"
        payload_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        if dry_run or not self.configured:
            return PublishResult(
                ok=True,
                mode="dry-run",
                run_dir=str(run_dir),
                payload_path=str(payload_path),
                response={"dry_run": True, "configured": self.configured, "episodes": payload["meta"]["episode_count"]},
            )

        endpoint = f"{self.supabase_url}/rest/v1/rpc/submit_verified_run"
        body = json.dumps(
            {"p_provenance": payload["p_provenance"], "p_episodes": payload["p_episodes"]},
            ensure_ascii=False,
        ).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers={
                "Content-Type": "application/json",
                "apikey": self.supabase_key,
                "Authorization": f"Bearer {self.supabase_key}",
                "Prefer": "return=representation",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                raw = resp.read().decode("utf-8")
                parsed = json.loads(raw) if raw else {}
                if isinstance(parsed, list) and parsed:
                    parsed = parsed[0]
                if not isinstance(parsed, dict):
                    parsed = {"result": parsed}
                return PublishResult(
                    ok=True,
                    mode="supabase",
                    run_dir=str(run_dir),
                    payload_path=str(payload_path),
                    response=parsed,
                )
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            return PublishResult(
                ok=False,
                mode="supabase",
                run_dir=str(run_dir),
                payload_path=str(payload_path),
                response=None,
                error=f"HTTP {exc.code}: {detail}",
            )
        except Exception as exc:
            return PublishResult(
                ok=False,
                mode="supabase",
                run_dir=str(run_dir),
                payload_path=str(payload_path),
                response=None,
                error=str(exc),
            )
