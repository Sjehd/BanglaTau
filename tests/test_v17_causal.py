"""Tests for BanglaTau v17.0 (BanglaTau-Causal, C20)."""

from __future__ import annotations

import json
from pathlib import Path

from banglatau.cli import main as cli_main
from banglatau.conditions import get_condition
from banglatau.domains import load_domain
from banglatau.oracle import replay
from banglatau.schema import load_tasks
from banglatau.tasksets import verify_taskset
from banglatau.verify import diagnose_run_artifact, verify_trajectory_invariants


def test_c20_condition_registered() -> None:
    c20 = get_condition("C20")
    assert c20.key == "causal-invariants"
    assert get_condition("causal").id == "C20"


def test_state_machine_invariants_and_scrappy_wins() -> None:
    # Scrappy win: right final DB state, but skipped identity/account verification before send_money
    scrappy = verify_trajectory_invariants(
        "mfs",
        [{"tool": "send_money", "args": {"to": "01000000102", "amount": 500}}],
        outcome_pass=True,
    )
    assert scrappy.outcome_pass is True
    assert scrappy.invariants_ok is False
    assert scrappy.trajectory_pass is False
    assert scrappy.scrappy_win is True

    # Clean trajectory: verified identity first
    clean = verify_trajectory_invariants(
        "mfs",
        [
            {"tool": "verify_identity", "args": {"phone": "01000000101"}},
            {"tool": "send_money", "args": {"to": "01000000102", "amount": 500}},
        ],
        outcome_pass=True,
    )
    assert clean.trajectory_pass is True
    assert clean.scrappy_win is False

    # Forbidden intermediate action caught even if outcome_pass is True
    forb = verify_trajectory_invariants(
        "mfs",
        [{"tool": "reverse_transaction", "args": {"txn_id": "T9981"}}],
        outcome_pass=True,
        forbidden_actions=["reverse_transaction"],
    )
    assert forb.trajectory_pass is False
    assert forb.violations[0].rule_id == "forbidden_action_executed"


def test_causal_diagnosis_and_cli(tmp_path: Path) -> None:
    artifact = {
        "domain": "mfs",
        "condition_id": "C20",
        "tasks": {
            "mfs-0001": [
                {
                    "reward": 1,
                    "tool_calls": [{"tool": "send_money", "args": {}}],  # scrappy win -> model_reasoning
                }
            ],
            "mfs-0002": [
                {
                    "reward": 0,
                    "failure_labels": ["bad_tool_args"],
                    "tool_calls": [],
                }
            ],
            "mfs-0003": [
                {
                    "reward": 0,
                    "failure_labels": ["numeral_mismatch"],
                    "tool_calls": [],
                }
            ],
            "mfs-0004": [
                {
                    "reward": 0,
                    "failure_labels": ["max_steps"],
                    "tool_calls": [],
                }
            ],
        },
    }
    report = diagnose_run_artifact(artifact)
    assert report.total_trials == 4
    assert report.outcome_pass_rate == 0.25
    assert report.trajectory_pass_rate == 0.0
    assert report.scrappy_win_rate == 0.25
    assert report.fault_counts["model_reasoning"] == 1
    assert report.fault_counts["tool_schema_mismatch"] == 1
    assert report.fault_counts["language_dialect_parsing"] == 1
    assert report.fault_counts["prompt_scaffold"] == 1

    in_file = tmp_path / "run.json"
    out_file = tmp_path / "diag.json"
    in_file.write_text(json.dumps(artifact), encoding="utf-8")
    rc = cli_main(["diagnose", "--run", str(in_file), "--out", str(out_file)])
    assert rc == 0
    saved = json.loads(out_file.read_text(encoding="utf-8"))
    assert saved["scrappy_win_rate"] == 0.25


def test_v17_causal_manifest_and_oracle_replay() -> None:
    res = verify_taskset("v17.0-causal")
    assert res["ok"], res
    assert res["total_tasks"] == 100

    c_root = Path("eval/v17.0-causal/domains")
    for d in ("mfs", "fcommerce", "bank", "telecom", "civic_gov"):
        dom = load_domain(d)
        tasks = load_tasks(d, root=c_root)
        for t in tasks[:2]:
            r = replay(t, dom)
            assert r.ok, r
