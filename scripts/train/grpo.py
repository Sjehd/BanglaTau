"""Phase 6d: multi-turn GRPO on BanglaTau-Train tasks.

Why TRL GRPO: among TRL, verl and OpenPipe ART, TRL's GRPOTrainer exposes the
smallest customisation surface for **multi-turn tool use** — a reward function
can be supplied directly and generation can be driven by our own
``BanglaTauGymEnv`` rollout loop, so each action is executed against a fresh DB
copy and the reward is the rule-based value from ``reward.py``. verl and ART
require separate rollout services/checkpoint converters that add infrastructure
without improving a 7B single-node QLoRA setup.

Heavy imports are lazy; ``--dry-run`` performs real CPU rollouts with a
deterministic mock policy and reports rewards (no model weights needed).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Protocol

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for path in (HERE, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import grpo_env as genv  # noqa: E402
import reward as rw  # noqa: E402
from model_card import write_model_card  # noqa: E402

DEFAULT_CONFIG = ROOT / "train" / "configs" / "grpo.yaml"


class Policy(Protocol):
    def act(self, observation: dict[str, Any], turns: int) -> tuple[str, dict[str, Any] | None]:
        """Return assistant text and one tool call, or None to end the episode."""


class GoldenPolicy:
    """Deterministic CPU policy that replays the task's golden actions."""

    def __init__(self, task: Any) -> None:
        self.task = task
        self.index = 0
        self.final_sent = False

    def act(self, observation: dict[str, Any], turns: int) -> tuple[str, dict[str, Any] | None]:
        actions = self.task.expected_actions
        if self.index >= len(actions):
            self.final_sent = True
            text = "Done. " + ", ".join(self.task.required_outputs)
            return text, None
        action = actions[self.index]
        self.index += 1
        return "Checking the records.", {"name": action.tool, "args": dict(action.args)}


def rollout(env: genv.BanglaTauGymEnv, policy: Policy, max_steps: int) -> dict[str, Any]:
    """Run one multi-turn episode and return its reward components."""
    env.reset()
    for turn in range(max_steps):
        observation = env.observe()
        text, call = policy.act(observation, turn)
        _, _, done, _ = env.step(call, agent_text=text)
        if done:
            break
    if not env.done:
        env.step(None, agent_text="")
    return env.last_reward


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise SystemExit("[grpo] PyYAML missing; install '.[train]'") from exc
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _resolve(path: str | Path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


def _tasks(config: dict[str, Any]) -> list[tuple[str, Any]]:
    out: list[tuple[str, Any]] = []
    raw_limit = config.get("dev_tasks_per_domain", 5)
    limit = int(raw_limit) if raw_limit is not None else 0
    for name in ("mfs", "fcommerce", "bank", "telecom", "utility_bill", "rideshare", "eticket"):
        domain = genv.load_domain(name, root=genv.DOMAINS)
        selected = domain.tasks[:limit] if limit > 0 else domain.tasks
        out.extend((name, task) for task in selected)
    return out


def build_grpo_rows(
    tasks: list[tuple[str, Any]],
    conditions: list[str],
    *,
    tokenizer: Any = None,
    root: Path = genv.DOMAINS,
    with_think: bool = False,
    oversample_c2_c3: int = 1,
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], tuple[str, Any, list[dict[str, Any]]]]]:
    """Build prompt rows for ``GRPOTrainer`` plus a lookup table for reward evaluation."""
    rows: list[dict[str, Any]] = []
    lookup: dict[tuple[str, str], tuple[str, Any, list[dict[str, Any]]]] = {}
    for domain_name, task in tasks:
        for condition in conditions:
            prompt_row = genv.build_grpo_prompt_row(
                domain_name,
                task,
                condition,
                root=root,
                with_think=with_think,
            )
            lookup[(task.id, condition)] = (domain_name, task, prompt_row["messages"])
            prompt_value: Any
            if tokenizer is not None:
                prompt_value = tokenizer.apply_chat_template(
                    prompt_row["messages"],
                    tools=prompt_row["tools"],
                    tokenize=False,
                    add_generation_prompt=True,
                )
            else:
                prompt_value = prompt_row["messages"]
            record = {
                "prompt": prompt_value,
                "domain_name": domain_name,
                "task_id": task.id,
                "condition": condition,
            }
            repeat = oversample_c2_c3 if condition in {"C2", "C3"} and oversample_c2_c3 > 1 else 1
            for _ in range(repeat):
                rows.append(dict(record))
    return rows, lookup


def make_env_reward_fn(
    lookup: dict[tuple[str, str], tuple[str, Any, list[dict[str, Any]]]],
    *,
    weights: rw.RewardWeights | None = None,
    root: Path = genv.DOMAINS,
    max_steps: int = 30,
):
    """Return a TRL ``GRPOTrainer`` reward function backed by ``BanglaTauGymEnv``."""

    def reward_fn(prompts: list[Any], completions: list[Any], **kwargs: Any) -> list[float]:
        task_ids = kwargs.get("task_id") or []
        conditions = kwargs.get("condition") or []
        rewards: list[float] = []
        for idx, completion in enumerate(completions):
            text = (
                completion[-1].get("content", "")
                if isinstance(completion, list) and completion
                else str(completion)
            )
            task_id = str(task_ids[idx]) if idx < len(task_ids) else ""
            condition = str(conditions[idx]) if idx < len(conditions) else "C0"
            entry = lookup.get((task_id, condition))
            if entry is None:
                rewards.append(0.0)
                continue
            domain_name, task, prior_messages = entry
            score = genv.evaluate_completion_in_env(
                domain_name,
                task,
                condition,
                text,
                root=root,
                weights=weights,
                max_steps=max_steps,
                prior_messages=prior_messages,
            )
            rewards.append(float(score["total"]))
        return rewards

    return reward_fn


def _train(config: dict[str, Any]) -> None:
    """GPU path: load TRL GRPO and fine-tune from the SFT+DPO adapter using ``BanglaTauGymEnv``."""
    from datasets import Dataset
    from trl import GRPOConfig, GRPOTrainer

    adapter = _resolve(config.get("sft_dpo_adapter_dir", "train/models/dpo"))
    output_dir = str(_resolve(config.get("output_dir", "train/models/grpo")))
    use_unsloth = bool(config.get("use_unsloth", False))
    max_seq_length = int(config.get("max_seq_length", 4096))

    if use_unsloth:
        from unsloth import FastLanguageModel

        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=str(adapter),
            max_seq_length=max_seq_length,
            load_in_4bit=bool(config.get("load_in_4bit", True)),
            fast_inference=bool(config.get("fast_inference", False)),
            gpu_memory_utilization=float(config.get("gpu_memory_utilization", 0.6)),
        )
    else:
        import torch
        from peft import PeftConfig, PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        peft_cfg = PeftConfig.from_pretrained(str(adapter))
        base = config.get("base_model") or peft_cfg.base_model_name_or_path
        tokenizer = AutoTokenizer.from_pretrained(base, trust_remote_code=False)
        model = AutoModelForCausalLM.from_pretrained(
            base,
            load_in_4bit=bool(config.get("load_in_4bit", True)),
            torch_dtype=torch.bfloat16 if config.get("bf16", True) else None,
        )
        model = PeftModel.from_pretrained(model, str(adapter), is_trainable=True)

    tasks = _tasks(config)
    conditions = [str(c) for c in config.get("conditions", ["C0", "C1", "C2", "C3"])]
    rows, lookup = build_grpo_rows(
        tasks,
        conditions,
        tokenizer=tokenizer,
        root=genv.DOMAINS,
        with_think=bool(config.get("with_think", False)),
        oversample_c2_c3=int(config.get("oversample_c2_c3", 1)),
    )
    dataset = Dataset.from_list(rows)
    weights = rw.RewardWeights.from_dict(config.get("reward_weights"))
    reward_fn = make_env_reward_fn(
        lookup,
        weights=weights,
        root=genv.DOMAINS,
        max_steps=int(config.get("max_steps", 30)),
    )

    args = GRPOConfig(
        output_dir=output_dir,
        learning_rate=float(config.get("learning_rate", 1e-5)),
        num_train_epochs=float(config.get("epochs", 1)),
        per_device_train_batch_size=int(config.get("per_device_batch_size", 1)),
        gradient_accumulation_steps=int(config.get("gradient_accumulation_steps", 4)),
        num_generations=int(config.get("num_generations", 4)),
        max_prompt_length=int(config.get("max_prompt_length", 2048)),
        max_completion_length=int(config.get("max_completion_length", 1024)),
        temperature=float(config.get("temperature", 0.9)),
        optim=str(config.get("optim", "paged_adamw_8bit" if use_unsloth else "adamw_torch")),
        report_to=[],
        seed=int(config.get("seed", 20261129)),
    )
    trainer_kwargs: dict[str, Any] = {
        "model": model,
        "args": args,
        "train_dataset": dataset,
        "reward_funcs": [reward_fn],
    }
    if "processing_class" in GRPOTrainer.__init__.__code__.co_varnames:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer

    trainer = GRPOTrainer(**trainer_kwargs)
    trainer.train()
    if use_unsloth:
        model.save_pretrained(output_dir)
        tokenizer.save_pretrained(output_dir)
    else:
        trainer.save_model(output_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--model-card-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    config = _load_yaml(args.config)
    weights = rw.RewardWeights.from_dict(config.get("reward_weights"))
    tasks = _tasks(config)
    conditions = [str(c) for c in config.get("conditions", ["C0"])]
    results: list[dict[str, Any]] = []
    for domain_name, task in tasks:
        for condition in conditions:
            env = genv.BanglaTauGymEnv(
                domain_name,
                task,
                condition,
                weights=weights,
                max_steps=int(config.get("max_steps", 30)),
            )
            reward = rollout(env, GoldenPolicy(task), int(config.get("max_steps", 30)))
            results.append({"task_id": task.id, "condition": condition, **reward})
    totals = [r["total"] for r in results]
    summary = {
        "episodes": len(results),
        "mean_reward": round(sum(totals) / max(1, len(totals)), 6),
        "successful": sum(1 for r in results if r["task_success"] == 1.0),
        "by_condition": dict(Counter(r["condition"] for r in results)),
    }
    if not args.dry_run:
        _train(config)
    out_dir = args.model_card_dir or _resolve(config.get("output_dir", "train/models/grpo"))
    card = write_model_card(
        out_dir,
        stage="grpo",
        base_model=config["base_model"],
        data={
            "cpu_rollout": summary,
            "status": "dry_run" if args.dry_run else "trained",
            "reward_weights": weights.__dict__,
        },
        hyperparams={k: v for k, v in config.items() if k not in {"base_model", "reward_weights"}},
        seed=int(config.get("seed", 20261129)),
        root=ROOT,
    )
    print(
        json.dumps(
            {"summary": summary, "dry_run": args.dry_run, "model_card": str(card)},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
