"""Command-line interface: ``banglatau <command>``.

Commands
--------
``oracle``       replay every task's golden actions and verify the DB hash
``run``          run an experiment (mock by default; any LiteLLM model id works)
``score``        summarise a result file
``leaderboard``  build/show the Markdown leaderboard from real run files
``conditions``   print the C0–C3 condition matrix
``tasks``        count/list tasks per domain
``export-hf``    write a Hugging Face ``datasets``-compatible JSONL export

Everything is offline by default: ``run`` uses ``mock/perfect`` and
``mock/user``, so CI and demos never touch a paid API.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from banglatau import __version__
from banglatau.conditions import conditions_as_json
from banglatau.domains import list_domains, load_domain
from banglatau.leaderboard import build_leaderboard, render_markdown, write_leaderboard
from banglatau.oracle import run_oracle, run_oracle_all, summarize
from banglatau.paths import results_dir
from banglatau.runner import RunConfig, run_experiment, summarize_result
from banglatau.schema import load_tasks

__all__ = ["build_parser", "main"]


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------


def cmd_oracle(args: argparse.Namespace) -> int:
    if args.all or not args.domain:
        report = run_oracle_all()
        summary = summarize(report)
        _print_json(summary)
        return 0 if summary["ok"] else 1
    results = run_oracle(args.domain)
    failed = [r.as_dict() for r in results if not r.ok]
    summary = {
        "domain": args.domain,
        "total": len(results),
        "failed": len(failed),
        "failures": failed,
        "ok": not failed,
    }
    _print_json(summary)
    return 0 if not failed else 1


def cmd_run(args: argparse.Namespace) -> int:
    out = Path(args.out) if args.out else _default_out_path(args)
    config = RunConfig(
        domain=args.domain,
        condition=args.condition,
        agent=args.agent,
        user=args.user,
        trials=args.trials,
        seed=args.seed,
        max_steps=args.max_steps,
        budget_usd=args.budget,
        dry_run=args.dry_run,
    )
    result = run_experiment(config, out=out)
    summary = summarize_result(result)
    summary["result_file"] = str(out)
    _print_json(summary)
    return 0


def _default_out_path(args: argparse.Namespace) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_agent = args.agent.replace("/", "-").replace(":", "-")
    return results_dir() / f"{stamp}_{args.domain}_{args.condition}_{safe_agent}.json"


def cmd_score(args: argparse.Namespace) -> int:
    path = Path(args.result)
    if not path.exists():
        print(f"error: no such result file: {path}", file=sys.stderr)
        return 2
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"error: invalid result file {path}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print(f"error: result file {path} must contain a JSON object", file=sys.stderr)
        return 2
    summary = summarize_result(data)
    if args.per_task:
        summary["tasks"] = data.get("tasks", {})
    _print_json(summary)
    return 0


def cmd_leaderboard(args: argparse.Namespace) -> int:
    if args.action == "build":
        entries = build_leaderboard()
        path = write_leaderboard()
        _print_json({"entries": len(entries), "markdown": str(path)})
        return 0
    print(render_markdown())
    return 0


def cmd_conditions(_: argparse.Namespace) -> int:
    print(conditions_as_json())
    return 0


def cmd_tasks(args: argparse.Namespace) -> int:
    names = [args.domain] if args.domain else list_domains()
    payload: dict[str, Any] = {}
    for name in names:
        tasks = load_tasks(name)
        by_difficulty: dict[str, int] = {}
        for task in tasks:
            by_difficulty[task.difficulty] = by_difficulty.get(task.difficulty, 0) + 1
        payload[name] = {
            "total": len(tasks),
            "by_difficulty": by_difficulty,
            "ids": [t.id for t in tasks] if args.ids else None,
        }
    _print_json(payload)
    return 0


def cmd_inventory(args: argparse.Namespace) -> int:
    """Print deterministic dataset counts for the whole benchmark."""
    names = [args.domain] if args.domain else list_domains()
    payload: dict[str, Any] = {}
    for name in names:
        domain = load_domain(name)
        db_records = {
            key: len(value) for key, value in domain.db.items() if isinstance(value, (list, dict))
        }
        payload[name] = {
            "tasks": len(domain.tasks),
            "read_tools": len(domain.read_tools),
            "write_tools": len(domain.write_tools),
            "db_records": db_records,
            "policy_chars": {"en": len(domain.policy_en), "bn": len(domain.policy_bn)},
            "by_script": dict(sorted(Counter(t.user.script for t in domain.tasks).items())),
            "by_difficulty": dict(sorted(Counter(t.difficulty for t in domain.tasks).items())),
        }
    _print_json(payload)
    return 0


def cmd_export_hf(args: argparse.Namespace) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    data_file = out / "tasks.jsonl"
    total = 0
    with data_file.open("w", encoding="utf-8") as fh:
        for name in list_domains():
            for task in load_tasks(name):
                row = {
                    "task_id": task.id,
                    "domain": task.domain,
                    "user_persona": task.user.persona,
                    "user_address_form": task.user.address_form,
                    "user_script": task.user.script,
                    "user_noise": task.user.noise,
                    "instructions": task.user.instructions,
                    "known_info": json.dumps(task.user.known_info, ensure_ascii=False),
                    "expected_actions": json.dumps(
                        [a.model_dump() for a in task.expected_actions], ensure_ascii=False
                    ),
                    "required_outputs": json.dumps(task.required_outputs, ensure_ascii=False),
                    "forbidden_actions": json.dumps(task.forbidden_actions, ensure_ascii=False),
                    "final_db_hash": task.final_db_hash,
                    "difficulty": task.difficulty,
                }
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                total += 1
    (out / "README.md").write_text(_hf_card(total), encoding="utf-8")
    _print_json({"out": str(out), "rows": total})
    return 0


def _hf_card(total: int) -> str:
    return (
        "---\n"
        "license: mit\n"
        "language:\n- bn\n- en\n"
        "task_categories:\n- text-generation\n"
        "tags:\n- benchmark\n- tool-calling\n- bangla\n- banglish\n"
        "---\n\n"
        "# BanglaTau\n\n"
        f"{total} executable customer-service tasks for Bangla/Banglish tool-calling agents.\n"
        "Each row carries the user's private goal, the golden tool calls, required\n"
        "outputs and the final database hash. All brands, people and accounts are\n"
        "fictional. Generated by `banglatau export-hf`.\n\n"
        "The canonical repository is https://github.com/nurunnobejisan/BanglaTau.\n"
    )


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="banglatau",
        description="BanglaTau: a Tool-Agent-User benchmark for Bangla and Banglish agents.",
    )
    parser.add_argument("--version", action="version", version=f"banglatau {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_oracle = sub.add_parser("oracle", help="replay golden actions and verify DB hashes")
    p_oracle.add_argument("--domain", choices=list_domains(), help="one domain (default: all)")
    p_oracle.add_argument("--all", action="store_true", help="run every domain (default)")
    p_oracle.set_defaults(func=cmd_oracle)

    p_run = sub.add_parser("run", help="run an experiment")
    p_run.add_argument("--domain", required=True, choices=list_domains())
    p_run.add_argument(
        "--condition",
        default="C2",
        help="C0|C1|C2|C3 or alias (en, bn-user, banglish-user, bn-full)",
    )
    p_run.add_argument("--agent", default="mock/perfect", help="mock/perfect or a LiteLLM model id")
    p_run.add_argument("--user", default="mock/user", help="mock/user or a LiteLLM model id")
    p_run.add_argument("--trials", type=int, default=1)
    p_run.add_argument("--seed", type=int, default=0)
    p_run.add_argument("--max-steps", type=int, default=30)
    p_run.add_argument("--budget", type=float, default=5.0, help="USD budget guard")
    p_run.add_argument("--dry-run", action="store_true", help="mark results as a dry run")
    p_run.add_argument("--out", help="result JSON path")
    p_run.set_defaults(func=cmd_run)

    p_score = sub.add_parser("score", help="summarise a result file")
    p_score.add_argument("result")
    p_score.add_argument("--per-task", action="store_true")
    p_score.set_defaults(func=cmd_score)

    p_lb = sub.add_parser("leaderboard", help="build or show the leaderboard")
    p_lb.add_argument("action", choices=["build", "show"], nargs="?", default="show")
    p_lb.set_defaults(func=cmd_leaderboard)

    p_cond = sub.add_parser("conditions", help="print the condition matrix")
    p_cond.set_defaults(func=cmd_conditions)

    p_tasks = sub.add_parser("tasks", help="count tasks per domain")
    p_tasks.add_argument("--domain")
    p_tasks.add_argument("--ids", action="store_true")
    p_tasks.set_defaults(func=cmd_tasks)

    p_hf = sub.add_parser("export-hf", help="write a Hugging Face dataset export")
    p_hf.add_argument("--out", default="hf/data")
    p_hf.set_defaults(func=cmd_export_hf)

    p_inv = sub.add_parser("inventory", help="print task, tool and DB counts per domain")
    p_inv.add_argument("--domain", choices=list_domains(), help="one domain (default: all)")
    p_inv.set_defaults(func=cmd_inventory)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except KeyError as exc:  # unknown condition/domain
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
