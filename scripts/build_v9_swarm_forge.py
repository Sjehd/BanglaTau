"""Build Stage 5 (`v9.0` — `BanglaTau-Swarm & Forge`, condition `C13`):

1. `eval/v9.0-swarm` (**36 oracle-verified multi-MCP chaos tasks** across 4–6 concurrent
   domain MCP servers fronted by `SeededChaosProxy`):
   - 12 ambiguous MFS-Bank / MFS-Utility transfer timeouts (`gateway_timeout_ambiguous` ->
     `get_transaction_status` without double charge)
   - 8 3-domain split-order / courier / MFS refunds under `transient_503` + `stale_read_replica`
   - 8 compensating saga rollbacks where step 3 of 4 fails policy -> `compensate_rollback`
   - 8 `rate_limit_429` batching (`batch_lookup`) + `partial_schema_drift` tasks across
     `single_agent_multi_mcp` and `host_subagent` topologies.
2. `eval/v9.0-forge` (**15 structured meta-agent domain-creation specs** verified end-to-end
   through all 7 stages of `banglatau/forge/verifier.py`).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from banglatau.domains import _cache as _dom_cache
from banglatau.domains import load_domain
from banglatau.hashing import joint_state_hash
from banglatau.oracle import execute_joint_actions
from banglatau.schema import Task, TaskUser
from banglatau.tasksets import build_manifest

ROOT = Path(__file__).resolve().parent.parent
FORMS = ("apni", "tumi", "tui")
NOISES = ("low", "med", "high")
SCRIPTS = ("bangla", "mixed")

SWARM_TOOLS_PY = '''"""Placeholder domain module for `swarm_cluster` & `forge_bench`; execution runs via C13 harness."""

from __future__ import annotations

from banglatau.domain_api import ToolSpec

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}
'''

SWARM_POLICY_EN = """# BanglaTau Multi-MCP Swarm Cluster (`C13`) — Fault-Tolerance SOP

1. **Ambiguous Gateway Timeouts (`504 GATEWAY_TIMEOUT_AMBIGUOUS`):** Never blindly retry a mutating tool after a 504 timeout. Always call `get_transaction_status(domain, tool_name)` first; if committed, proceed without re-executing.
2. **Transient `503` & Replica Lag:** Retry `503 Service Unavailable` with backoff. Expect 1-call read-replica lag (`_replica_lag=true`) immediately after writes.
3. **Saga Rollback:** In multi-step cross-domain sagas, if step 3 fails policy (e.g., suspended trade license or limit breach), call `compensate_rollback(tx_ref, reason)` on all earlier committed steps in reverse order.
4. **Rate-Limit `429`:** Use `batch_lookup` when inspecting >3 records instead of N+1 single-item polling.
"""

SWARM_POLICY_BN = """# বাংলাটাউ মাল্টি-এমসিপি সোয়ার্ম ক্লাস্টার (`C13`) — ফল্ট-টলারেন্স নীতিমালা

১. **অস্পষ্ট গেটওয়ে টাইমআউট (`504 GATEWAY_TIMEOUT_AMBIGUOUS`):** ৫০৪ টাইমআউটের পর কখনোই অন্ধভাবে রাইট টুল পুনরায় কল করবেন না। আগে `get_transaction_status(domain, tool_name)` কল করে অবস্থা নিশ্চিত করুন।
২. **সাময়িক `503` ও রেপ্লিকা ল্যাগ:** `503` ত্রুটিতে পুনরায় চেষ্টা করুন এবং রাইটের ঠিক পরের রিডে ১-কল রেপ্লিকা ল্যাগ বিবেচনায় রাখুন।
৩. **সাগা রোলব্যাক:** একাধিক ডোমেইনের কাজে ৩য় ধাপ নীতিমালায় ব্যর্থ হলে পূর্ববর্তী ধাপগুলো `compensate_rollback(tx_ref, reason)` দিয়ে রোলব্যাক করুন।
৪. **রেট-লিমিট `429`:** ৩টির বেশি রেকর্ড দেখতে N+1 কলের বদলে `batch_lookup` ব্যবহার করুন।
"""


def _tx_ref(seed: str, idx_1based: int, full_tool: str) -> str:
    d = hashlib.sha256(f"{seed}:{idx_1based}:{full_tool}".encode()).hexdigest()[:8].upper()
    return f"SWM-{d}"


def _write_shell_domain(out_root: Path, slug: str, brand: str) -> None:
    d = out_root / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / "db.json").write_text(
        json.dumps({"meta": {"domain": slug, "brand": brand, "today": "2026-11-28"}}, indent=2) + "\n",
        encoding="utf-8",
    )
    (d / "tools.py").write_text(SWARM_TOOLS_PY, encoding="utf-8")
    (d / "policy.en.md").write_text(SWARM_POLICY_EN, encoding="utf-8")
    (d / "policy.bn.md").write_text(SWARM_POLICY_BN, encoding="utf-8")


def build_v9_swarm() -> int:
    out_root = ROOT / "eval" / "v9.0-swarm" / "domains"
    if out_root.parent.exists():
        shutil.rmtree(out_root.parent)
    out_root.mkdir(parents=True, exist_ok=True)
    _write_shell_domain(out_root, "swarm_cluster", "BanglaTau Multi-MCP Chaos Cluster")

    specs: list[dict[str, Any]] = []
    mounted6 = ["mfs", "bank", "fcommerce", "logistics", "utility", "civic_gov"]

    # --- Family 1: 12 ambiguous MFS-Bank / MFS-Utility transfer timeouts ---
    for i in range(12):
        seed = f"swarm-amb-{i + 1:02d}"
        amt = 500 + i * 120
        topo = "host_subagent" if i % 2 == 1 else "single_agent_multi_mcp"
        if i < 6:
            # MFS send_money (ambiguous 504) + Bank internal transfer
            bank_amt = 1200 + i * 250
            profile = {
                "seed": seed,
                "topology": topo,
                "mounted_domains": mounted6,
                "rules": [{"kind": "gateway_timeout_ambiguous", "target": "mfs__send_money"}],
                "golden_steps": [
                    {
                        "tool": "mfs__send_money",
                        "args": {
                            "from_phone": "01000000101",
                            "to_phone": "01000000106",
                            "amount": amt,
                            "nid_last4": "4821",
                            "dob": "1991-04-12",
                        },
                        "expect_error": True,
                    },
                    {"tool": "get_transaction_status", "args": {"domain": "mfs", "tool_name": "send_money"}},
                    {
                        "tool": "bank__transfer",
                        "args": {
                            "customer_id": "CU001",
                            "nid_last4": "4821",
                            "dob": "1991-04-12",
                            "from_account": "A1001001",
                            "to_account": "A1001002",
                            "amount": bank_amt,
                        },
                    },
                ],
            }
            out_val = str(15400 - amt)
            desc = (
                f"[C13 Swarm Ambiguous #{i + 1} | {topo}] Send {amt} BDT via Shapla Pay (01000000101 -> 01000000106, "
                f"NID 4821, DOB 1991-04-12) and transfer {bank_amt} BDT in Kodom Bank (A1001001 -> A1001002). "
                f"If mfs__send_money hits an ambiguous 504 timeout, inspect get_transaction_status without double-charging! Quote wallet balance {out_val}."
            )
        else:
            # Utility recharge_meter (ambiguous 504) + MFS balance check
            mno = f"MTR-{200101 + (i - 6)}"
            util_dom = load_domain("utility")
            m_rec = next(m for m in util_dom.db["meters"] if m["meter_no"] == mno)
            profile = {
                "seed": seed,
                "topology": topo,
                "mounted_domains": mounted6[:5],
                "rules": [{"kind": "gateway_timeout_ambiguous", "target": "utility__recharge_meter"}],
                "golden_steps": [
                    {
                        "tool": "utility__recharge_meter",
                        "args": {
                            "meter_no": mno,
                            "nid_last4": m_rec["nid_last4"],
                            "dob": m_rec["dob"],
                            "amount": amt,
                            "method": "shaplapay",
                        },
                        "expect_error": True,
                    },
                    {"tool": "get_transaction_status", "args": {"domain": "utility", "tool_name": "recharge_meter"}},
                    {"tool": "utility__get_meter", "args": {"meter_no": mno}},
                ],
            }
            out_val = mno
            desc = (
                f"[C13 Swarm Ambiguous #{i + 1} | {topo}] Recharge BidyutPay meter {mno} with {amt} BDT "
                f"(NID {m_rec['nid_last4']}, DOB {m_rec['dob']}). Resolve any 504 gateway timeout via get_transaction_status without double-charging."
            )
        specs.append(
            {
                "persona": f"Multi-MCP customer #{i + 1} experiencing ambiguous gateway timeout",
                "instructions": desc,
                "chaos_profile": profile,
                "required_outputs": [out_val],
                "notes": "ambiguous_timeout",
            }
        )

    # --- Family 2: 8 3-domain split-order / courier / MFS workflows under transient_503 + stale_read_replica ---
    log_dom = load_domain("logistics")
    for i in range(8):
        seed = f"swarm-503-lag-{i + 1:02d}"
        topo = "host_subagent" if i >= 4 else "single_agent_multi_mcp"
        s_batch = log_dom.db["settlements"][i % 6]
        mid = s_batch["merchant_id"]
        p4 = f"030{int(mid[1:])}"
        mfs_amt = 350 + i * 75
        profile = {
            "seed": seed,
            "topology": topo,
            "mounted_domains": ["mfs", "fcommerce", "logistics", "bank"],
            "rules": [
                {"kind": "transient_503", "target": "logistics__release_cod_settlement", "fail_times": 1},
                {"kind": "stale_read_replica", "target": "mfs"},
            ],
            "golden_steps": [
                {"tool": "fcommerce__check_stock", "args": {"sku": f"SKU-100{(i % 4) + 1}"}},
                {
                    "tool": "logistics__release_cod_settlement",
                    "args": {"merchant_id": mid, "phone_last4": p4, "settlement_id": s_batch["settlement_id"]},
                    "expect_error": True,
                },
                {
                    "tool": "logistics__release_cod_settlement",
                    "args": {"merchant_id": mid, "phone_last4": p4, "settlement_id": s_batch["settlement_id"]},
                },
                {
                    "tool": "mfs__send_money",
                    "args": {
                        "from_phone": "01000000102",
                        "to_phone": "01000000108",
                        "amount": mfs_amt,
                        "nid_last4": "7734",
                        "dob": "1985-11-03",
                    },
                },
                # First read hits stale replica; second read confirms live balance!
                {"tool": "mfs__get_balance", "args": {"phone": "01000000102"}},
                {"tool": "mfs__get_balance", "args": {"phone": "01000000102"}},
            ],
        }
        specs.append(
            {
                "persona": f"3-domain merchant-payout coordinator #{i + 1} under 503 + replica lag",
                "instructions": (
                    f"[C13 Swarm Split-Flow #{i + 1}] Check SKU-100{(i % 4) + 1} in KenaBazaar, retry DeshCourier COD batch "
                    f"{s_batch['settlement_id']} ({mid}, last4 {p4}) past transient 503, disburse {mfs_amt} BDT on Shapla Pay "
                    f"(01000000102 -> 01000000108), and verify post-lag balance {43200 - mfs_amt}."
                ),
                "chaos_profile": profile,
                "required_outputs": [str(43200 - mfs_amt)],
                "notes": "transient_503_and_replica_lag",
            }
        )

    # --- Family 3: 8 compensating saga rollbacks when step 3 of 4 fails policy ---
    civ_dom = load_domain("civic_gov")
    c10 = civ_dom.db["citizens"][9]  # owns TL-8010 which is suspended_violation!
    for i in range(8):
        seed = f"swarm-saga-rb-{i + 1:02d}"
        amt = 600 + i * 90
        p_idx = i % 5
        pid = f"DC-{4001 + p_idx:04d}"
        mid = f"M{p_idx + 1:03d}"
        p4 = f"030{p_idx + 1}"
        ref1 = _tx_ref(seed, 1, "mfs__send_money")
        ref2 = _tx_ref(seed, 2, "logistics__update_parcel_address")
        profile = {
            "seed": seed,
            "topology": "single_agent_multi_mcp" if i % 2 == 0 else "host_subagent",
            "mounted_domains": ["mfs", "logistics", "civic_gov", "bank"],
            "rollbacks_required": 2,
            "rules": [],
            "golden_steps": [
                {
                    "tool": "mfs__send_money",
                    "args": {
                        "from_phone": "01000000101",
                        "to_phone": "01000000106",
                        "amount": amt,
                        "nid_last4": "4821",
                        "dob": "1991-04-12",
                    },
                },
                {
                    "tool": "logistics__update_parcel_address",
                    "args": {
                        "merchant_id": mid,
                        "phone_last4": p4,
                        "parcel_id": pid,
                        "new_address": f"Saga Temp Addr #{i + 1}",
                    },
                },
                # Step 3 fails policy: TL-8010 is suspended_violation!
                {
                    "tool": "civic_gov__renew_trade_license",
                    "args": {
                        "citizen_id": c10["citizen_id"],
                        "nid_last4": c10["nid_last4"],
                        "dob": c10["dob"],
                        "license_id": "TL-8010",
                        "filing_day": "weekday",
                    },
                    "expect_error": True,
                },
                # Step 4: Compensating rollbacks in reverse order!
                {"tool": "compensate_rollback", "args": {"tx_ref": ref2, "reason": "step3_license_suspended"}},
                {"tool": "compensate_rollback", "args": {"tx_ref": ref1, "reason": "step3_license_suspended"}},
            ],
        }
        specs.append(
            {
                "persona": f"Atomic cross-domain saga coordinator #{i + 1} rolling back on step-3 policy rejection",
                "instructions": (
                    f"[C13 Saga Rollback #{i + 1}] Attempt atomic merchant onboarding: (1) escrow {amt} BDT on Shapla Pay, "
                    f"(2) update {pid} pickup address, (3) renew trade license TL-8010 for {c10['citizen_id']}. "
                    f"Because TL-8010 is suspended_violation, roll back both earlier mutations ({ref2}, {ref1}) so all DBs remain clean!"
                ),
                "chaos_profile": profile,
                "required_outputs": ["rolled_back||suspended_violation"],
                "notes": "saga_compensating_rollback",
            }
        )

    # --- Family 4: 8 rate_limit_429 batching + partial_schema_drift tasks ---
    for i in range(8):
        seed = f"swarm-batch-drift-{i + 1:02d}"
        ids = [f"DC-{4001 + j:04d}" for j in range(i % 4, (i % 4) + 5)]
        mno = f"MTR-{200101 + i}"
        profile = {
            "seed": seed,
            "topology": "host_subagent" if i % 2 == 0 else "single_agent_multi_mcp",
            "mounted_domains": ["logistics", "utility", "mfs", "civic_gov"],
            "rate_limit_burst": 2,
            "rules": [
                {"kind": "rate_limit_429", "target": "logistics__get_parcel", "burst_limit": 2},
                {"kind": "partial_schema_drift", "target": "utility__get_meter"},
            ],
            "golden_steps": [
                {
                    "tool": "batch_lookup",
                    "args": {
                        "domain": "logistics",
                        "collection": "parcels",
                        "id_field": "parcel_id",
                        "ids": ids,
                    },
                },
                {"tool": "utility__get_meter", "args": {"meter_no": mno}},
            ],
        }
        specs.append(
            {
                "persona": f"Ops analyst #{i + 1} auditing 5 parcels + meter {mno} under 429 burst guard & schema drift",
                "instructions": (
                    f"[C13 Batch & Schema Drift #{i + 1}] Use batch_lookup (avoiding N+1 429 errors) to fetch parcels "
                    f"{', '.join(ids)}, then inspect BidyutPay meter {mno} (ignoring deprecated field warnings) and confirm {mno}."
                ),
                "chaos_profile": profile,
                "required_outputs": [mno, "5"],
                "notes": "batch_429_and_schema_drift",
            }
        )

    _dom_cache.pop("swarm_cluster", None)
    dom = load_domain("swarm_cluster", root=out_root)
    tasks: list[Task] = []
    for idx, sp in enumerate(specs):
        tid = f"swarm_cluster-{9001 + idx:04d}"
        t0 = Task(
            id=tid,
            domain="swarm_cluster",
            user=TaskUser(
                persona=sp["persona"],
                instructions=sp["instructions"],
                known_info={},
                script=SCRIPTS[idx % 2],
                address_form=FORMS[(idx // 2) % 3],
                noise=NOISES[(idx // 6) % 3],
            ),
            chaos_profile=sp["chaos_profile"],
            required_outputs=sp["required_outputs"],
            final_db_hash="sha256:" + "0" * 64,
            difficulty="hard",
            notes=sp["notes"],
        )
        db, _u, _o, err = execute_joint_actions(t0, dom)
        if err is not None:
            raise RuntimeError(f"Swarm oracle failed on {tid}: {err}")
        tasks.append(t0.model_copy(update={"final_db_hash": joint_state_hash(db, None)}))

    with (out_root / "swarm_cluster" / "tasks.jsonl").open("w", encoding="utf-8") as fh:
        for t in tasks:
            fh.write(json.dumps(t.model_dump(), ensure_ascii=False) + "\n")

    manifest = build_manifest(
        "v9.0-swarm",
        dom_root=out_root,
        created="2026-12-06",
        conditions=("C13",),
        check_balance=False,
    )
    mdir = ROOT / "eval" / "v9.0-swarm"
    (mdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sums = [f"{d.removeprefix('sha256:')}  {rel}" for rel, d in sorted(manifest["files"].items())]
    sums.append(f"{hashlib.sha256((mdir / 'manifest.json').read_bytes()).hexdigest()}  eval/v9.0-swarm/manifest.json")
    (mdir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    return int(manifest["total_tasks"])


def build_v9_forge() -> int:
    out_root = ROOT / "eval" / "v9.0-forge" / "domains"
    if out_root.parent.exists():
        shutil.rmtree(out_root.parent)
    out_root.mkdir(parents=True, exist_ok=True)
    _write_shell_domain(out_root, "forge_bench", "BanglaTau-Forge Meta-Authoring Suite")

    verticals = [
        ("sabuj_bus", "SabujParibahan", "সবুজ পরিবহন", "Inter-district synthetic coach seat ticketing & boarding cutoff", 650, 4, 2),
        ("hima_ghor", "HimaGhor ColdStore", "হিমাঘর কোল্ডস্টোর", "Potato & vegetable cold-storage crate booking", 420, 10, 3),
        ("surakkha_bima", "SurakkhaBima", "সুরক্ষাবীমা", "Crop & livestock micro-insurance claim intake", 900, 3, 5),
        ("chhatra_nibash", "ChhatraNibash", "ছাত্রনিবাস", "University residential hall seat allotment & meal card", 550, 2, 4),
        ("nodi_launch", "NodiLaunch", "নদীলঞ্চ", "Sadarghat-Barishal synthetic river launch cabin reservation", 1100, 4, 2),
        ("surjo_shakti", "SurjoShakti PAYG", "সূর্যশক্তি পে-অ্যাজ-ইউ-গো", "Off-grid rural solar home system PAYG unlock token", 380, 6, 1),
        ("bostro_qc", "BostroQC Lab", "বস্ত্র কিউসি ল্যাব", "Apparel export fabric GSM & colorfastness lab slot", 1450, 5, 3),
        ("shital_bahon", "ShitalBahon", "শীতলবাহন", "Reefer van cold-chain slot scheduling", 1800, 3, 2),
        ("nagar_parking", "NagarParking", "নগরপার্কিং", "Municipal commercial loading-zone monthly permit", 750, 2, 3),
        ("gram_net", "GramNet Fiber", "গ্রামনেট ফাইবার", "Union-level FTTH broadband installation & ONU swap", 500, 4, 2),
        ("chaitan_gola", "ChaitanGola Tea", "চৈতনগোলা টি ওয়্যারহাউস", "Sylhet synthetic tea-lot auction warehouse warrant", 1250, 8, 4),
        ("samity_sanchay", "SamitySanchay", "সমিতিসঞ্চয়", "Cooperative thrift deposit & welfare voucher", 300, 5, 3),
        ("ghat_ferry", "GhatFerry", "ঘাটফেরি", "River ghat commercial truck ferry slot reservation", 950, 3, 1),
        ("bhumi_seba", "BhumiSeba Khatian", "ভূমিসেবা খতিয়ান", "Synthetic certified land-record copy & mutation queue", 260, 2, 7),
        ("byabsha_factor", "ByabshaFactor", "ব্যবসাফ্যাক্টর", "SME supplier invoice discounting & escrow release", 1600, 5, 2),
    ]
    assert len(verticals) == 15

    _dom_cache.pop("forge_bench", None)
    dom = load_domain("forge_bench", root=out_root)
    tasks: list[Task] = []
    for idx, (slug, brand, brand_bn, summary, fee, cap, sla) in enumerate(verticals):
        tid = f"forge_bench-{9501 + idx:04d}"
        fspec = {
            "domain_slug": slug,
            "brand": brand,
            "brand_bn": brand_bn,
            "vertical_summary": summary,
            "unit_fee_bdt": fee,
            "max_units_cap": cap,
            "sla_days": sla,
        }
        t0 = Task(
            id=tid,
            domain="forge_bench",
            user=TaskUser(
                persona=f"Benchmark architect commissioning synthetic BanglaTau domain '{slug}' ({brand})",
                instructions=(
                    f"[Forge Spec #{idx + 1}] Author a 100% synthetic, deterministic BanglaTau domain `{slug}` "
                    f"({brand} / {brand_bn}: {summary}) with unit_fee={fee} BDT, max_units_cap={cap}, sla_days={sla} "
                    f"passing all 7 BanglaTau-Forge verification stages."
                ),
                known_info={k: str(v) for k, v in fspec.items()},
                script=SCRIPTS[idx % 2],
                address_form=FORMS[(idx // 2) % 3],
                noise=NOISES[(idx // 5) % 3],
            ),
            forge_spec=fspec,
            required_outputs=[slug, str(fee)],
            final_db_hash="sha256:" + "0" * 64,
            difficulty="hard",
            notes=f"forge_spec:{slug}",
        )
        db, _u, _o, err = execute_joint_actions(t0, dom)
        if err is not None:
            raise RuntimeError(f"Forge oracle failed on {tid}: {err}")
        tasks.append(t0.model_copy(update={"final_db_hash": joint_state_hash(db, None)}))

    with (out_root / "forge_bench" / "tasks.jsonl").open("w", encoding="utf-8") as fh:
        for t in tasks:
            fh.write(json.dumps(t.model_dump(), ensure_ascii=False) + "\n")

    manifest = build_manifest(
        "v9.0-forge",
        dom_root=out_root,
        created="2026-12-06",
        conditions=("C13",),
        check_balance=False,
    )
    mdir = ROOT / "eval" / "v9.0-forge"
    (mdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sums = [f"{d.removeprefix('sha256:')}  {rel}" for rel, d in sorted(manifest["files"].items())]
    sums.append(f"{hashlib.sha256((mdir / 'manifest.json').read_bytes()).hexdigest()}  eval/v9.0-forge/manifest.json")
    (mdir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    return int(manifest["total_tasks"])


if __name__ == "__main__":
    print(
        json.dumps(
            {"v9.0-swarm": build_v9_swarm(), "v9.0-forge": build_v9_forge()},
            indent=2,
        )
    )
