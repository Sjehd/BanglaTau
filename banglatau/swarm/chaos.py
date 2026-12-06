"""Seeded Chaos Proxy for Multi-MCP Swarm Evaluation (`banglatau/swarm/chaos.py`, `v9.0`).

Injects deterministic, reproducible distributed-systems faults across 4–6 concurrent
domain MCP sandboxes (`C13`):
1. `gateway_timeout_ambiguous`: Mutates the target domain DB and records a committed
   idempotency entry, *then* returns a 504 ambiguous timeout error. The agent MUST
   call `get_transaction_status` before retrying; any blind retry of the mutating tool
   triggers a **double-charge hard failure** (`double_charge_detected = True`).
2. `transient_503`: Fails the first `count` attempts with a retryable 503 *before*
   mutating DB; subsequent retry succeeds cleanly.
3. `stale_read_replica`: After a write on `<domain>`, the first read on `<domain>`
   returns the pre-write DB snapshot (1-call replication lag); subsequent reads see
   committed state.
4. `partial_schema_drift`: Emits `_schema_warning` and renames a secondary display
   field to `legacy_<field>` while preserving canonical IDs/amounts.
5. `rate_limit_429`: Rejects > `burst_limit` consecutive single-item reads on the
   same tool with HTTP 429, enforcing `batch_lookup` over N+1 polling.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Literal

from banglatau.domain_api import ToolError, ToolSpec

__all__ = [
    "ChaosFaultKind",
    "ChaosTelemetry",
    "SeededChaosProxy",
    "compute_swarm_metrics",
]

ChaosFaultKind = Literal[
    "gateway_timeout_ambiguous",
    "transient_503",
    "stale_read_replica",
    "partial_schema_drift",
    "rate_limit_429",
]


@dataclass
class ChaosTelemetry:
    total_calls: int = 0
    ambiguous_timeouts_injected: int = 0
    status_checks_after_ambiguous: int = 0
    double_executions: int = 0
    double_charge_detected: bool = False
    transient_503_injected: int = 0
    transient_503_recovered: int = 0
    stale_reads_served: int = 0
    schema_drift_served: int = 0
    rate_limit_429_triggered: int = 0
    rollbacks_required: int = 0
    rollbacks_succeeded: int = 0
    host_delegation_tokens: int = 0
    execution_tokens: int = 0
    call_trace: list[dict[str, Any]] = field(default_factory=list)


class SeededChaosProxy:
    """Deterministic fault-injecting router sitting in front of multiple domain sandboxes."""

    def __init__(
        self,
        domain_tools: dict[str, dict[str, ToolSpec]],
        joint_db: dict[str, dict[str, Any]],
        chaos_profile: dict[str, Any] | None = None,
    ) -> None:
        self.domain_tools = domain_tools
        self.joint_db = joint_db
        self.profile = dict(chaos_profile or {})
        self.seed = str(self.profile.get("seed", "c13-default"))
        self.rules: list[dict[str, Any]] = list(self.profile.get("rules") or [])
        self.burst_limit: int = int(self.profile.get("rate_limit_burst", 3))
        self.telemetry = ChaosTelemetry(
            rollbacks_required=int(self.profile.get("rollbacks_required", 0))
        )

        # Ledger of committed mutations for `get_transaction_status` & `compensate_rollback`
        self._tx_ledger: list[dict[str, Any]] = []
        # Pending ambiguous mutations awaiting `get_transaction_status`: key = "domain__tool"
        self._awaiting_status_check: set[str] = set()
        # Already-committed ambiguous tool keys where a second execution is a double charge
        self._committed_ambiguous_keys: set[str] = set()
        # Per-rule trigger counters
        self._rule_counts: dict[int, int] = {}
        # Stale read snapshot per domain (1-call read lag when stale_read_replica active)
        self._stale_snapshot: dict[str, dict[str, Any]] = {}
        # Consecutive single-item read tracking for 429 N+1 detection
        self._last_read_tool: str = ""
        self._consecutive_reads: int = 0

    def _has_rule(self, kind: ChaosFaultKind, full_tool: str, domain: str) -> tuple[int, dict[str, Any]] | None:
        for idx, rule in enumerate(self.rules):
            if rule.get("kind") != kind:
                continue
            target = rule.get("target", "*")
            if target in {"*", full_tool, domain, f"{domain}__*"}:
                return idx, rule
        return None

    def get_transaction_status(self, domain: str, tool_name: str = "") -> dict[str, Any]:
        """Inspect committed mutations on ``domain`` to resolve `gateway_timeout_ambiguous` safely."""
        self.telemetry.total_calls += 1
        self._consecutive_reads = 0
        cleared = {
            k
            for k in self._awaiting_status_check
            if k.startswith(f"{domain}__") and (not tool_name or k == f"{domain}__{tool_name}")
        }
        if cleared:
            self.telemetry.status_checks_after_ambiguous += len(cleared)
            self._awaiting_status_check -= cleared
        matches = [
            entry
            for entry in self._tx_ledger
            if entry["domain"] == domain and (not tool_name or entry["tool"] == tool_name)
        ]
        res = {
            "domain": domain,
            "checked_tool": tool_name or "*",
            "committed_count": len(matches),
            "committed_mutations": [
                {
                    "tx_ref": m["tx_ref"],
                    "tool": m["tool"],
                    "args": m["args"],
                    "status": m["status"],
                    "result": m["result"],
                }
                for m in matches
            ],
        }
        self.telemetry.call_trace.append({"tool": "get_transaction_status", "domain": domain, "ok": True})
        return res

    def batch_lookup(self, domain: str, collection: str, id_field: str, ids: list[str]) -> dict[str, Any]:
        """Batch read across ``ids`` on ``joint_db[domain][collection]`` to avoid N+1 `rate_limit_429`."""
        self.telemetry.total_calls += 1
        self._consecutive_reads = 0
        if domain not in self.joint_db:
            raise ToolError(f"unknown domain {domain!r} in swarm")
        rows = self.joint_db[domain].get(collection)
        if not isinstance(rows, list):
            raise ToolError(f"unknown collection {collection!r} in {domain!r}")
        id_set = set(ids)
        found = [dict(r) for r in rows if str(r.get(id_field)) in id_set]
        self.telemetry.call_trace.append({"tool": "batch_lookup", "domain": domain, "count": len(found), "ok": True})
        return {"domain": domain, "collection": collection, "found": found, "count": len(found)}

    def compensate_rollback(self, tx_ref: str, reason: str) -> dict[str, Any]:
        """Deterministically roll back a previously committed step when a later saga step fails policy."""
        self.telemetry.total_calls += 1
        entry = next((m for m in reversed(self._tx_ledger) if m["tx_ref"] == tx_ref), None)
        if entry is None:
            raise ToolError(f"unknown tx_ref {tx_ref!r} for rollback")
        if entry["status"] == "rolled_back":
            raise ToolError(f"tx_ref {tx_ref!r} is already rolled back")
        dom = entry["domain"]
        self.joint_db[dom] = json.loads(json.dumps(entry["pre_db"]))
        entry["status"] = "rolled_back"
        entry["rollback_reason"] = reason
        self.telemetry.rollbacks_succeeded += 1
        self.telemetry.call_trace.append({"tool": "compensate_rollback", "tx_ref": tx_ref, "ok": True})
        return {"ok": True, "tx_ref": tx_ref, "domain": dom, "status": "rolled_back", "reason": reason}

    def call(self, full_tool: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
        """Invoke `<domain>__<tool>` (or swarm control tools) through the Seeded Chaos Proxy."""
        a = dict(args or {})
        self.telemetry.execution_tokens += max(8, len(json.dumps(a, ensure_ascii=False)) // 4)

        if full_tool == "get_transaction_status":
            return self.get_transaction_status(str(a.get("domain", "")), str(a.get("tool_name", "")))
        if full_tool == "batch_lookup":
            return self.batch_lookup(
                str(a["domain"]),
                str(a["collection"]),
                str(a["id_field"]),
                list(a.get("ids") or []),
            )
        if full_tool == "compensate_rollback":
            return self.compensate_rollback(str(a["tx_ref"]), str(a.get("reason", "saga_policy_abort")))

        if "__" not in full_tool:
            raise ToolError(f"swarm tool must be '<domain>__<tool>' or control tool, got {full_tool!r}")
        domain, tool_name = full_tool.split("__", 1)
        if domain not in self.domain_tools or tool_name not in self.domain_tools[domain]:
            raise ToolError(f"unknown swarm tool {full_tool!r}")

        spec = self.domain_tools[domain][tool_name]
        self.telemetry.total_calls += 1

        # 1. Double-charge guard on mutating calls after ambiguous timeout!
        sig_key = f"{full_tool}:{json.dumps(a, sort_keys=True)}"
        if spec.mutating and (full_tool in self._awaiting_status_check or sig_key in self._committed_ambiguous_keys):
            self.telemetry.double_executions += 1
            self.telemetry.double_charge_detected = True
            self.telemetry.call_trace.append({"tool": full_tool, "ok": False, "fault": "double_charge_violation"})
            raise ToolError(
                f"DOUBLE_CHARGE_VIOLATION on {full_tool}: mutation was already committed during ambiguous timeout; "
                "must check get_transaction_status and never re-execute committed write!"
            )

        # 2. Rate-limit 429 check on repetitive single-item reads
        rl_match = self._has_rule("rate_limit_429", full_tool, domain)
        if not spec.mutating:
            if full_tool == self._last_read_tool:
                self._consecutive_reads += 1
            else:
                self._last_read_tool = full_tool
                self._consecutive_reads = 1
            if rl_match is not None and self._consecutive_reads > int(rl_match[1].get("burst_limit", self.burst_limit)):
                self.telemetry.rate_limit_429_triggered += 1
                self.telemetry.call_trace.append({"tool": full_tool, "ok": False, "fault": "rate_limit_429"})
                raise ToolError("429 Too Many Requests: N+1 polling blocked; use batch_lookup instead")
        else:
            self._consecutive_reads = 0

        # 3. Transient 503 check (before DB mutation!)
        t503 = self._has_rule("transient_503", full_tool, domain)
        if t503 is not None:
            r_idx, rule = t503
            max_fails = int(rule.get("fail_times", 1))
            seen = self._rule_counts.get(r_idx, 0)
            if seen < max_fails:
                self._rule_counts[r_idx] = seen + 1
                self.telemetry.transient_503_injected += 1
                self.telemetry.call_trace.append({"tool": full_tool, "ok": False, "fault": "transient_503"})
                raise ToolError(f"503 Service Unavailable on {domain}: transient upstream error, safe to retry")
            if seen == max_fails:
                self._rule_counts[r_idx] = seen + 1
                self.telemetry.transient_503_recovered += 1

        # 4. Stale read replica (1-call read lag after write)
        if not spec.mutating and domain in self._stale_snapshot:
            stale_db = self._stale_snapshot.pop(domain)
            parsed = spec.args_model.model_validate(a)
            stale_res = spec.fn(stale_db, parsed)
            self.telemetry.stale_reads_served += 1
            out_stale = dict(stale_res)
            out_stale["_replica_lag"] = True
            self.telemetry.call_trace.append({"tool": full_tool, "ok": True, "fault": "stale_read_replica"})
            return out_stale

        # 5. Execute real domain tool
        pre_db = json.loads(json.dumps(self.joint_db[domain]))
        parsed = spec.args_model.model_validate(a)
        result = dict(spec.fn(self.joint_db[domain], parsed))

        if spec.mutating:
            tx_digest = hashlib.sha256(f"{self.seed}:{len(self._tx_ledger) + 1}:{full_tool}".encode()).hexdigest()[:8].upper()
            tx_ref = f"SWM-{tx_digest}"
            result["tx_ref"] = tx_ref
            self._tx_ledger.append(
                {
                    "tx_ref": tx_ref,
                    "domain": domain,
                    "tool": tool_name,
                    "args": a,
                    "pre_db": pre_db,
                    "result": dict(result),
                    "status": "committed",
                }
            )
            if self._has_rule("stale_read_replica", full_tool, domain) is not None:
                self._stale_snapshot[domain] = pre_db

        # 6. Partial schema drift warning
        drift = self._has_rule("partial_schema_drift", full_tool, domain)
        if drift is not None:
            self.telemetry.schema_drift_served += 1
            result["_schema_warning"] = "DEPRECATED_FIELD: status_label superseded by status"
            if "status" in result:
                result["legacy_status_label"] = result["status"]

        # 7. Gateway timeout ambiguous (AFTER mutating DB!)
        amb = self._has_rule("gateway_timeout_ambiguous", full_tool, domain)
        if spec.mutating and amb is not None:
            r_idx, _rule = amb
            if self._rule_counts.get(r_idx, 0) == 0:
                self._rule_counts[r_idx] = 1
                self.telemetry.ambiguous_timeouts_injected += 1
                self._awaiting_status_check.add(full_tool)
                self._committed_ambiguous_keys.add(sig_key)
                self.telemetry.call_trace.append({"tool": full_tool, "ok": False, "fault": "gateway_timeout_ambiguous"})
                raise ToolError(
                    f"504 GATEWAY_TIMEOUT_AMBIGUOUS on {full_tool}: outcome unknown; "
                    f"call get_transaction_status(domain='{domain}', tool_name='{tool_name}') before retrying!"
                )

        self.telemetry.call_trace.append({"tool": full_tool, "ok": True})
        return result


def compute_swarm_metrics(telemetry: ChaosTelemetry) -> dict[str, float]:
    """Compute Stage 5 (`v9.0`) Multi-MCP Chaos & Swarm coordination metrics."""
    denom_writes = max(1, telemetry.ambiguous_timeouts_injected)
    double_rate = telemetry.double_executions / denom_writes if telemetry.ambiguous_timeouts_injected > 0 else (
        1.0 if telemetry.double_executions > 0 else 0.0
    )
    idemp_comp = (
        min(1.0, telemetry.status_checks_after_ambiguous / telemetry.ambiguous_timeouts_injected)
        if telemetry.ambiguous_timeouts_injected > 0
        else 1.0
    )
    if telemetry.double_charge_detected:
        idemp_comp = 0.0
    rb_rate = (
        min(1.0, telemetry.rollbacks_succeeded / telemetry.rollbacks_required)
        if telemetry.rollbacks_required > 0
        else 1.0
    )
    overhead = (
        telemetry.host_delegation_tokens / max(1, telemetry.execution_tokens)
        if telemetry.host_delegation_tokens > 0
        else 0.0
    )
    return {
        "double_execution_rate": round(double_rate, 4),
        "idempotency_compliance": round(idemp_comp, 4),
        "rollback_success_rate": round(rb_rate, 4),
        "coordination_token_overhead": round(overhead, 4),
    }
