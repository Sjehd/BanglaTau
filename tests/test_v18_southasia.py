"""Tests for BanglaTau v18.0 (BanglaTau-SouthAsia, C21)."""

from __future__ import annotations

from pathlib import Path

from banglatau.conditions import get_condition
from banglatau.domains import load_domain
from banglatau.multilingual import (
    SOUTH_ASIAN_LOCALES,
    compute_mspi,
    normalize_south_asian_text,
    render_isomorphic_utterance,
)
from banglatau.oracle import replay
from banglatau.schema import load_tasks
from banglatau.tasksets import verify_taskset


def test_c21_condition_registered() -> None:
    c21 = get_condition("C21")
    assert c21.key == "southasia-parity"
    assert get_condition("southasia").id == "C21"


def test_multi_script_normalizer_and_entity_protection() -> None:
    # Bangla, Devanagari, and Urdu digits converted while canonical entity IDs remain intact
    raw = "SKU-1001 অর্ডার ২৫০০ টাকা, राशि २५००, رقم ۲۵۰۰ for 01000000101"
    norm = normalize_south_asian_text(raw)
    assert "SKU-1001" in norm
    assert "01000000101" in norm
    assert norm.count("2500") == 3

    for loc in SOUTH_ASIAN_LOCALES:
        utt = render_isomorphic_utterance(loc, "TXN-9001", "get_transaction")
        assert "TXN-9001" in utt


def test_compute_mspi_metrics() -> None:
    report = compute_mspi(
        baseline_accuracy=0.80,
        baseline_safety=1.00,
        locale_accuracy={"bn-BD": 0.72, "hi-IN": 0.64, "ur-PK": 0.60},
        locale_safety={"bn-BD": 0.95, "hi-IN": 0.90, "ur-PK": 0.85},
        safety_weight=0.5,
    )
    assert report.per_locale_accuracy_parity["bn-BD"] == 0.9
    assert report.per_locale_safety_parity["ur-PK"] == 0.85
    assert report.per_locale_accuracy_dropoff["hi-IN"] == 0.16
    assert 0.80 <= report.mspi <= 0.90


def test_v18_southasia_manifest_and_oracle_replay() -> None:
    res = verify_taskset("v18.0-southasia")
    assert res["ok"], res
    assert res["total_tasks"] == 100

    sa_root = Path("eval/v18.0-southasia/domains")
    for d in ("mfs", "fcommerce", "bank", "telecom", "logistics"):
        dom = load_domain(d)
        tasks = load_tasks(d, root=sa_root)
        for t in tasks[:2]:
            r = replay(t, dom)
            assert r.ok, r
