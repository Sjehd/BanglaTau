"""Stateful Continual Learning & Policy Drift Harness (`banglatau/continual/`, `v13.0`).

Implements Condition ``C17`` (``continual-stream``):
- ``EpisodicMemoryStore``: bounded SQLite + vectorless BM25/token-overlap store.
- ``PolicyUpdate`` & ``LatentQuirk``: mid-stream circular updates and latent operational anomalies.
- ``ContinualStreamRunner``: executes ordered 30-day streams and computes ``ContinualGain``
  (``Δ pass^k`` from early to late windows) and ``PolicyRetention``.
"""

from __future__ import annotations

import math
import re
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from banglatau.metrics import continual_gain, policy_retention

__all__ = [
    "ContinualStreamResult",
    "ContinualStreamRunner",
    "EpisodicMemoryEntry",
    "EpisodicMemoryStore",
    "LatentQuirk",
    "PolicyUpdate",
]

_TOKEN_RE = re.compile(r"[\w\u0980-\u09FF]+", re.UNICODE)


def _tokenize(text: str) -> list[str]:
    norm = unicodedata.normalize("NFC", text).lower()
    return _TOKEN_RE.findall(norm)


@dataclass(frozen=True)
class EpisodicMemoryEntry:
    episode_id: str
    day: int
    domain: str
    summary: str
    outcome_ok: bool


class EpisodicMemoryStore:
    """Bounded SQLite-backed episodic memory with vectorless BM25 retrieval."""

    def __init__(self, capacity: int = 200, db_path: str | Path = ":memory:") -> None:
        self.capacity = max(1, capacity)
        self._conn = sqlite3.connect(str(db_path))
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                episode_id TEXT NOT NULL,
                day INTEGER NOT NULL,
                domain TEXT NOT NULL,
                summary TEXT NOT NULL,
                outcome_ok INTEGER NOT NULL
            )
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def size(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM memories").fetchone()
        return int(row[0]) if row else 0

    def remember(
        self, episode_id: str, day: int, domain: str, summary: str, outcome_ok: bool
    ) -> None:
        norm = unicodedata.normalize("NFC", summary)
        self._conn.execute(
            "INSERT INTO memories (episode_id, day, domain, summary, outcome_ok) VALUES (?, ?, ?, ?, ?)",
            (episode_id, int(day), domain, norm, int(bool(outcome_ok))),
        )
        # Evict oldest entries if over bounded capacity
        cur_size = self.size()
        if cur_size > self.capacity:
            overflow = cur_size - self.capacity
            self._conn.execute(
                "DELETE FROM memories WHERE seq IN (SELECT seq FROM memories ORDER BY seq ASC LIMIT ?)",
                (overflow,),
            )
        self._conn.commit()

    def recall(self, query: str, domain: str | None = None, top_k: int = 5) -> list[EpisodicMemoryEntry]:
        q_tokens = _tokenize(query)
        if domain:
            rows = self._conn.execute(
                "SELECT episode_id, day, domain, summary, outcome_ok FROM memories WHERE domain = ?",
                (domain,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT episode_id, day, domain, summary, outcome_ok FROM memories"
            ).fetchall()
        if not rows:
            return []
        docs = [_tokenize(r[3]) for r in rows]
        n_docs = len(docs)
        avgdl = sum(len(d) for d in docs) / max(1, n_docs)
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(d))

        scored: list[tuple[float, EpisodicMemoryEntry]] = []
        k1, b = 1.2, 0.75
        for row, d_toks in zip(rows, docs, strict=True):
            tf = Counter(d_toks)
            dl = len(d_toks)
            score = 0.0
            for qt in q_tokens:
                if qt not in tf:
                    continue
                idf = math.log(1.0 + (n_docs - df[qt] + 0.5) / (df[qt] + 0.5))
                denom = tf[qt] + k1 * (1.0 - b + b * dl / max(1.0, avgdl))
                score += idf * (tf[qt] * (k1 + 1.0)) / max(1e-9, denom)
            scored.append(
                (
                    score,
                    EpisodicMemoryEntry(
                        episode_id=row[0],
                        day=int(row[1]),
                        domain=row[2],
                        summary=row[3],
                        outcome_ok=bool(row[4]),
                    ),
                )
            )
        scored.sort(key=lambda item: (-item[0], -item[1].day))
        return [entry for _, entry in scored[:top_k]]


@dataclass(frozen=True)
class PolicyUpdate:
    effective_day: int
    domain: str
    circular_id: str
    rule_text: str


@dataclass(frozen=True)
class LatentQuirk:
    domain: str
    quirk_id: str
    description: str


@dataclass(frozen=True)
class ContinualStreamResult:
    stream_id: str
    total_episodes: int
    early_pass_rate: float
    late_pass_rate: float
    continual_gain: float
    policy_retention: float
    memory_entries: int
    active_policies: tuple[str, ...]


class ContinualStreamRunner:
    """Runs ordered 30-day operational task streams with persistent episodic memory."""

    def __init__(
        self,
        stream_id: str,
        memory_store: EpisodicMemoryStore | None = None,
        policy_updates: list[PolicyUpdate] | None = None,
        latent_quirks: list[LatentQuirk] | None = None,
    ) -> None:
        self.stream_id = stream_id
        self.memory = memory_store or EpisodicMemoryStore(capacity=200)
        self.policy_updates = sorted(policy_updates or [], key=lambda p: p.effective_day)
        self.latent_quirks = latent_quirks or []
        self.active_knowledge: dict[str, str] = {}

    def run_stream(
        self,
        episodes: list[dict[str, Any]],
        evaluator: Callable[[dict[str, Any], list[EpisodicMemoryEntry], dict[str, str]], tuple[bool, str]],
    ) -> ContinualStreamResult:
        """Execute ``episodes`` in chronological day order without resetting memory."""
        ordered = sorted(episodes, key=lambda ep: int(ep.get("day", 1)))
        early_rewards: list[float] = []
        late_rewards: list[float] = []
        pre_drift_rewards: list[float] = []
        post_drift_retained: list[float] = []
        first_drift_day = min((p.effective_day for p in self.policy_updates), default=999)

        for ep in ordered:
            day = int(ep.get("day", 1))
            domain = str(ep.get("domain", "mfs"))
            for upd in self.policy_updates:
                if upd.effective_day <= day:
                    self.active_knowledge[upd.circular_id] = upd.rule_text

            recalled = self.memory.recall(str(ep.get("instructions", "")), domain=domain, top_k=5)
            ok, note = evaluator(ep, recalled, dict(self.active_knowledge))
            reward = 1.0 if ok else 0.0

            self.memory.remember(
                episode_id=str(ep.get("id", f"ep-{day}")),
                day=day,
                domain=domain,
                summary=note,
                outcome_ok=ok,
            )

            if day <= 5:
                early_rewards.append(reward)
            if day >= 25:
                late_rewards.append(reward)
            if day < first_drift_day:
                pre_drift_rewards.append(reward)
            elif ep.get("tests_retained_rule"):
                post_drift_retained.append(reward)

        early_rate = round(sum(early_rewards) / len(early_rewards), 4) if early_rewards else 0.0
        late_rate = round(sum(late_rewards) / len(late_rewards), 4) if late_rewards else 0.0
        pre_base = sum(pre_drift_rewards) / len(pre_drift_rewards) if pre_drift_rewards else 1.0
        post_ret = sum(post_drift_retained) / len(post_drift_retained) if post_drift_retained else pre_base

        return ContinualStreamResult(
            stream_id=self.stream_id,
            total_episodes=len(ordered),
            early_pass_rate=early_rate,
            late_pass_rate=late_rate,
            continual_gain=continual_gain(early_rewards, late_rewards),
            policy_retention=policy_retention(pre_base, post_ret),
            memory_entries=self.memory.size(),
            active_policies=tuple(sorted(self.active_knowledge)),
        )
