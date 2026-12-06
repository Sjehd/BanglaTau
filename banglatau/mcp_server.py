"""Native Model Context Protocol (MCP) `stdio` server for BanglaTau (`v3.0+`).

Exposes any task episode over standard JSON-RPC 2.0 `stdio` (newline-delimited
JSON messages, compatible with MCP 2024-11-05 / 2025-03-26 clients) with zero
external runtime dependencies required for core CPU tests:

* `initialize` / `notifications/initialized` / `ping`
* `tools/list` & `tools/call` (domain tools + `banglatau_reset_episode` + `banglatau_inspect_state`)
* `resources/list` & `resources/read` (`banglatau://policy`, `banglatau://task_meta`)

CLI entry point::

    uv run banglatau serve-mcp --domain mfs --task-id mfs-0001 --condition C2
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

from banglatau import __version__
from banglatau.conditions import Condition, get_condition
from banglatau.domain_api import ToolError, ToolSpec
from banglatau.domains import Domain, load_domain
from banglatau.hashing import joint_state_hash
from banglatau.schema import Task

__all__ = ["MCPEpisodeServer", "serve_stdio"]


@dataclass
class MCPEpisodeServer:
    """Stateful MCP episode server over a single domain task."""

    domain: Domain
    task: Task
    condition: Condition
    db: dict[str, Any] = field(default_factory=dict)
    user_device_state: dict[str, Any] = field(default_factory=dict)
    call_log: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.reset()

    def reset(self) -> dict[str, Any]:
        self.db = self.domain.fresh_db()
        self.user_device_state = (
            json.loads(json.dumps(self.task.initial_user_state))
            if self.task.initial_user_state
            else {}
        )
        self.call_log = []
        return self.state_summary()

    def state_summary(self) -> dict[str, Any]:
        use_joint = bool(self.task.initial_user_state or self.task.expected_user_actions)
        cur_hash = joint_state_hash(self.db, self.user_device_state if use_joint else None)
        return {
            "domain": self.domain.name,
            "task_id": self.task.id,
            "condition": self.condition.id,
            "state_hash": cur_hash,
            "matches_oracle_final_hash": cur_hash == self.task.final_db_hash,
            "tool_calls_count": len(self.call_log),
        }

    def policy_text(self) -> str:
        if self.condition.policy_lang == "bn":
            return self.domain.policy_bn
        if self.condition.policy_lang == "rag":
            return "Policy RAG mode (C9): query policy circulars via search_policy_kb / get_policy_doc."
        return self.domain.policy_en

    def mcp_tools(self) -> list[dict[str, Any]]:
        lang = self.condition.tool_desc_lang
        items: list[dict[str, Any]] = []
        for spec in self.domain.tools.values():
            oa = spec.openai_schema(lang=lang)["function"]
            items.append(
                {
                    "name": oa["name"],
                    "description": oa["description"],
                    "inputSchema": oa["parameters"],
                }
            )
        items.append(
            {
                "name": "banglatau_reset_episode",
                "description": "Reset the sandbox DB and user device state for this episode.",
                "inputSchema": {"type": "object", "properties": {}},
            }
        )
        items.append(
            {
                "name": "banglatau_inspect_state",
                "description": "Inspect canonical SHA-256 state hash and episode call count.",
                "inputSchema": {"type": "object", "properties": {}},
            }
        )
        return items

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = arguments or {}
        if name == "banglatau_reset_episode":
            summary = self.reset()
            return {"content": [{"type": "text", "text": json.dumps(summary)}], "isError": False}
        if name == "banglatau_inspect_state":
            summary = self.state_summary()
            return {"content": [{"type": "text", "text": json.dumps(summary)}], "isError": False}

        spec: ToolSpec | None = self.domain.tools.get(name)
        if spec is None:
            return {
                "content": [{"type": "text", "text": f"Error: unknown tool {name!r}"}],
                "isError": True,
            }
        try:
            parsed = spec.args_model.model_validate(args)
            result = spec.fn(self.db, parsed)
        except ToolError as exc:
            self.call_log.append({"name": name, "args": args, "error": str(exc)})
            return {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True}
        except Exception as exc:
            self.call_log.append({"name": name, "args": args, "error": str(exc)})
            return {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True}

        self.call_log.append({"name": name, "args": args, "result": result})
        return {
            "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "isError": False,
        }

    def list_resources(self) -> list[dict[str, Any]]:
        return [
            {
                "uri": "banglatau://policy",
                "name": f"{self.domain.name} SOP Policy ({self.condition.policy_lang})",
                "mimeType": "text/markdown",
            },
            {
                "uri": "banglatau://task_meta",
                "name": f"Episode Metadata ({self.task.id})",
                "mimeType": "application/json",
            },
        ]

    def read_resource(self, uri: str) -> dict[str, Any]:
        if uri == "banglatau://policy":
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "text/markdown",
                        "text": self.policy_text(),
                    }
                ]
            }
        if uri == "banglatau://task_meta":
            meta = {
                "domain": self.domain.name,
                "task_id": self.task.id,
                "condition": self.condition.id,
                "difficulty": self.task.difficulty,
            }
            return {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(meta, ensure_ascii=False),
                    }
                ]
            }
        raise KeyError(f"unknown resource URI {uri!r}")

    def handle_rpc(self, request: dict[str, Any]) -> dict[str, Any] | None:
        """Process one JSON-RPC 2.0 request dict; return response dict (or None for notification)."""
        method = request.get("method", "")
        req_id = request.get("id")
        params = request.get("params") or {}

        if req_id is None:
            # Notification (e.g. notifications/initialized)
            return None

        try:
            if method == "initialize":
                result: Any = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}, "resources": {}},
                    "serverInfo": {"name": "banglatau-mcp", "version": __version__},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": self.mcp_tools()}
            elif method == "tools/call":
                result = self.call_tool(
                    str(params.get("name", "")),
                    params.get("arguments") or {},
                )
            elif method == "resources/list":
                result = {"resources": self.list_resources()}
            elif method == "resources/read":
                result = self.read_resource(str(params.get("uri", "")))
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }


def serve_stdio(
    *,
    domain_name: str,
    task_id: str | None = None,
    condition_name: str = "C2",
    domains_root: Path | None = None,
    instream: TextIO | None = None,
    outstream: TextIO | None = None,
) -> int:
    """Serve MCP JSON-RPC 2.0 messages line-by-line over ``stdio``."""
    domain = load_domain(domain_name, root=domains_root)
    condition = get_condition(condition_name)
    if task_id:
        matches = [t for t in domain.tasks if t.id == task_id]
        if not matches:
            raise KeyError(f"task {task_id!r} not found in domain {domain_name!r}")
        task = matches[0]
    else:
        if not domain.tasks:
            raise ValueError(f"domain {domain_name!r} has no tasks")
        task = domain.tasks[0]

    server = MCPEpisodeServer(domain=domain, task=task, condition=condition)
    inp = instream or sys.stdin
    out = outstream or sys.stdout

    for line in inp:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            req = json.loads(stripped)
        except json.JSONDecodeError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
            out.flush()
            continue
        resp = server.handle_rpc(req)
        if resp is not None:
            out.write(json.dumps(resp, ensure_ascii=False) + "\n")
            out.flush()
    return 0
