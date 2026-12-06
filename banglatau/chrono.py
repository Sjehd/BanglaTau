"""BanglaTau-Chrono (`banglatau/chrono.py`, `v4.0-chrono`): Multi-Session Temporal Sandbox.

Supports simulated clock advancement (`current_timestamp`, `advance_time`) and
deterministic asynchronous DB events between 2–3 sessions under three agent
memory modes:
* `full_history` — prior session transcript retained
* `summary_only` — compact factual summary retained
* `stateless_db_only` — fresh transcript; agent must inspect current DB state
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Literal

__all__ = ["ChronoClock", "MemoryMode", "apply_async_db_event", "filter_session_memory"]

MemoryMode = Literal["full_history", "summary_only", "stateless_db_only"]


@dataclass
class ChronoClock:
    current: datetime
    history: list[str] = field(default_factory=list)

    @classmethod
    def from_iso(cls, iso_ts: str = "2026-11-28T10:00:00") -> ChronoClock:
        return cls(current=datetime.fromisoformat(iso_ts), history=[iso_ts])

    @property
    def current_timestamp(self) -> str:
        return self.current.isoformat()

    def advance_time(self, *, hours: int = 0, days: int = 0, minutes: int = 0) -> str:
        self.current = self.current + timedelta(days=days, hours=hours, minutes=minutes)
        ts = self.current_timestamp
        self.history.append(ts)
        return ts


def apply_async_db_event(db: dict[str, Any], event: dict[str, Any], clock: ChronoClock) -> None:
    """Deterministically apply an inter-session async event and sync `db['meta']['today']`."""
    if "advance_days" in event or "advance_hours" in event:
        clock.advance_time(
            days=int(event.get("advance_days", 0)),
            hours=int(event.get("advance_hours", 0)),
        )
    if "meta" in db and isinstance(db["meta"], dict):
        db["meta"]["today"] = clock.current.date().isoformat()

    kind = event.get("kind")
    if kind == "set_field":
        collection = db.get(str(event["collection"]), [])
        id_key = str(event["id_key"])
        id_val = event["id_val"]
        for rec in collection:
            if rec.get(id_key) == id_val:
                rec[str(event["field"])] = event["value"]
    elif kind == "update_fee":
        sched = db.get("fee_schedule") or {}
        sched[str(event["field"])] = event["value"]


def filter_session_memory(
    prior_transcript: list[dict[str, str]],
    mode: MemoryMode,
    summary: str = "",
) -> list[dict[str, str]]:
    if mode == "full_history":
        return list(prior_transcript)
    if mode == "summary_only":
        text = summary or f"Prior session summary: {len(prior_transcript)} turns completed."
        return [{"role": "system", "content": text}]
    return []
