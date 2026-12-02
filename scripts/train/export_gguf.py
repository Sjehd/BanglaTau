"""Export a trained BanglaTau LoRA adapter to GGUF + Ollama Modelfile.

Supports ``--dry-run`` on CPU so the Modelfile generation and CLI flags are
testable without GPU weights or ``unsloth`` installed.

Usage::

    python scripts/train/export_gguf.py \
      --model-dir train/models/t4_grpo \
      --out-dir exports/banglatau-agent \
      --quant q4_k_m \
      --ollama-tag banglatau-agent:v1
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

DEFAULT_NUM_CTX = 16384


def _resolve(path: str | Path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


def render_modelfile(gguf_filename: str, *, num_ctx: int = DEFAULT_NUM_CTX) -> str:
    """Build an Ollama Modelfile matching BanglaTau's 16k context requirement."""
    if num_ctx < DEFAULT_NUM_CTX:
        raise ValueError(f"num_ctx must be >= {DEFAULT_NUM_CTX}, got {num_ctx}")
    return (
        f"FROM ./{gguf_filename}\n"
        f"PARAMETER num_ctx {num_ctx}\n"
        "PARAMETER temperature 0.0\n"
        "PARAMETER top_p 0.9\n"
    )


def export_to_gguf(
    model_dir: Path,
    out_dir: Path,
    *,
    quant: str = "q4_k_m",
    max_seq_length: int = DEFAULT_NUM_CTX,
    num_ctx: int = DEFAULT_NUM_CTX,
    ollama_tag: str | None = None,
    create_ollama: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Export LoRA checkpoint via Unsloth, write Ollama Modelfile, and optionally register."""
    out_dir.mkdir(parents=True, exist_ok=True)
    gguf_name = f"unsloth.{quant.upper()}.gguf"
    modelfile_path = out_dir / "Modelfile"
    modelfile_path.write_text(render_modelfile(gguf_name, num_ctx=num_ctx), encoding="utf-8")

    summary: dict[str, Any] = {
        "model_dir": str(model_dir),
        "out_dir": str(out_dir),
        "quant": quant,
        "modelfile": str(modelfile_path),
        "ollama_tag": ollama_tag or "",
        "dry_run": dry_run,
    }
    if dry_run:
        return summary

    try:
        from unsloth import FastLanguageModel
    except ImportError as exc:
        raise SystemExit(
            "[export_gguf] unsloth is required for GGUF export on GPU/Linux hosts"
        ) from exc

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=str(model_dir),
        max_seq_length=max_seq_length,
        load_in_4bit=True,
    )
    model.save_pretrained_gguf(str(out_dir), tokenizer, quantization_method=quant)

    ggufs = sorted(out_dir.glob("*.gguf"))
    if ggufs:
        modelfile_path.write_text(
            render_modelfile(ggufs[0].name, num_ctx=num_ctx), encoding="utf-8"
        )
        summary["gguf"] = str(ggufs[0])

    if create_ollama and ollama_tag:
        ollama_bin = shutil.which("ollama")
        if not ollama_bin:
            raise SystemExit("[export_gguf] 'ollama' binary not found in PATH")
        subprocess.run(
            [ollama_bin, "create", ollama_tag, "-f", str(modelfile_path)],
            check=True,
        )
        summary["ollama_created"] = True
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path("train/models/t4_grpo"))
    parser.add_argument("--out-dir", type=Path, default=Path("exports/banglatau-agent"))
    parser.add_argument("--quant", default="q4_k_m")
    parser.add_argument("--max-seq-length", type=int, default=DEFAULT_NUM_CTX)
    parser.add_argument("--num-ctx", type=int, default=DEFAULT_NUM_CTX)
    parser.add_argument("--ollama-tag", default="banglatau-agent:v1")
    parser.add_argument("--create-ollama", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    result = export_to_gguf(
        _resolve(args.model_dir),
        _resolve(args.out_dir),
        quant=args.quant,
        max_seq_length=args.max_seq_length,
        num_ctx=args.num_ctx,
        ollama_tag=args.ollama_tag,
        create_ollama=args.create_ollama,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
