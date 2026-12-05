"""Freeze the BanglaTau v6 evaluation split, scorer, and reference simulator.

This script never edits source tasks.  It partitions already validated task IDs
into a separate dev-cal slice and a sealed held-out slice, copies held-out task
and domain files into ``data/heldout/v6.0.0`` for an immutable release bundle,
and pins SHA-256 hashes.  It does not run a model or touch human labels.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from banglatau import __version__
from banglatau.agent import ollama_model_digest
from banglatau.domains import DOMAINS
from banglatau.realism.fingerprint import condition_fingerprint_sha256
from banglatau.scoring import SCORING_VERSION
from banglatau.simulator import build_simulator_prompt

from judges import JUDGES_SCHEMA_VERSION

RELEASE_VERSION = "v6.0.0"
TASKSET_VERSION = "v6.0.0-heldout"
CONDITIONS = ("C0", "C1", "C2", "C3")
REFERENCE_USER_MODEL = "ollama/qwen3.5:9b"
REFERENCE_USER_TAG = "qwen3.5:9b"

SCORER_FILES = (
    "judges.py",
    "banglatau/scoring.py",
    "banglatau/hashing.py",
    "banglatau/oracle.py",
    "banglatau/domain_api.py",
    "banglatau/rescore.py",
    "banglatau/metrics.py",
    "banglatau/conditions.py",
    "banglatau/realism/fingerprint.py",
    "domains/mfs/tools.py",
    "domains/fcommerce/tools.py",
    "domains/bank/tools.py",
    "domains/telecom/tools.py",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_path(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def git_sha(root: Path, rev: str = "HEAD") -> str | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", rev],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout.strip() or None


def git_dirty(root: Path) -> bool:
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return bool(proc.stdout.strip())


def load_jsonl_with_lines(path: Path) -> list[tuple[str, dict[str, Any]]]:
    rows: list[tuple[str, dict[str, Any]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append((line, json.loads(line)))
    return rows


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def copy_domain_shell(src_domain: Path, dst_domain: Path) -> None:
    dst_domain.mkdir(parents=True, exist_ok=True)
    for name in ("db.json", "policy.en.md", "policy.bn.md", "tools.py"):
        shutil.copyfile(src_domain / name, dst_domain / name)
    (dst_domain / "tasks").mkdir(exist_ok=True)


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _strip_sha(value: str) -> str:
    return value.removeprefix("sha256:")


def build_freeze(root: Path, *, dev_cal_per_domain: int = 2) -> dict[str, Any]:
    source_domains = root / "domains"
    heldout_root = root / "data" / "heldout" / RELEASE_VERSION
    heldout_domains = heldout_root / "domains"
    calibration_root = root / "data" / "calibration" / "dev-cal"
    calibration_domains = calibration_root / "domains"

    if heldout_root.exists():
        shutil.rmtree(heldout_root)
    if calibration_root.exists():
        shutil.rmtree(calibration_root)

    heldout_task_files: list[dict[str, Any]] = []
    calibration_task_files: list[dict[str, Any]] = []
    source_task_files: list[dict[str, Any]] = []
    heldout_task_ids: list[str] = []
    calibration_task_ids: list[str] = []
    heldout_counts: Counter[str] = Counter()
    calibration_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()

    for domain in DOMAINS:
        src_domain = source_domains / domain
        src_tasks_path = src_domain / "tasks.jsonl"
        source_task_sha = sha256_path(src_tasks_path)
        source_task_files.append(
            {
                "domain": domain,
                "path": _rel(root, src_tasks_path),
                "sha256": source_task_sha,
                "source_taskset_version": "v1.0",
            }
        )
        rows = load_jsonl_with_lines(src_tasks_path)
        source_counts[domain] += len(rows)
        rows_sorted = sorted(rows, key=lambda item: str(item[1]["id"]))

        held_domain = heldout_domains / domain
        cal_domain = calibration_domains / domain
        copy_domain_shell(src_domain, held_domain)
        copy_domain_shell(src_domain, cal_domain)

        cal_rows = rows_sorted[:dev_cal_per_domain]
        held_rows = rows_sorted[dev_cal_per_domain:]
        cal_ids = {str(row["id"]) for _, row in cal_rows}
        held_ids = {str(row["id"]) for _, row in held_rows}
        if cal_ids & held_ids:
            raise RuntimeError(f"split overlap in {domain}: {sorted(cal_ids & held_ids)}")

        def write_split(domain_root: Path, split_rows: list[tuple[str, dict[str, Any]]]) -> None:
            tasks_path = domain_root / "tasks.jsonl"
            tasks_path.write_text(
                "".join(line + "\n" for line, _ in split_rows),
                encoding="utf-8",
            )

        write_split(held_domain, held_rows)
        write_split(cal_domain, cal_rows)

        for split_name, domain_root, split_rows, output_list, ids, counts in (
            ("heldout", held_domain, held_rows, heldout_task_files, heldout_task_ids, heldout_counts),
            ("dev-cal", cal_domain, cal_rows, calibration_task_files, calibration_task_ids, calibration_counts),
        ):
            split_tasks_path = domain_root / "tasks.jsonl"
            for line, task in split_rows:
                task_id = str(task["id"])
                task_file = domain_root / "tasks" / f"{task_id}.json"
                task_file.parent.mkdir(parents=True, exist_ok=True)
                task_file.write_text(line + "\n", encoding="utf-8")
                output_list.append(
                    {
                        "split": split_name,
                        "domain": domain,
                        "task_id": task_id,
                        "task_file": _rel(root, task_file),
                        "task_file_sha256": sha256_path(task_file),
                        "source_line_sha256": sha256_text(line),
                        "source_task_file": _rel(root, src_tasks_path),
                        "source_task_file_sha256": source_task_sha,
                        "conditions": list(CONDITIONS),
                    }
                )
                ids.append(task_id)
                counts[domain] += 1
            output_list.append(
                {
                    "split": split_name,
                    "domain": domain,
                    "task_id": None,
                    "task_file": _rel(root, split_tasks_path),
                    "task_file_sha256": sha256_path(split_tasks_path),
                    "source_task_file": _rel(root, src_tasks_path),
                    "source_task_file_sha256": source_task_sha,
                    "kind": "domain_tasks_jsonl",
                    "conditions": list(CONDITIONS),
                }
            )

    heldout_ids_set = set(heldout_task_ids)
    calibration_ids_set = set(calibration_task_ids)
    overlap = sorted(heldout_ids_set & calibration_ids_set)
    if overlap:
        raise RuntimeError(f"dev-cal / held-out overlap: {overlap}")

    scorer_files = {
        rel: {"path": rel, "sha256": sha256_path(root / rel)}
        for rel in SCORER_FILES
    }
    simulator_path = root / "banglatau" / "simulator.py"
    simulator_source = inspect.getsource(build_simulator_prompt)
    prompt_template_sha256 = sha256_text(simulator_source)

    reference_user_spec = {
        "model": REFERENCE_USER_MODEL,
        "provider": "ollama",
        "model_tag": REFERENCE_USER_TAG,
        "model_digest": ollama_model_digest(REFERENCE_USER_MODEL),
        "role": "reference_user_simulator",
        "strategy": "LLMUserSimulator",
        "temperature": 0.0,
        "seed": 0,
        "turn_limit": 30,
        "max_user_message_chars": None,
        "done_token": "###DONE###",
        "prompt_template_source": "banglatau/simulator.py::build_simulator_prompt",
        "prompt_template_sha256": prompt_template_sha256,
        "simulator_sha256": sha256_path(simulator_path),
        "condition_fingerprint_sha256": condition_fingerprint_sha256(),
        "deterministic_seed_policy": (
            "temperature=0.0; seed=0; stable sorted task order; per-trial cache namespace "
            "task_id + trial_index; no shuffling; no synthetic human labels; backend seed "
            "is requested when supported but offline re-scoring never depends on provider determinism"
        ),
        "receives_policy_or_db": False,
        "official_leaderboard_mock_allowed": False,
        "paid_simulator_allowed": False,
    }

    run_spec = {
        "conditions": list(CONDITIONS),
        "trials_per_task": 4,
        "pass_metrics": ["pass@1", "pass^1", "pass^2", "pass^3", "pass^4"],
        "outcome_buckets": ["pass", "task_failure", "fidelity_failure", "infra_error"],
        "infra_error_policy": (
            "infra_error is separate from task_failure/fidelity_failure; void trials are "
            "reported separately and not counted as model failure"
        ),
        "tuned_on_evaluated_models": False,
        "tuned_on_evaluated_models_attestation": (
            "No held-out tasks, scorer rules, reference user prompts, or human labels were "
            "edited to improve any evaluated model score. Error analysis uses dev-cal only."
        ),
        "anti_tuning": {
            "heldout_sealed": True,
            "no_task_edits": True,
            "no_scorer_edits_after_freeze": True,
            "error_analysis_slice": "dev-cal",
            "calibration_overlap": 0,
        },
        "max_steps": 30,
        "agent_temperature": 0.0,
        "domains": list(DOMAINS),
        "task_selection": "all held-out tasks in data/heldout/v6.0.0/domains/<domain>/tasks.jsonl",
        "budget_usd": None,
        "gate_a_required_for_paid_models": True,
        "gate_b_required_for_publishing": True,
    }

    calibration_manifest = {
        "schema": "banglatau.calibration-slice/v1",
        "name": "dev-cal",
        "release_version": RELEASE_VERSION,
        "purpose": "separate diagnostic/calibration slice; never sealed held-out",
        "zero_overlap_with_heldout": not overlap,
        "per_domain_counts": dict(sorted(calibration_counts.items())),
        "total_tasks": len(calibration_task_ids),
        "task_ids": sorted(calibration_task_ids),
        "task_files": calibration_task_files,
        "conditions": list(CONDITIONS),
    }
    write_json(calibration_root / "manifest.json", calibration_manifest)

    heldout_manifest = {
        "schema": "banglatau.heldout-manifest/v1",
        "release_version": RELEASE_VERSION,
        "taskset_version": TASKSET_VERSION,
        "sealed": True,
        "source_taskset_version": "v1.0",
        "source_task_total": sum(source_counts.values()),
        "source_per_domain_counts": dict(sorted(source_counts.items())),
        "domains": list(DOMAINS),
        "conditions": list(CONDITIONS),
        "trials_per_task": 4,
        "heldout_total_tasks": len(heldout_task_ids),
        "heldout_per_domain_counts": dict(sorted(heldout_counts.items())),
        "heldout_task_ids": sorted(heldout_task_ids),
        "heldout_task_files": heldout_task_files,
        "source_task_files": source_task_files,
        "calibration_slice": "dev-cal",
        "calibration_manifest": _rel(root, calibration_root / "manifest.json"),
        "zero_overlap_with_dev_cal": not overlap,
        "overlap_task_ids": overlap,
        "no_task_edits": True,
        "scorer_version": SCORING_VERSION,
        "judges_schema_version": JUDGES_SCHEMA_VERSION,
        "scorer_files": scorer_files,
        "reference_user_spec": reference_user_spec,
        "run_spec": run_spec,
    }
    write_json(heldout_root / "manifest.json", heldout_manifest)

    freeze = {
        "schema": "banglatau.v6-eval-freeze/v1",
        "release_version": RELEASE_VERSION,
        "taskset_version": TASKSET_VERSION,
        "source_taskset_version": "v1.0",
        "banglatau_version": __version__,
        "git_commit": git_sha(root),
        "git_dirty": git_dirty(root),
        "scorer_version": SCORING_VERSION,
        "judges_schema_version": JUDGES_SCHEMA_VERSION,
        "scorer_files": scorer_files,
        "source_task_files": source_task_files,
        "heldout_manifest": _rel(root, heldout_root / "manifest.json"),
        "heldout_manifest_sha256": sha256_path(heldout_root / "manifest.json"),
        "calibration_manifest": _rel(root, calibration_root / "manifest.json"),
        "calibration_manifest_sha256": sha256_path(calibration_root / "manifest.json"),
        "calibration_slice": calibration_manifest,
        "heldout_task_count": len(heldout_task_ids),
        "calibration_task_count": len(calibration_task_ids),
        "zero_overlap": not overlap,
        "reference_user_spec": reference_user_spec,
        "run_spec": run_spec,
    }
    write_json(root / "configs" / "v6_eval_freeze.json", freeze)
    return freeze


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Freeze BanglaTau v6 evaluation artifacts.")
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--dev-cal-per-domain", type=int, default=2)
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    freeze = build_freeze(root, dev_cal_per_domain=args.dev_cal_per_domain)
    print(json.dumps(freeze, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
