"""Canonical v6 scorer entry point.

BanglaTau's deterministic judge lives in :mod:`banglatau.scoring`.  This
module is intentionally tiny: it gives the frozen v6 release one stable,
hashable path to pin while re-exporting the exact scoring implementation used
by the runner and offline rescore.  It performs no model calls and has no
network or human-label behavior.
"""

from __future__ import annotations

from banglatau.scoring import (
    FIDELITY_FAILURE,
    INFRA_ERROR,
    PASS,
    SCORING_VERSION,
    TASK_FAILURE,
    Episode,
    ScoreResult,
    ToolCall,
    failure_bucket,
    failure_taxonomy,
    match_required_outputs,
    score_episode,
)

JUDGES_SCHEMA_VERSION = "banglatau.judges/v6"

__all__ = [
    "FIDELITY_FAILURE",
    "INFRA_ERROR",
    "JUDGES_SCHEMA_VERSION",
    "PASS",
    "SCORING_VERSION",
    "TASK_FAILURE",
    "Episode",
    "ScoreResult",
    "ToolCall",
    "failure_bucket",
    "failure_taxonomy",
    "match_required_outputs",
    "score_episode",
]
