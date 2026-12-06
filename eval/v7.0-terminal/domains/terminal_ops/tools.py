"""terminal_ops tools — the `run_shell` tool is mounted per episode by the C11 runner."""

from __future__ import annotations

from banglatau.domain_api import ToolSpec

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}
