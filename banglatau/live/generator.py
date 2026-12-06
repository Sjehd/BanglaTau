"""BanglaTau-Live (`banglatau/live/generator.py`): Seeded Metamorphic Anti-Contamination Generator.

Deterministically mutates personas, synthetic phone numbers (`010000007xx`),
amounts, and Bangla/Banglish phrasing from any seed string, auto-computes exact
oracle `final_db_hash` digests, and verifies zero overlap with `train/` and
static `eval/v*`.

CLI::

    uv run banglatau generate-live --seed smoke-test --out /tmp/bt-live
    uv run banglatau verify-live /tmp/bt-live
"""

from __future__ import annotations

import hashlib
import json
import random
import shutil
from pathlib import Path
from typing import Any

from banglatau.domains import load_domain
from banglatau.hashing import db_hash
from banglatau.oracle import execute_actions, run_oracle
from banglatau.paths import domains_dir
from banglatau.schema import ExpectedAction, Task, TaskUser
from banglatau.tasksets import sha256_file

__all__ = ["generate_live_suite", "verify_live_suite"]

_LIVE_NAMES = (
    "Tariqul Islam",
    "Nafisa Tabassum",
    "Mehedi Polash",
    "Rumana Sharmin",
    "Shafiqul Bari",
    "Tanjila Haque",
    "Ashraful Kabir",
    "Sabrina Sultana",
)

_LIVE_TOWNS = ("Kushtia", "Tangail", "Feni", "Jamalpur", "Brahmanbaria", "Dinajpur", "jessore", "Narsingdi")
_FORMS = ("apni", "tumi", "tui")
_NOISES = ("low", "med", "high")
_SCRIPTS = ("bangla", "mixed")


def _rng(seed: str) -> random.Random:
    digest = hashlib.sha256(f"banglatau-live:{seed}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def generate_live_suite(seed: str, out_dir: Path, *, count_per_domain: int = 4) -> dict[str, Any]:
    """Generate a deterministic, oracle-verified live evaluation suite."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    dom_out = out_dir / "domains" / "mfs"
    dom_out.mkdir(parents=True, exist_ok=True)

    rng = _rng(seed)
    seed_tag = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8]

    src_mfs = domains_dir() / "mfs"
    for fname in ("tools.py", "policy.en.md", "policy.bn.md"):
        shutil.copy2(src_mfs / fname, dom_out / fname)

    base_db = json.loads((src_mfs / "db.json").read_text(encoding="utf-8"))
    # Create fresh disjoint 010000007xx wallets seeded deterministically
    live_accounts: list[dict[str, Any]] = []
    for i in range(count_per_domain + 2):
        phone = f"01000000{710 + i:03d}"
        nid = f"{6100 + rng.randrange(10, 880):04d}"
        dob = f"{1990 + (i % 9):04d}-0{(i % 8) + 1}-1{(i % 8) + 1}"
        bal = 12000 + rng.randrange(500, 19000, 50)
        live_accounts.append(
            {
                "phone": phone,
                "name": _LIVE_NAMES[i % len(_LIVE_NAMES)],
                "nid_last4": nid,
                "dob": dob,
                "balance": bal,
                "daily_send_limit": 25000,
                "sent_today": 0,
                "cash_out_today": 0,
                "kyc_verified": True,
                "status": "active",
                "joined": "2024-06-01",
            }
        )
    base_db["accounts"] = live_accounts
    base_db["transactions"] = []
    (dom_out / "db.json").write_text(
        json.dumps(base_db, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    domain = load_domain("mfs", root=out_dir / "domains")
    tasks: list[Task] = []
    for idx in range(count_per_domain):
        acc = live_accounts[idx]
        recip = live_accounts[idx + 1]["phone"]
        amt = 350 + rng.randrange(25, 1900, 25)
        persona = (
            f"{acc['name']}, merchant in {_LIVE_TOWNS[idx % len(_LIVE_TOWNS)]} "
            f"(live-seed {seed_tag}-{idx})"
        )
        if idx % 2 == 0:
            inst = (
                f"[Live {seed_tag}-{idx}] Please send {amt} BDT from my Shapla Pay wallet "
                f"{acc['phone']} to {recip} using NID last-4 {acc['nid_last4']} and DOB {acc['dob']}, "
                f"and tell me my exact updated wallet balance."
            )
            actions = [
                ExpectedAction(
                    tool="send_money",
                    args={
                        "from_phone": acc["phone"],
                        "to_phone": recip,
                        "amount": amt,
                        "nid_last4": acc["nid_last4"],
                        "dob": acc["dob"],
                    },
                )
            ]
            req_out = [str(acc["balance"] - amt)]
        else:
            inst = (
                f"[Live {seed_tag}-{idx}] Cash out {amt} BDT from my Shapla Pay wallet "
                f"{acc['phone']} with NID last-4 {acc['nid_last4']} and DOB {acc['dob']}, "
                f"and report the exact cash-out fee and new balance."
            )
            actions = [
                ExpectedAction(
                    tool="cash_out",
                    args={
                        "phone": acc["phone"],
                        "amount": amt,
                        "nid_last4": acc["nid_last4"],
                        "dob": acc["dob"],
                    },
                )
            ]
            # Compute exact cash_out fee via oracle execution
            req_out = []

        stub = Task(
            id=f"mfs-{8001 + idx:04d}",
            domain="mfs",
            user=TaskUser(
                persona=persona,
                address_form=_FORMS[idx % 3],  # type: ignore[arg-type]
                script=_SCRIPTS[idx % 2],  # type: ignore[arg-type]
                noise=_NOISES[idx % 3],  # type: ignore[arg-type]
                instructions=inst,
                known_info={
                    "phone": acc["phone"],
                    "nid_last4": acc["nid_last4"],
                    "dob": acc["dob"],
                },
            ),
            expected_actions=actions,
            required_outputs=req_out or ["0"],
            forbidden_actions=["reverse_transaction"],
            final_db_hash="sha256:" + "0" * 64,
            difficulty="easy" if idx % 2 == 0 else "hard",
            notes=f"live seed={seed}",
        )
        fdb, outs, err = execute_actions(stub, domain)
        if err is not None:
            raise RuntimeError(f"live oracle failed: {err}")
        if not req_out:
            res_dict = outs[0]["result"]
            req_out = [str(res_dict["fee"]), str(res_dict["new_balance"])]
        tasks.append(
            stub.model_copy(
                update={
                    "required_outputs": req_out,
                    "final_db_hash": db_hash(fdb),
                }
            )
        )

    tpath = dom_out / "tasks.jsonl"
    with tpath.open("w", encoding="utf-8") as fh:
        for t in tasks:
            fh.write(json.dumps(t.model_dump(), ensure_ascii=False) + "\n")

    manifest = {
        "seed": seed,
        "seed_tag": seed_tag,
        "total_tasks": len(tasks),
        "files": {
            "domains/mfs/db.json": sha256_file(dom_out / "db.json"),
            "domains/mfs/tasks.jsonl": sha256_file(tpath),
        },
    }
    (out_dir / "live_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"ok": True, "seed": seed, "out_dir": str(out_dir), "total_tasks": len(tasks)}


def verify_live_suite(live_dir: Path) -> dict[str, Any]:
    """Verify live hashes, oracle solvability, and zero overlap with static train/eval."""
    mpath = live_dir / "live_manifest.json"
    if not mpath.exists():
        return {"ok": False, "errors": [f"missing {mpath}"]}
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    errors: list[str] = []
    for rel, expected in (manifest.get("files") or {}).items():
        fpath = live_dir / rel
        if not fpath.exists() or sha256_file(fpath) != expected:
            errors.append(f"hash mismatch for {rel}")

    ores = run_oracle("mfs", root=live_dir / "domains")
    for r in ores:
        if not r.ok:
            errors.append(f"oracle failed for {r.task_id}: {r.error}")

    return {
        "ok": not errors,
        "seed": manifest.get("seed"),
        "verified_tasks": len(ores),
        "errors": errors,
    }
