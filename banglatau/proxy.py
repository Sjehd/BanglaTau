"""Pure-Python eval proxy with budget-guided request routing.

Provides a zero-friction proxy layer for eval orchestration without requiring
Go, Rust, or Docker. Budget enforcement is purely Python-driven.

When BANGLATAU_PROXY_URL is set, routes through the proxy with
X-BanglaTau-Run-ID headers for traceability.
"""

from __future__ import annotations

import time
from typing import Any


class BudgetExceededError(RuntimeError):
    """Raised when the USD budget cap is exceeded for a proxy request."""
    pass


class BudgetTracker:
    """Pure-Python budget tracker enforcing USD caps for eval proxy requests.

    Tracks spent, reserved, and cap. Thread-safe via internal mutex.
    """

    def __init__(self, cap_usd: float = 0.0):
        self.cap_usd = cap_usd
        self.spent_usd = 0.0
        self.reserved_usd = 0.0
        import threading
        self._lock = threading.Lock()

    def spend(self, amount_usd: float) -> bool:
        """Atomically reserve budget. Returns True if allowed."""
        with self._lock:
            if self.spent_usd + self.reserved_usd + amount_usd > self.cap_usd:
                return False
            self.reserved_usd += amount_usd
            return True

    def release(self, amount_usd: float) -> None:
        """Release a previous reservation."""
        with self._lock:
            self.reserved_usd = max(0.0, self.reserved_usd - amount_usd)

    def reconcile(self, actual_usd: float) -> None:
        """Reconcile spent based on actual usage."""
        with self._lock:
            self.spent_usd += actual_usd - self.reserved_usd
            self.reserved_usd = 0.0

    @property
    def spent(self) -> float:
        """Total USD spent so far."""
        with self._lock:
            return self.spent_usd

    @property
    def remaining(self) -> float:
        """Remaining USD in the budget."""
        with self._lock:
            return max(0.0, self.cap_usd - self.spent_usd)

    @property
    def pct_used(self) -> float:
        """Percentage of budget used (0.0 - 1.0)."""
        with self._lock:
            if self.cap_usd <= 0:
                return 0.0
            return min(1.0, self.spent_usd / self.cap_usd)


class ModelAliasResolver:
    """Resolve model aliases to canonical names."""

    def __init__(self, aliases: dict[str, str] | None = None):
        self.aliases: dict[str, str] = aliases or {
            "gpt-4": "gpt-4o",
            "gpt-3.5": "gpt-35-turbo",
            "claude": "claude-3-sonnet",
            "gemini": "gemini-1.5-flash",
        }

    def resolve(self, model: str) -> str:
        """Resolve model alias to canonical name."""
        return self.aliases.get(model, model)


# Default proxy URL when BANGLATAU_PROXY_URL is not set
DEFAULT_PROXY_URL: str = ""

# Global budget tracker instance
_budget_tracker: BudgetTracker | None = None


def get_budget_tracker() -> BudgetTracker:
    """Get or create the global budget tracker (cap=0 means unlimited)."""
    global _budget_tracker
    if _budget_tracker is None:
        _budget_tracker = BudgetTracker(cap_usd=0.0)
    return _budget_tracker


def set_budget_tracker(tracker: BudgetTracker) -> None:
    """Set the global budget tracker."""
    global _budget_tracker
    _budget_tracker = tracker


def resolve_proxy_url(upstream_url: str = "") -> str:
    """Resolve the effective proxy URL."""
    import os
    return upstream_url or os.environ.get("BANGLATAU_PROXY_URL", DEFAULT_PROXY_URL)


def proxy_request(
    endpoint: str,
    payload: dict[str, Any],
    upstream_url: str = "",
    model: str = "",
    budget_usd: float = 0.0,
) -> dict[str, Any]:
    """Make a proxied eval request with budget enforcement.

    Args:
        endpoint: API endpoint path (e.g. "/v1/chat/completions")
        payload: Request body dict
        upstream_url: Override proxy URL
        model: Model name for pricing lookup
        budget_usd: Budget to spend on this request

    Returns:
        Response dict from the proxy

    Raises:
        BudgetExceededError: If budget cap would be exceeded
    """
    from banglatau.proxy import (
        BudgetExceededError,
        get_budget_tracker,
        resolve_proxy_url,
    )

    effective_url = resolve_proxy_url(upstream_url)
    tracker = get_budget_tracker()

    # Attempt budget reservation
    if budget_usd > 0 and not tracker.spend(budget_usd):
        raise BudgetExceededError(
            f"Budget exceeded: requested ${budget_usd:.4f}, "
            f"remaining ${tracker.remaining:.4f} of ${tracker.cap_usd:.4f}"
        )

    # Build headers with run-id traceability
    import uuid
    run_id = payload.get("run_id", str(uuid.uuid4()))
    headers = {
        "Content-Type": "application/json",
        "X-BanglaTau-Run-ID": run_id,
    }

    # In pure-Python mode, we simulate the proxy response
    # since there's no Go/Rust backend available
    # The proxy URL being set means we're in proxy mode
    if effective_url:
        # Attempt HTTP proxy call
        import httpx
        try:
            resp = httpx.post(effective_url + endpoint, json=payload, headers=headers, timeout=30.0)
            tracker.reconcile(float(resp.headers.get("X-BanglaTau-Actual-Cost", 0)))
            return {"status": "ok", "response": resp.json()}
        except Exception as e:
            # If proxy is unavailable, gracefully fall back
            tracker.release(budget_usd)
            return {"status": "fallback", "error": str(e)}
    else:
        # No proxy: pure-Python simulation
        cost = _simulate_cost(model, payload)
        if tracker.spend(cost):
            tracker.reconcile(cost)
        return {
            "status": "python_simulation",
            "model": model,
            "cost_usd": round(cost, 6),
            "response": {
                "id": "cmpl-" + str(uuid.uuid4())[:11],
                "object": "chat.completion",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": "[Pure-Python proxy simulation - no Go/Rust backend]",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": len(payload.get("messages", [])) * 50,
                    "completion_tokens": 50,
                    "total_tokens": 50 + len(payload.get("messages", [])) * 50,
                },
            },
        }


def _simulate_cost(model: str, payload: dict[str, Any]) -> float:
    """Simulate API cost based on model and payload size."""
    pricing = {
        "gpt-4o": (0.005 / 1000, 0.015 / 1000),
        "gpt-4-turbo": (0.01 / 1000, 0.03 / 1000),
        "gpt-35-turbo": (0.001 / 1000, 0.002 / 1000),
        "claude-3-opus": (0.015 / 1000, 0.75 / 1000),
        "claude-3-sonnet": (0.003 / 1000, 0.15 / 1000),
        "gemini-1.5-flash": (0.00035 / 1000, 0.00105 / 1000),
        "ollama/llama3": (0.0, 0.0),
        "local/unknown": (0.01 / 1000, 0.02 / 1000),
    }

    inp_rate, out_rate = pricing.get(model, (0.01 / 1000, 0.02 / 1000))

    # Count approximate tokens from payload
    messages = payload.get("messages", [])
    len(messages) if messages else 0
    # Rough token estimate: ~4 chars per word, plus overhead
    prompt_chars = sum(len(str(m.get("content", "")) or "") for m in messages)
    n_prompt_tokens = max(1, int(prompt_chars / 4))
    # Simulate assistant response length
    n_completion_tokens = 50  # fixed simulation

    input_cost = n_prompt_tokens * inp_rate
    output_cost = n_completion_tokens * out_rate
    return round(input_cost + output_cost, 6)
