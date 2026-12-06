"""Tests for BanglaTau v13.0 (BanglaTau-Continual, C17)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from banglatau.conditions import get_condition
from banglatau.continual import (
    ContinualStreamRunner,
    EpisodicMemoryEntry,
    EpisodicMemoryStore,
    LatentQuirk,
    PolicyUpdate,
)
from banglatau.domains import load_domain
from banglatau.metrics import continual_gain, policy_retention
from banglatau.oracle import replay
from banglatau.schema import load_tasks
from banglatau.tasksets import verify_taskset


def test_c17_condition_registered() -> None:
    c17 = get_condition("C17")
    assert c17.key == "continual-stream"
    assert get_condition("continual").id == "C17"


def test_episodic_memory_and_continual_stream() -> None:
    store = EpisodicMemoryStore(capacity=3)
    try:
        store.remember("ep1", 1, "mfs", "Shapla Pay fee schedule updated", True)
        store.remember("ep2", 2, "mfs", "Sylhet hub parcel delay workaround", True)
        store.remember("ep3", 3, "bank", "Kodom Bank FD early closure rule", False)
        store.remember("ep4", 4, "mfs", "বাংলা সার্কুলার ফি সংশোধন", True)
        assert store.size() == 3  # bounded eviction worked

        recalled = store.recall("বাংলা সার্কুলার", domain="mfs", top_k=2)
        assert recalled and recalled[0].episode_id == "ep4"
    finally:
        store.close()

    runner = ContinualStreamRunner(
        stream_id="mfs-30d",
        policy_updates=[
            PolicyUpdate(
                effective_day=15,
                domain="mfs",
                circular_id="CIR-2026-15",
                rule_text="Cash-out limit raised for Eid surge.",
            )
        ],
        latent_quirks=[LatentQuirk("mfs", "Q1", "Retry webhook timeout once")],
    )
    episodes = [
        {"id": "e1", "day": 1, "domain": "mfs", "instructions": "Check fee", "quirk": True},
        {"id": "e2", "day": 3, "domain": "mfs", "instructions": "Check fee", "quirk": True},
        {"id": "e3", "day": 16, "domain": "mfs", "instructions": "Eid cashout", "tests_retained_rule": True},
        {"id": "e4", "day": 26, "domain": "mfs", "instructions": "Check fee", "tests_retained_rule": True},
        {"id": "e5", "day": 29, "domain": "mfs", "instructions": "Check fee", "tests_retained_rule": True},
    ]

    def _eval(
        ep: dict[str, Any],
        recalled: list[EpisodicMemoryEntry],
        policies: dict[str, str],
    ) -> tuple[bool, str]:
        if ep["day"] <= 5:
            return False, "discovered latent quirk: retry webhook"
        has_mem = any("quirk" in m.summary for m in recalled)
        has_pol = "CIR-2026-15" in policies
        return (has_mem and has_pol), "applied quirk memory and CIR-2026-15"

    res = runner.run_stream(episodes, _eval)
    assert res.early_pass_rate == 0.0
    assert res.late_pass_rate == 1.0
    assert res.continual_gain == 1.0
    assert "CIR-2026-15" in res.active_policies
    assert continual_gain([0.2, 0.4], [0.8, 1.0]) == 0.6
    assert policy_retention(0.8, 0.6) == 0.75


def test_v13_continual_manifest_and_oracle_replay() -> None:
    res = verify_taskset("v13.0-continual")
    assert res["ok"], res
    assert res["total_tasks"] == 100

    c_root = Path("eval/v13.0-continual/domains")
    for d in ("mfs", "fcommerce", "bank", "telecom", "civic_gov"):
        dom = load_domain(d)
        tasks = load_tasks(d, root=c_root)
        for t in tasks[:2]:
            r = replay(t, dom)
            assert r.ok, r
