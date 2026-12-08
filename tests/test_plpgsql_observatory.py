from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path
from unittest.mock import patch

import pytest
from banglatau.observatory_db import ObservatoryPublisher
from banglatau.provenance import write_provenance

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_run_dir(tmp_path: Path) -> Path:
    run_dir = tmp_path / "run1"
    run_dir.mkdir()
    # Minimal valid TrajectoryV1 line (matches schema in banglatau/trajectory.py).
    rec = {
        "schema_version": "banglatau.trajectory/v1",
        "run_id": "run1",
        "model": "mock/test-model",
        "domain": "mfs",
        "condition": "C0",
        "task_id": "mfs-0001",
        "trial": 1,
        "passed": True,
        "cost_usd": 0.01,
        "latency_ms": 12,
        "cmi_score": 0.1,
        "final_state_sha256": "abc123",
        "messages": [],
        "tool_calls": [],
        "judge_verdicts": [],
        "detail": {},
    }
    (run_dir / "episodes.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    write_provenance(run_dir, "run1")
    return run_dir


def test_publisher_dry_run_payload_shape_matches_rpc(tmp_path: Path) -> None:
    run_dir = _write_run_dir(tmp_path)
    publisher = ObservatoryPublisher(supabase_url="", supabase_key="")
    result = publisher.publish_run(run_dir, dry_run=True)

    assert result.ok is True
    assert result.mode == "dry-run"
    assert result.payload_path is not None

    payload = json.loads(Path(result.payload_path).read_text(encoding="utf-8"))
    assert "p_provenance" in payload
    assert "p_episodes" in payload
    assert isinstance(payload["p_episodes"], list)
    assert len(payload["p_episodes"]) == 1

    prov = payload["p_provenance"]
    # Required by submit_verified_run
    assert prov["schema_version"] == "banglatau.provenance/v1"
    assert prov["run_id"] == "run1"
    assert isinstance(prov["git_commit"], str) and prov["git_commit"]
    assert isinstance(prov["provenance_sha256"], str) and len(prov["provenance_sha256"]) == 64

    ep = payload["p_episodes"][0]
    for key in ["domain", "condition", "task_id", "trial", "passed", "cost_usd", "latency_ms", "cmi_score", "trajectory"]:
        assert key in ep
    assert ep["domain"] == "mfs"
    assert ep["condition"] == "C0"
    assert ep["task_id"] == "mfs-0001"
    assert ep["trial"] == 1
    assert ep["passed"] is True


def test_publisher_rejects_tampered_provenance(tmp_path: Path) -> None:
    run_dir = _write_run_dir(tmp_path)
    provenance_path = run_dir / "provenance.json"
    data = json.loads(provenance_path.read_text(encoding="utf-8"))
    data["git_commit"] = "0000000000000000000000000000000000000000"  # tamper
    provenance_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    publisher = ObservatoryPublisher(supabase_url="", supabase_key="")
    try:
        publisher.publish_run(run_dir, dry_run=True)
        raised = False
    except ValueError as e:
        raised = True
        assert "unverified/tampered" in str(e).lower() or "Refusing" in str(e)

    assert raised is True


def test_migrations_contain_required_plpgsql_rpcs_and_triggers() -> None:
    migrations = [
        REPO_ROOT / "supabase/migrations/001_observatory_core.sql",
        REPO_ROOT / "supabase/migrations/002_plpgsql_rpcs.sql",
        REPO_ROOT / "supabase/migrations/003_plpgsql_triggers_and_rollback.sql",
        REPO_ROOT / "supabase/migrations/004_plpgsql_v21_conditions_and_analytics.sql",
        REPO_ROOT / "supabase/migrations/005_plpgsql_domain_policy_engine.sql",
    ]
    for p in migrations:
        assert p.exists(), f"missing migration: {p}"
        text = p.read_text(encoding="utf-8")
        assert "BEGIN;" in text
        assert "COMMIT;" in text

    m2 = (REPO_ROOT / "supabase/migrations/002_plpgsql_rpcs.sql").read_text(encoding="utf-8")
    for fn in ["submit_verified_run", "record_arena_vote", "recompute_leaderboard_rollups"]:
        assert f"CREATE OR REPLACE FUNCTION {fn}" in m2
    assert "LANGUAGE plpgsql" in m2
    assert "SECURITY DEFINER" in m2
    assert "schema_version must be banglatau.provenance/v1" in m2
    assert "provenance_sha256" in m2
    assert "23505" in m2
    assert "FOR UPDATE" in m2
    assert "ON CONFLICT (model, domain, condition) DO UPDATE" in m2

    m3 = (REPO_ROOT / "supabase/migrations/003_plpgsql_triggers_and_rollback.sql").read_text(encoding="utf-8")
    assert "prevent_audit_log_mutation" in m3
    assert "prevent_sealed_episode_mutation" in m3
    assert "quarantine_run" in m3
    assert "BEFORE UPDATE OR DELETE ON observatory_audit_log" in m3
    assert "BEFORE UPDATE OR DELETE ON observatory_episodes" in m3
    assert "run_quarantined" in m3

    m4 = (REPO_ROOT / "supabase/migrations/004_plpgsql_v21_conditions_and_analytics.sql").read_text(encoding="utf-8")
    for fn in [
        "recompute_failure_taxonomy",
        "recompute_cost_pareto",
        "unquarantine_run",
        "compare_runs",
        "get_arena_leaderboard",
    ]:
        assert f"CREATE OR REPLACE FUNCTION {fn}" in m4
    assert "arena_votes_condition_v21_chk" in m4
    assert "failure_taxonomy_snapshots" in m4
    assert "cost_pareto_snapshots" in m4

    m5 = (REPO_ROOT / "supabase/migrations/005_plpgsql_domain_policy_engine.sql").read_text(encoding="utf-8")
    for fn in [
        "banglatau_sandbox.prevent_ledger_mutation",
        "banglatau_sandbox.mfs_execute_transfer",
        "banglatau_sandbox.mfs_execute_cash_out",
        "banglatau_sandbox.bank_execute_transfer",
        "banglatau_sandbox.fcommerce_cancel_order",
        "banglatau_sandbox.fcommerce_request_return",
        "banglatau_sandbox.telecom_request_sim_replacement",
    ]:
        assert f"CREATE OR REPLACE FUNCTION {fn}" in m5

    # static "parse" sanity: no obvious placeholder markers
    for p in migrations:
        text = p.read_text(encoding="utf-8")
        assert "TODO" not in text.upper()
        assert "STUB" not in text.upper()


def test_plpgsql_verification_sql_exists_and_has_assertions() -> None:
    p = REPO_ROOT / "supabase/tests/verify_plpgsql.sql"
    assert p.exists()
    text = p.read_text(encoding="utf-8")
    for needle in [
        "DO $$",
        "submit_verified_run",
        "recompute_leaderboard_rollups",
        "record_arena_vote",
        "quarantine_run",
        "unquarantine_run",
        "compare_runs",
        "get_arena_leaderboard",
        "cost_pareto_snapshots",
        "failure_taxonomy_snapshots",
        "banglatau_sandbox.mfs_execute_transfer",
        "banglatau_sandbox.bank_execute_transfer",
        "banglatau_sandbox.fcommerce_cancel_order",
        "banglatau_sandbox.telecom_request_sim_replacement",
        "duplicate provenance_sha256 rejected",
        "episodes UPDATE blocked",
        "audit log DELETE blocked",
        "ALL PL/pgSQL assertions passed",
    ]:
        assert needle in text


class _FakeResponse:
    def __init__(self, payload: object) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def test_publisher_rpc_and_query_helpers(tmp_path: Path) -> None:
    unconfigured = ObservatoryPublisher(supabase_url="", supabase_key="")
    with pytest.raises(RuntimeError, match="BANGLATAU_SUPABASE_URL"):
        unconfigured.quarantine_run("r1", "reason")

    pub = ObservatoryPublisher(supabase_url="https://example.supabase.co/", supabase_key="service-key")
    run_dir = _write_run_dir(tmp_path)

    with patch("urllib.request.urlopen", return_value=_FakeResponse({"ok": True, "run_id": "run1"})) as mock_open:
        res = pub.publish_run(run_dir, dry_run=False)
        assert res.ok is True
        assert res.mode == "supabase"
        assert res.response == {"ok": True, "run_id": "run1"}
        assert mock_open.call_count == 1

    with patch("urllib.request.urlopen", return_value=_FakeResponse({"ok": True, "status": "quarantined"})):
        assert pub.quarantine_run("run1", "bad data")["status"] == "quarantined"

    with patch("urllib.request.urlopen", return_value=_FakeResponse({"ok": True, "status": "verified"})):
        assert pub.unquarantine_run("run1", "restored")["status"] == "verified"

    with patch("urllib.request.urlopen", return_value=_FakeResponse({"shared_trials": 3, "regressions": 0})):
        assert pub.compare_runs("run1", "run2")["shared_trials"] == 3

    with patch("urllib.request.urlopen", return_value=_FakeResponse([{"category": "passed", "episode_count": 4}])):
        rows = pub.fetch_failure_taxonomy(model="mock/test-model")
        assert rows[0]["category"] == "passed"

    with patch("urllib.request.urlopen", return_value=_FakeResponse([{"model": "m1", "is_pareto_optimal": True}])):
        pareto = pub.fetch_cost_pareto(condition="C0")
        assert pareto[0]["is_pareto_optimal"] is True

    with patch("urllib.request.urlopen", return_value=_FakeResponse([{"rank": 1, "model": "m1"}])):
        lb = pub.fetch_arena_leaderboard(condition="C21", limit=10)
        assert lb[0]["rank"] == 1

    err = urllib.error.HTTPError(
        url="https://example.supabase.co/rest/v1/rpc/submit_verified_run",
        code=409,
        msg="Conflict",
        hdrs=None,  # type: ignore[arg-type]
        fp=io.BytesIO(b'{"code":"23505"}'),
    )
    with patch("urllib.request.urlopen", side_effect=err):
        failed = pub.publish_run(run_dir, dry_run=False)
        assert failed.ok is False
        assert failed.error is not None and "HTTP 409" in failed.error
