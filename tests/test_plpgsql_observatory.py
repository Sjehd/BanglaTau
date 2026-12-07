from __future__ import annotations

import json
from pathlib import Path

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
    # key semantics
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
        "duplicate provenance_sha256 rejected",
        "episodes UPDATE blocked",
        "audit log DELETE blocked",
        "ALL PL/pgSQL assertions passed",
    ]:
        assert needle in text
