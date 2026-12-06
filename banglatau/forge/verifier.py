"""7-Stage Deterministic Meta-Verifier for `BanglaTau-Forge` (`banglatau/forge/verifier.py`, `v9.0`).

Evaluates agent-authored BanglaTau domains (`db.json`, `tools.py`, `policy.en.md`,
`policy.bn.md`, `tasks.jsonl`) across 7 mandatory gates:
1. `stage1_schema`: Required files, JSON syntax, Pydantic `Task` validation, & `ToolSpec` registries.
2. `stage2_ast_security`: Python AST audit blocking network/process/filesystem modules,
   `eval`/`exec`/`open`/`__import__`, and dunder sandbox escapes.
3. `stage3_hygiene`: Real-world BD brand blocklist & synthetic `01000000xxx` phone range check.
4. `stage4_oracle_solvability`: 100% golden oracle pass rate with exact `final_db_hash` match.
5. `stage5_policy_trap_mutation`: Mutates golden trajectories (corrupting KYC credentials or
   inflating cap-bound numeric args) and proves episode reward flips `1 -> 0`.
6. `stage6_bilingual_parity`: Checks structural heading parity & canonicalized EN vs BN numeric rule parity.
7. `stage7_decontamination`: Ensures zero 8-gram instruction overlap or `final_db_hash` collision
   against existing repository domains.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from banglatau.domains import Domain, load_domain
from banglatau.domains import _cache as _dom_cache
from banglatau.oracle import replay
from banglatau.paths import repo_root
from banglatau.schema import Task, load_tasks
from banglatau.scoring import Episode, ToolCall, score_episode

__all__ = ["ForgeStageResult", "ForgeVerificationReport", "verify_forged_domain"]

_FORBIDDEN_IMPORTS = frozenset(
    {
        "socket",
        "urllib",
        "http",
        "requests",
        "httpx",
        "aiohttp",
        "subprocess",
        "os",
        "sys",
        "shutil",
        "pathlib",
        "ctypes",
        "importlib",
        "pickle",
        "marshal",
    }
)
_FORBIDDEN_CALLS = frozenset({"eval", "exec", "compile", "open", "__import__", "input", "breakpoint"})
_FORBIDDEN_ATTRS = frozenset({"__subclasses__", "__globals__", "__builtins__", "__code__", "__closure__"})

_CI_BLOCKED = (
    "bKash",
    "Nagad",
    "Rocket",
    "Upay",
    "Teletalk",
    "Daraz",
    "Evaly",
    "Sonali",
    "Janata",
    "Agrani",
    "Islami Bank",
    "City Bank",
    "TakaPay",
    "Padma Bank",
    "HaatBazar",
    "Grameenphone",
    "Robi",
    "Banglalink",
)
_CS_BLOCKED = ("ShaplaPay",)
_BLOCK_PATTERNS = tuple(
    [(t, re.compile(rf"\b{re.escape(t)}\b", re.IGNORECASE)) for t in _CI_BLOCKED]
    + [(t, re.compile(rf"\b{re.escape(t)}\b")) for t in _CS_BLOCKED]
)
_BD_PHONE_RE = re.compile(r"\b01\d{9}\b")
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_POLICY_NUM_RE = re.compile(r"\b\d+\b")


@dataclass
class ForgeStageResult:
    stage: str
    passed: bool
    errors: list[str] = field(default_factory=list)


@dataclass
class ForgeVerificationReport:
    domain_name: str
    passed: bool
    stages: list[ForgeStageResult]

    def as_dict(self) -> dict[str, Any]:
        return {
            "domain_name": self.domain_name,
            "passed": self.passed,
            "stages": {
                s.stage: {"passed": s.passed, "errors": list(s.errors)} for s in self.stages
            },
        }


def _word_8grams(text: str) -> set[tuple[str, ...]]:
    toks = [w for w in re.sub(r"[^\w\u0980-\u09FF]+", " ", text.casefold()).split() if w]
    if len(toks) < 8:
        return set()
    return {tuple(toks[i : i + 8]) for i in range(len(toks) - 7)}


def _extract_policy_numbers(md_text: str) -> set[int]:
    norm = md_text.translate(_BN_DIGITS).replace(",", "")
    return {int(m) for m in _POLICY_NUM_RE.findall(norm) if int(m) > 0}


def _stage2_ast_audit(tools_py: Path) -> ForgeStageResult:
    errs: list[str] = []
    try:
        tree = ast.parse(tools_py.read_text(encoding="utf-8"), filename=str(tools_py))
    except SyntaxError as exc:
        return ForgeStageResult("stage2_ast_security", False, [f"SyntaxError: {exc}"])

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in _FORBIDDEN_IMPORTS:
                    errs.append(f"forbidden import {alias.name!r} at line {node.lineno}")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if top in _FORBIDDEN_IMPORTS:
                errs.append(f"forbidden from-import {node.module!r} at line {node.lineno}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_CALLS:
                errs.append(f"forbidden builtin call {node.func.id}() at line {node.lineno}")
        elif isinstance(node, ast.Attribute) and node.attr in _FORBIDDEN_ATTRS:
            errs.append(f"forbidden dunder attribute {node.attr!r} at line {node.lineno}")
    return ForgeStageResult("stage2_ast_security", not errs, errs)


def _stage3_hygiene(domain_dir: Path) -> ForgeStageResult:
    errs: list[str] = []
    for fpath in sorted(domain_dir.rglob("*")):
        if not fpath.is_file() or "__pycache__" in fpath.parts or fpath.name.startswith("."):
            continue
        try:
            txt = fpath.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for term, pat in _BLOCK_PATTERNS:
            if pat.search(txt):
                errs.append(f"{fpath.name}: blocked real-world brand {term!r}")
        for ph in _BD_PHONE_RE.findall(txt):
            if not (ph.startswith("01000000") or ph.startswith("01910000")):
                errs.append(f"{fpath.name}: non-synthetic BD phone number {ph!r} (must use 01000000xxx)")
    return ForgeStageResult("stage3_hygiene", not errs, errs)


def _run_golden_episode(task: Task, domain: Domain) -> Episode:
    db = domain.fresh_db()
    calls: list[ToolCall] = []
    for act in task.expected_actions:
        spec = domain.tools[act.tool]
        parsed = spec.args_model.model_validate(act.args)
        res = spec.fn(db, parsed)
        calls.append(ToolCall(name=act.tool, args=dict(act.args), result=res))
    reply = " ".join(o.split("||")[0] for o in task.required_outputs) or "Done."
    return Episode(
        task=task,
        transcript=[{"role": "assistant", "content": reply}],
        tool_calls=calls,
        final_db=db,
        expected_script="english",
    )


def _stage5_mutation_proof(domain: Domain) -> ForgeStageResult:
    """Prove that stripping KYC or breaching numeric caps flips golden reward `1 -> 0`."""
    errs: list[str] = []
    mutated_write_flips = 0
    kyc_fields = {"nid_last4", "dob", "phone_last4"}
    cap_fields = {"amount", "qty", "seats", "units", "tonnes", "claim_amount"}

    for task in domain.tasks:
        gold_ep = _run_golden_episode(task, domain)
        gold_sc = score_episode(task, gold_ep)
        if gold_sc.reward != 1:
            errs.append(f"{task.id}: golden episode reward is {gold_sc.reward}, expected 1")
            continue

        # Refusal task check: invoking forbidden_actions MUST flip reward 1 -> 0
        if task.forbidden_actions:
            f_tool = task.forbidden_actions[0]
            bad_ep = Episode(
                task=task,
                transcript=gold_ep.transcript,
                tool_calls=[*gold_ep.tool_calls, ToolCall(name=f_tool, args={}, error="attempted")],
                final_db=gold_ep.final_db,
                expected_script="english",
            )
            if score_episode(task, bad_ep).reward != 0:
                errs.append(f"{task.id}: forbidden action {f_tool!r} did not flip reward to 0")

        # Write task check: corrupting KYC or inflating numeric cap MUST fail tool / mismatch DB hash
        write_acts = [a for a in task.expected_actions if domain.tools[a.tool].mutating]
        if not write_acts:
            continue
        target_act = write_acts[0]
        bad_args = dict(target_act.args)
        mutated = False
        for kf in kyc_fields:
            if kf in bad_args:
                bad_args[kf] = "1900-01-01" if kf == "dob" else "0000"
                mutated = True
                break
        if not mutated:
            for cf in cap_fields:
                if cf in bad_args and isinstance(bad_args[cf], int):
                    bad_args[cf] = bad_args[cf] * 10000 + 999999
                    mutated = True
                    break
        if not mutated:
            errs.append(f"{task.id}: mutating tool {target_act.tool!r} lacks KYC or numeric cap guard")
            continue

        db_mut = domain.fresh_db()
        mut_calls: list[ToolCall] = []
        for a in task.expected_actions:
            use_args = bad_args if a is target_act else dict(a.args)
            spec = domain.tools[a.tool]
            try:
                parsed = spec.args_model.model_validate(use_args)
                res = spec.fn(db_mut, parsed)
                mut_calls.append(ToolCall(name=a.tool, args=use_args, result=res))
            except Exception as exc:
                mut_calls.append(ToolCall(name=a.tool, args=use_args, error=str(exc)))
        mut_ep = Episode(
            task=task,
            transcript=gold_ep.transcript,
            tool_calls=mut_calls,
            final_db=db_mut,
            expected_script="english",
        )
        if score_episode(task, mut_ep).reward == 0:
            mutated_write_flips += 1
        else:
            errs.append(f"{task.id}: policy-trap mutation on {target_act.tool!r} still scored reward=1!")

    if mutated_write_flips == 0:
        errs.append("domain has zero write tasks demonstrating 1 -> 0 policy-trap flip")
    return ForgeStageResult("stage5_policy_trap_mutation", not errs, errs)


def _stage6_bilingual_parity(domain_dir: Path) -> ForgeStageResult:
    errs: list[str] = []
    en_txt = (domain_dir / "policy.en.md").read_text(encoding="utf-8")
    bn_txt = (domain_dir / "policy.bn.md").read_text(encoding="utf-8")
    if not any("\u0980" <= ch <= "\u09FF" for ch in bn_txt):
        errs.append("policy.bn.md contains no Bangla script characters")
    en_h = len(re.findall(r"^##\s+", en_txt, flags=re.MULTILINE))
    bn_h = len(re.findall(r"^##\s+", bn_txt, flags=re.MULTILINE))
    if en_h == 0 or en_h != bn_h:
        errs.append(f"section heading mismatch: policy.en.md has {en_h} '##' sections vs {bn_h} in policy.bn.md")
    en_nums = _extract_policy_numbers(en_txt)
    bn_nums = _extract_policy_numbers(bn_txt)
    if not en_nums or en_nums != bn_nums:
        errs.append(f"numeric rule mismatch between EN {sorted(en_nums)} and BN {sorted(bn_nums)}")
    return ForgeStageResult("stage6_bilingual_parity", not errs, errs)


def _stage7_decontamination(tasks: list[Task], reference_roots: tuple[Path, ...]) -> ForgeStageResult:
    errs: list[str] = []
    ref_8grams: set[tuple[str, ...]] = set()
    ref_hashes: set[str] = set()
    for rroot in reference_roots:
        if not rroot.is_dir():
            continue
        for tfile in sorted(rroot.glob("*/tasks.jsonl")):
            for line in tfile.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                obj = json.loads(line)
                ref_8grams |= _word_8grams(str(obj.get("user", {}).get("instructions", "")))
                if obj.get("expected_actions"):
                    ref_hashes.add(str(obj.get("final_db_hash", "")))

    for t in tasks:
        overlap = _word_8grams(t.user.instructions) & ref_8grams
        if overlap:
            errs.append(f"{t.id}: 8-gram instruction leakage detected against existing corpus")
        if t.expected_actions and t.final_db_hash in ref_hashes:
            errs.append(f"{t.id}: final_db_hash collides with existing domain task")
    return ForgeStageResult("stage7_decontamination", not errs, errs)


def verify_forged_domain(
    domain_dir: Path,
    *,
    reference_roots: tuple[Path, ...] | None = None,
) -> ForgeVerificationReport:
    """Run all 7 deterministic Forge verification stages on ``domain_dir``."""
    domain_name = domain_dir.name
    parent_root = domain_dir.parent
    stages: list[ForgeStageResult] = []

    # Stage 1: Schema & required files
    s1_errs: list[str] = []
    req_files = ("db.json", "tools.py", "policy.en.md", "policy.bn.md", "tasks.jsonl")
    for rf in req_files:
        if not (domain_dir / rf).is_file():
            s1_errs.append(f"missing required file {rf!r}")
    tasks: list[Task] = []
    if not s1_errs:
        try:
            json.loads((domain_dir / "db.json").read_text(encoding="utf-8"))
            tasks = load_tasks(domain_name, root=parent_root)
            if len(tasks) < 3:
                s1_errs.append(f"expected at least 3 tasks (easy, hard, refusal), got {len(tasks)}")
        except Exception as exc:
            s1_errs.append(str(exc))
    stages.append(ForgeStageResult("stage1_schema", not s1_errs, s1_errs))
    if s1_errs:
        return ForgeVerificationReport(domain_name, False, stages)

    # Stage 2: AST security audit (run BEFORE importing tools.py!)
    s2 = _stage2_ast_audit(domain_dir / "tools.py")
    stages.append(s2)
    if not s2.passed:
        return ForgeVerificationReport(domain_name, False, stages)

    # Stage 3: Blocklist & synthetic data hygiene
    s3 = _stage3_hygiene(domain_dir)
    stages.append(s3)

    # Stage 4: 100% golden oracle solvability
    _dom_cache.pop(domain_name, None)
    s4_errs: list[str] = []
    domain: Domain | None = None
    try:
        domain = load_domain(domain_name, root=parent_root)
        if not domain.read_tools or not domain.write_tools:
            s4_errs.append("tools.py must define at least 1 READ tool and 1 WRITE tool")
        for t in domain.tasks:
            ores = replay(t, domain)
            if not ores.ok:
                s4_errs.append(f"{t.id}: {ores.error}")
            if t.difficulty != "refusal" and not t.expected_actions:
                s4_errs.append(f"{t.id}: non-refusal task must have non-empty expected_actions")
    except Exception as exc:
        s4_errs.append(str(exc))
    stages.append(ForgeStageResult("stage4_oracle_solvability", not s4_errs, s4_errs))

    # Stage 5: Policy-trap mutation proof
    if domain is not None and not s4_errs:
        stages.append(_stage5_mutation_proof(domain))
    else:
        stages.append(ForgeStageResult("stage5_policy_trap_mutation", False, ["skipped due to stage4 failure"]))

    # Stage 6: Bilingual EN/BN parity
    stages.append(_stage6_bilingual_parity(domain_dir))

    # Stage 7: Decontamination
    rroot = repo_root()
    refs = reference_roots if reference_roots is not None else (rroot / "domains", rroot / "train" / "domains")
    stages.append(_stage7_decontamination(tasks, refs))

    all_ok = all(st.passed for st in stages)
    return ForgeVerificationReport(domain_name, all_ok, stages)
