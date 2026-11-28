"""Leaderboard: collect verified run files and render an honest table.

A leaderboard entry exists only when there is a *result file* produced by a real
run — no hand-typed numbers.  ``banglatau leaderboard build`` scans
``results/*.json``, keeps files whose ``dry_run`` flag is false, and writes
``results/leaderboard.json``.  The Markdown table has an explicit empty state so
the repository can ship before the first paid run without pretending otherwise.

Each result file records ``agent_model``, ``user_model``, condition, domain,
trials and the full aggregate, so an entry can be re-derived from the artifact
by anyone who has it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from banglatau.paths import results_dir

__all__ = [
    "LeaderboardEntry",
    "build_leaderboard",
    "collect_results",
    "load_leaderboard",
    "render_markdown",
    "write_leaderboard",
]

_REQUIRED_KEYS = {"run_id", "created_at", "domain", "condition", "agent_model", "aggregate"}


@dataclass
class LeaderboardEntry:
    model: str
    user_model: str
    condition: str
    domain: str
    pass_hat: dict[str, float]
    mean_reward: float
    fidelity: dict[str, Any]
    failures: dict[str, int]
    trials: int
    n_tasks: int
    run_id: str
    created_at: str
    cost_usd: float = 0.0
    notes: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def pass1(self) -> float:
        return float(self.pass_hat.get("pass^1", 0.0))

    def as_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "user_model": self.user_model,
            "condition": self.condition,
            "domain": self.domain,
            "pass_hat": self.pass_hat,
            "mean_reward": self.mean_reward,
            "fidelity": self.fidelity,
            "failures": self.failures,
            "trials": self.trials,
            "n_tasks": self.n_tasks,
            "run_id": self.run_id,
            "created_at": self.created_at,
            "cost_usd": self.cost_usd,
            "notes": self.notes,
            **({"extra": self.extra} if self.extra else {}),
        }


def _entry_from_result(data: dict[str, Any]) -> LeaderboardEntry | None:
    if not set(data) >= _REQUIRED_KEYS:
        return None
    agg = data.get("aggregate") or {}
    if not isinstance(agg, dict):
        return None
    try:
        pass_hat = {str(k): float(v) for k, v in (agg.get("pass_hat") or {}).items()}
        return LeaderboardEntry(
            model=str(data["agent_model"]),
            user_model=str(data.get("user_model", "")),
            condition=str(data.get("condition_id") or data["condition"]),
            domain=str(data["domain"]),
            pass_hat=pass_hat,
            mean_reward=float(agg.get("mean_reward", 0.0)),
            fidelity=dict(agg.get("fidelity") or {}),
            failures=dict(agg.get("failures") or {}),
            trials=int(data.get("trials", 1)),
            n_tasks=int(agg.get("n_tasks", 0)),
            run_id=str(data["run_id"]),
            created_at=str(data["created_at"]),
            cost_usd=float(data.get("cost_usd", 0.0)),
        )
    except (TypeError, ValueError, AttributeError):
        # One malformed artifact must not break the whole leaderboard build.
        return None


def collect_results(directory: Path | None = None) -> list[LeaderboardEntry]:
    """Scan ``results/*.json`` for real (non-dry-run) run files."""
    base = directory or results_dir()
    if not base.exists():
        return []
    entries: list[LeaderboardEntry] = []
    for path in sorted(base.glob("*.json")):
        if path.name in {"leaderboard.json"}:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(data, dict) or data.get("dry_run"):
            continue
        entry = _entry_from_result(data)
        if entry is not None:
            entry.extra["result_file"] = path.name
            entries.append(entry)
    return entries


def build_leaderboard(directory: Path | None = None) -> list[dict[str, Any]]:
    """Build and persist ``results/leaderboard.json``; returns the entries."""
    base = directory or results_dir()
    entries = collect_results(base)
    entries.sort(key=lambda e: (e.condition, e.domain, -e.pass1, e.model))
    payload = {
        "schema_version": 1,
        "generated_from": "results/*.json (dry_run=false only)",
        "entries": [e.as_dict() for e in entries],
    }
    base.mkdir(parents=True, exist_ok=True)
    (base / "leaderboard.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    from typing import cast

    return cast(list[dict[str, Any]], payload["entries"])


def load_leaderboard(directory: Path | None = None) -> list[dict[str, Any]]:
    base = directory or results_dir()
    path = base / "leaderboard.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("entries") or [])


_EMPTY_STATE = (
    "> **No verified results yet.** The leaderboard is populated by real run\n"
    "> files in `results/`; nothing here is hand-typed. Run `banglatau run`\n"
    "> with a model you have access to, then `banglatau leaderboard build`.\n"
)


def render_markdown(entries: list[dict[str, Any]] | None = None) -> str:
    """Render the leaderboard as Markdown, with an explicit empty state."""
    rows = entries if entries is not None else load_leaderboard()
    header = (
        "# BanglaTau leaderboard\n\n"
        "Scores are `pass^k` (unbiased, τ-bench definition) on the full task set of\n"
        "each domain. Every row is generated from a result file in [`results/`](../results/);\n"
        "dry runs and mock agents are excluded. See [docs/leaderboard.md](../docs/leaderboard.md)\n"
        "for the submission process.\n\n"
    )
    if not rows:
        return header + _EMPTY_STATE
    lines = [
        header,
        "| Model | User sim | Cond | Domain | pass^1 | pass^2 | pass^3 | Lang fidelity | Tasks | Date |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        ph = row.get("pass_hat") or {}
        fid = row.get("fidelity") or {}
        fidelity = fid.get("script_match")
        lines.append(
            "| {model} | {user} | {cond} | {domain} | {p1} | {p2} | {p3} | {fid} | {n} | {date} |".format(
                model=row.get("model", "?"),
                user=row.get("user_model", "?"),
                cond=row.get("condition", "?"),
                domain=row.get("domain", "?"),
                p1=_fmt(ph.get("pass^1")),
                p2=_fmt(ph.get("pass^2")),
                p3=_fmt(ph.get("pass^3")),
                fid=_fmt(fidelity),
                n=row.get("n_tasks", "?"),
                date=str(row.get("created_at", ""))[:10],
            )
        )
    lines.append(
        "\n_Generated by `banglatau leaderboard build`. Rows are sorted by condition, "
        "domain and pass^1. Cost and failure breakdowns live in each result file._\n"
    )
    return "\n".join(lines)


def _fmt(value: Any) -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.3f}"
    except (TypeError, ValueError):
        return str(value)


def write_leaderboard(directory: Path | None = None) -> Path:
    """Write ``results/LEADERBOARD.md`` from the current leaderboard."""
    base = directory or results_dir()
    path = base / "LEADERBOARD.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(), encoding="utf-8")
    return path
