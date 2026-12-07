"""Unit tests for Phase 1A-4 modules (analytics, artifacts, proxy, db state, trajectory)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from banglatau.analytics import main as analytics_main
from banglatau.artifacts import generate_all_artifacts
from banglatau.db.state import create_state
from banglatau.proxy import (
    BudgetExceededError,
    BudgetTracker,
    ModelAliasResolver,
    get_budget_tracker,
    proxy_request,
    resolve_proxy_url,
    set_budget_tracker,
)
from banglatau.trajectory import (
    cmi_score_from_stats,
    trajectory_schema_version,
    validate_trajectory_v1,
    write_trajectory_v1,
)

GOLDEN_JSONL = Path("tests/golden_fixtures.jsonl")


def test_generate_all_artifacts(tmp_path: Path) -> None:
    generated = generate_all_artifacts(GOLDEN_JSONL, tmp_path / "artifacts")
    assert len(generated) >= 4
    for path in generated.values():
        assert path.exists()
        assert path.read_text(encoding="utf-8").strip()


def test_analytics_cli_query_and_summarize(tmp_path: Path) -> None:
    res_dir = tmp_path / "results"
    res_dir.mkdir()
    shutil.copy(GOLDEN_JSONL, res_dir / "episodes.jsonl")

    out_dir = tmp_path / "out"
    rc = analytics_main(["summarize", "--results", str(res_dir), "--out", str(out_dir)])
    assert rc == 0
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["total_records"] > 0
    assert "pass_at_k" in summary

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    assert analytics_main(["summarize", "--results", str(empty_dir), "--out", str(out_dir)]) == 2

    q_sql = f"SELECT COUNT(*) AS n FROM read_ndjson_auto('{GOLDEN_JSONL.as_posix()}', filename=true)"
    assert analytics_main(["query", q_sql]) == 0
    assert analytics_main(["query", "DELETE FROM x"]) == 1
    assert analytics_main(["query", "SELECT * FROM nonexistent_table_xyz"]) == 1


def test_proxy_budget_and_simulation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BANGLATAU_PROXY_URL", raising=False)
    assert resolve_proxy_url() == ""
    assert resolve_proxy_url("http://example.local") == "http://example.local"

    resolver = ModelAliasResolver()
    assert resolver.resolve("gpt-4") == "gpt-4o"
    assert resolver.resolve("custom") == "custom"

    tracker = BudgetTracker(cap_usd=1.0)
    assert tracker.spend(0.4) is True
    tracker.release(0.1)
    tracker.reconcile(0.2)
    assert tracker.spent >= 0.0
    assert 0.0 <= tracker.pct_used <= 1.0
    assert tracker.remaining <= 1.0

    prev = get_budget_tracker()
    try:
        set_budget_tracker(BudgetTracker(cap_usd=0.05))
        with pytest.raises(BudgetExceededError):
            proxy_request("/v1/chat/completions", {"messages": []}, model="gpt-4o", budget_usd=0.10)

        set_budget_tracker(BudgetTracker(cap_usd=10.0))
        resp = proxy_request(
            "/v1/chat/completions",
            {"messages": [{"role": "user", "content": "hello world"}]},
            model="gpt-4o",
            budget_usd=0.01,
        )
        assert resp["status"] == "python_simulation"
        assert resp["model"] == "gpt-4o"

        fallback = proxy_request(
            "/v1/chat/completions",
            {"messages": [{"role": "user", "content": "hello"}]},
            upstream_url="http://127.0.0.1:1",
            model="gpt-4o",
            budget_usd=0.01,
        )
        assert fallback["status"] == "fallback"
    finally:
        set_budget_tracker(prev)


def test_trajectory_validation_and_cmi_stats() -> None:
    assert trajectory_schema_version() == "banglatau.trajectory/v1"
    assert cmi_score_from_stats(0, 0, 0, 0) == 0.0
    assert 0.0 <= cmi_score_from_stats(10, 2, 1, 3) <= 1.0

    line = write_trajectory_v1(
        run_id="r1",
        model="mock/test",
        domain="mfs",
        condition="C0",
        task_id="mfs-0001",
        trial=0,
        passed=True,
        cost_usd=0.0,
        latency_ms=10,
        cmi_score=0.2,
        final_state_sha256="abc",
        messages=[],
        tool_calls=[],
        judge_verdicts=[],
    )
    rec = validate_trajectory_v1(line)
    assert rec["task_id"] == "mfs-0001"

    with pytest.raises(ValueError):
        validate_trajectory_v1(json.dumps({"cost_usd": -1.0}))
    with pytest.raises(ValueError):
        validate_trajectory_v1(json.dumps({"latency_ms": -1}))
    with pytest.raises(ValueError):
        validate_trajectory_v1(json.dumps({"cmi_score": 1.5}))


def test_sqlite_state_diff_and_mutations() -> None:
    s1 = create_state("sql/schemas/mfs.sql")
    s2 = create_state("sql/schemas/mfs.sql")
    assert s1.diff(s1.snapshot(), s2.snapshot()) == {}
    assert s1.canonical_hash() == s2.canonical_hash()


def test_v21_agrifin_generator_reproducible(tmp_path: Path) -> None:
    from banglatau.generators.v21_agrifin import build_v21_release_artifacts

    target_dom = tmp_path / "domains" / "agrifin"
    target_dom.mkdir(parents=True)
    shutil.copy(Path("domains/agrifin/tools.py"), target_dom / "tools.py")
    shutil.copy(Path("domains/agrifin/policy.en.md"), target_dom / "policy.en.md")
    shutil.copy(Path("domains/agrifin/policy.bn.md"), target_dom / "policy.bn.md")

    res = build_v21_release_artifacts(repo=tmp_path)
    assert res["ok"] is True
    assert res["eval_tasks"] == 800
    assert res["root_tasks"] == 48

