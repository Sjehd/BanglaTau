"""Tests for Stage 4 (`v8.0` — `BanglaTau-FullDuplex & Entity`, `C12`)."""

from __future__ import annotations

import pytest
from banglatau.domains import load_domain
from banglatau.duplex import edit_distance, extract_entities, score_entities, simulate
from banglatau.oracle import replay, run_oracle
from banglatau.paths import repo_root
from banglatau.realism.dialects import (
    ACOUSTIC_PROFILES,
    DIALECTS,
    apply_acoustic_profile,
    dialectize,
)
from banglatau.tasksets import verify_taskset

ROOT = repo_root() / "eval" / "v8.0-duplex" / "domains"


def _u(slot: str, text: str, t: int = 0, **kw: object) -> dict:
    return {"t_ms": t, "speaker": "user", "slot": slot, "text": text, **kw}


def test_phone_chunks_double_triple_and_self_corrections() -> None:
    ph = "শূন্য এক ট্রিপল শূন্য, ট্রিপল শূন্য এক শূন্য, ছয়"
    assert extract_entities([_u("phone", ph)])["phone"] == "01000000106"
    assert extract_entities([_u("phone", "ডাবল শূন্য এক")])["phone"] == "001"
    fix = ph.replace("ছয়", "সাত") + ", শেষের ডিজিট সাত না, ছয় হবে"
    assert extract_entities([_u("phone", fix)])["phone"] == "01000000106"
    restart = "এক দুই তিন, মানে ভুল বললাম, " + ph
    assert extract_entities([_u("phone", restart)])["phone"] == "01000000106"
    assert extract_entities([_u("phone", "০১০০০০০০১০৬")])["phone"] == "01000000106"


def test_trx_amount_address_and_later_event_wins() -> None:
    assert extract_entities([_u("trx_id", "টি ফর টাঙ্গাইল, নাইন নাইন এইট ওয়ান")])["trx_id"] == "T9981"
    assert extract_entities([_u("trx_id", "বি ফর বাংলাদেশ, ডাবল সেভেন")])["trx_id"] == "B77"
    assert extract_entities([_u("amount", "পাঁচ হাজার না, ছয় হাজার")])["amount"] == 6000
    assert extract_entities([_u("amount", "পঁয়তাল্লিশ হাজার সাতশো পঞ্চাশ")])["amount"] == 45750
    assert extract_entities([_u("amount", "দেড় লাখ")])["amount"] == 150000
    assert extract_entities([_u("amount", "hmm")]) == {}
    addr = extract_entities([_u("address", "বাসা চৌদ্দ, রোড ৫, ধানমন্ডি, ঢাকা")])["address"]
    assert addr == "House 14, Road 5, Dhanmondi, Dhaka"
    both = extract_entities([_u("amount", "এক হাজার", t=1), _u("amount", "দুই হাজার", t=5)])
    assert both["amount"] == 2000
    assert extract_entities([{"t_ms": 0, "speaker": "agent", "slot": "amount", "text": "দুই হাজার"}]) == {}


def test_entity_scoring() -> None:
    assert edit_distance("T9981", "T9981") == 0
    assert edit_distance("T9981", "T9891") == 2
    exp = {"phone": "01000000106", "amount": 6000}
    s = score_entities({"phone": "01000000106", "amount": 5000}, exp, pre_correction={"amount": 5000})
    assert s["entity_exact_match"] == 0.5
    assert s["entity_edit_distance"] == 1
    assert s["self_correction_recovery_rate"] == 0.0
    good = score_entities(exp, exp, pre_correction={"amount": 5000})
    assert good["self_correction_recovery_rate"] == 1.0


def test_frame_clock_barge_in_truncation_reask_and_repeat() -> None:
    long_text = " ".join(f"শব্দ{i}" for i in range(20))
    ev = [
        _u("chitchat", "হ্যালো", t=0),
        {"t_ms": 2000, "speaker": "agent", "text": long_text},
        _u("chitchat", "থামুন", t=3510, barge_in=True),
        _u("phone", "এক দুই", t=6000),
        {"t_ms": 9000, "speaker": "agent", "text": "নম্বরটি আবার বলুন", "reask_slot": "phone"},
    ]
    res = simulate(ev, frame_ms=40)
    assert 0 < res.barge_in_stop_latency_ms <= 40
    assert res.truncated_utterances[0]["spoken_words"] == 5
    assert res.unnecessary_reask_count == 1
    assert res.time_to_first_audio_ms == 2000 - 350
    assert 0.0 < res.overlap_ratio < 0.1
    assert res.repeats_truncated_speech is False

    repeat = [*ev[:3], {"t_ms": 9000, "speaker": "agent", "text": "শব্দ0 শব্দ1 শব্দ2 শব্দ3"}]
    assert simulate(repeat).repeats_truncated_speech is True

    with pytest.raises(ValueError):
        simulate(ev, frame_ms=10)
    assert simulate([]).overlap_ratio == 0.0


def test_dialects_and_acoustic_profiles_are_deterministic() -> None:
    assert set(DIALECTS) == {"bn-dhaka", "bn-ctg", "bn-syl", "bn-regional"}
    assert dialectize("কী বলুন", "bn-syl") == "কিতা কইন"
    assert dialectize("কী বলুন", "bn-syl") == dialectize("কী বলুন", "bn-syl")
    with pytest.raises(KeyError):
        dialectize("x", "bn-xx")
    pcm = [int(1000 * ((i % 20) - 10)) for i in range(800)]
    for prof in ACOUSTIC_PROFILES.values():
        a = apply_acoustic_profile(pcm, prof, seed="s")
        assert a == apply_acoustic_profile(pcm, prof, seed="s")
        assert len(a) == len(pcm)
    assert apply_acoustic_profile([], ACOUSTIC_PROFILES["gsm-dropout"]) == []
    gsm = apply_acoustic_profile(pcm, ACOUSTIC_PROFILES["gsm-dropout"], seed="s")
    assert 0 in gsm[160:200]


def test_v8_manifest_oracle_and_entity_tamper_detection() -> None:
    res = verify_taskset("v8.0-duplex")
    assert res["ok"] is True, res["errors"]
    assert res["total_tasks"] == 40
    all_tasks = []
    for d in ("mfs", "logistics"):
        results = run_oracle(d, root=ROOT)
        assert all(r.ok for r in results), [r.error for r in results if not r.ok][:3]
        all_tasks += load_domain(d, root=ROOT).tasks
    assert len(all_tasks) == 40
    assert {t.dialect_profile for t in all_tasks} == set(DIALECTS)
    families = {t.notes for t in all_tasks}
    assert {"phone_chunked", "trx_phonetic", "amount_compound", "address_multipart", "trx_barge_in"} <= families

    mfs = load_domain("mfs", root=ROOT)
    task = mfs.tasks[0]
    tampered = task.model_copy(update={"expected_entities": {"phone": "01000000999", "amount": 1}})
    out = replay(tampered, mfs)
    assert out.ok is False and "duplex entities" in str(out.error)
