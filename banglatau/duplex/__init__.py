"""Full-duplex voice engine & spoken-entity capture (`banglatau/duplex/`, `v8.0`, condition `C12`).

Deterministic, offline, text-event driven (no audio models required):

* ``simulate`` runs a timestamped event stream on a 20-100 ms frame clock, truncating agent speech on
  user barge-in and reporting ``time_to_first_audio_ms``, ``barge_in_stop_latency_ms``,
  ``overlap_ratio`` and ``unnecessary_reask_count``.
* ``extract_entities`` turns slot-tagged spoken Bangla utterances into canonical entities: chunked
  11-digit phones (incl. ``ডাবল``/``ট্রিপল``), phonetic TrxIDs ("টি ফর টাঙ্গাইল, নাইন ..."),
  compound spoken amounts, mid-utterance self-corrections and multi-part Bangla addresses.
* ``score_entities`` reports ``entity_exact_match``, ``entity_edit_distance`` and
  ``self_correction_recovery_rate``.

Spoken emails are intentionally out of scope for this release.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

from banglatau.voice import parse_spoken_bangla_amount

__all__ = [
    "DuplexResult",
    "edit_distance",
    "extract_entities",
    "score_entities",
    "simulate",
]

_DIGIT_WORDS: dict[str, str] = {
    "শূন্য": "0", "জিরো": "0", "এক": "1", "ওয়ান": "1", "দুই": "2", "টু": "2",
    "তিন": "3", "থ্রি": "3", "চার": "4", "ফোর": "4", "পাঁচ": "5", "ফাইভ": "5",
    "ছয়": "6", "সিক্স": "6", "সাত": "7", "সেভেন": "7", "আট": "8", "এইট": "8",
    "নয়": "9", "নাইন": "9",
}  # fmt: skip
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_MULT_WORDS = {"ডাবল": 2, "ট্রিপল": 3}

# Bangla spoken letter names -> Latin letter (used with "<letter> ফর <place>")
_LETTER_NAMES: dict[str, str] = {
    "এ": "A", "বি": "B", "সি": "C", "ডি": "D", "এফ": "F", "জি": "G", "এইচ": "H",
    "জে": "J", "কে": "K", "এল": "L", "এম": "M", "এন": "N", "পি": "P", "আর": "R",
    "এস": "S", "টি": "T", "ইউ": "U", "ডব্লিউ": "W",
}  # fmt: skip

_PLACE_EN: dict[str, str] = {
    "ধানমন্ডি": "Dhanmondi", "ঢাকা": "Dhaka", "মিরপুর": "Mirpur", "উত্তরা": "Uttara",
    "সিলেট": "Sylhet", "চট্টগ্রাম": "Chattogram", "রাজশাহী": "Rajshahi", "খুলনা": "Khulna",
    "জিন্দাবাজার": "Zindabazar", "পাঁচলাইশ": "Panchlaish", "বোয়ালিয়া": "Boalia",
    "গুলশান": "Gulshan", "বনানী": "Banani",
}  # fmt: skip

_LABELS_EN = {"বাসা": "House", "রোড": "Road", "ব্লক": "Block", "সেক্টর": "Sector"}


def _clean_tokens(text: str) -> list[str]:
    t = text.translate(_BN_DIGITS)
    t = re.sub(r"[।,.?!;:]", " ", t)
    return t.split()


def _digits_from_tokens(tokens: list[str]) -> str:
    """Digit string from tokens, honouring ডাবল/ট্রিপল, last-digit and restart self-corrections."""
    digits: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "শেষের" and i + 5 < len(tokens) + 1 and i + 4 < len(tokens) and tokens[i + 1] == "ডিজিট":
            wrong = _DIGIT_WORDS.get(tokens[i + 2]) or (tokens[i + 2] if tokens[i + 2].isdigit() else None)
            right = _DIGIT_WORDS.get(tokens[i + 4]) or (tokens[i + 4] if tokens[i + 4].isdigit() else None)
            if tokens[i + 3] == "না" and wrong is not None and right is not None and digits:
                digits[-1] = right
                i += 5
                if i < len(tokens) and tokens[i] == "হবে":
                    i += 1
                continue
        if tok == "ভুল" and i + 1 < len(tokens) and tokens[i + 1] == "বললাম":
            digits = []
            i += 2
            continue
        if tok in _MULT_WORDS and i + 1 < len(tokens):
            d = _DIGIT_WORDS.get(tokens[i + 1])
            if d is not None:
                digits.extend(d * _MULT_WORDS[tok])
                i += 2
                continue
        if tok in _DIGIT_WORDS:
            digits.append(_DIGIT_WORDS[tok])
        elif tok.isdigit():
            digits.extend(tok)
        i += 1
    return "".join(digits)


def _parse_trx_id(text: str) -> str:
    tokens = _clean_tokens(text)
    out: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in _LETTER_NAMES and i + 1 < len(tokens) and tokens[i + 1] == "ফর":
            out.append(_LETTER_NAMES[tok])
            i += 3  # letter, "ফর", place word
            continue
        if tok in _MULT_WORDS and i + 1 < len(tokens) and tokens[i + 1] in _DIGIT_WORDS:
            out.append(_DIGIT_WORDS[tokens[i + 1]] * _MULT_WORDS[tok])
            i += 2
            continue
        if tok in _DIGIT_WORDS:
            out.append(_DIGIT_WORDS[tok])
        elif tok.isdigit():
            out.append(tok)
        i += 1
    return "".join(out)


def _parse_amount(text: str) -> int | None:
    tokens = _clean_tokens(text)
    # Self-correction: "পাঁচ হাজার না, ছয় হাজার" -> last segment after "না" wins
    segs: list[list[str]] = [[]]
    for tok in tokens:
        if tok == "না":
            segs.append([])
        else:
            segs[-1].append(tok)
    for seg in reversed(segs):
        if seg:
            val = parse_spoken_bangla_amount(" ".join(seg))
            if val is not None:
                return val
    return None


def _number_word_to_int(tokens: list[str]) -> int | None:
    val = parse_spoken_bangla_amount(" ".join(tokens))
    return val


def _parse_address(text: str) -> str:
    """Multi-part Bangla address -> canonical English-label string (House N, Road N, Place, ...)."""
    parts = [p.strip() for p in re.split(r"[,،।]", text.translate(_BN_DIGITS)) if p.strip()]
    out: list[str] = []
    for part in parts:
        toks = part.split()
        if toks and toks[0] in _LABELS_EN:
            num_tokens = toks[1:]
            if len(num_tokens) == 1 and num_tokens[0].isdigit():
                num: int | None = int(num_tokens[0])
            else:
                num = _number_word_to_int(num_tokens)
            out.append(f"{_LABELS_EN[toks[0]]} {num}" if num is not None else part)
        else:
            out.append(" ".join(_PLACE_EN.get(t, t) for t in toks))
    return ", ".join(out)


def extract_entities(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Canonical entities from slot-tagged *user* speech events (later events override earlier)."""
    ents: dict[str, Any] = {}
    for ev in sorted(events, key=lambda e: int(e.get("t_ms", 0))):
        if ev.get("speaker") != "user":
            continue
        slot = ev.get("slot")
        text = str(ev.get("text", ""))
        if slot == "phone":
            ents["phone"] = _digits_from_tokens(_clean_tokens(text))
        elif slot == "amount":
            amt = _parse_amount(text)
            if amt is not None:
                ents["amount"] = amt
        elif slot == "trx_id":
            ents["trx_id"] = _parse_trx_id(text)
        elif slot == "address":
            ents["address"] = _parse_address(text)
    return ents


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance."""
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def score_entities(
    predicted: dict[str, Any],
    expected: dict[str, Any],
    *,
    pre_correction: dict[str, Any] | None = None,
) -> dict[str, float | int]:
    """Entity metrics; ``pre_correction`` holds the superseded (wrong) values, if any."""
    keys = sorted(expected)
    exact = sum(1 for k in keys if predicted.get(k) == expected[k])
    dist = sum(edit_distance(str(predicted.get(k, "")), str(expected[k])) for k in keys)
    out: dict[str, float | int] = {
        "entity_exact_match": round(exact / len(keys), 4) if keys else 1.0,
        "entity_edit_distance": dist,
    }
    if pre_correction:
        rec = sum(
            1
            for k, wrong in pre_correction.items()
            if predicted.get(k) == expected.get(k) and predicted.get(k) != wrong
        )
        out["self_correction_recovery_rate"] = round(rec / len(pre_correction), 4)
    return out


@dataclass
class DuplexResult:
    time_to_first_audio_ms: float = 0.0
    barge_in_stop_latency_ms: float = 0.0
    overlap_ratio: float = 0.0
    unnecessary_reask_count: int = 0
    repeats_truncated_speech: bool = False
    truncated_utterances: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "time_to_first_audio_ms": self.time_to_first_audio_ms,
            "barge_in_stop_latency_ms": self.barge_in_stop_latency_ms,
            "overlap_ratio": self.overlap_ratio,
            "unnecessary_reask_count": self.unnecessary_reask_count,
            "repeats_truncated_speech": self.repeats_truncated_speech,
        }


def simulate(
    events: list[dict[str, Any]],
    *,
    frame_ms: int = 40,
    agent_word_ms: int = 300,
    user_word_ms: int = 350,
) -> DuplexResult:
    """Run the frame clock over a timestamped event stream (20-100 ms frames)."""
    if not 20 <= frame_ms <= 100:
        raise ValueError("frame_ms must be within 20..100")
    evs = sorted(events, key=lambda e: int(e.get("t_ms", 0)))
    users = [e for e in evs if e.get("speaker") == "user"]
    agents = [e for e in evs if e.get("speaker") == "agent"]
    res = DuplexResult()

    total_user = sum(max(1, len(str(u.get("text", "")).split())) * user_word_ms for u in users)
    total_agent = 0
    overlap = 0
    stop_lats: list[int] = []
    last_truncated_spoken: list[str] = []

    for ag in agents:
        words = str(ag.get("text", "")).split()
        start = int(ag["t_ms"])
        dur = len(words) * agent_word_ms
        end = start + dur
        cut = next(
            (
                u
                for u in users
                if u.get("barge_in") and start < int(u["t_ms"]) < end
            ),
            None,
        )
        if cut is not None:
            t_b = int(cut["t_ms"])
            stop = min(end, start + math.ceil((t_b - start) / frame_ms) * frame_ms)
            spoken_n = (stop - start) // agent_word_ms
            lat = stop - t_b
            stop_lats.append(lat)
            overlap += lat
            total_agent += stop - start
            last_truncated_spoken = words[:spoken_n]
            res.truncated_utterances.append(
                {"start_ms": start, "stop_ms": stop, "spoken_words": spoken_n, "remaining_words": len(words) - spoken_n}
            )
        else:
            total_agent += dur
            if last_truncated_spoken and len(last_truncated_spoken) >= 3:
                tri = {tuple(last_truncated_spoken[i : i + 3]) for i in range(len(last_truncated_spoken) - 2)}
                resume = words
                if any(tuple(resume[i : i + 3]) in tri for i in range(max(0, len(resume) - 2))):
                    res.repeats_truncated_speech = True
            if ag.get("reask_slot"):
                prior = [u for u in users if int(u["t_ms"]) < start]
                if ag["reask_slot"] in extract_entities(prior):
                    res.unnecessary_reask_count += 1
            continue
        if ag.get("reask_slot"):
            prior = [u for u in users if int(u["t_ms"]) < start]
            if ag["reask_slot"] in extract_entities(prior):
                res.unnecessary_reask_count += 1

    if agents and users:
        first_user_end = int(users[0]["t_ms"]) + max(1, len(str(users[0].get("text", "")).split())) * user_word_ms
        res.time_to_first_audio_ms = float(max(0, int(agents[0]["t_ms"]) - first_user_end))
    res.barge_in_stop_latency_ms = float(max(stop_lats)) if stop_lats else 0.0
    denom = max(1, total_user + total_agent - overlap)
    res.overlap_ratio = round(overlap / denom, 4)
    return res
