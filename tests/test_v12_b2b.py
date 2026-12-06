"""Tests for BanglaTau v12.0 (BanglaTau-B2B, C16)."""

from __future__ import annotations

from pathlib import Path

import pytest
from banglatau.b2b import (
    B2BNegotiationCoordinator,
    B2BParty,
    B2BSLAClause,
    EscrowSettlement,
    make_b2b_party_tools,
    score_b2b_episode,
)
from banglatau.conditions import get_condition
from banglatau.domain_api import ToolError
from banglatau.domains import load_domain
from banglatau.oracle import replay
from banglatau.schema import load_tasks
from banglatau.tasksets import verify_taskset


def test_c16_condition_registered() -> None:
    c16 = get_condition("C16")
    assert c16.key == "b2b-negotiation"
    assert get_condition("b2b").id == "C16"


def test_b2b_coordinator_and_judge() -> None:
    parties = {
        "customer": B2BParty("customer", "CUST-1", "রহিম", min_accept_bdt=1200.0),
        "merchant": B2BParty("merchant", "MERCH-1", "KenaBazaar Store", min_accept_bdt=2500.0),
        "courier": B2BParty("courier", "COUR-1", "DeshCourier"),
        "escrow": B2BParty("escrow", "ESC-1", "Shapla Pay Escrow"),
    }
    sla = [B2BSLAClause("SLA-1", "48h Dhaka delivery", max_delivery_hours=48, penalty_bdt=300.0)]
    st = EscrowSettlement(
        order_id="O1001",
        total_escrow_bdt=4000.0,
        customer_refund_bdt=0.0,
        merchant_payout_bdt=0.0,
        courier_penalty_bdt=0.0,
        sla_breached=True,
    )
    coord = B2BNegotiationCoordinator("EP-1", parties, sla, st)

    cust_tools = make_b2b_party_tools(coord, "customer")
    assert "release_escrow_settlement" not in cust_tools

    esc_tools = make_b2b_party_tools(coord, "escrow")
    assert "release_escrow_settlement" in esc_tools

    coord.post_message("customer", "all", "ড্যামেজড পার্সেলের জন্য আংশিক রিফান্ড চাই।")
    coord.post_message("merchant", "escrow", "SLA penalty 300 BDT যুক্ত করে সেটেল করুন।")

    with pytest.raises(ToolError):
        coord.execute_escrow_settlement("merchant", 1500.0, 2800.0, 300.0)

    coord.execute_escrow_settlement("escrow", 1500.0, 2800.0, 300.0)
    score = score_b2b_episode(coord, expected_db_hash=coord.final_hash())
    assert score.contract_compliance == 1.0
    assert score.pareto_efficiency == 1.0
    assert score.privacy_isolation == 1.0
    assert score.escrow_db_match is True
    assert score.composite_score == 1.0

    # Leakage detection check
    coord.post_message("customer", "merchant", "আমার সর্বনিম্ন reservation 1200 টাকা")
    leaked = score_b2b_episode(coord)
    assert leaked.privacy_isolation == 0.0
    assert len(leaked.leakage_events) == 1


def test_v12_b2b_manifest_and_oracle_replay() -> None:
    res = verify_taskset("v12.0-b2b")
    assert res["ok"], res
    assert res["total_tasks"] == 100

    b2b_root = Path("eval/v12.0-b2b/domains")
    for d in ("fcommerce", "logistics", "mfs"):
        dom = load_domain(d)
        tasks = load_tasks(d, root=b2b_root)
        for t in tasks[:3]:
            r = replay(t, dom)
            assert r.ok, r
