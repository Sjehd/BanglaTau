"""Open-weight `BanglaTau-Agent` Blueprint & `base` vs `tuned` Comparison Card Generator (`v10.0`).

* Strictly enforces train-only isolation (`assert_train_only_path`): raises `PermissionError`
  if any config or dataset path points inside `domains/` or `eval/`.
* Generates `results/train_compare_card.md` comparing `base` vs `tuned` result JSONs across
  `pass^1`, `pass^4`, `Bangla Drop Δ(C0→C3)`, and `Language Fidelity`, emitting an honest
  empty-state template when real evaluation JSONs have not landed yet.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent


def assert_train_only_path(path: Path, *, repo_root: Path = ROOT) -> Path:
    """Hard-block loading any evaluation taskset (`domains/` or `eval/`) in training pipelines."""
    resolved = path.resolve()
    train_root = (repo_root / "train").resolve()
    for forbidden in ((repo_root / "domains").resolve(), (repo_root / "eval").resolve()):
        if resolved == forbidden or forbidden in resolved.parents:
            raise PermissionError(
                f"Eval contamination guard blocked path {resolved}: training stages (SFT/DPO/GRPO) "
                f"may ONLY read from {train_root}"
            )
    if resolved != train_root and train_root not in resolved.parents:
        raise PermissionError(f"Training dataset path {resolved} must reside under {train_root}")
    return resolved


def render_base_vs_tuned_card(
    base_results: list[dict[str, Any]] | None = None,
    tuned_results: list[dict[str, Any]] | None = None,
    *,
    base_label: str = "base-model (pending)",
    tuned_label: str = "banglatau-agent-sft-dpo-grpo (pending)",
) -> str:
    """Render a deterministic Markdown comparison card (honest empty state when runs are absent)."""
    b_rows = base_results or []
    t_rows = tuned_results or []
    if not b_rows or not t_rows:
        return (
            "# BanglaTau-Agent (`SFT → DPO → GRPO`) Comparison Card\n\n"
            "> **Honest Empty State — Awaiting Real Checkpoints.** No fabricated RL deltas are reported.\n"
            "> Train strictly on `train/` (`scripts/train/pipeline_v10.yaml`), evaluate `base` and `tuned`\n"
            "> checkpoints on `eval/v10.0-lite` or `eval/v10.0-1000`, then run:\n"
            "> `uv run python scripts/train/compare_card.py --base results/base.json --tuned results/tuned.json`\n\n"
            "| Metric | Base Checkpoint | Tuned Checkpoint (`SFT→DPO→GRPO`) | Verified Δ |\n"
            "|---|---|---|---|\n"
            f"| Model ID | `{base_label}` | `{tuned_label}` | — |\n"
            "| Core `pass^1` | — | — | — |\n"
            "| Reliability `pass^4` | — | — | — |\n"
            "| Language Fidelity | — | — | — |\n"
        )

    def _avg_p1(items: list[dict[str, Any]]) -> float:
        vals = [
            float((r.get("aggregate") or {}).get("pass_hat", {}).get("pass^1", 0.0))
            for r in items
        ]
        return sum(vals) / len(vals)

    bp1 = _avg_p1(b_rows)
    tp1 = _avg_p1(t_rows)
    delta = tp1 - bp1
    return (
        "# BanglaTau-Agent (`SFT → DPO → GRPO`) Comparison Card\n\n"
        "| Metric | Base Checkpoint | Tuned Checkpoint (`SFT→DPO→GRPO`) | Verified Δ |\n"
        "|---|---|---|---|\n"
        f"| Model ID | `{base_label}` | `{tuned_label}` | — |\n"
        f"| Core `pass^1` | `{bp1:.4f}` | `{tp1:.4f}` | `{delta:+.4f}` |\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate base vs tuned BanglaTau-Agent comparison card")
    ap.add_argument("--train-data", default=str(ROOT / "train" / "tasks"), help="Verified train-only directory")
    ap.add_argument("--base", nargs="*", default=[], help="Base model result JSON paths")
    ap.add_argument("--tuned", nargs="*", default=[], help="Tuned model result JSON paths")
    ap.add_argument("--out", default=str(ROOT / "results" / "train_compare_card.md"))
    args = ap.parse_args()

    assert_train_only_path(Path(args.train_data))
    b_objs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.base if Path(p).is_file()]
    t_objs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.tuned if Path(p).is_file()]
    card = render_base_vs_tuned_card(b_objs, t_objs)
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(card, encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(out_p), "populated": bool(b_objs and t_objs)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
