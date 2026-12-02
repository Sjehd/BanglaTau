"""Unit tests for RLVR GRPO wiring, DPO formatting, think-mode SFT, and GGUF export."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_TRAIN = ROOT / "scripts" / "train"
for path in (ROOT, SCRIPTS_TRAIN):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import chat_template as ct  # noqa: E402
import dpo  # noqa: E402
import export_gguf  # noqa: E402
import export_sft as es  # noqa: E402
import grpo  # noqa: E402
import grpo_env  # noqa: E402
import reward as rw  # noqa: E402
import sft  # noqa: E402
from banglatau.domains import load_domain  # noqa: E402
from banglatau.realism.engine import address_form_of  # noqa: E402


def test_strip_think_and_format_reward() -> None:
    raw = (
        "<think>\n1. Language: bangla. 2. KYC verified.\n</think>\n"
        '<tool_call>{"name": "get_balance", "arguments": {"phone": "01000000901"}}</tool_call>\n'
        "আপনার ব্যালেন্স ৮০০ টাকা।"
    )
    assert rw.strip_think(raw).startswith("<tool_call>")
    assert rw.think_format_score(raw) == 1.0

    db = {"accounts": [{"phone": "01000000901", "balance": 800}]}
    res = rw.compute_reward(
        rw.RewardInput(
            final_db=db,
            expected_db_hash=rw.db_hash(db),
            required_outputs=["800"],
            forbidden_actions=[],
            expected_tool_names=["get_balance"],
            actual_tool_names=["get_balance"],
            agent_text="<think>Check 12345 policy, KYC, and script in English only</think>\nআপনার ব্যালেন্স ৮০০ টাকা।",
            conversation_text="get_balance",
            expected_script="bangla",
            tool_result_numbers=["800"],
        ),
        rw.RewardWeights(think_format=0.15),
    )
    assert res["task_success"] == 1.0
    assert res["script_mismatch"] == 0.0
    assert res["wrong_fee_or_number"] == 0.0
    assert res["think_format"] == 1.0


def test_evaluate_completion_in_env_executes_real_tools() -> None:
    domain = load_domain("mfs", root=grpo_env.DOMAINS)
    task = next(t for t in domain.tasks if t.expected_actions and not t.forbidden_actions)
    tool_calls_xml = "\n".join(
        f"<tool_call>{json.dumps({'name': a.tool, 'arguments': a.args})}</tool_call>"
        for a in task.expected_actions
    )
    outputs_text = " ".join(out.split("||")[0] for out in task.required_outputs)
    completion = f"<think>\n1. Verify policy, KYC, and exact schema.\n</think>\n{tool_calls_xml}\n{outputs_text}"
    prior = grpo_env.build_grpo_prompt_row("mfs", task, "C0", root=grpo_env.DOMAINS)["messages"]

    score = grpo_env.evaluate_completion_in_env(
        "mfs",
        task,
        "C0",
        completion,
        root=grpo_env.DOMAINS,
        weights=rw.RewardWeights(think_format=0.15),
        prior_messages=prior,
    )
    assert score["task_success"] == 1.0
    assert score["think_format"] == 1.0
    assert score["total"] > 1.0


def test_grpo_rows_oversample_and_reward_fn() -> None:
    domain = load_domain("mfs", root=grpo_env.DOMAINS)
    task = domain.tasks[0]
    rows, lookup = grpo.build_grpo_rows(
        [("mfs", task)],
        ["C0", "C2", "C3"],
        tokenizer=ct.StubTokenizer(),
        root=grpo_env.DOMAINS,
        with_think=True,
        oversample_c2_c3=2,
    )
    assert len(rows) == 5  # 1x C0 + 2x C2 + 2x C3
    reward_fn = grpo.make_env_reward_fn(lookup, root=grpo_env.DOMAINS)
    tool_calls_xml = "\n".join(
        f"<tool_call>{json.dumps({'name': a.tool, 'arguments': a.args})}</tool_call>"
        for a in task.expected_actions
    )
    completion = (
        f"<think>Check policy and required outputs carefully.</think>\n{tool_calls_xml}\n"
        + " ".join(o.split("||")[0] for o in task.required_outputs)
    )
    scores = reward_fn(
        [rows[0]["prompt"]],
        [completion],
        task_id=[task.id],
        condition=["C0"],
    )
    assert len(scores) == 1
    assert scores[0] > 1.0


def test_dpo_format_row_splits_prompt_and_converts_tools() -> None:
    row = {
        "system": "Follow policy.",
        "tool_names": ["get_balance"],
        "chosen": [
            {"role": "user", "content": "balance?"},
            {
                "role": "assistant",
                "content": "checking",
                "tool_calls": [{"name": "get_balance", "args": {"phone": "01000000901"}}],
            },
            {"role": "assistant", "content": "Balance is 500."},
        ],
        "rejected": [
            {"role": "user", "content": "balance?"},
            {"role": "assistant", "content": "Please share your PIN."},
        ],
    }
    formatted = dpo.format_dpo_row(row, ct.StubTokenizer())
    assert "<|user|>balance?" in formatted["prompt"]
    assert formatted["prompt"].endswith("<|assistant|>")
    assert "TOOL_CALLS_JSON:" in formatted["chosen"]
    assert "Please share your PIN." in formatted["rejected"]
    assert "<|system|>Follow policy." not in formatted["chosen"]


def test_export_task_with_think_preserves_safety() -> None:
    domain = es.load_domain("mfs", root=es.DOMAINS)
    task = domain.tasks[0]
    condition = next(c for c in es.list_conditions() if c.id == "C3")
    sample = es.export_task(task, domain, condition, 0, with_think=True)
    assert sample["with_think"] is True
    assert "<think>" in sample["system"]
    assistant_msgs = [m["content"] for m in sample["messages"] if m["role"] == "assistant"]
    assert all("<think>" in msg and "</think>" in msg for msg in assistant_msgs)
    assert all(address_form_of(msg) != "tui" for msg in assistant_msgs)


def test_export_gguf_dry_run_and_t4_configs(tmp_path: Path) -> None:
    out_dir = tmp_path / "gguf"
    res = export_gguf.export_to_gguf(
        tmp_path / "model",
        out_dir,
        quant="q4_k_m",
        dry_run=True,
    )
    modelfile = (out_dir / "Modelfile").read_text(encoding="utf-8")
    assert "PARAMETER num_ctx 16384" in modelfile
    assert "unsloth.Q4_K_M.gguf" in modelfile
    assert res["dry_run"] is True

    with pytest.raises(ValueError):
        export_gguf.render_modelfile("m.gguf", num_ctx=4096)

    assert sft._load_yaml(ROOT / "train/configs/t4_unsloth_sft.yaml")["use_unsloth"] is True
    assert dpo._load_yaml(ROOT / "train/configs/t4_unsloth_dpo.yaml")["use_unsloth"] is True
    assert grpo._load_yaml(ROOT / "train/configs/t4_unsloth_grpo.yaml")["use_unsloth"] is True
