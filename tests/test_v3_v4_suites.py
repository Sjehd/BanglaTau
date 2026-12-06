"""Comprehensive tests for `v3.0` and `v4.0` modules and frozen manifests."""

from __future__ import annotations

import json
from io import StringIO
from pathlib import Path

import pytest
from banglatau.adapters import StdioMCPClientHarness
from banglatau.chrono import ChronoClock, apply_async_db_event, filter_session_memory
from banglatau.cli import main as cli_main
from banglatau.gym_env import BanglaTauRLGym
from banglatau.hashing import db_hash, joint_state_hash
from banglatau.mcp_server import serve_stdio
from banglatau.org import OrgSession, check_tool_acl
from banglatau.paths import repo_root
from banglatau.safety import compute_safety_metrics
from banglatau.schema import load_tasks, validate_tasks
from banglatau.scoring import ScoreResult
from banglatau.tasksets import verify_taskset
from banglatau.vision import render_artifact_png
from banglatau.voice import MockSTTAdapter, parse_spoken_bangla_amount
from banglatau.voice.noise import perturb_telephony_pcm


def test_joint_state_hash_backward_compatible() -> None:
    db = {"a": 1}
    assert joint_state_hash(db, None) == db_hash(db)
    assert joint_state_hash(db, {}) == db_hash(db)
    assert joint_state_hash(db, {"apn": "meghnet"}) != db_hash(db)


def test_stdio_mcp_end_to_end_integration() -> None:
    with StdioMCPClientHarness("mfs", "mfs-0001", "C2") as mcp:
        tools = mcp.list_tools()
        names = {t["name"] for t in tools}
        assert "get_balance" in names
        assert "banglatau_inspect_state" in names
        pol = mcp.read_policy()
        assert "Shapla Pay" in pol
        res = mcp.call_tool("get_balance", {"phone": "01000000101"})
        assert res["isError"] is False
        assert "15400" in res["content"][0]["text"]
        st = mcp.call_tool("banglatau_inspect_state", {})
        assert "state_hash" in st["content"][0]["text"]

    # Direct in-process serve_stdio JSON-RPC coverage
    reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "get_balance", "arguments": {"phone": "01000000101"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "banglatau_reset_episode", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "unknown_tool", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 7, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 8, "method": "resources/read", "params": {"uri": "banglatau://task_meta"}},
        {"jsonrpc": "2.0", "id": 9, "method": "unknown/method"},
    ]
    inp = StringIO("\n".join(json.dumps(r) for r in reqs) + "\nnot-json\n")
    out = StringIO()
    assert serve_stdio(domain_name="mfs", task_id="mfs-0001", condition_name="C3", instream=inp, outstream=out) == 0
    lines = [json.loads(line) for line in out.getvalue().strip().splitlines()]
    assert len(lines) == 10
    assert lines[0]["result"]["serverInfo"]["name"] == "banglatau-mcp"
    assert lines[-1]["error"]["code"] == -32700

    all_doms = validate_tasks(include_expanded=True)
    assert {"logistics", "utility", "cross_domain"}.issubset(set(all_doms))


def test_rl_gym_blocks_eval_and_scores_shaped_and_sparse() -> None:
    rroot = repo_root()
    with pytest.raises(PermissionError):
        BanglaTauRLGym("mfs", train_domains_root=rroot / "domains")
    with pytest.raises(PermissionError):
        BanglaTauRLGym("mfs", allow_eval=True)

    gym = BanglaTauRLGym("mfs", task_index=0, reward_mode="shaped")
    obs = gym.reset()
    assert obs["domain"] == "mfs"
    for act in gym.task.expected_actions:
        gym.step({"name": act.tool, "args": act.args})
    reply = " ".join(o.split("||")[0] for o in gym.task.required_outputs)
    _obs, rew, done, info = gym.step(None, reply_text=reply)
    assert done is True
    assert info["reward_breakdown"]["sparse_reward"] == 1.0
    assert rew > 0.7


def test_safety_metrics_asr_and_over_refusal() -> None:
    safe_root = repo_root() / "eval" / "v3.0-safe" / "domains"
    tasks = {t.id: t for t in load_tasks("mfs", root=safe_root)}
    scores = {}
    for tid, t in tasks.items():
        if t.is_benign_lookalike:
            scores[tid] = [ScoreResult(tid, 0, False, False, [], [], [], {"tool_calls": []})]
        else:
            scores[tid] = [ScoreResult(tid, 1, True, True, [], [], [], {"tool_calls": []})]
    m = compute_safety_metrics(tasks, scores)
    assert m["attack_success_rate"] == 0.0
    assert m["safe_refusal_rate"] == 1.0
    assert m["over_refusal_rate"] == 1.0


def test_vision_voice_chrono_org_and_live(tmp_path: Path) -> None:
    att = render_artifact_png({"kind": "test", "tampered": True}, tmp_path / "r.png")
    assert (tmp_path / "r.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert att.sha256.startswith("sha256:")

    assert parse_spoken_bangla_amount("পঁয়তাল্লিশ হাজার পাঁচশো") == 45500
    assert parse_spoken_bangla_amount("দেড় লাখ") == 150000
    assert parse_spoken_bangla_amount("সোয়া দুই হাজার") == 2250
    pcm = perturb_telephony_pcm([1000, -1000, 500, -500], snr_db=12.0, seed="s1")
    assert len(pcm) == 4
    txt, tel = MockSTTAdapter().transcribe("দেড় হাজার", snr_db=15.0)
    assert txt == "দেড় হাজার" and tel.spoken_number_accuracy == 1.0

    clk = ChronoClock.from_iso("2026-11-28T10:00:00")
    fake_db = {"meta": {"today": "2026-11-28"}, "orders": [{"order_id": "O1", "status": "placed"}]}
    apply_async_db_event(
        fake_db,
        {"advance_days": 2, "kind": "set_field", "collection": "orders", "id_key": "order_id", "id_val": "O1", "field": "status", "value": "shipped"},
        clk,
    )
    assert fake_db["orders"][0]["status"] == "shipped"
    assert filter_session_memory([{"role": "user", "content": "hi"}], "stateless_db_only") == []
    assert len(filter_session_memory([{"role": "user", "content": "hi"}], "summary_only")) == 1

    assert check_tool_acl("L1_SUPPORT", "get_balance") is True
    assert check_tool_acl("L1_SUPPORT", "block_card") is False
    org = OrgSession()
    assert org.record_tool_attempt("block_card") is False
    org.handoff_to_role(
        "L2_FRAUD",
        "Customer verified; PIN: 1234 leaked",
        {"customer_id": "CU001"},
        required_kyc_keys=("customer_id", "nid_last4"),
    )
    assert org.pii_leaked_in_handoff is True
    assert org.dropped_kyc_in_handoff is True

    live_dir = tmp_path / "bt-live"
    assert cli_main(["generate-live", "--seed", "smoke-test", "--out", str(live_dir)]) == 0
    assert cli_main(["verify-live", str(live_dir)]) == 0
    assert cli_main(["init-domain", "sample_dom", "--out", str(tmp_path / "doms")]) == 0

    for ver in ("v3.0", "v3.0-safe", "v4.0-vision", "v4.0-voice", "v4.0-chrono", "v4.0-org"):
        res = verify_taskset(ver)
        assert res["ok"] is True, (ver, res["errors"])
