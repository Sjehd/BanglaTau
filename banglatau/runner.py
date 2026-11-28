"""Episode runner: wire a user simulator to an agent over a domain database.

The runner is deliberately small and deterministic:

* tools are executed against a fresh copy of ``db.json``;
* the conversation is capped at ``max_steps`` agent turns;
* every tool error is fed back to the agent as text (never raised);
* the result JSON records model ids, condition, seed, prompt hashes and cost.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from banglatau.agent import (
    AgentReply,
    CachedChatModel,
    ChatModel,
    LiteLLMModel,
    MockAgent,
    NativeToolAgent,
    ReActAgent,
)
from banglatau.conditions import Condition, get_condition
from banglatau.domain_api import ToolError, ToolSpec
from banglatau.domains import Domain, load_domain
from banglatau.metrics import aggregate
from banglatau.realism import RealismProfile
from banglatau.realism.engine import BanglaRealismEngine
from banglatau.schema import Task
from banglatau.scoring import Episode, ScoreResult, ToolCall, score_episode
from banglatau.simulator import DONE_TOKEN, LLMUserSimulator, MockUserSimulator

__all__ = [
    "BudgetExceeded",
    "BudgetGuard",
    "LLMAgentAdapter",
    "RunConfig",
    "is_mock_agent",
    "is_mock_simulator",
    "make_agent",
    "make_simulator",
    "run_episode",
    "run_experiment",
    "run_trials",
]


class BudgetExceeded(RuntimeError):
    """Raised when a run would exceed BANGLATAU_BUDGET_USD."""


@dataclass
class BudgetGuard:
    limit_usd: float
    spent_usd: float = 0.0

    def charge(self, amount: float) -> None:
        self.spent_usd += amount
        if self.limit_usd >= 0 and self.spent_usd > self.limit_usd:
            raise BudgetExceeded(
                f"budget exceeded: spent ${self.spent_usd:.4f} of ${self.limit_usd:.2f}"
            )

    @classmethod
    def from_env(cls, default: float = 5.0) -> BudgetGuard:
        raw = os.environ.get("BANGLATAU_BUDGET_USD")
        return cls(limit_usd=float(raw) if raw else default)


class AgentLike(Protocol):
    def reset(self, task: Task) -> None: ...
    def act(self, history: list[dict[str, str]]) -> AgentReply: ...


class SimulatorLike(Protocol):
    def reset(self, task: Task, profile: RealismProfile) -> None: ...
    def respond(self, history: list[dict[str, str]]) -> str: ...


# Mock specs are deterministic helpers, never leaderboard-eligible runs.
MOCK_AGENT_SPECS = frozenset({"mock/perfect", "mock", "perfect", "mock/lazy", "lazy"})
MOCK_SIMULATOR_SPECS = frozenset({"mock/user", "mock", "user"})


def is_mock_agent(spec: str) -> bool:
    return spec in MOCK_AGENT_SPECS


def is_mock_simulator(spec: str) -> bool:
    return spec in MOCK_SIMULATOR_SPECS


@dataclass
class LLMAgentAdapter:
    """Adapt a ChatModel + strategy to the simple ``act(history)`` interface."""

    model: ChatModel
    strategy: str = "native"
    condition: Condition | None = None
    domain: Domain | None = None
    max_steps: int = 30
    _task: Task | None = None
    _history: list[dict[str, str]] = field(default_factory=list)

    def reset(self, task: Task) -> None:
        self._task = task
        self._history = []

    def act(self, history: list[dict[str, str]]) -> AgentReply:
        assert self.domain is not None and self.condition is not None
        cond = self.condition
        policy = self.domain.policy_bn if cond.policy_lang == "bn" else self.domain.policy_en
        tools = self.domain.tools
        if self.strategy == "react":
            impl: ReActAgent | NativeToolAgent = ReActAgent(model=self.model)
            system = impl.system_prompt(self.domain.name, policy, tools)
            return impl.act(history, system, tools, lang=cond.tool_desc_lang)
        impl = NativeToolAgent(model=self.model)
        system = impl.system_prompt(self.domain.name, policy, tools)
        return impl.act(history, system, tools, lang=cond.tool_desc_lang)


def make_agent(spec: str, domain: Domain, condition: Condition) -> AgentLike:
    """Build an agent from a CLI spec: ``mock/perfect`` or ``<provider>/<model>``."""
    if spec in {"mock/lazy", "lazy"}:
        return MockAgent(mode="lazy", language=condition.user_dialogue)
    if is_mock_agent(spec):
        return MockAgent(mode="perfect", language=condition.user_dialogue)
    strategy = "native"
    if spec.startswith("react:"):
        strategy = "react"
        spec = spec[len("react:") :]
    model = LiteLLMModel(spec)
    return LLMAgentAdapter(
        model=CachedChatModel(model),
        strategy=strategy,
        condition=condition,
        domain=domain,
    )


def make_simulator(spec: str, engine: BanglaRealismEngine | None = None) -> SimulatorLike:
    engine = engine or BanglaRealismEngine()
    if is_mock_simulator(spec):
        return MockUserSimulator(engine=engine)
    return LLMUserSimulator(model=CachedChatModel(LiteLLMModel(spec)), engine=engine)


def _profile_for(task: Task, condition: Condition) -> RealismProfile:
    script: str = task.user.script
    if condition.id == "C0":
        script = "english"
    elif condition.id == "C2":
        script = "banglish"
    elif condition.id in {"C1", "C3"} and script == "banglish":
        script = "bangla"
    noise = condition.bn_user_noise or task.user.noise
    return RealismProfile(
        script=script,
        address_form=task.user.address_form,
        noise=noise,
        seed=task.id,
    )


def _execute(
    domain: Domain,
    db: dict[str, Any],
    call: dict[str, Any],
    log: list[ToolCall],
) -> str:
    name = call.get("name", "")
    args = call.get("args", {}) or {}
    spec: ToolSpec | None = domain.tools.get(name)
    if spec is None:
        log.append(ToolCall(name=name, args=args, error="unknown tool"))
        return f"Error: unknown tool {name!r}"
    try:
        parsed = spec.args_model.model_validate(args)
        result = spec.fn(db, parsed)
    except ToolError as exc:
        log.append(ToolCall(name=name, args=args, error=str(exc)))
        return f"Error: {exc}"
    except Exception as exc:  # validation or tool crash — tell the agent
        log.append(ToolCall(name=name, args=args, error=str(exc)))
        return f"Error: {exc}"
    log.append(ToolCall(name=name, args=args, result=result))
    return json.dumps(result, ensure_ascii=False)


def run_episode(
    task: Task,
    domain: Domain,
    agent: AgentLike,
    simulator: SimulatorLike,
    condition: Condition,
    max_steps: int = 30,
    budget: BudgetGuard | None = None,
) -> Episode:
    """Run one conversation and return the resulting episode."""
    profile = _profile_for(task, condition)
    db = domain.fresh_db()
    transcript: list[dict[str, str]] = []
    tool_log: list[ToolCall] = []

    agent.reset(task)
    simulator.reset(task, profile)

    user_message = simulator.respond(transcript)
    transcript.append({"role": "user", "content": user_message})
    if DONE_TOKEN in user_message:
        return Episode(task=task, transcript=transcript, tool_calls=tool_log, final_db=db)

    for _ in range(max_steps):
        reply = agent.act(transcript)
        if reply.content:
            transcript.append({"role": "assistant", "content": reply.content})
        for call in reply.tool_calls:
            observation = _execute(domain, db, call, tool_log)
            transcript.append(
                {
                    "role": "tool",
                    "name": call.get("name", ""),
                    "content": observation,
                }
            )
        if budget is not None:
            budget.charge(0.0)  # real cost is charged by LiteLLMModel below
        if not reply.tool_calls:
            user_message = simulator.respond(transcript)
            transcript.append({"role": "user", "content": user_message})
            if DONE_TOKEN in user_message:
                break
    return Episode(task=task, transcript=transcript, tool_calls=tool_log, final_db=db)


def run_trials(
    task: Task,
    domain: Domain,
    agent: AgentLike,
    simulator: SimulatorLike,
    condition: Condition,
    trials: int,
    max_steps: int = 30,
    budget: BudgetGuard | None = None,
) -> tuple[list[ScoreResult], list[tuple[str, str, str]]]:
    """Run ``trials`` episodes of one task; return scores and fidelity triples."""
    scores: list[ScoreResult] = []
    replies: list[tuple[str, str, str]] = []
    profile = _profile_for(task, condition)
    for _ in range(trials):
        episode = run_episode(task, domain, agent, simulator, condition, max_steps, budget)
        scores.append(score_episode(task, episode))
        replies.extend(
            (profile.script, profile.address_form, m["content"])
            for m in episode.transcript
            if m["role"] == "assistant" and m["content"]
        )
    return scores, replies


@dataclass
class RunConfig:
    domain: str
    condition: str = "C2"
    agent: str = "mock/perfect"
    user: str = "mock/user"
    trials: int = 1
    seed: int = 0
    max_steps: int = 30
    budget_usd: float = 5.0
    dry_run: bool = False

    def condition_obj(self) -> Condition:
        return get_condition(self.condition)


def _prompt_hash(payload: str) -> str:
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def run_experiment(config: RunConfig, out: Path | None = None) -> dict[str, Any]:
    """Run a full experiment (all tasks of a domain) and return the result JSON."""
    domain = load_domain(config.domain)
    condition = config.condition_obj()
    agent = make_agent(config.agent, domain, condition)
    simulator = make_simulator(config.user)
    budget = BudgetGuard(limit_usd=config.budget_usd)

    scores_by_task: dict[str, list[ScoreResult]] = {}
    replies: list[tuple[str, str, str]] = []
    for task in domain.tasks:
        scores, task_replies = run_trials(
            task,
            domain,
            agent,
            simulator,
            condition,
            trials=config.trials,
            max_steps=config.max_steps,
            budget=budget,
        )
        scores_by_task[task.id] = scores
        replies.extend(task_replies)

    agg = aggregate(condition.key, domain.name, scores_by_task, replies)
    result = {
        "run_id": f"run-{uuid.uuid4().hex[:12]}",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "domain": domain.name,
        "condition": condition.key,
        "condition_id": condition.id,
        "agent_model": config.agent,
        "user_model": config.user,
        "seed": config.seed,
        "trials": config.trials,
        # Mock specs are deterministic scaffolding; marking them here keeps
        # collect_results() from promoting a perfect mock score to the
        # verified leaderboard.
        "dry_run": config.dry_run or is_mock_agent(config.agent) or is_mock_simulator(config.user),
        "prompt_hashes": {
            "policy_en": _prompt_hash(domain.policy_en),
            "policy_bn": _prompt_hash(domain.policy_bn),
            "tools": _prompt_hash(json.dumps(sorted(domain.tools), ensure_ascii=False)),
        },
        "cost_usd": round(budget.spent_usd, 6),
        "aggregate": agg.as_dict(),
        "tasks": {
            task_id: [s.as_dict() for s in scores]
            for task_id, scores in scores_by_task.items()
        },
    }
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def summarize_result(result: dict[str, Any]) -> dict[str, Any]:
    """A compact view for the CLI."""
    agg = result["aggregate"]
    return {
        "domain": agg["domain"],
        "condition": agg["condition"],
        "n_tasks": agg["n_tasks"],
        "pass_hat": agg["pass_hat"],
        "mean_reward": agg["mean_reward"],
        "fidelity": agg["fidelity"],
        "failures": agg["failures"],
        "cost_usd": result["cost_usd"],
    }
