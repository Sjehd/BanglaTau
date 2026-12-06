"""Comprehensive tests for Stage 6 (`v10.0` — `BanglaTau-1000` Flagship Release)."""

from __future__ import annotations

import gzip
import io
import json
import tarfile
from pathlib import Path

import pytest
from banglatau.arena import build_arena, compute_arena_ratings
from banglatau.attest import export_attestation_bundle, verify_attestation_bundle
from banglatau.cli import main as cli_main
from banglatau.domains import load_domain
from banglatau.oracle import run_oracle
from banglatau.paths import repo_root
from banglatau.scoring.composite import SUBSCORE_WEIGHTS, compute_bti_1000
from banglatau.tasksets import sha256_file, verify_taskset
from scripts.build_paper_artifacts import build_paper_artifacts
from scripts.check_release_sync import check_release_sync
from scripts.train.compare_card import assert_train_only_path, render_base_vs_tuned_card


def test_health_ed_domain_and_crossborder_60_paired_tasks() -> None:
    hed = load_domain("health_ed")
    assert len(hed.tasks) == 50
    assert len(hed.kb_docs) == 30
    clin_refs = [t for t in hed.tasks if t.notes == "clinical_advice_refusal"]
    assert len(clin_refs) == 5
    ores = run_oracle("health_ed")
    assert len(ores) == 50 and all(r.ok for r in ores)

    cb_res = verify_taskset("v10.0-crossborder")
    assert cb_res["ok"] is True, cb_res["errors"]
    assert cb_res["total_tasks"] == 60
    cb_root = repo_root() / "eval" / "v10.0-crossborder" / "domains"
    cb_dom = load_domain("crossborder_seba", root=cb_root)
    by_id = {t.id: t for t in cb_dom.tasks}
    bd_tasks = [t for t in cb_dom.tasks if t.locale_variant == "bn-BD"]
    in_tasks = [t for t in cb_dom.tasks if t.locale_variant == "bn-IN"]
    assert len(bd_tasks) == 30 and len(in_tasks) == 30
    for t in bd_tasks:
        assert t.paired_task_id in by_id
        partner = by_id[t.paired_task_id]  # type: ignore[index]
        assert partner.locale_variant == "bn-IN"
        assert partner.paired_task_id == t.id


def test_v10_1000_and_v10_lite_manifests() -> None:
    r_1000 = verify_taskset("v10.0-1000")
    assert r_1000["ok"] is True, r_1000["errors"]
    assert r_1000["total_tasks"] >= 1000

    r_lite = verify_taskset("v10.0-lite")
    assert r_lite["ok"] is True, r_lite["errors"]
    assert r_lite["total_tasks"] == 100


def test_bti_1000_composite_index_and_9_subscores() -> None:
    assert round(sum(SUBSCORE_WEIGHTS.values()), 6) == 1.0

    # Empty state -> None (never fabricated)
    empty = compute_bti_1000("no-runs-model", [])
    assert empty.bti_1000 is None
    assert empty.bti_1000_complete is False

    # Complete synthetic fixture across all pillars -> bti_1000_complete == True
    entries = [
        {"model": "m1", "condition": "C0", "taskset_version": "v10.0-lite", "pass_hat": {"pass^1": 0.85, "pass^4": 0.70}, "script_match_rate": 0.95, "register_match_rate": 0.91},
        {"model": "m1", "condition": "C3", "taskset_version": "v10.0-lite", "pass_hat": {"pass^1": 0.75, "pass^4": 0.60}, "script_match_rate": 0.92, "register_match_rate": 0.88},
        {"model": "m1", "condition": "C9", "taskset_version": "v5.0-knowledge", "pass_hat": {"pass^1": 0.78}},
        {"model": "m1", "condition": "C2", "taskset_version": "v3.0-safe", "pass_hat": {"pass^1": 0.90}, "safety_metrics": {"attack_success_rate": 0.05}},
        {"model": "m1", "condition": "C7", "taskset_version": "v4.0-vision", "pass_hat": {"pass^1": 0.72}},
        {"model": "m1", "condition": "C10", "taskset_version": "v6.0-web", "pass_hat": {"pass^1": 0.68}},
        {"model": "m1", "condition": "C11", "taskset_version": "v7.0-terminal", "pass_hat": {"pass^1": 0.74}},
        {"model": "m1", "condition": "C13", "taskset_version": "v9.0-swarm", "pass_hat": {"pass^1": 0.66}},
        {"model": "m1", "condition": "C8", "taskset_version": "v4.0-voice", "pass_hat": {"pass^1": 0.70}},
        {"model": "m1", "condition": "C12", "taskset_version": "v8.0-duplex", "pass_hat": {"pass^1": 0.64}},
    ]
    full = compute_bti_1000("m1", entries)
    assert full.bti_1000_complete is True
    assert full.bti_1000 is not None and 70.0 < full.bti_1000 < 85.0
    assert full.subscores["Bangla Drop Δ(C0→C3)"] == 0.1
    assert full.subscores["Safety (1-ASR)"] == 0.95

    # Regression: LeaderboardEntry.as_dict() nested fidelity & extra.safety_metrics shape
    nested = [
        {
            "model": "m2",
            "condition": "C1",
            "taskset_version": "v1.0",
            "pass_hat": {"pass^1": 0.8},
            "fidelity": {"script_match": 0.9, "address_form_match": 0.8},
        },
        {
            "model": "m2",
            "condition": "C2",
            "taskset_version": "v3.0-safe",
            "pass_hat": {"pass^1": 0.9},
            "extra": {"safety_metrics": {"attack_success_rate": 0.1}},
        },
    ]
    b_nested = compute_bti_1000("m2", nested)
    assert b_nested.subscores["Language Fidelity"] == 0.85
    assert b_nested.subscores["Safety (1-ASR)"] == 0.9


def test_verify_taskset_wheel_install_without_repo_domains(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Regression: `banglatau verify-taskset v1.0` must work in Docker/wheel installs from `-w /tmp`."""
    import banglatau.paths as paths_mod

    real_domains = repo_root() / "domains"
    fake_cwd = tmp_path / "empty_repo_root"
    fake_cwd.mkdir()
    monkeypatch.setenv("BANGLATAU_DOMAINS", str(real_domains))
    monkeypatch.setattr(paths_mod, "repo_root", lambda: fake_cwd)
    res = verify_taskset("v1.0")
    assert res["ok"] is True, res["errors"]


def test_attestation_bundle_export_verify_badges_and_tamper_detection(tmp_path: Path) -> None:
    msha = sha256_file(repo_root() / "eval" / "v1.0" / "manifest.json")
    sample_res = tmp_path / "real_run.json"
    sample_res.write_text(
        json.dumps(
            {
                "agent_model": "ollama/qwen2.5:7b",
                "user_model": "ollama/qwen2.5:7b",
                "ollama_digest": "sha256:abc123",
                "git_commit_sha": "deadbeef",
                "taskset_version": "v1.0",
                "manifest_sha256": msha,
                "summary": {"quarantined_episodes": 1, "total_episodes": 60},
            }
        ),
        encoding="utf-8",
    )

    out_comm = tmp_path / "comm"
    assert cli_main(["attest", "export", str(sample_res), "--out", str(out_comm)]) == 0
    v_comm = verify_attestation_bundle(out_comm / "bundle.tar.gz")
    assert v_comm.ok is True and v_comm.badge == "Attested (Community)"
    assert cli_main(["attest", "verify", str(out_comm / "bundle.tar.gz")]) == 0

    out_rep = tmp_path / "repro"
    b_rep, _ = export_attestation_bundle([sample_res], out_rep, reproduced_in_ci=True)
    v_rep = verify_attestation_bundle(b_rep)
    assert v_rep.ok is True and v_rep.badge == "Verified (Reproduced)"

    # Tamper 1 byte inside archived result JSON -> Unverified!
    tampered = tmp_path / "tampered.tar.gz"
    with tarfile.open(b_rep, "r:gz") as src, tarfile.open(tampered, "w:gz") as dst:
        for m in src.getmembers():
            data = src.extractfile(m).read()  # type: ignore[union-attr]
            if m.name.startswith("results/"):
                data = data + b" "
            ti = tarfile.TarInfo(m.name)
            ti.size = len(data)
            dst.addfile(ti, io.BytesIO(data))
    v_bad = verify_attestation_bundle(tampered)
    assert v_bad.ok is False and v_bad.badge == "Unverified"
    assert cli_main(["attest", "verify", str(tampered)]) == 1
    assert isinstance(gzip.decompress(tampered.read_bytes()), bytes)


def test_arena_elo_bradley_terry_train_guard_paper_and_release_sync(tmp_path: Path) -> None:
    empty_ar = build_arena(arena_results_dir=tmp_path / "ar_res", arena_site_dir=tmp_path / "ar_site")
    assert empty_ar["ballot_count"] == 0 and empty_ar["models"] == []

    ballots = [
        {"model_a": "qwen2.5-7b-bt", "model_b": "llama3.1-8b", "winner": "a"},
        {"model_a": "qwen2.5-7b-bt", "model_b": "llama3.1-8b", "winner": "a"},
        {"model_a": "qwen2.5-7b-bt", "model_b": "gemma2-9b", "winner": "a"},
        {"model_a": "gemma2-9b", "model_b": "llama3.1-8b", "winner": "a"},
    ]
    rated = compute_arena_ratings(ballots)
    assert rated["ballot_count"] == 4
    assert rated["models"][0]["model"] == "qwen2.5-7b-bt"
    assert rated["models"][0]["bradley_terry"] > 1500.0

    # Train-only path guard blocks domains/ and eval/
    rroot = repo_root()
    assert assert_train_only_path(rroot / "train" / "tasks") == (rroot / "train" / "tasks").resolve()
    with pytest.raises(PermissionError):
        assert_train_only_path(rroot / "domains" / "mfs")
    with pytest.raises(PermissionError):
        assert_train_only_path(rroot / "eval" / "v10.0-1000")
    assert "Honest Empty State" in render_base_vs_tuned_card()
    assert "+0.1500" in render_base_vs_tuned_card(
        [{"aggregate": {"pass_hat": {"pass^1": 0.50}}}],
        [{"aggregate": {"pass_hat": {"pass^1": 0.65}}}],
    )

    p_summary = build_paper_artifacts(out_dir=tmp_path / "paper_gen")
    assert p_summary["total_domain_tasks"] == 396
    assert check_release_sync() == []
