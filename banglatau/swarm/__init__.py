"""Multi-MCP Swarm Harness (`banglatau/swarm/__init__.py`, `v9.0`, condition `C13`).

Supports mounting 4–6 domain MCP servers concurrently behind `SeededChaosProxy` in
two execution topologies:
1. `single_agent_multi_mcp`: One agent holds prefixed tools across all mounted domains
   plus `get_transaction_status`, `batch_lookup`, and `compensate_rollback`.
2. `host_subagent`: A `HostAgent` delegates domain sub-goals to isolated `DomainSubAgent`s,
   tracking `coordination_token_overhead` alongside fault-tolerance metrics.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from banglatau.conditions import get_condition
from banglatau.domain_api import ToolError, ToolSpec
from banglatau.domains import Domain, load_domain
from banglatau.mcp_server import MCPEpisodeServer
from banglatau.swarm.chaos import (
    ChaosFaultKind,
    ChaosTelemetry,
    SeededChaosProxy,
    compute_swarm_metrics,
)

__all__ = [
    "ChaosFaultKind",
    "ChaosTelemetry",
    "MultiMCPSwarmHarness",
    "SeededChaosProxy",
    "compute_swarm_metrics",
    "replay_swarm_plan",
]

DEFAULT_SWARM_DOMAINS: tuple[str, ...] = (
    "mfs",
    "bank",
    "fcommerce",
    "logistics",
    "utility",
    "civic_gov",
)


@dataclass
class MultiMCPSwarmHarness:
    """Concurrent 4–6 domain MCP cluster fronted by `SeededChaosProxy`."""

    domains: dict[str, Domain]
    mcp_servers: dict[str, MCPEpisodeServer]
    joint_db: dict[str, dict[str, Any]]
    proxy: SeededChaosProxy
    topology: Literal["single_agent_multi_mcp", "host_subagent"] = "single_agent_multi_mcp"

    @classmethod
    def create(
        cls,
        domain_names: tuple[str, ...] = DEFAULT_SWARM_DOMAINS,
        *,
        chaos_profile: dict[str, Any] | None = None,
        topology: Literal["single_agent_multi_mcp", "host_subagent"] = "single_agent_multi_mcp",
        domains_root: Path | None = None,
        initial_joint_db: dict[str, dict[str, Any]] | None = None,
    ) -> MultiMCPSwarmHarness:
        if not (4 <= len(domain_names) <= 6):
            raise ValueError(f"Swarm harness requires 4..6 concurrent domains, got {len(domain_names)}")
        doms: dict[str, Domain] = {}
        servers: dict[str, MCPEpisodeServer] = {}
        jdb: dict[str, dict[str, Any]] = {}
        tool_map: dict[str, dict[str, ToolSpec]] = {}
        cond = get_condition("C13")
        for name in domain_names:
            d = load_domain(name, root=domains_root)
            doms[name] = d
            db_copy = (
                dict(initial_joint_db[name])
                if initial_joint_db and name in initial_joint_db
                else d.fresh_db()
            )
            jdb[name] = db_copy
            tool_map[name] = d.tools
            if d.tasks:
                srv = MCPEpisodeServer(domain=d, task=d.tasks[0], condition=cond)
                srv.db = db_copy
                servers[name] = srv
        proxy = SeededChaosProxy(tool_map, jdb, chaos_profile=chaos_profile)
        return cls(
            domains=doms,
            mcp_servers=servers,
            joint_db=jdb,
            proxy=proxy,
            topology=topology,
        )

    def execute_step(self, step: dict[str, Any]) -> dict[str, Any]:
        """Execute a swarm step (recording host<->subagent delegation overhead if `host_subagent`)."""
        tool_name = str(step["tool"])
        args = dict(step.get("args") or {})
        expect_error = bool(step.get("expect_error", False))
        if self.topology == "host_subagent" and "__" in tool_name:
            dom_target = tool_name.split("__", 1)[0]
            sub_brief = str(step.get("subagent_brief") or f"Delegate {tool_name} to {dom_target} specialist")
            self.proxy.telemetry.host_delegation_tokens += max(12, len(sub_brief) // 3)
        try:
            res = self.proxy.call(tool_name, args)
            if expect_error:
                raise ToolError(f"expected chaos/policy error on {tool_name}, but call succeeded")
            return {"ok": True, "tool": tool_name, "result": res}
        except ToolError as exc:
            if expect_error:
                return {"ok": False, "expected_fault": True, "tool": tool_name, "error": str(exc)}
            raise


def replay_swarm_plan(
    chaos_profile: dict[str, Any],
    *,
    domains_root: Path | None = None,
    topology: Literal["single_agent_multi_mcp", "host_subagent"] | None = None,
) -> tuple[dict[str, dict[str, Any]], ChaosTelemetry, dict[str, float]]:
    """Deterministically execute a golden fault-tolerant `C13` plan across 4–6 MCP domains."""
    mounted = tuple(chaos_profile.get("mounted_domains") or DEFAULT_SWARM_DOMAINS)
    topo: Literal["single_agent_multi_mcp", "host_subagent"] = (
        topology or chaos_profile.get("topology") or "single_agent_multi_mcp"
    )
    harness = MultiMCPSwarmHarness.create(
        mounted,
        chaos_profile=chaos_profile,
        topology=topo,
        domains_root=domains_root,
    )
    for step in chaos_profile.get("golden_steps") or []:
        harness.execute_step(step)
    metrics = compute_swarm_metrics(harness.proxy.telemetry)
    return harness.joint_db, harness.proxy.telemetry, metrics
