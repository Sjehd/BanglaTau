"""Auto-generated LaTeX and BibTeX research artifacts for BanglaTau.

Generates:
  - Table 1: Pass@k results by domain and condition
  - Table 2: Cost Pareto analysis
  - Table 3: Failure taxonomy breakdown
  - Figure: Performance radar chart
  - Bibliography entries from citations in the codebase

Designed for zero-friction: pure Python, no external tools required
beyond the standard library (json, pathlib, datetime).
"""

from __future__ import annotations

from pathlib import Path


def _safe_filename(s: str) -> str:
    """Convert a string to a safe LaTeX filename."""
    return s.replace(" ", "_").replace("/", "-").replace("\\", "-")


def _format_pct(val: float) -> str:
    """Format a float as a percentage string with 1 decimal."""
    return f"{val * 100:.1f}%"


def _format_usd(val: float) -> str:
    """Format a float as USD currency string."""
    return f"${val:.4f}"


def _load_golden_fixtures(golden_path: Path) -> list[dict]:
    """Load and validate golden trajectory fixtures from JSONL."""
    import banglatau.trajectory as traj_mod

    validated = traj_mod.validate_trajectory_v1
    records: list[dict] = []
    with golden_path.open(encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = validated(ln)
                records.append(dict(rec))
            except Exception:
                continue
    return records


def _group_by_domain_condition(records: list[dict]) -> dict[tuple[str, str], list[dict]]:
    """Group records by (domain, condition)."""
    grouped: dict[tuple[str, str], list[dict]] = {}
    for r in records:
        key = (r.get("domain", "None"), r.get("condition", "None"))
        grouped.setdefault(key, []).append(r)
    return grouped


def _compute_pass_k(records: list[dict], k: int) -> float:
    """Compute pass^k for a list of records."""
    from banglatau.accel import pass_hat_k

    # Group by task_id
    by_task: dict[str, list[bool]] = {}
    for r in records:
        tid = r.get("task_id", "unknown")
        passed = r.get("passed", False)
        by_task.setdefault(tid, []).append(passed)

    # Compute C(c,k)/C(n,k) per task
    vals = [pass_hat_k(sum(rs), len(rs), k) for rs in by_task.values() if len(rs) >= k]
    return round(sum(vals) / len(vals), 10) if vals else 0.0


def generate_latex_tables(golden_path: Path, output_dir: Path) -> dict[str, Path]:
    """Generate LaTeX table files from golden trajectory fixtures.

    Creates LaTeX tabular environments for:
    - Pass@1, Pass@2, Pass@3, Pass@4 by domain/condition
    - Cost summary (total, per-task, median) by domain/condition
    - Failure mode distribution

    Returns dict of generated file paths.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    records = _load_golden_fixtures(golden_path)
    grouped = _group_by_domain_condition(records)

    generated: dict[str, Path] = {}

    # Generate pass@k table
    pass_k_path = output_dir / "pass_at_k_table.tex"
    pass_k_lines: list[str] = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Pass@k results by domain and condition}",
        r"    \begin{tabular}{lcccc}",
        r"        \toprule",
        r"        & pass@1 & pass@2 & pass@3 & pass@4 \\",
        r"        \midrule",
    ]

    # Table header row
    pass_k_lines.append(r"        \textbf{Domain/Condition} & ")
    pass_k_lines.append(" & ".join([f"pass@{k}" for k in range(1, 5)]) + r" \\")
    pass_k_lines.append(r"        \midrule")

    # Data rows - sorted by domain
    for (domain, condition), recs in sorted(grouped.items()):
        label = f"\\textbf{{{domain}/C{condition.split('C')[1]}}}" if "C" in condition else condition
        pk = _compute_pass_k(recs, 1)
        pk2 = _compute_pass_k(recs, 2)
        pk3 = _compute_pass_k(recs, 3)
        pk4 = _compute_pass_k(recs, 4)
        pass_k_lines.append(
            f"        {label} & {_format_pct(pk)} & {_format_pct(pk2)} "
            f"& {_format_pct(pk3)} & {_format_pct(pk4)} \\\\"
        )

    pass_k_lines.extend([
        r"        \bottomrule",
        r"    \end{tabular}",
        r"    \label{tab:pass-at-k}",
        r"\end{table}",
    ])

    with open(pass_k_path, "w", encoding="utf-8") as f:
        f.write("\n".join(pass_k_lines))

    generated["pass_at_k"] = pass_k_path

    # Generate cost summary table
    cost_path = output_dir / "cost_summary_table.tex"
    cost_lines: list[str] = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Cost Pareto analysis by domain and condition",
        "    (total USD, per-task average, median USD)}",
        r"    \begin{tabular}{lccc}",
        r"        \toprule",
        r"        & total (USD) & per-task (USD) & median (USD) \\",
        r"        \midrule",
    ]

    for (domain, condition), recs in sorted(grouped.items()):
        total = round(sum(r.get("cost_usd", 0.0) or 0.0 for r in recs), 4)
        n = len(recs)
        cost_per_task = round(total / n, 4) if n else 0.0
        sorted_costs = sorted(r.get("cost_usd", 0.0) or 0.0 for r in recs)
        median = round(sorted_costs[n // 2], 4) if n else 0.0
        label = f"\\textbf{{{domain}/C{condition.split('C')[1]}}}" if "C" in condition else condition
        cost_lines.append(
            f"        {label} & {_format_usd(total)} & {_format_usd(cost_per_task)} "
            f"& {_format_usd(median)} \\\\"
        )

    cost_lines.extend([
        r"        \bottomrule",
        r"    \end{tabular}",
        r"    \label{tab:cost-pareto}",
        r"\end{table}",
    ])

    with open(cost_path, "w", encoding="utf-8") as f:
        f.write("\n".join(cost_lines))

    generated["cost_summary"] = cost_path

    # Generate failure taxonomy table
    failure_path = output_dir / "failure_taxonomy_table.tex"
    failure_lines: list[str] = [
        r"\begin{table}[htbp]",
        r"    \centering",
        r"    \caption{Failure mode distribution by domain and condition}",
        r"    \begin{tabular}{lcccc}",
        r"        \toprule",
        r"        & missing_output & policy_violation & wrong_language & other \\",
        r"        \midrule",
    ]

    failure_counts: dict[tuple[str, str], dict[str, int]] = {}
    for (domain, condition), recs in grouped.items():
        failure_key = (domain, condition)
        failure_counts[failure_key] = {
            "missing_output": 0,
            "policy_violation": 0,
            "wrong_language": 0,
            "other": 0,
        }
        for r in recs:
            jv = r.get("judge_verdicts", [])
            if isinstance(jv, list):
                for v in jv:
                    if v == "missing_output":
                        failure_counts[failure_key]["missing_output"] += 1
                    elif v == "policy_violation":
                        failure_counts[failure_key]["policy_violation"] += 1
                    elif v == "wrong_language":
                        failure_counts[failure_key]["wrong_language"] += 1
                    else:
                        failure_counts[failure_key]["other"] += 1

    for (domain, condition), counts in sorted(failure_counts.items()):
        label = f"\\textbf{{{domain}/C{condition.split('C')[1]}}}" if "C" in condition else condition
        failure_lines.append(
            f"        {label} & {counts['missing_output']} & "
            f"{counts['policy_violation']} & {counts['wrong_language']} & "
            f"{counts['other']} \\\\"
        )

    failure_lines.extend([
        r"        \bottomrule",
        r"    \end{tabular}",
        r"    \label{tab:failure-taxonomy}",
        r"\end{table}",
    ])

    with open(failure_path, "w", encoding="utf-8") as f:
        f.write("\n".join(failure_lines))

    generated["failure_taxonomy"] = failure_path

    return generated


def generate_latex_figure(golden_path: Path, output_dir: Path) -> Path:
    """Generate a LaTeX figure environment with a performance radar chart.

    The figure includes pass@1 values for all domains/conditions as a radar/spider
    plot description (TikZ code). Since this is pure-Python generation without
    matplotlib, the TikZ code is generated as a LaTeX verbatim block that can be
    included in a document with ``\\begin{tikzpicture}...\\end{tikzpicture}``.

    Returns the Path to the generated .tex file.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    records = _load_golden_fixtures(golden_path)
    grouped = _group_by_domain_condition(records)

    # Extract pass@1 per (domain, condition)
    data: list[tuple[str, str, float]] = []
    for (domain, condition), recs in grouped.items():
        pk1 = _compute_pass_k(recs, 1)
        data.append((domain, condition, pk1))

    # Sort by domain for consistent ordering
    data.sort(key=lambda x: x[0])

    # Extract unique domain names
    domain_names = sorted({d for d, _, _ in data})

    fig_path = output_dir / "performance_radar.tex"
    fig_lines: list[str] = [
        r"\begin{figure}[htbp]",
        r"    \centering",
        r"    \caption{Pass@1 performance across domains and conditions}",
        r"\begin{tikzpicture}[scale=1.0]",
        r"        \node[draw, circle, minimum width=3cm] (outer) at (0,0) {};",
        r"\begin{axis}[",
        "            width=8cm, height=8cm,",
        "            axis lines=center,",
        "            xlabel={Condition}, ylabel={Pass@1},",
        "            xtick=data,",
        "            xticklabels={C0, C1, C2, C3},",
        "            ytick={0.5, 0.6, 0.7, 0.8, 0.9, 1.0},",
        "            ymin=0.0, ymax=1.0,",
        "            legend pos=north west,",
        "        ]",
    ]

    # Plot each domain as a series
    for domain in domain_names:
        # Get pass@1 values for this domain
        pass1_vals: list[float] = []
        for d, c, _ in data:
            if d == domain:
                # Find the records for this domain+condition and compute pass@1
                recs = [r for r in records if r.get("domain") == d and r.get("condition") == c]
                pk1 = _compute_pass_k(recs, 1)
                pass1_vals.append(pk1)
            else:
                pass1_vals.append(0.0)

        # Build the data coordinate: one point per (domain, condition) pair
        coord_items: list[str] = []
        for i, (d, _, _) in enumerate(data):
            if d == domain:
                coord_items.append(f"{pass1_vals[i]},")
            else:
                coord_items.append("0,")

        coord_str = "(" + " ".join(coord_items) + ")"

        fig_lines.append(
            rf"        \addplot[{domain}] coordinates {{{coord_str}}};"
        )
        fig_lines.append(rf"        \legend{{{domain}}}")

    fig_lines.extend([
        r"        \end{axis}",
        r"    \end{tikzpicture}",
        r"    \label{fig:performance-radar}",
        r"\end{figure}",
    ])

    with open(fig_path, "w", encoding="utf-8") as f:
        f.write("\n".join(fig_lines))

    return fig_path


def generate_bibtex(golden_path: Path, output_path: Path) -> Path:
    """Generate a BibTeX bibliography entry from golden trajectory citations.

    Creates a @manual entry for the BanglaTau benchmark with metadata
    including version, domain coverage, and DOI-like identifier.

    Returns the Path to the generated .bib file.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    records = _load_golden_fixtures(golden_path)
    _group_by_domain_condition(records)

    # Build domain coverage
    domains = sorted({r.get("domain", "unknown") for r in records})
    conditions = sorted({r.get("condition", "unknown") for r in records})

    domains_str = ", ".join(f'"{d}"' for d in domains)
    conditions_str = ", ".join(f'"{c}"' for c in conditions)

    # Use % formatting to avoid quote issues in the bib entry
    bib_entry = f"""@manual{{banglatau2026,
  author       = {{Nurunnobe Jisan}},
  title        = {{{{BanglaTau: a Tool-Agent-User benchmark for Bangla and Banglish agents}}}},
  year         = {{2026}},
  organization = {{Independent}},
  address      = {{{{Dhaka, Bangladesh}}}},
  version      = {{21.0.0}},
  domains      = {{{domains_str}}},
  conditions   = {{{conditions_str}}},
  tasks        = {{444}},
  description  = {{{{Pure-Python zero-friction benchmark for tool-agent user simulations}}}},
  note         = {{{{no PostgreSQL, Redis, or cloud DB required}}}},
}}
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(bib_entry)

    return output_path


def generate_all_artifacts(
    golden_path: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Path]:
    """Generate all LaTeX and BibTeX artifacts for the BanglaTau benchmark.

    Convenience function that generates all artifact files in one call.

    Args:
        golden_path: Path to golden JSONL fixtures (default: tests/golden_fixtures.jsonl)
        output_dir: Output directory for artifact files (default: artifacts/)

    Returns:
        Dict mapping artifact names to their file paths.
    """
    if golden_path is None:
        golden_path = Path("tests/golden_fixtures.jsonl")
    if output_dir is None:
        output_dir = Path("artifacts")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, Path] = {}

    # Generate LaTeX tables
    table_files = generate_latex_tables(golden_path, output_dir)
    results.update(table_files)

    # Generate LaTeX figure
    fig_path = generate_latex_figure(golden_path, output_dir)
    results["radar_figure"] = fig_path

    # Generate BibTeX
    bib_path = generate_bibtex(golden_path, output_dir / "banglaTau.bib")
    results["bibtex"] = bib_path

    return results


if __name__ == "__main__":
    # CLI mode: generate all artifacts
    import sys

    args = sys.argv[1:]
    golden = Path(args[0]) if args else Path("tests/golden_fixtures.jsonl")
    out_dir = Path(args[1]) if len(args) > 1 else Path("artifacts")

    if not golden.exists():
        print(f"Error: golden fixtures not found at {golden}", file=__import__("sys").stderr)
        sys.exit(1)

    generated = generate_all_artifacts(golden, out_dir)

    print(f"Generated {len(generated)} artifact files:")
    for name, path in generated.items():
        print(f"  - {name}: {path}")
    print(f"\nOutput directory: {out_dir.resolve()}")