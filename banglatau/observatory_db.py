"""Optional Observatory DB publisher (Supabase/Postgres RPC) with local dry-run fallback.

This module is intentionally optional: the benchmark core remains fully offline.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.parse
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

        try:
            parsed = self.call_rpc(
                "submit_verified_run",
                {"p_provenance": payload["p_provenance"], "p_episodes": payload["p_episodes"]},
            )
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

    def _require_configured(self) -> None:
        if not self.configured:
            raise RuntimeError("BANGLATAU_SUPABASE_URL and BANGLATAU_SUPABASE_KEY must be configured")

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        query: dict[str, str] | None = None,
    ) -> Any:
        self._require_configured()
        url = f"{self.supabase_url}{path}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        headers = {
            "Accept": "application/json",
            "apikey": self.supabase_key,
            "Authorization": f"Bearer {self.supabase_key}",
        }
        data: bytes | None = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            headers["Prefer"] = "return=representation"
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            raw = resp.read().decode("utf-8")
            parsed: Any = json.loads(raw) if raw else {}
            return parsed

    def call_rpc(self, fn_name: str, params: dict[str, Any] | None = None) -> Any:
        """Invoke a Supabase/PostgREST PL/pgSQL RPC function."""
        parsed = self._request_json("POST", f"/rest/v1/rpc/{fn_name}", body=params or {})
        if isinstance(parsed, list) and len(parsed) == 1 and isinstance(parsed[0], dict):
            return parsed[0]
        return parsed

    def _fetch_rows(self, table: str, *, select: str, order: str, filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
        query: dict[str, str] = {"select": select, "order": order}
        if filters:
            query.update(filters)
        parsed = self._request_json("GET", f"/rest/v1/{table}", query=query)
        return [row for row in parsed if isinstance(row, dict)] if isinstance(parsed, list) else []

    def quarantine_run(self, run_id: str, reason: str, actor: str = "maintainer") -> dict[str, Any]:
        """Quarantine a run via PL/pgSQL RPC and recompute observatory rollups."""
        res = self.call_rpc("quarantine_run", {"p_run_id": run_id, "p_reason": reason, "p_actor": actor})
        return res if isinstance(res, dict) else {"result": res}

    def unquarantine_run(self, run_id: str, reason: str, actor: str = "maintainer") -> dict[str, Any]:
        """Restore a quarantined run via PL/pgSQL RPC and recompute observatory rollups."""
        res = self.call_rpc("unquarantine_run", {"p_run_id": run_id, "p_reason": reason, "p_actor": actor})
        return res if isinstance(res, dict) else {"result": res}

    def compare_runs(self, run_id_a: str, run_id_b: str) -> dict[str, Any]:
        """Compare two runs on shared task trials via PL/pgSQL RPC."""
        res = self.call_rpc("compare_runs", {"p_run_id_a": run_id_a, "p_run_id_b": run_id_b})
        return res if isinstance(res, dict) else {"result": res}

    def fetch_failure_taxonomy(self, model: str | None = None) -> list[dict[str, Any]]:
        """Fetch failure taxonomy rollup rows from PostgreSQL."""
        filters = {"model": f"eq.{model}"} if model else None
        return self._fetch_rows(
            "failure_taxonomy_snapshots",
            select="model,domain,condition,category,episode_count,share_pct,avg_cmi_score,computed_at",
            order="model.asc,domain.asc,condition.asc,episode_count.desc",
            filters=filters,
        )

    def fetch_cost_pareto(self, condition: str | None = None) -> list[dict[str, Any]]:
        """Fetch cost-Pareto frontier rows from PostgreSQL."""
        filters = {"condition": f"eq.{condition}"} if condition else None
        return self._fetch_rows(
            "cost_pareto_snapshots",
            select="model,condition,total_episodes,resolved_episodes,pass_rate,total_cost_usd,cost_per_episode_usd,cost_per_resolved_usd,p50_latency_ms,p95_latency_ms,avg_cmi_score,is_pareto_optimal,computed_at",
            order="condition.asc,pass_rate.desc",
            filters=filters,
        )

    def fetch_arena_leaderboard(self, condition: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """Fetch ranked Arena leaderboard via PL/pgSQL RPC."""
        parsed = self._request_json(
            "POST",
            "/rest/v1/rpc/get_arena_leaderboard",
            body={"p_condition": condition, "p_limit": limit},
        )
        return [row for row in parsed if isinstance(row, dict)] if isinstance(parsed, list) else []
