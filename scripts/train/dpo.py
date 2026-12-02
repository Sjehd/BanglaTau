"""Phase 6c: DPO starting from the Phase 6b SFT adapter.

Heavy imports are lazy. ``--dry-run`` verifies pair provenance on CPU.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for path in (HERE, ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from chat_template import to_openai_calls, to_openai_tools  # noqa: E402
from model_card import file_sha256, write_model_card  # noqa: E402
from sft_logic import read_jsonl  # noqa: E402

DEFAULT_CONFIG = ROOT / "train" / "configs" / "dpo.yaml"


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise SystemExit("[dpo] PyYAML missing; install '.[train]'") from exc
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _resolve(path: str | Path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


def _convert_messages(system: str, turns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    msgs: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for msg in turns:
        converted = dict(msg)
        if converted.get("tool_calls"):
            converted["tool_calls"] = to_openai_calls(converted["tool_calls"])
        msgs.append(converted)
    return msgs


def format_dpo_row(row: dict[str, Any], tokenizer: Any) -> dict[str, str]:
    """Render a DPO pair into ``{prompt, chosen, rejected}`` strings via chat template."""
    system = str(row.get("system") or "")
    chosen_msgs = _convert_messages(system, list(row["chosen"]))
    rejected_msgs = _convert_messages(system, list(row["rejected"]))
    tools = to_openai_tools(
        [{"type": "function", "function": {"name": n}} for n in row.get("tool_names", [])]
    )

    prefix_len = 0
    limit = min(len(chosen_msgs), len(rejected_msgs))
    while prefix_len < limit and chosen_msgs[prefix_len] == rejected_msgs[prefix_len]:
        prefix_len += 1
    # Keep at least system + opening user message in the prompt when possible,
    # and avoid leaving both chosen and rejected empty.
    prefix_len = max(1, min(prefix_len, len(chosen_msgs) - 1, len(rejected_msgs) - 1))
    while prefix_len > 1 and chosen_msgs[prefix_len - 1].get("role") == "assistant":
        prefix_len -= 1

    prompt_str = tokenizer.apply_chat_template(
        chosen_msgs[:prefix_len],
        tools=tools,
        tokenize=False,
        add_generation_prompt=True,
    )
    chosen_full = tokenizer.apply_chat_template(
        chosen_msgs,
        tools=tools,
        tokenize=False,
        add_generation_prompt=False,
    )
    rejected_full = tokenizer.apply_chat_template(
        rejected_msgs,
        tools=tools,
        tokenize=False,
        add_generation_prompt=False,
    )
    chosen_str = (
        chosen_full[len(prompt_str) :] if chosen_full.startswith(prompt_str) else chosen_full
    )
    rejected_str = (
        rejected_full[len(prompt_str) :] if rejected_full.startswith(prompt_str) else rejected_full
    )
    return {"prompt": prompt_str, "chosen": chosen_str, "rejected": rejected_str}


def _train(config: dict[str, Any]) -> None:
    """Load TRL + PEFT (or Unsloth) only on a GPU host."""
    from datasets import Dataset
    from trl import DPOConfig, DPOTrainer

    adapter_dir = _resolve(config.get("sft_adapter_dir", "train/models/sft"))
    output_dir = str(_resolve(config.get("output_dir", "train/models/dpo")))
    use_unsloth = bool(config.get("use_unsloth", False))
    max_length = int(config.get("max_length", 2048))

    if use_unsloth:
        from unsloth import FastLanguageModel, PatchDPOTrainer, is_bfloat16_supported

        PatchDPOTrainer()
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=str(adapter_dir),
            max_seq_length=max_length,
            dtype=None,
            load_in_4bit=bool(config.get("load_in_4bit", True)),
        )
        fp16 = not is_bfloat16_supported()
        bf16 = is_bfloat16_supported()
    else:
        import torch
        from peft import PeftConfig, PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        peft_cfg = PeftConfig.from_pretrained(str(adapter_dir))
        base = config.get("base_model") or peft_cfg.base_model_name_or_path
        tokenizer = AutoTokenizer.from_pretrained(base, trust_remote_code=False)
        model = AutoModelForCausalLM.from_pretrained(
            base,
            load_in_4bit=bool(config.get("load_in_4bit", True)),
            torch_dtype=torch.bfloat16 if config.get("bf16", True) else None,
        )
        model = PeftModel.from_pretrained(model, str(adapter_dir), is_trainable=True)
        fp16 = False
        bf16 = bool(config.get("bf16", True))

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    pairs_path = _resolve(config.get("pairs_path", "train/dpo/pairs.jsonl"))
    rows = read_jsonl(pairs_path)
    oversample = int(config.get("oversample_c2_c3", 1))
    if oversample > 1:
        expanded: list[dict[str, Any]] = []
        for row in rows:
            repeat = oversample if row.get("condition") in {"C2", "C3"} else 1
            for _ in range(repeat):
                expanded.append(row)
        rows = expanded

    dataset = Dataset.from_list([format_dpo_row(row, tokenizer) for row in rows])
    args = DPOConfig(
        output_dir=output_dir,
        beta=float(config.get("beta", 0.1)),
        learning_rate=float(config.get("learning_rate", 5e-5)),
        num_train_epochs=float(config.get("epochs", 1)),
        per_device_train_batch_size=int(config.get("per_device_batch_size", 1)),
        gradient_accumulation_steps=int(config.get("gradient_accumulation_steps", 8)),
        max_length=max_length,
        max_prompt_length=int(config.get("max_prompt_length", 1536)),
        fp16=fp16,
        bf16=bf16,
        optim=str(config.get("optim", "adamw_8bit" if use_unsloth else "adamw_torch")),
        lr_scheduler_type=str(config.get("lr_scheduler_type", "cosine")),
        report_to=[],
        seed=int(config.get("seed", 20261129)),
    )
    trainer_kwargs: dict[str, Any] = {
        "model": model,
        "ref_model": None,  # TRL uses the PEFT adapter as an implicit reference
        "args": args,
        "train_dataset": dataset,
        "peft_config": None,
    }
    if "processing_class" in DPOTrainer.__init__.__code__.co_varnames:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer

    trainer = DPOTrainer(**trainer_kwargs)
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
    pairs_path = _resolve(config.get("pairs_path", "train/dpo/pairs.jsonl"))
    pairs = read_jsonl(pairs_path)
    type_counts = Counter(str(pair.get("pair_type")) for pair in pairs)
    data = {
        "pairs_file": file_sha256(pairs_path),
        "pairs": len(pairs),
        "pair_types": dict(sorted(type_counts.items())),
        "starts_from": str(config.get("sft_adapter_dir")),
        "status": "dry_run" if args.dry_run else "trained",
    }
    out_dir = args.model_card_dir or _resolve(config.get("output_dir", "train/models/dpo"))
    if not args.dry_run:
        _train(config)
    card = write_model_card(
        out_dir,
        stage="dpo",
        base_model=config["base_model"],
        data=data,
        hyperparams={k: v for k, v in config.items() if k != "base_model"},
        seed=int(config.get("seed", 20261129)),
        root=ROOT,
    )
    print(
        json.dumps(
            {"pairs": len(pairs), "dry_run": args.dry_run, "model_card": str(card)},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
