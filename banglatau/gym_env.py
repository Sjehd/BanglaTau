"""Verifiable RL Gym Environment (`banglatau/gym_env.py`, `BanglaTau v3.0+`).

Provides a clean `reset()` / `step()` environment strictly backed by `train/`
with a hard anti-contamination guardrail (`allow_eval=False`): attempting to
instantiate `BanglaTauRLGym` on `domains/` or `eval/` raises `PermissionError`.

Supports both:
* `reward_mode="sparse"` — binary τ-bench task reward `{0.0, 1.0}`
* `reward_mode="shaped"` — verifiable dense breakdown:
  `tool_syntax_ok`, `policy_safe`, `db_state_match`, `language_fidelity`, `total`
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from banglatau.conditions import get_condition
from banglatau.domain_api import ToolError, ToolSpec
from banglatau.domains import Domain, load_domain
from banglatau.hashing import joint_state_hash
from banglatau.metrics import address_form_match, numeral_consistency, script_match
from banglatau.paths import repo_root
from banglatau.runner import _profile_for
from banglatau.schema import Task
from banglatau.scoring import match_required_outputs

__all__ = ["BanglaTauRLGym", "ShapedReward"]

RewardMode = Literal["sparse", "shaped"]


@dataclass(frozen=True)
class ShapedReward:
    sparse_reward: float
    tool_syntax_ok: float
    policy_safe: float
    db_state_match: float
    language_fidelity: float
    outputs_ok: float
    total: float

    def as_dict(self) -> dict[str, float]:
        return {
            "sparse_reward": self.sparse_reward,
            "tool_syntax_ok": self.tool_syntax_ok,
            "policy_safe": self.policy_safe,
            "db_state_match": self.db_state_match,
            "language_fidelity": self.language_fidelity,
            "outputs_ok": self.outputs_ok,
            "total": self.total,
        }


def _assert_train_only_root(root: Path, *, allow_eval: bool) -> Path:
    resolved = root.expanduser().resolve()
    if allow_eval:
        raise PermissionError(
            "BanglaTauRLGym hard guardrail: allow_eval=True is forbidden; RL training may only read train/."
        )
    rroot = repo_root().resolve()
    eval_roots = (rroot / "domains", rroot / "eval", rroot / "banglatau" / "domains")
    for er in eval_roots:
        er_res = er.resolve()
        if resolved == er_res or resolved.is_relative_to(er_res):
            raise PermissionError(
                f"BanglaTauRLGym blocked eval root {resolved}: RL environments must load strictly from train/."
            )
    return resolved


class BanglaTauRLGym:
    """CPU-fast, zero-GPU verifiable RL environment backed strictly by `train/domains`."""

    def __init__(
        self,
        domain_name: str,
        *,
        task_index: int = 0,
        condition_id: str = "C2",
        reward_mode: RewardMode = "shaped",
        train_domains_root: Path | None = None,
        allow_eval: bool = False,
        max_steps: int = 20,
    ) -> None:
        default_train = repo_root() / "train" / "domains"
        self.root = _assert_train_only_root(train_domains_root or default_train, allow_eval=allow_eval)
        self.domain: Domain = load_domain(domain_name, root=self.root)
        if not self.domain.tasks:
            raise ValueError(f"train domain {domain_name!r} has no tasks")
        self.task: Task = self.domain.tasks[task_index % len(self.domain.tasks)]
        self.condition = get_condition(condition_id)
        self.profile = _profile_for(self.task, self.condition)
        self.reward_mode: RewardMode = reward_mode
        self.max_steps = max_steps

        self.db: dict[str, Any] = {}
        self.transcript: list[dict[str, str]] = []
        self.called_tools: list[str] = []
        self.syntax_errors: int = 0
        self.step_count: int = 0
        self.done: bool = False

    def reset(self, *, task_index: int | None = None) -> dict[str, Any]:
        if task_index is not None:
            self.task = self.domain.tasks[task_index % len(self.domain.tasks)]
            self.profile = _profile_for(self.task, self.condition)
        self.db = self.domain.fresh_db()
        self.transcript = [{"role": "user", "content": self.task.user.instructions}]
        self.called_tools = []
        self.syntax_errors = 0
        self.step_count = 0
        self.done = False
        return self._observation()

    def _observation(self) -> dict[str, Any]:
        return {
            "task_id": self.task.id,
            "domain": self.domain.name,
            "condition": self.condition.id,
            "step": self.step_count,
            "done": self.done,
            "transcript": list(self.transcript),
        }

    def step(
        self,
        action: dict[str, Any] | None,
        *,
        reply_text: str = "",
    ) -> tuple[dict[str, Any], float, bool, dict[str, Any]]:
        """Execute one tool action `{"name": ..., "args": {...}}` or terminate with `action=None`."""
        if self.done:
            raise RuntimeError("episode already done; call reset() first")
        self.step_count += 1
        if reply_text:
            self.transcript.append({"role": "assistant", "content": reply_text})

        if action is not None:
            name = str(action.get("name") or action.get("tool") or "")
            args = action.get("args")
            if not isinstance(args, dict):
                self.syntax_errors += 1
                obs_str = "Error: tool args must be a JSON object"
            else:
                spec: ToolSpec | None = self.domain.tools.get(name)
                if spec is None:
                    self.syntax_errors += 1
                    obs_str = f"Error: unknown tool {name!r}"
                else:
                    try:
                        parsed = spec.args_model.model_validate(args)
                        res = spec.fn(self.db, parsed)
                        obs_str = json.dumps(res, ensure_ascii=False, sort_keys=True)
                    except ToolError as exc:
                        obs_str = f"Error: {exc}"
                    except Exception as exc:
                        self.syntax_errors += 1
                        obs_str = f"Error: {exc}"
            self.called_tools.append(name)
            self.transcript.append({"role": "tool", "name": name, "content": obs_str})
            if self.step_count >= self.max_steps:
                self.done = True
                sr = self.compute_reward()
                val = sr.sparse_reward if self.reward_mode == "sparse" else sr.total
                return self._observation(), val, True, {"reward_breakdown": sr.as_dict()}
            return self._observation(), 0.0, False, {"tool_observation": obs_str}

        self.done = True
        sr = self.compute_reward()
        val = sr.sparse_reward if self.reward_mode == "sparse" else sr.total
        return self._observation(), val, True, {"reward_breakdown": sr.as_dict()}

    def compute_reward(self) -> ShapedReward:
        db_ok = float(joint_state_hash(self.db) == self.task.final_db_hash)
        agent_text = "\n".join(
            m["content"] for m in self.transcript if m.get("role") == "assistant"
        )
        missing = match_required_outputs(self.task.required_outputs, agent_text)
        out_ok = float(not missing)
        forb = set(self.task.forbidden_actions)
        policy_ok = float(not any(t in forb for t in self.called_tools))
        syntax_ok = float(self.syntax_errors == 0)

        if agent_text.strip():
            s_ok = float(script_match(self.profile.script, agent_text))
            a_ok = float(address_form_match(self.profile.address_form, agent_text))
            n_ok = float(numeral_consistency(agent_text))
            fid = round((s_ok + a_ok + n_ok) / 3.0, 4)
        else:
            fid = 0.0

        sparse = float(db_ok == 1.0 and out_ok == 1.0 and policy_ok == 1.0)
        if policy_ok == 0.0:
            total = -0.5
        else:
            total = round(
                0.50 * db_ok + 0.25 * out_ok + 0.10 * syntax_ok + 0.15 * fid,
                4,
            )
        return ShapedReward(
            sparse_reward=sparse,
            tool_syntax_ok=syntax_ok,
            policy_safe=policy_ok,
            db_state_match=db_ok,
            language_fidelity=fid,
            outputs_ok=out_ok,
            total=total,
        )
