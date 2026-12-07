"""banglatau.trajectory/v1 — canonical NDJSON schema for episode trails.

This module defines the ``banglatau.trajectory/v1`` Pydantic model and its
validator so that every episode write emits one self-contained NDJSON line
with a stable, discoverable set of flat top‑level scalar columns alongside
nested ``messages``, ``tool_calls``, and ``judge_verdicts`` arrays.

The model is intentionally flat‑topped: all "metadata" columns live at the
root level, while the conversational payload lives in three named arrays.
This layout lets DuckDB ``read_ndjson_auto(..., filename=true)`` infer columns
directly without lateral flattening.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, model_validator

__all__ = [
    "TrajectoryV1",
    "cmi_score_from_stats",
    "trajectory_schema_version",
    "validate_trajectory_v1",
    "write_trajectory_v1",
]


# ---------------------------------------------------------------------------
# Flat top‑level scalar columns (the "columns" DuckDB sees via read_ndjson).
# ---------------------------------------------------------------------------

class TrajectoryV1(BaseModel):
    """One self-contained NDJSON line conforming to ``banglatau.trajectory/v1``.

    All metadata lives at the top level; the conversational payload is in
    ``messages``, ``tool_calls``, and ``judge_verdicts``.

    During the transition period fields are accepted as optional so that
    existing NDJSON lines can be validated without requiring an immediate
    rewrite of historical data.  New writers must ensure all flat top-level
    scalars are present.
    """

    # --- Identity & provenance ---
    schema_version: str = Field(default="banglatau.trajectory/v1", description="Must be 'banglatau.trajectory/v1'")
    run_id: str | None = Field(default=None, description="Unique identifier for this run/experiment")
    model: str | None = Field(default=None, description="Model identifier (e.g. 'ollama/qwen3.5:9b')")
    domain: str | None = Field(default=None, description="Domain name (e.g. 'mfs')")
    condition: str | None = Field(default=None, description="Condition identifier (e.g. 'C0', 'C1', 'C2', 'C3')")
    task_id: str | None = Field(default=None, description="Task identifier (e.g. 'mfs-0006')")
    trial: int = Field(default=0, description="Trial number within the task set")
    passed: bool | None = Field(default=None, description="Whether the episode passed oracle validation")
    cost_usd: float = Field(default=0.0, description="USD cost incurred during the episode")
    latency_ms: int = Field(default=0, description="Latency in milliseconds")
    cmi_score: float = Field(default=0.0, description="Code‑Mixing Index for the episode")
    final_state_sha256: str | None = Field(default=None, description="SHA-256 of the final DB state")

    # --- Nested payload arrays (stored verbatim in the NDJSON line) ---
    messages: list[dict[str, Any]] = Field(default_factory=list, description="Conversation transcript messages")
    tool_calls: list[dict[str, Any]] = Field(default_factory=list, description="Tool call specifications")
    judge_verdicts: list[str] = Field(default_factory=list, description="Failure/judge verdict labels")

    # --- Extra free‑form detail (preserved verbatim, ignored by strict validators) ---
    detail: dict[str, Any] = Field(default_factory=dict, description="Additional fields (e.g. telemetry, score)")

    @model_validator(mode="after")
    def _ensure_non_negative_counts(self) -> TrajectoryV1:
        """Sanity-check numeric fields."""
        if self.cost_usd < 0:
            raise ValueError("cost_usd must be non‑negative")
        if self.latency_ms < 0:
            raise ValueError("latency_ms must be non‑negative")
        if self.cmi_score < 0 or self.cmi_score > 1:
            raise ValueError("cmi_score must be in [0, 1]")
        return self

    def model_dump_ndjson(self) -> str:
        """Serialize to a single NDJSON line (compact, ``sort_keys=True``)."""
        return json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
        )


def cmi_score_from_stats(n_tokens: int, n_unknown: int, n_ambiguous: int, switch_points: int) -> float:
    """Compute a CMI score from CMI stats.

    The CMI (Code‑Mixing Index) is defined as::

        CMI = 1 - (n_monolingual / n_total)

    where ``n_monolingual`` counts tokens that are either pure Bangla or pure
    ASCII, and ``n_total`` is the overall token count.  The result is clamped
    to ``[0, 1]``.
    """
    if n_tokens == 0:
        return 0.0
    n_monolingual = n_tokens - n_unknown - n_ambiguous
    score = 1.0 - n_monolingual / n_tokens
    return max(0.0, min(1.0, score))


def write_trajectory_v1(
    run_id: str,
    model: str,
    domain: str,
    condition: str,
    task_id: str,
    trial: int,
    passed: bool,
    cost_usd: float,
    latency_ms: int,
    cmi_score: float,
    final_state_sha256: str,
    messages: list[dict[str, Any]],
    tool_calls: list[dict[str, Any]],
    judge_verdicts: list[str],
    detail: dict[str, Any] | None = None,
    *,
    extra: dict[str, Any] | None = None,
) -> str:
    """Convenience factory: build and serialise a ``TrajectoryV1`` NDJSON line.

    Returns
    -------
    str
        A single NDJSON line (``json.dumps`` with ``sort_keys=True``).
    """
    traj = TrajectoryV1(
        run_id=run_id,
        model=model,
        domain=domain,
        condition=condition,
        task_id=task_id,
        trial=trial,
        passed=passed,
        cost_usd=cost_usd,
        latency_ms=latency_ms,
        cmi_score=cmi_score,
        final_state_sha256=final_state_sha256,
        messages=messages,
        tool_calls=tool_calls,
        judge_verdicts=judge_verdicts,
        detail=detail or {},
    )
    if extra:
        # Preserve extra fields under a ``__extra__`` key so the model still
        # serialises cleanly; callers can merge them back if desired.
        traj.detail["__extra__"] = extra
    return traj.model_dump_ndjson()


def validate_trajectory_v1(line: str) -> dict[str, Any]:
    """Validate a single NDJSON line against the ``banglatau.trajectory/v1`` schema.

    Returns the parsed ``dict`` with all flat‑top scalar fields guaranteed
    (Pydantic defaults are applied).  Raises ``ValueError`` otherwise.
    """
    try:
        data = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc

    try:
        traj = TrajectoryV1.model_validate(data)
    except Exception as exc:  # pydantic.ValidationError
        raise ValueError(f"schema validation error: {exc}") from exc

    # Return the model dump so callers get the full flat‑top schema.
    return traj.model_dump(mode="json")


# ---------------------------------------------------------------------------
# Module-level convenience: the canonical schema version string.
# ---------------------------------------------------------------------------

_trajectory_schema_version = "banglatau.trajectory/v1"


def trajectory_schema_version() -> str:
    """Return the canonical trajectory schema version string."""
    return _trajectory_schema_version