"""Oracle runner: prove every task is solvable.

The oracle replays a task's ``expected_actions`` against a fresh copy of the
domain database using the very same tool functions the agent calls, then
hashes the resulting state and compares it with the task's ``final_db_hash``.
CI runs ``banglatau oracle --all`` so an unsolvable task can never land on
main.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from banglatau.domain_api import ToolError, ToolSpec
from banglatau.domains import Domain, list_all_domains, load_domain
from banglatau.hashing import joint_state_hash
from banglatau.schema import Task, validate_tasks

__all__ = [
    "OracleFailure",
    "OracleResult",
    "execute_actions",
    "execute_joint_actions",
    "replay",
    "run_oracle",
    "run_oracle_all",
    "summarize",
]


@dataclass
class OracleResult:
    task_id: str
    ok: bool
    replayed_hash: str
    expected_hash: str
    tool_outputs: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "ok": self.ok,
            "replayed_hash": self.replayed_hash,
            "expected_hash": self.expected_hash,
            "error": self.error,
        }


class OracleFailure(Exception):
    """Raised when a replay cannot complete (unknown tool, bad args, ToolError)."""


def _call_tool(
    tools: dict[str, ToolSpec], tool_name: str, args: dict[str, Any], db: dict[str, Any]
) -> dict[str, Any]:
    spec = tools.get(tool_name)
    if spec is None:
        raise OracleFailure(f"unknown tool {tool_name!r}")
    try:
        parsed = spec.args_model.model_validate(args)
    except Exception as exc:
        raise OracleFailure(f"bad args for {tool_name!r}: {exc}") from exc
    try:
        result = spec.fn(db, parsed)
    except ToolError as exc:
        raise OracleFailure(f"tool {tool_name!r} raised ToolError: {exc}") from exc
    except Exception as exc:
        raise OracleFailure(f"tool {tool_name!r} crashed: {exc}") from exc
    if not isinstance(result, dict):
        raise OracleFailure(f"tool {tool_name!r} must return a dict, got {type(result)}")
    return result


def execute_joint_actions(
    task: Task, domain: Domain
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], str | None]:
    """Run ``task.expected_actions`` (backend) and ``task.expected_user_actions`` (device)."""
    import json

    db = domain.fresh_db()
    user_state: dict[str, Any] = (
        json.loads(json.dumps(task.initial_user_state)) if task.initial_user_state else {}
    )
    outputs: list[dict[str, Any]] = []
    try:
        if task.duplex_events:
            from banglatau.duplex import extract_entities

            parsed_ents = extract_entities(task.duplex_events)
            want = {k: v for k, v in task.expected_entities.items() if not k.startswith("_")}
            if want and parsed_ents != want:
                raise OracleFailure(f"duplex entities {parsed_ents} do not match expected {want}")
        all_agent_tools = {**domain.tools, **domain.kb_tools}
        for action in task.expected_actions:
            result = _call_tool(all_agent_tools, action.tool, action.args, db)
            outputs.append({"side": "agent", "tool": action.tool, "args": action.args, "result": result})
        for uaction in task.expected_user_actions:
            uresult = _call_tool(domain.user_tools, uaction.tool, uaction.args, user_state)
            outputs.append(
                {"side": "user", "tool": uaction.tool, "args": uaction.args, "result": uresult}
            )
        if task.expected_shell_commands:
            from banglatau.terminal_env import TerminalSandbox, make_terminal_tools

            with TerminalSandbox(task.terminal_workspace_spec) as sandbox:
                shell_tools = make_terminal_tools(sandbox)
                for cmd in task.expected_shell_commands:
                    sres = _call_tool(shell_tools, "run_shell", {"command": cmd}, db)
                    outputs.append(
                        {"side": "shell", "tool": "run_shell", "args": {"command": cmd}, "result": sres}
                    )
                    if sres.get("exit_code") != 0:
                        raise OracleFailure(
                            f"golden shell command failed (exit {sres.get('exit_code')}): "
                            f"{str(sres.get('stderr'))[:200]}"
                        )
        if task.expected_web_actions and not task.expected_actions:
            from banglatau.web_env import PortalApp, WebDriver, make_web_tools

            drv = WebDriver(PortalApp(domain, db), obs_mode=task.web_obs_mode or "hybrid")
            wtools = make_web_tools(drv)
            for waction in task.expected_web_actions:
                wres = _call_tool(wtools, waction.tool, waction.args, db)
                outputs.append(
                    {"side": "web", "tool": waction.tool, "args": waction.args, "result": wres}
                )
        if task.chaos_profile and task.chaos_profile.get("golden_steps"):
            from banglatau.swarm import replay_swarm_plan

            try:
                s_db, s_tel, s_metrics = replay_swarm_plan(task.chaos_profile)
            except Exception as exc:
                raise OracleFailure(f"swarm chaos replay failed: {exc}") from exc
            if s_tel.double_charge_detected or s_metrics["idempotency_compliance"] < 1.0 or s_metrics["rollback_success_rate"] < 1.0:
                raise OracleFailure(f"swarm compliance check failed: {s_metrics}")
            db["swarm_joint_db"] = s_db
            db["swarm_metrics"] = {
                "double_execution_rate": s_metrics["double_execution_rate"],
                "idempotency_compliance": s_metrics["idempotency_compliance"],
                "rollback_success_rate": s_metrics["rollback_success_rate"],
            }
            outputs.append({"side": "swarm", "tool": "replay_swarm_plan", "args": {}, "result": s_metrics})
        if task.forge_spec:
            import tempfile
            from pathlib import Path

            from banglatau.forge import synthesize_reference_domain_from_spec, verify_forged_domain

            with tempfile.TemporaryDirectory(prefix="banglatau_forge_oracle_") as tmpd:
                forged_dir = synthesize_reference_domain_from_spec(task.forge_spec, Path(tmpd))
                rep = verify_forged_domain(forged_dir)
                if not rep.passed:
                    raise OracleFailure(f"forge 7-stage verifier failed: {rep.as_dict()}")
                db["forge_verified"] = {"slug": task.forge_spec["domain_slug"], "passed": True}
                outputs.append({"side": "forge", "tool": "verify_forged_domain", "args": {}, "result": rep.as_dict()})
    except OracleFailure as exc:
        return db, user_state, outputs, str(exc)
    return db, user_state, outputs, None


def execute_actions(
    task: Task, domain: Domain
) -> tuple[dict[str, Any], list[dict[str, Any]], str | None]:
    """Run ``task.expected_actions`` on a fresh DB (backward-compatible helper)."""
    db, _ustate, outputs, err = execute_joint_actions(task, domain)
    return db, outputs, err


def replay(task: Task, domain: Domain) -> OracleResult:
    """Replay ``task.expected_actions`` (+ ``expected_user_actions``) and compare hash."""
    db, user_state, outputs, error = execute_joint_actions(task, domain)
    expected_hash = task.final_db_hash
    use_joint = bool(task.initial_user_state or task.expected_user_actions)
    actual = joint_state_hash(db, user_state if use_joint else None)
    if error is not None:
        return OracleResult(
            task_id=task.id,
            ok=False,
            replayed_hash=actual,
            expected_hash=expected_hash,
            tool_outputs=outputs,
            error=error,
        )
    ok = actual == expected_hash
    return OracleResult(
        task_id=task.id,
        ok=ok,
        replayed_hash=actual,
        expected_hash=expected_hash,
        tool_outputs=outputs,
        error=None if ok else "replayed DB hash does not match final_db_hash",
    )


def run_oracle(domain_name: str, root: Any = None) -> list[OracleResult]:
    """Run the oracle over every task of one domain."""
    domain = load_domain(domain_name, root=root)
    return [replay(task, domain) for task in domain.tasks]


def run_oracle_all(root: Any = None, *, include_expanded: bool = False) -> dict[str, list[OracleResult]]:
    """Run the oracle over every task of every domain (plus schema validation)."""
    validate_tasks(root=root, include_expanded=include_expanded)
    report: dict[str, list[OracleResult]] = {}
    from banglatau.domains import list_domains

    names = list_all_domains(root=root) if (include_expanded or root is not None) else list_domains(root=root)
    for name in names:
        if (load_domain(name, root=root).root / "tasks.jsonl").exists():
            report[name] = run_oracle(name, root=root)
    return report


def summarize(report: dict[str, list[OracleResult]]) -> dict[str, Any]:
    total = sum(len(v) for v in report.values())
    failed = [r for results in report.values() for r in results if not r.ok]
    return {
        "domains": {
            k: {"total": len(v), "failed": sum(1 for r in v if not r.ok)} for k, v in report.items()
        },
        "total_tasks": total,
        "failed_tasks": len(failed),
        "failures": [r.as_dict() for r in failed],
        "ok": not failed,
    }
