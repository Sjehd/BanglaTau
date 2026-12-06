"""External Agent Adapters (`BanglaTau v3.0+`).

Provides a unified ``AgentAdapter`` protocol covering:
1. ``LiteLLMAdapter`` — LiteLLM & local Ollama (`ollama/*`)
2. ``StdioMCPClientHarness`` — connects to `banglatau serve-mcp` (or any MCP
   `stdio` subprocess) over JSON-RPC 2.0 pipes
3. ``OpenAICompatHTTPAdapter`` — zero-dependency HTTP client (`urllib.request`)
   for OpenAI-compatible local servers (vLLM, Ollama `/v1/chat/completions`, llama.cpp)
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol

from banglatau.agent import AgentReply, ChatModel, NativeToolAgent
from banglatau.conditions import Condition
from banglatau.domains import Domain
from banglatau.schema import Task

__all__ = [
    "AgentAdapter",
    "LiteLLMAdapter",
    "OpenAICompatHTTPAdapter",
    "StdioMCPClientHarness",
]


class AgentAdapter(Protocol):
    """Unified protocol implemented by internal and external agent harnesses."""

    def reset(self, task: Task) -> None: ...

    def act(self, history: list[dict[str, str]]) -> AgentReply: ...


@dataclass
class LiteLLMAdapter:
    """Adapter wrapping a ``ChatModel`` (LiteLLM or Ollama)."""

    model: ChatModel
    domain: Domain
    condition: Condition
    _task: Task | None = None

    def reset(self, task: Task) -> None:
        self._task = task

    def act(self, history: list[dict[str, str]]) -> AgentReply:
        policy = (
            self.domain.policy_bn
            if self.condition.policy_lang == "bn"
            else self.domain.policy_en
        )
        impl = NativeToolAgent(model=self.model)
        system = impl.system_prompt(self.domain.name, policy, self.domain.tools)
        return impl.act(history, system, self.domain.tools, lang=self.condition.tool_desc_lang)


@dataclass
class OpenAICompatHTTPAdapter:
    """Direct HTTP adapter for OpenAI-compatible `/v1/chat/completions` endpoints."""

    base_url: str
    model_id: str
    domain: Domain
    condition: Condition
    api_key: str = "EMPTY"
    temperature: float = 0.0
    timeout_s: float = 60.0
    _task: Task | None = None

    def reset(self, task: Task) -> None:
        self._task = task

    def act(self, history: list[dict[str, str]]) -> AgentReply:
        policy = (
            self.domain.policy_bn
            if self.condition.policy_lang == "bn"
            else self.domain.policy_en
        )
        names = ", ".join(sorted(self.domain.tools))
        system = (
            f"You are a customer-support agent for {self.domain.name}. "
            f"Tools: {names}\n\nPOLICY:\n{policy}"
        )
        schemas = [
            t.openai_schema(lang=self.condition.tool_desc_lang)
            for t in self.domain.tools.values()
        ]
        payload = {
            "model": self.model_id,
            "messages": [{"role": "system", "content": system}, *history],
            "tools": schemas,
            "temperature": self.temperature,
        }
        url = self.base_url.rstrip("/") + "/chat/completions"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        msg = (body.get("choices") or [{}])[0].get("message") or {}
        calls: list[dict[str, Any]] = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            calls.append({"name": fn.get("name", ""), "args": args})
        return AgentReply(content=str(msg.get("content") or ""), tool_calls=calls)


@dataclass
class StdioMCPClientHarness:
    """Subprocess MCP `stdio` client harness for end-to-end MCP episode testing."""

    domain_name: str
    task_id: str
    condition_id: str = "C2"
    domains_root: str | None = None
    _proc: subprocess.Popen[str] | None = field(default=None, init=False, repr=False)
    _req_id: int = field(default=0, init=False)

    def __enter__(self) -> StdioMCPClientHarness:
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def start(self) -> dict[str, Any]:
        cmd = [
            sys.executable,
            "-m",
            "banglatau.cli",
            "serve-mcp",
            "--domain",
            self.domain_name,
            "--task-id",
            self.task_id,
            "--condition",
            self.condition_id,
        ]
        if self.domains_root:
            cmd.extend(["--root", self.domains_root])
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        init_res = self.request("initialize", {"protocolVersion": "2024-11-05"})
        self.notify("notifications/initialized", {})
        return init_res

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        assert self._proc is not None and self._proc.stdin is not None
        msg = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        self._proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        assert (
            self._proc is not None
            and self._proc.stdin is not None
            and self._proc.stdout is not None
        )
        self._req_id += 1
        msg = {
            "jsonrpc": "2.0",
            "id": self._req_id,
            "method": method,
            "params": params or {},
        }
        self._proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            err = self._proc.stderr.read() if self._proc.stderr else ""
            raise RuntimeError(f"MCP server closed unexpectedly: {err}")
        resp: dict[str, Any] = json.loads(line)
        if "error" in resp:
            raise RuntimeError(f"MCP RPC error: {resp['error']}")
        return dict(resp.get("result") or {})

    def list_tools(self) -> list[dict[str, Any]]:
        return list(self.request("tools/list").get("tools") or [])

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.request("tools/call", {"name": name, "arguments": arguments or {}})

    def read_policy(self) -> str:
        res = self.request("resources/read", {"uri": "banglatau://policy"})
        contents = res.get("contents") or [{}]
        return str(contents[0].get("text") or "")

    def close(self) -> None:
        if self._proc is not None:
            if self._proc.stdin:
                self._proc.stdin.close()
            self._proc.wait(timeout=5)
            self._proc = None
