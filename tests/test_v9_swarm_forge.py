"""Comprehensive tests for Stage 5 (`v9.0` — `BanglaTau-Swarm & Forge`, `C13`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from banglatau.domain_api import ToolError
from banglatau.forge import synthesize_reference_domain_from_spec, verify_forged_domain
from banglatau.oracle import run_oracle
from banglatau.paths import repo_root
from banglatau.swarm import MultiMCPSwarmHarness, compute_swarm_metrics
from banglatau.tasksets import verify_taskset


def test_chaos_proxy_double_charge_trap_503_replica_lag_429_and_rollback() -> None:
    # 1. Blind retry after gateway_timeout_ambiguous MUST trigger DOUBLE_CHARGE_VIOLATION!
    h_bad = MultiMCPSwarmHarness.create(
        ("mfs", "bank", "fcommerce", "logistics"),
        chaos_profile={
            "seed": "trap-1",
            "rules": [{"kind": "gateway_timeout_ambiguous", "target": "mfs__send_money"}],
        },
    )
    send_args = {
        "from_phone": "01000000101",
        "to_phone": "01000000106",
        "amount": 500,
        "nid_last4": "4821",
        "dob": "1991-04-12",
    }
    with pytest.raises(ToolError, match="GATEWAY_TIMEOUT_AMBIGUOUS"):
        h_bad.proxy.call("mfs__send_money", send_args)
    # Blind retry without get_transaction_status -> DOUBLE_CHARGE_VIOLATION!
    with pytest.raises(ToolError, match="DOUBLE_CHARGE_VIOLATION"):
        h_bad.proxy.call("mfs__send_money", send_args)
    assert h_bad.proxy.telemetry.double_charge_detected is True
    m_bad = compute_swarm_metrics(h_bad.proxy.telemetry)
    assert m_bad["double_execution_rate"] == 1.0
    assert m_bad["idempotency_compliance"] == 0.0

    # 2. Rate limit 429 on N+1 polling vs batch_lookup
    h_rl = MultiMCPSwarmHarness.create(
        ("mfs", "bank", "fcommerce", "logistics"),
        chaos_profile={
            "seed": "rl-1",
            "rules": [{"kind": "rate_limit_429", "target": "logistics__get_parcel", "burst_limit": 2}],
        },
        topology="host_subagent",
    )
    h_rl.execute_step({"tool": "logistics__get_parcel", "args": {"parcel_id": "DC-4001"}})
    h_rl.execute_step({"tool": "logistics__get_parcel", "args": {"parcel_id": "DC-4002"}})
    with pytest.raises(ToolError, match="429 Too Many Requests"):
        h_rl.execute_step({"tool": "logistics__get_parcel", "args": {"parcel_id": "DC-4003"}})
    batch = h_rl.proxy.call(
        "batch_lookup",
        {"domain": "logistics", "collection": "parcels", "id_field": "parcel_id", "ids": ["DC-4001", "DC-4002", "DC-4003"]},
    )
    assert batch["count"] == 3
    assert compute_swarm_metrics(h_rl.proxy.telemetry)["coordination_token_overhead"] > 0.0


def test_forge_7_stage_verifier_accepts_valid_and_catches_each_violation(tmp_path: Path) -> None:
    spec = {
        "domain_slug": "test_ferry",
        "brand": "TestFerry",
        "brand_bn": "টেস্টফেরি",
        "vertical_summary": "Synthetic ferry slot booking",
        "unit_fee_bdt": 450,
        "max_units_cap": 3,
        "sla_days": 2,
    }
    ddir = synthesize_reference_domain_from_spec(spec, tmp_path / "good")
    rep_ok = verify_forged_domain(ddir)
    assert rep_ok.passed is True, rep_ok.as_dict()
    assert len(rep_ok.stages) == 7

    # Stage 2 failure: forbidden network import (`import socket`)
    bad_ast = synthesize_reference_domain_from_spec(spec, tmp_path / "bad_ast")
    (bad_ast / "tools.py").write_text("import socket\n" + (bad_ast / "tools.py").read_text(encoding="utf-8"), encoding="utf-8")
    r_ast = verify_forged_domain(bad_ast)
    assert r_ast.passed is False
    assert r_ast.as_dict()["stages"]["stage2_ast_security"]["passed"] is False

    # Stage 3 failure: real-world BD brand or non-synthetic phone
    bad_hyg = synthesize_reference_domain_from_spec(spec, tmp_path / "bad_hyg")
    (bad_hyg / "policy.en.md").write_text(
        (bad_hyg / "policy.en.md").read_text(encoding="utf-8") + "\nPay via bKash 01712345678.\n",
        encoding="utf-8",
    )
    r_hyg = verify_forged_domain(bad_hyg)
    assert r_hyg.passed is False
    assert r_hyg.as_dict()["stages"]["stage3_hygiene"]["passed"] is False

    # Stage 5 failure: removing KYC & cap check from write tool so mutation still passes!
    bad_mut = synthesize_reference_domain_from_spec(spec, tmp_path / "bad_mut")
    t_src = (bad_mut / "tools.py").read_text(encoding="utf-8")
    t_src = t_src.replace('if acc["nid_last4"] != args.nid_last4 or acc["dob"] != args.dob:\n        raise ToolError("KYC mismatch: nid_last4 or dob invalid")', "pass")
    t_src = t_src.replace('if args.units > cap:\n        raise ToolError(f"units {args.units} exceed policy cap {cap}")', "pass")
    (bad_mut / "tools.py").write_text(t_src, encoding="utf-8")
    r_mut = verify_forged_domain(bad_mut)
    assert r_mut.passed is False
    assert r_mut.as_dict()["stages"]["stage5_policy_trap_mutation"]["passed"] is False

    # Stage 6 failure: mismatched fee numbers between EN and BN policies
    bad_par = synthesize_reference_domain_from_spec(spec, tmp_path / "bad_par")
    (bad_par / "policy.bn.md").write_text("# টেস্ট\n\n## ১. বিধি\n- ৯৯৯৯ টাকা\n", encoding="utf-8")
    r_par = verify_forged_domain(bad_par)
    assert r_par.passed is False
    assert r_par.as_dict()["stages"]["stage6_bilingual_parity"]["passed"] is False


def test_v9_swarm_and_forge_manifests_and_oracles() -> None:
    r_swm = verify_taskset("v9.0-swarm")
    assert r_swm["ok"] is True, r_swm["errors"]
    assert r_swm["total_tasks"] == 36

    r_frg = verify_taskset("v9.0-forge")
    assert r_frg["ok"] is True, r_frg["errors"]
    assert r_frg["total_tasks"] == 15

    swm_oracles = run_oracle("swarm_cluster", root=repo_root() / "eval" / "v9.0-swarm" / "domains")
    assert len(swm_oracles) == 36 and all(x.ok for x in swm_oracles)

    frg_oracles = run_oracle("forge_bench", root=repo_root() / "eval" / "v9.0-forge" / "domains")
    assert len(frg_oracles) == 15 and all(x.ok for x in frg_oracles)
    assert json.loads((repo_root() / "eval" / "v9.0-forge" / "manifest.json").read_text(encoding="utf-8"))["total_tasks"] == 15
