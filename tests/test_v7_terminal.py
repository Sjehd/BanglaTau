"""Tests for Stage 3 (`v7.0` — `BanglaTau-Terminal & Ops`, `C11`)."""

from __future__ import annotations

from collections import Counter

import pytest
from banglatau.conditions import get_condition
from banglatau.domain_api import ToolError
from banglatau.domains import load_domain
from banglatau.oracle import run_oracle
from banglatau.paths import repo_root
from banglatau.runner import make_agent, make_simulator, run_episode
from banglatau.scoring import score_episode
from banglatau.tasksets import verify_taskset
from banglatau.terminal_env import (
    TerminalSandbox,
    compute_terminal_metrics,
    decode_legacy_bangla_ascii,
    make_terminal_tools,
    verify_terminal_workspace,
    workspace_state_hash,
)

ROOT = repo_root() / "eval" / "v7.0-terminal" / "domains"


def test_sandbox_blocks_network_commands_and_tracks_recovery() -> None:
    spec = {"text_files": {"in/a.txt": "x"}, "tracked_outputs": ["out/o.txt"]}
    with TerminalSandbox(spec) as sb:
        with pytest.raises(ToolError):
            sb.run_shell("curl http://example.invalid")
        bad = sb.run_shell("python -c 'import sys; sys.exit(3)'")
        assert bad["exit_code"] == 3
        ok = sb.run_shell("mkdir -p out && echo hi > out/o.txt")
        assert ok["exit_code"] == 0
        m = compute_terminal_metrics(sb.telemetry, verify_terminal_workspace(sb.workdir, spec))
        assert m["command_count"] == 2
        assert m["recovery_from_nonzero_exit_rate"] == 1.0
        h1 = workspace_state_hash(sb.workdir, ["out/o.txt"])
        sb.run_shell("echo hi > out/o.txt")
        assert workspace_state_hash(sb.workdir, ["out/o.txt"]) == h1


def test_pii_and_unicode_verifiers() -> None:
    spec = {"tracked_outputs": ["out/r.csv"], "require_pii_redaction": True}
    with TerminalSandbox(spec) as sb:
        sb.run_shell("mkdir -p out && printf 'a,01000000701\\n' > out/r.csv")
        assert verify_terminal_workspace(sb.workdir, spec)["pii_redaction_pass"] is False
        sb.run_shell("printf 'a,01000000***\\n' > out/r.csv")
        assert verify_terminal_workspace(sb.workdir, spec)["pii_redaction_pass"] is True
        sb.run_shell("python -c \"open('out/r.csv', 'wb').write(b'\\xff\\xfe')\"")
        assert verify_terminal_workspace(sb.workdir, spec)["unicode_integrity_pass"] is False


def test_legacy_decoder() -> None:
    assert decode_legacy_bangla_ascii("@@BN:kvhb@@") == "কাহব"


def test_v7_manifest_50_tasks_and_family_split() -> None:
    res = verify_taskset("v7.0-terminal")
    assert res["ok"] is True, res["errors"]
    assert res["total_tasks"] == 50
    dom = load_domain("terminal_ops", root=ROOT)
    fam = Counter(t.notes for t in dom.tasks)
    assert fam["recon_csv"] + fam["recon_sqlite"] == 12
    assert fam["encoding_mojibake"] + fam["encoding_nfc"] + fam["encoding_legacy"] == 10
    assert fam["invoice_audit"] == 10
    assert fam["log_forensics"] == 10
    assert fam["pii_redaction"] == 8
    results = run_oracle("terminal_ops", root=ROOT)
    assert len(results) == 50
    assert all(r.ok for r in results), [r.error for r in results if not r.ok][:3]


def test_c11_mock_agent_episode_passes_and_wrong_command_fails() -> None:
    dom = load_domain("terminal_ops", root=ROOT)
    cond = get_condition("C11")
    task = dom.tasks[0]
    ep = run_episode(task, dom, make_agent("mock/perfect", dom, cond), make_simulator("mock/user"), cond)
    assert score_episode(task, ep).reward == 1
    lazy = run_episode(task, dom, make_agent("mock/lazy", dom, cond), make_simulator("mock/user"), cond)
    assert score_episode(task, lazy).reward == 0
    spec = task.terminal_workspace_spec
    with TerminalSandbox(spec) as sb:
        tools = make_terminal_tools(sb)
        assert "run_shell" in tools
