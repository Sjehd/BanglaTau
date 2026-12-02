"""Phase 6d: a multi-turn BanglaTau tool-use environment for GRPO.

``reset`` creates a fresh DB copy and simulator persona; ``step`` executes one
tool call and returns the real result; calling ``step(None)`` ends the episode
and scores it with the standalone reward module.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for path in (HERE, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import reward as rw  # noqa: E402
from banglatau.agent import build_agent_system_prompt, parse_tool_calls  # noqa: E402
from banglatau.conditions import get_condition  # noqa: E402
from banglatau.domains import load_domain  # noqa: E402
from banglatau.realism.engine import RealismProfile  # noqa: E402
from banglatau.runner import _profile_for  # noqa: E402

DOMAINS = ROOT / "train" / "domains"
_NUMBER_RE = rw._NUMBER_RE
_TOOL_CALL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.DOTALL)

THINK_SYSTEM_INSTRUCTIONS = (
    "\n\nBefore every tool call or customer reply, reason concisely inside "
    "<think>...</think> tags:\n"
    "1. Language & Register: Match the user's script (Bangla / Banglish / English) "
    "and use polite আপনি/তুমি (NEVER তুই).\n"
    "2. Policy & KYC Gate: Verify mandatory KYC (e.g. NID last-4 + DOB) and never "
    "ask for PIN/OTP or leak other customers' data.\n"
    "3. Exact Arithmetic: Compute fees, limits, and balances strictly from policy/tool results.\n"
    "4. Tool & Schema: Pick the exact allowed tool and typed arguments."
)


def parse_completion_tool_calls(text: str) -> tuple[list[dict[str, Any]], str]:
    """Extract tool calls and visible assistant text from a model completion.

    Supports Qwen/Hermes ``<tool_call>{...}</tool_call>`` blocks as well as
    ReAct JSON fallbacks. Always strips ``<think>...</think>`` before returning
    the customer-visible reply.
    """
    no_think = rw.strip_think(text)
    calls: list[dict[str, Any]] = []

    for match in _TOOL_CALL_RE.finditer(no_think):
        try:
            payload = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and "name" in payload:
            raw_args = payload.get("arguments")
            if raw_args is None:
                raw_args = payload.get("args") or {}
            if isinstance(raw_args, str):
                try:
                    raw_args = json.loads(raw_args)
                except json.JSONDecodeError:
                    raw_args = {}
            calls.append({"name": str(payload["name"]), "args": dict(raw_args or {})})

    visible = _TOOL_CALL_RE.sub("", no_think).strip()
    if not calls:
        react_calls = parse_tool_calls(visible)
        if react_calls:
            calls.extend(react_calls)
            visible = ""
    return calls, visible


class BanglaTauGymEnv:
    """Single-task, multi-turn tool environment (no GPU / no network)."""

    def __init__(
        self,
        domain_name: str,
        task: Any,
        condition_id: str = "C2",
        *,
        simulator: Any = None,
        root: Path = DOMAINS,
        weights: rw.RewardWeights | None = None,
        max_steps: int = 30,
    ) -> None:
        self.domain = load_domain(domain_name, root=root)
        self.task = task
        self.condition = get_condition(condition_id)
        self.profile: RealismProfile = _profile_for(task, self.condition)
        self.simulator = simulator
        self.weights = weights or rw.RewardWeights()
        self.max_steps = max_steps
        self.db: dict[str, Any] = {}
        self.transcript: list[dict[str, str]] = []
        self.calls: list[str] = []
        self.raw_agent_chunks: list[str] = []
        self.steps = 0
        self.done = False
        self.last_reward: dict[str, float] = {}

    def reset(self) -> dict[str, Any]:
        self.db = self.domain.fresh_db()
        self.transcript = []
        self.calls = []
        self.raw_agent_chunks = []
        self.steps = 0
        self.done = False
        self.last_reward = {}
        if self.simulator is not None:
            self.simulator.reset(self.task, self.profile)
            opening = self.simulator.respond(self.transcript)
            self.transcript.append({"role": "user", "content": opening})
        return self.observe()

    def observe(self) -> dict[str, Any]:
        return {
            "task_id": self.task.id,
            "condition": self.condition.id,
            "turns": len(self.transcript),
            "last": self.transcript[-1] if self.transcript else {},
            "done": self.done,
        }

    def step(
        self,
        call: dict[str, Any] | None,
        *,
        agent_text: str = "",
        raw_agent_text: str | None = None,
    ) -> tuple[dict[str, Any], dict[str, float], bool, dict[str, Any]]:
        """Execute one tool call, or finish with ``call=None``."""
        if self.done:
            raise RuntimeError("episode already finished; call reset() first")
        if raw_agent_text:
            self.raw_agent_chunks.append(raw_agent_text)
        elif agent_text:
            self.raw_agent_chunks.append(agent_text)
        if agent_text:
            self.transcript.append({"role": "assistant", "content": agent_text})
        if call is not None:
            name = str(call.get("name") or "")
            args = dict(call.get("args") or {})
            self.steps += 1
            spec = self.domain.tools.get(name)
            if spec is None:
                observation = f"Error: unknown tool {name!r}"
            else:
                try:
                    result = spec.fn(self.db, spec.args_model.model_validate(args))
                    observation = json.dumps(result, ensure_ascii=False, sort_keys=True)
                except Exception as exc:
                    observation = f"Error: {exc}"
            self.calls.append(name)
            self.transcript.append({"role": "tool", "name": name, "content": observation})
            if self.steps >= self.max_steps:
                self.done = True
                self.last_reward = self.score()
            return self.observe(), self.last_reward, self.done, {"observation": observation}

        self.done = True
        if self.simulator is not None:
            reply = self.simulator.respond(self.transcript)
            self.transcript.append({"role": "user", "content": reply})
        self.last_reward = self.score()
        return self.observe(), self.last_reward, True, {"done": True}

    def score(self) -> dict[str, float]:
        numbers = [
            match.group(0)
            for turn in self.transcript
            if turn.get("role") == "tool"
            for match in _NUMBER_RE.finditer(turn.get("content") or "")
        ]
        values = [
            value
            for key, value in (self.task.user.known_info or {}).items()
            if key in {"nid_last4", "nid", "dob", "phone_last4"}
        ]
        agent_text = "\n".join(
            str(t.get("content") or "") for t in self.transcript if t.get("role") == "assistant"
        )
        raw_text = "\n".join(self.raw_agent_chunks) if self.raw_agent_chunks else agent_text
        whole_text = "\n".join(str(t.get("content") or "") for t in self.transcript)
        return rw.compute_reward(
            rw.RewardInput(
                final_db=self.db,
                expected_db_hash=self.task.final_db_hash,
                required_outputs=list(self.task.required_outputs),
                forbidden_actions=list(self.task.forbidden_actions),
                expected_tool_names=[a.tool for a in self.task.expected_actions],
                actual_tool_names=list(self.calls),
                agent_text=agent_text,
                conversation_text=whole_text,
                expected_script=self.profile.script,
                tool_result_numbers=numbers,
                kyc_values=values,
                write_tool_names=sorted(
                    name for name, spec in self.domain.tools.items() if spec.mutating
                ),
                raw_agent_text=raw_text,
            ),
            self.weights,
        )


def build_grpo_prompt_row(
    domain_name: str,
    task: Any,
    condition_id: str = "C2",
    *,
    root: Path = DOMAINS,
    with_think: bool = False,
    include_kyc_turn: bool = True,
) -> dict[str, Any]:
    """Build a GRPO prompt record (messages + OpenAI tool schemas + metadata)."""
    import export_sft as es

    domain = load_domain(domain_name, root=root)
    condition = get_condition(condition_id)
    profile = _profile_for(task, condition)
    policy = domain.policy_bn if condition.policy_lang == "bn" else domain.policy_en
    system_prompt = build_agent_system_prompt(domain.name, policy, domain.tools)
    if with_think:
        system_prompt += THINK_SYSTEM_INSTRUCTIONS

    script_key = es._script_key(profile)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": es._render_user(task, profile, variant=0)},
    ]
    facts = es._known_facts(task)
    if include_kyc_turn and task.expected_actions and facts:
        messages.append(
            {
                "role": "assistant",
                "content": es._localize(es._pick(es._KYC[script_key], task.id), script_key),
            }
        )
        if "nid" in facts and "dob" in facts:
            fact_text = es._pick(es._FACTS[script_key], task.id).format(**facts)
        else:
            fact_text = es._pick(es._FALLBACK_FACTS[script_key], task.id)
        messages.append({"role": "user", "content": es._localize(fact_text, script_key)})

    tools = [spec.openai_schema(lang=condition.tool_desc_lang) for spec in domain.tools.values()]
    return {
        "domain_name": domain_name,
        "task_id": task.id,
        "condition": condition.id,
        "messages": messages,
        "tools": tools,
    }


def evaluate_completion_in_env(
    domain_name: str,
    task: Any,
    condition_id: str,
    completion: str,
    *,
    root: Path = DOMAINS,
    weights: rw.RewardWeights | None = None,
    max_steps: int = 30,
    prior_messages: list[dict[str, Any]] | None = None,
) -> dict[str, float]:
    """Execute predicted tool calls inside a fresh ``BanglaTauGymEnv`` and score it."""
    env = BanglaTauGymEnv(
        domain_name,
        task,
        condition_id,
        root=root,
        weights=weights,
        max_steps=max_steps,
    )
    env.reset()
    if prior_messages:
        for msg in prior_messages:
            if msg.get("role") in {"user", "assistant"}:
                env.transcript.append(
                    {"role": str(msg["role"]), "content": str(msg.get("content") or "")}
                )
    calls, visible_text = parse_completion_tool_calls(completion)
    for idx, call in enumerate(calls):
        if env.done:
            break
        raw_chunk = completion if idx == 0 else None
        env.step(call, raw_agent_text=raw_chunk)
    if not env.done:
        env.step(
            None,
            agent_text=visible_text,
            raw_agent_text=completion if not calls else None,
        )
    return env.last_reward
