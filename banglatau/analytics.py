"""Observability exporters: CLI subcommands and dashboard data converters.

This module provides the CLI entry points for querying and summarizing
banglatau results.  All data derives from schema-validated
``banglatau.trajectory/v1`` JSONL logs (single source of truth) and
sealed ``results/`` provenance files.

No external or hosted database servers are required: DuckDB analytics run
offline against the local ``results/`` directory, and SQLite state
determinism is verified via ``banglatau.db.state``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import duckdb

from banglatau.trajectory import validate_trajectory_v1

__all__ = ["build_parser", "main"]


# ---------------------------------------------------------------------------
# Helper: run a read-only DuckDB query against results NDJSON glob
# ---------------------------------------------------------------------------

def _duckdb_query(sql_view_name: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Execute a registered DuckDB view/sql file against results/**/*.jsonl.

    The view must be created earlier (e.g. via ``scripts/build_paper_artifacts.py``
    or manually with ``con.execute(sql_file)``).

    Returns
    -------
    list[dict]
        Rows as dicts (column-name -> value).
    """
    con = duckdb.connect(read_only=True)
    try:
        if params:
            q = f"SELECT * FROM {sql_view_name} WHERE {sql_view_name}.model = ?"
            # Use parameterized approach via direct SQL
            result = con.execute(q, [params.get("model", "")]).fetchall()
        else:
            result = con.execute(f"SELECT * FROM {sql_view_name}").fetchall()
        # Convert to list of dicts
        cols = [desc[0] for desc in con.description] if con.description else []
        return [dict(zip(cols, row, strict=False)) for row in result]
    finally:
        con.close()


# ---------------------------------------------------------------------------
# CLI: `banglatau query "<sql>"`
# ---------------------------------------------------------------------------

def cmd_query(args: argparse.Namespace) -> int:
    """Execute a read-only DuckDB query against results/**/*.jsonl."""
    sql = args.sql.strip()
    if not sql.upper().startswith("SELECT"):
        print("error: only SELECT queries are allowed (read-only)", file=sys.stderr)
        return 1
    con = None
    try:
        con = duckdb.connect()
        result = con.execute(sql).fetchall()
        cols = [desc[0] for desc in con.description] if con.description else []
        for row in result:
            # Render each row as compact JSON
            row_dict = dict(zip(cols, row, strict=False))
            print(json.dumps(row_dict, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        if con is not None:
            con.close()


# ---------------------------------------------------------------------------
# CLI: `banglatau summarize --results results/ --out dashboard/public/data/`
# ---------------------------------------------------------------------------

def cmd_summarize(args: argparse.Namespace) -> int:
    """Summarize result files and export compact JSON + optional Parquet.

    Exports align with the Next.js dashboard data contract:
    - ``dashboard/public/data/summary.json``
    - ``dashboard/public/data/pass_at_k.parquet`` (optional)
    - ``dashboard/public/data/cost_pareto.parquet`` (optional)
    - ``dashboard/public/data/failure_taxonomy.parquet`` (optional)
    """
    results_dir = Path(args.results) if args.results else Path("results")
    out_dir = Path(args.out) if args.out else Path("dashboard") / "public" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Validate that results directory has trajectory NDJSON lines
    jsonl_files = sorted(results_dir.glob("**/*.jsonl"))
    if not jsonl_files:
        print(f"error: no JSONL files found in {results_dir}", file=sys.stderr)
        return 2

    # Read all NDJSON lines and validate schema
    records: list[dict[str, Any]] = []
    for jf in jsonl_files:
        with jf.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = validate_trajectory_v1(line)
                except ValueError as exc:
                    print(f"error: invalid trajectory in {jf}: {exc}", file=sys.stderr)
                    return 3
                records.append(rec)

    if not records:
        print("error: no valid trajectory records found", file=sys.stderr)
        return 4

    # Compute summary statistics
    by_model_cond: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in records:
        key = (rec.get("domain") or "None", rec.get("condition") or "None")
        by_model_cond.setdefault(key, []).append(rec)

    summary: dict[str, Any] = {
        "total_records": len(records),
        "by_model_domain_condition": {},
        "pass_at_k": {},
        "cost_summary": {},
        "failure_distribution": {},
    }

    # Pass^k per (model, domain, condition)
    for (model, condition), recs in sorted(by_model_cond.items()):
        n_trials = len(recs)
        c_passes = sum(1 for r in recs if r["passed"])
        # pass^1..pass^4 using τ-bench unbiased formula
        pass_hat: dict[str, float] = {}
        for k in range(1, 5):
            if k <= n_trials and c_passes >= k:
                # C(c,k) / C(n,k) = (c!/(k!(c-k)!)) / (n!/(k!(n-k)!)) = c*(c-1)*...*(c-k+1) / n*(n-1)*...*(n-k+1)
                numer = 1.0
                for i in range(k):
                    numer *= (c_passes - i)
                denom = 1.0
                for i in range(k):
                    denom *= (n_trials - i)
                pass_hat[f"pass^{k}"] = round(numer / denom, 6) if denom else 0.0
            else:
                pass_hat[f"pass^{k}"] = 0.0

        summary["pass_at_k"][f"{model}/{condition}"] = {
            "n_tasks": n_trials,
            "passed": c_passes,
            **pass_hat,
        }

    # Cost summary
    cost_by_mc: dict[tuple[str, str], list[float]] = {}
    for rec in records:
        key = (rec.get("domain") or "None", rec.get("condition") or "None")
        cost_by_mc.setdefault(key, []).append(rec["cost_usd"])

    cost_summary: dict[str, Any] = {}
    for (model, condition), costs in sorted(cost_by_mc.items()):
        n = len(costs)
        total = sum(costs)
        cost_summary[f"{model}/{condition}"] = {
            "n_episodes": n,
            "total_usd": round(total, 6),
            "cost_per_task": round(total / n, 6) if n else 0.0,
            "median_usd": round(sorted(costs)[n // 2] if n else 0.0, 6),
        }

    summary["cost_summary"] = cost_summary

    # Failure distribution
    fail_counts: dict[str, int] = {}
    for rec in records:
        for label in rec.get("judge_verdicts", []) or []:
            fail_counts[label] = fail_counts.get(label, 0) + 1

    summary["failure_distribution"] = dict(sorted(fail_counts.items(), key=lambda x: -x[1]))

    # Write summary JSON
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Summary written to {summary_path}")
    print(f"  Total records: {len(records)}")
    print(f"  Domains/conditions: {len(by_model_cond)}")

    return 0


# ---------------------------------------------------------------------------
# CLI parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="banglatau",
        description="BanglaTau: a fully localized, executable Tool-Agent-User benchmark for Bangla and Banglish agents.",
    )
    parser.add_argument("--version", action="version", version=f"banglatau {__import__('banglatau').__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # `banglatau query "<sql>"`
    p_query = sub.add_parser("query", help="Execute a read-only DuckDB query against results/**/*.jsonl")
    p_query.add_argument("sql", help="SQL query string (SELECT only)")
    p_query.set_defaults(func=cmd_query)

    # `banglatau summarize --results results/ --out dashboard/public/data/`
    p_summarize = sub.add_parser("summarize", help="Summarize result files and export dashboard data")
    p_summarize.add_argument("--results", default="results", help="Root directory containing result JSONL files")
    p_summarize.add_argument("--out", default=None, help="Output directory for dashboard data (default: dashboard/public/data/)")
    p_summarize.set_defaults(func=cmd_summarize)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except AttributeError:
        parser.print_help()
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())