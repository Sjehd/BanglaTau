"""Parity tests for banglatau.accel (pure-Python fallback & optional Rust backend)."""

from __future__ import annotations

from banglatau.accel import (
    aggregate_results,
    cost_summary,
    cost_summary_python,
    cost_summary_rust,
    get_accel_status,
    get_accel_status_global,
    pass_hat_k,
    pass_hat_k_rust,
    pass_k,
    pass_k_python,
    score_record,
    set_accel_status,
)


def test_accel_status_valid() -> None:
    status = get_accel_status()
    assert status in {"python", "rust"}
    assert get_accel_status_global() in {"python", "rust"}
    set_accel_status("python")
    assert get_accel_status_global() == "python"
    set_accel_status(status)


def test_accel_pass_hat_k_matches_formula() -> None:
    assert abs(pass_hat_k(2, 2, 1) - 1.0) < 1e-12
    assert abs(pass_hat_k(1, 2, 1) - 0.5) < 1e-12
    assert abs(pass_hat_k(1, 2, 2) - 0.0) < 1e-12
    assert abs(pass_hat_k(2, 2, 0) - 1.0) < 1e-12
    assert abs(pass_hat_k(0, 0, 1) - 0.0) < 1e-12
    assert abs(pass_hat_k_rust(2, 2, 1) - 1.0) < 1e-12

    records_by_task = {
        "t1": [True, True],
        "t2": [True, False],
    }
    assert abs(pass_k(records_by_task, 1) - 0.75) < 1e-12
    assert abs(pass_k_python(records_by_task, 2) - 0.5) < 1e-12


def test_accel_cost_summary_and_record_scoring() -> None:
    records = [
        {"cost_usd": 0.10, "passed": True, "latency_ms": 100},
        {"cost_usd": 0.30, "passed": False, "latency_ms": 200},
    ]
    summary = cost_summary(records)
    assert abs(summary["total_usd"] - 0.40) < 1e-12
    assert abs(summary["cost_per_task"] - 0.20) < 1e-12
    assert abs(summary["median_usd"] - 0.30) < 1e-12
    assert cost_summary_python([]) == {"total_usd": 0.0, "cost_per_task": 0.0, "median_usd": 0.0}
    assert cost_summary_rust(records) == summary

    scored = score_record(records[0], model="mock/test")
    assert scored["passed"] is True
    assert scored["model"] == "mock/test"
    assert aggregate_results([])["n_records"] == 0
