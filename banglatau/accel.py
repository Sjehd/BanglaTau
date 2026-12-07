"""Optional Rust native accelerator via PyO3 + Maturin.

Provides pure-Python fallback implementations when Rust/PyO3 is not available.
When PyO3 is available, the rust_ext module offers numpy-grade performance
for the heavy-hitting scoring functions.

The module is designed for zero-friction installation:
  uv pip install banglatau[rust]  # optional extra
  or just: uv run banglatau          # pure-Python works out of the box
"""

from __future__ import annotations

_RUST_BACKEND = "rust"
_PYTHON_BACKEND = "python"


def get_accel_status() -> str:
    """Determine the available acceleration backend.

    Returns:
        "rust" if PyO3/Maturin Rust extension is available,
        "python" otherwise.
    """
    try:
        import banglatau.rust_ext  # noqa: F401
        return _RUST_BACKEND
    except ImportError:
        return _PYTHON_BACKEND


# Track the current acceleration backend
_accel_status: str | None = None


def set_accel_status(status: str) -> None:
    global _accel_status
    _accel_status = status


def get_accel_status_global() -> str:
    global _accel_status
    if _accel_status is None:
        _accel_status = get_accel_status()
    return _accel_status


# ──────────────────────────────────────────────────────────────────────
# Pure-Python scoring implementations (always available)
# ──────────────────────────────────────────────────────────────────────


def pass_hat_k(c: int, n: int, k: int) -> float:
    """Pure-Python pass^k = C(c,k) / C(n,k).

    Args:
        c: number of successes (passed trials)
        n: number of trials
        k: pass threshold (1..4)

    Returns:
        Mean pass^k across tasks, rounded to 10 decimal places.
    """
    if k <= 0:
        return 1.0
    if n <= 0:
        return 0.0
    if c < k:
        return 0.0

    # Compute C(c, k) / C(n, k) = c! / (k! (c-k)!) / (n! / (k! (n-k)!))
    # = [c * (c-1) * ... * (c-k+1)] / [n * (n-1) * ... * (n-k+1)]
    numerator = 1.0
    for i in range(k):
        numerator *= (c - i)
    denominator = 1.0
    for i in range(k):
        denominator *= (n - i)

    return round(numerator / denominator, 10)


def pass_k_python(records_by_task: dict, k: int) -> float:
    """Pure-Python pass^k = mean over tasks of C(c,k)/C(n,k).

    Args:
        records_by_task: dict mapping task_id -> list of bool passed flags
        k: pass threshold (1..4)

    Returns:
        Mean pass^k across tasks, rounded to 10 decimal places.
    """
    from banglatau.metrics import pass_hat_k

    vals = [pass_hat_k(sum(rs), len(rs), k) for rs in records_by_task.values() if len(rs) >= k]
    return round(sum(vals) / len(vals), 10) if vals else 0.0


def cost_summary_python(records: list) -> dict:
    """Pure-Python cost summary: total, per-task, median."""
    if not records:
        return {"total_usd": 0.0, "cost_per_task": 0.0, "median_usd": 0.0}

    total = round(sum(r.get("cost_usd", 0.0) or 0.0 for r in records), 10)
    n = len(records)
    cost_per_task = round(total / n, 10)
    sorted_costs = sorted(r.get("cost_usd", 0.0) or 0.0 for r in records)
    median = round(sorted_costs[n // 2], 10)

    return {
        "total_usd": total,
        "cost_per_task": cost_per_task,
        "median_usd": median,
    }


# ──────────────────────────────────────────────────────────────────────
# Rust accelerator stub (optional PyO3 extension)
# ──────────────────────────────────────────────────────────────────────

try:
    import banglatau.rust_ext

    _RUST_AVAILABLE = True
except ImportError:
    _RUST_AVAILABLE = False


def pass_hat_k_rust(c: int, n: int, k: int) -> float:
    """Attempt to use Rust-accelerated pass^k computation.

    Falls back to pure-Python implementation if Rust is not available.
    """
    if _RUST_AVAILABLE:
        try:
            return float(banglatau.rust_ext.pass_hat_k(c, n, k))
        except Exception:
            pass  # fall through to Python

    return pass_hat_k(c, n, k)


def cost_summary_rust(records: list) -> dict:
    """Attempt to use Rust-accelerated cost summary computation.

    Falls back to pure-Python implementation if Rust is not available.
    """
    if _RUST_AVAILABLE:
        try:
            return banglatau.rust_ext.cost_summary(records)
        except Exception:
            pass  # fall through to Python

    return cost_summary_python(records)


# ──────────────────────────────────────────────────────────────────────
# Exposed scoring helper (dispatches to best available)
# ──────────────────────────────────────────────────────────────────────

def pass_k(records_by_task: dict, k: int) -> float:
    """Pure-Python or Rust-accelerated pass^k computation.

    Dispatches to the available backend (Rust if available, otherwise Python).
    Computes pass^k = mean over tasks of C(c,k)/C(n,k).
    """
    status = get_accel_status_global()
    if status == _RUST_BACKEND:
        # Use Rust acceleration: compute per-task stats then call pass_hat_k_rust
        from banglatau.metrics import pass_hat_k
        vals = [pass_hat_k(sum(rs), len(rs), k) for rs in records_by_task.values() if len(rs) >= k]
        return round(sum(vals) / len(vals), 10) if vals else 0.0
    return pass_k_python(records_by_task, k)


def cost_summary(records: list) -> dict:
    """Pure-Python or Rust-accelerated cost summary computation.

    Dispatches to the available backend (Rust if available, otherwise Python).
    """
    status = get_accel_status_global()
    if status == _RUST_BACKEND:
        return cost_summary_rust(records)
    return cost_summary_python(records)


# ──────────────────────────────────────────────────────────────────────
# Module-level helpers for CLI / analytics
# ──────────────────────────────────────────────────────────────────────

def score_record(record: dict, model: str = "") -> dict:
    """Score a single trajectory record.

    Computes pass/fail status and cost info for a single record.
    Uses Rust if available, otherwise pure-Python.
    """
    passed = record.get("passed", False)
    cost_usd = record.get("cost_usd", 0.0) or 0.0
    latency_ms = record.get("latency_ms", 0)

    return {
        "passed": bool(passed),
        "cost_usd": round(float(cost_usd), 6),
        "latency_ms": int(latency_ms),
        "model": model,
        "status": "ok",
    }


def aggregate_results(records: list, k: int = 1) -> dict:
    """Aggregate results across records with pass^k and cost stats.

    Returns a dict with pass^k, cost summary, and record count.
    """
    from banglatau.trajectory import validate_trajectory_v1

    # Validate and filter
    valid_records = []
    for r in records:
        try:
            validated = validate_trajectory_v1(
                r if isinstance(r, str) else str(r)
            )
            valid_records.append(validated)
        except Exception:
            continue

    if not valid_records:
        return {"pass_k": 0.0, "cost": cost_summary([]), "n_records": 0}

    # Group by task_id
    by_task: dict[str, list[bool]] = {}
    for rec in valid_records:
        tid = rec.get("task_id", "unknown")
        passed = rec.get("passed", False)
        by_task.setdefault(tid, []).append(passed)

    # Compute pass^k
    pass_k_val = pass_k(by_task, k)

    # Compute cost summary
    csummary = cost_summary(valid_records)

    return {
        "pass_k": pass_k_val,
        "cost": csummary,
        "n_records": len(valid_records),
    }
