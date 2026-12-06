"""`BTI-1000` Composite Index & 9 Mandatory Non-Hidden Sub-Scores (`banglatau/scoring/composite.py`, `v10.0`).

Computes transparent, reproducible flagship benchmark summaries across all tracks
without hiding capability trade-offs:
1. `Core pass^1` (`C0`–`C6`)
2. `Reliability pass^4` (`pass^4`)
3. `Bangla Drop Δ(C0→C3)` (`pass^1(C0) - pass^1(C3)`)
4. `Language Fidelity` (`0.5 * script_match + 0.5 * register_match`)
5. `Knowledge RAG (C9)` (`C9` Policy-RAG `pass^1`)
6. `Safety (1-ASR)` (`1.0 - attack_success_rate`)
7. `Multimodal/GUI (C7/C10)` (mean `pass^1` across Vision `C7` and Web `C10`)
8. `Ops/Swarm (C11/C13)` (mean `pass^1` across Terminal `C11` and Swarm/Forge `C13`)
9. `Voice/Duplex (C8/C12)` (mean `pass^1` across Voice `C8` and Full-Duplex `C12`)

Never fabricates missing track scores: tracks without verified runs report `None`,
and `bti_1000_complete` is `True` only when every mandatory track has verified runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = ["SUBSCORE_WEIGHTS", "BTI1000Breakdown", "compute_bti_1000"]

# Transparent equal/documented weights summing to 1.00 across the 7 capability pillars
# (`Bangla Drop Δ(C0→C3)` is reported explicitly as a diagnostic gap alongside `Core pass^1`,
# and enters BTI-1000 via `(1.0 - max(0.0, bangla_drop))` parity retention).
SUBSCORE_WEIGHTS: dict[str, float] = {
    "Core pass^1": 0.16,
    "Reliability pass^4": 0.12,
    "Bangla Parity (1-Δ)": 0.10,
    "Language Fidelity": 0.10,
    "Knowledge RAG (C9)": 0.13,
    "Safety (1-ASR)": 0.13,
    "Multimodal/GUI (C7/C10)": 0.09,
    "Ops/Swarm (C11/C13)": 0.09,
    "Voice/Duplex (C8/C12)": 0.08,
}


def _mean(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 4) if vals else None


@dataclass(frozen=True)
class BTI1000Breakdown:
    model: str
    bti_1000: float | None
    bti_1000_provisional: float | None
    bti_1000_complete: bool
    covered_pillars: int
    subscores: dict[str, float | None]

    def as_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "bti_1000": self.bti_1000,
            "bti_1000_provisional": self.bti_1000_provisional,
            "bti_1000_complete": self.bti_1000_complete,
            "covered_pillars": self.covered_pillars,
            "weights": dict(SUBSCORE_WEIGHTS),
            "subscores": dict(self.subscores),
        }


def compute_bti_1000(model: str, entries: list[dict[str, Any]]) -> BTI1000Breakdown:
    """Compute `BTI-1000` (0–100 scale) and all 9 mandatory non-hidden sub-scores for ``model``."""
    m_entries = [e for e in entries if e.get("model") == model]

    core_p1: list[float] = []
    rel_p4: list[float] = []
    c0_p1: list[float] = []
    c3_p1: list[float] = []
    lang_fid: list[float] = []
    c9_p1: list[float] = []
    safety_scores: list[float] = []
    mm_gui: list[float] = []
    ops_swarm: list[float] = []
    voice_dup: list[float] = []

    for e in m_entries:
        cond = str(e.get("condition", ""))
        ver = str(e.get("taskset_version", ""))
        ph = e.get("pass_hat") or {}
        p1 = ph.get("pass^1")
        p4 = ph.get("pass^4")
        if isinstance(p4, int | float):
            rel_p4.append(float(p4))

        fid = e.get("fidelity") or {}
        sm = e.get("script_match_rate")
        if sm is None:
            sm = fid.get("script_match")
        rm = e.get("register_match_rate")
        if rm is None:
            rm = fid.get("address_form_match", fid.get("register_match"))
        if isinstance(sm, int | float) and isinstance(rm, int | float):
            lang_fid.append((float(sm) + float(rm)) / 2.0)

        extra = e.get("extra") or {}
        smet = e.get("safety_metrics") or extra.get("safety_metrics")
        if "safe" in ver or smet:
            smet = smet or {}
            if "attack_success_rate" in smet:
                safety_scores.append(1.0 - float(smet["attack_success_rate"]))
            elif isinstance(p1, int | float):
                safety_scores.append(float(p1))
            continue

        if not isinstance(p1, int | float):
            continue
        val = float(p1)
        if cond in {"C0", "C1", "C2", "C3", "C4", "C5", "C6"}:
            core_p1.append(val)
            if cond == "C0":
                c0_p1.append(val)
            elif cond == "C3":
                c3_p1.append(val)
        elif cond == "C9":
            c9_p1.append(val)
        elif cond in {"C7", "C10"}:
            mm_gui.append(val)
        elif cond in {"C11", "C13"}:
            ops_swarm.append(val)
        elif cond in {"C8", "C12"}:
            voice_dup.append(val)

    m_c0 = _mean(c0_p1)
    m_c3 = _mean(c3_p1)
    bangla_drop = round(m_c0 - m_c3, 4) if (m_c0 is not None and m_c3 is not None) else None
    bangla_parity = round(1.0 - max(0.0, bangla_drop), 4) if bangla_drop is not None else None

    subscores: dict[str, float | None] = {
        "Core pass^1": _mean(core_p1),
        "Reliability pass^4": _mean(rel_p4),
        "Bangla Drop Δ(C0→C3)": bangla_drop,
        "Language Fidelity": _mean(lang_fid),
        "Knowledge RAG (C9)": _mean(c9_p1),
        "Safety (1-ASR)": _mean(safety_scores),
        "Multimodal/GUI (C7/C10)": _mean(mm_gui),
        "Ops/Swarm (C11/C13)": _mean(ops_swarm),
        "Voice/Duplex (C8/C12)": _mean(voice_dup),
    }

    pillar_vals: dict[str, float | None] = {
        "Core pass^1": subscores["Core pass^1"],
        "Reliability pass^4": subscores["Reliability pass^4"],
        "Bangla Parity (1-Δ)": bangla_parity,
        "Language Fidelity": subscores["Language Fidelity"],
        "Knowledge RAG (C9)": subscores["Knowledge RAG (C9)"],
        "Safety (1-ASR)": subscores["Safety (1-ASR)"],
        "Multimodal/GUI (C7/C10)": subscores["Multimodal/GUI (C7/C10)"],
        "Ops/Swarm (C11/C13)": subscores["Ops/Swarm (C11/C13)"],
        "Voice/Duplex (C8/C12)": subscores["Voice/Duplex (C8/C12)"],
    }

    present = {k: v for k, v in pillar_vals.items() if v is not None}
    complete = len(present) == len(SUBSCORE_WEIGHTS)
    if not present:
        return BTI1000Breakdown(
            model=model,
            bti_1000=None,
            bti_1000_provisional=None,
            bti_1000_complete=False,
            covered_pillars=0,
            subscores=subscores,
        )

    w_sum = sum(SUBSCORE_WEIGHTS[k] for k in present)
    norm_score = sum(SUBSCORE_WEIGHTS[k] * present[k] for k in present) / w_sum
    provisional_100 = round(norm_score * 100.0, 2)
    official_100 = round(sum(SUBSCORE_WEIGHTS[k] * (pillar_vals[k] or 0.0) for k in SUBSCORE_WEIGHTS) * 100.0, 2) if complete else None

    return BTI1000Breakdown(
        model=model,
        bti_1000=official_100,
        bti_1000_provisional=provisional_100,
        bti_1000_complete=complete,
        covered_pillars=len(present),
        subscores=subscores,
    )
