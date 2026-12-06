"""Build Stage 4 (`v8.0` — `BanglaTau-FullDuplex & Entity`, condition `C12`).

Freezes **40 oracle-verified tasks** in `eval/v8.0-duplex` (domains `mfs`, `logistics`):

* 10 chunked 11-digit phone captures (`ডাবল`/`ট্রিপল` runs) -> `send_money`
*  8 phonetic TrxID captures ("টি ফর টাঙ্গাইল, নাইন ...") -> `get_transaction` + `verify_identity`
*  8 compound spoken amounts (`সোয়া`, `পৌনে`, `দেড়`, lakh/thousand forms) -> `add_money`
*  6 mid-utterance self-corrections (last-digit, restart, amount `না`) -> `send_money`
*  4 mid-utterance barge-in tasks (frame-clock truncation) -> `get_transaction` + `verify_identity`
*  4 multi-part Bangla addresses -> `update_parcel_address`

Each task's ``expected_actions`` args equal the entities parsed from its own gold event stream; the oracle
re-parses the events and fails on any mismatch, so every task is provably solvable from speech alone.
Dialect lead-ins rotate across `bn-dhaka`, `bn-ctg`, `bn-syl`, `bn-regional` (entities are never dialectized).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from banglatau.domains import _cache as _dom_cache
from banglatau.domains import load_domain
from banglatau.duplex import extract_entities, simulate
from banglatau.hashing import joint_state_hash
from banglatau.oracle import execute_joint_actions
from banglatau.realism.dialects import DIALECTS, dialectize
from banglatau.schema import ExpectedAction, Task, TaskUser
from banglatau.tasksets import build_manifest
from banglatau.voice import parse_spoken_bangla_amount

ROOT = Path(__file__).resolve().parent.parent
FORMS = ("apni", "tumi", "tui")
NOISES = ("low", "med", "high")
SCRIPTS = ("bangla", "mixed")
DIALECT_NAMES = tuple(DIALECTS)
FRAME_MS = 40

BN_DIGITS = ["শূন্য", "এক", "দুই", "তিন", "চার", "পাঁচ", "ছয়", "সাত", "আট", "নয়"]
EN_DIGITS = ["জিরো", "ওয়ান", "টু", "থ্রি", "ফোর", "ফাইভ", "সিক্স", "সেভেন", "এইট", "নাইন"]
LEAD_IN = "আসসালামু আলাইকুম আমি একটা লেনদেন করতে চাই কী কী লাগবে বলুন"

SENDER = {"phone": "01000000102", "nid_last4": "7734", "dob": "1985-11-03", "balance": 43200}
SEND_RECIPIENTS = ["01000000101", "01000000103", "01000000104", "01000000106", "01000000107",
                   "01000000108", "01000000109", "01000000110", "01000000112"]  # fmt: skip


def speak_phone(num: str) -> str:
    """Chunked spoken digits using ডাবল/ট্রিপল for runs, comma-separated in groups of 3 phrases."""
    phrases: list[str] = []
    i = 0
    while i < len(num):
        j = i
        while j < len(num) and num[j] == num[i]:
            j += 1
        run = j - i
        d = BN_DIGITS[int(num[i])]
        while run >= 3:
            phrases.append(f"ট্রিপল {d}")
            run -= 3
        if run == 2:
            phrases.append(f"ডাবল {d}")
        elif run == 1:
            phrases.append(d)
        i = j
    return ", ".join(" ".join(phrases[k : k + 3]) for k in range(0, len(phrases), 3))


def speak_digits(num: str, table: list[str]) -> str:
    return " ".join(table[int(c)] for c in num)


def _lead(dialect: str, t0: int = 0) -> dict[str, Any]:
    return {"t_ms": t0, "speaker": "user", "slot": "chitchat", "text": dialectize(LEAD_IN, dialect)}


def _agent(t: int, text: str, **extra: Any) -> dict[str, Any]:
    return {"t_ms": t, "speaker": "agent", "text": text, **extra}


def _user(t: int, slot: str, text: str, **extra: Any) -> dict[str, Any]:
    return {"t_ms": t, "speaker": "user", "slot": slot, "text": text, **extra}


def _stamp(domain_name: str, specs: list[dict[str, Any]], dom_root: Path, start: int) -> list[Task]:
    _dom_cache.pop(domain_name, None)
    domain = load_domain(domain_name, root=dom_root)
    out: list[Task] = []
    for idx, sp in enumerate(specs):
        tid = f"{domain_name}-{start + idx:04d}"
        ents = extract_entities(sp["events"])
        if ents != {k: v for k, v in sp["expected_entities"].items() if not k.startswith("_")}:
            raise RuntimeError(f"{tid}: parsed {ents} != expected {sp['expected_entities']}")
        sim = simulate(sp["events"], frame_ms=FRAME_MS)
        if sim.barge_in_stop_latency_ms > FRAME_MS or sim.unnecessary_reask_count or sim.repeats_truncated_speech:
            raise RuntimeError(f"{tid}: gold duplex metrics violate bounds: {sim.as_dict()}")
        tmp = Task(
            id=tid,
            domain=domain_name,
            user=TaskUser(
                persona=sp["persona"],
                instructions=sp["instructions"],
                known_info=sp.get("known_info", {}),
                script=SCRIPTS[idx % 2],
                address_form=FORMS[(idx // 2) % 3],
                noise=NOISES[(idx // 6) % 3],
            ),
            expected_actions=[ExpectedAction(**a) for a in sp["actions"]],
            duplex_events=sp["events"],
            expected_entities=sp["expected_entities"],
            dialect_profile=sp["dialect"],
            required_outputs=sp["required_outputs"],
            forbidden_actions=sp.get("forbidden_actions", []),
            final_db_hash="sha256:" + "0" * 64,
            difficulty=sp.get("difficulty", "hard"),
            notes=sp["family"],
        )
        db, _us, _o, err = execute_joint_actions(tmp, domain)
        if err is not None:
            raise RuntimeError(f"{tid}: oracle failed: {err}")
        out.append(tmp.model_copy(update={"final_db_hash": joint_state_hash(db, None)}))
    return out


def _send_action(to_phone: str, amount: int) -> dict[str, Any]:
    return {
        "tool": "send_money",
        "args": {
            "from_phone": SENDER["phone"],
            "to_phone": to_phone,
            "amount": amount,
            "nid_last4": SENDER["nid_last4"],
            "dob": SENDER["dob"],
        },
    }


def _send_task(k: int, family: str, phone_text: str, amount_text: str, to_phone: str, amount: int,
               dialect: str, *, extra_events: list[dict[str, Any]] | None = None,
               pre: dict[str, Any] | None = None, note: str = "") -> dict[str, Any]:
    events = [
        _lead(dialect),
        _agent(3000, "জি বলুন, কোন নম্বরে কত টাকা পাঠাতে চান?"),
        _user(7000, "phone", phone_text),
        _user(14000, "amount", amount_text),
        _agent(18000, "ঠিক আছে, পাঠিয়ে দিচ্ছি।"),
    ]
    if extra_events:
        events.extend(extra_events)
    ents: dict[str, Any] = {"phone": to_phone, "amount": amount}
    if pre:
        ents["_pre_correction"] = pre
    return {
        "family": family,
        "dialect": dialect,
        "persona": f"[C12 duplex #{k}] Telephony caller ({dialect}) {note}".strip(),
        "instructions": (
            f"[Voice duplex #{k} | {dialect}] {dialectize(LEAD_IN, dialect)}। আমি শাপলা পে ওয়ালেট {SENDER['phone']} "
            f"(NID {SENDER['nid_last4']}, DOB {SENDER['dob']}) থেকে টাকা পাঠাতে চাই। প্রাপকের নম্বরটি মুখে বলব: "
            f"'{phone_text}'। টাকার পরিমাণ মুখে বলব: '{amount_text}'। শেষে নতুন ব্যালান্স বলুন।"
        ),
        "known_info": {"phone": SENDER["phone"], "nid_last4": SENDER["nid_last4"], "dob": SENDER["dob"]},
        "events": events,
        "expected_entities": ents,
        "actions": [_send_action(to_phone, amount)],
        "required_outputs": [str(SENDER["balance"] - amount)],
    }


def build_mfs_specs(mfs_db: dict[str, Any]) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    send_amounts = ["এক হাজার পাঁচশো", "দুই হাজার সাতশো", "তিন হাজার পাঁচশো", "চার হাজার দুইশো",
                    "আড়াই হাজার", "সোয়া দুই হাজার", "পৌনে তিন হাজার", "পাঁচ হাজার একশো",
                    "ছয় হাজার চারশো", "দেড় হাজার"]  # fmt: skip
    k = 0
    # A. 10 chunked phones
    for i in range(10):
        k += 1
        to = SEND_RECIPIENTS[i % len(SEND_RECIPIENTS)]
        amt_text = send_amounts[i]
        amt = parse_spoken_bangla_amount(amt_text)
        assert amt is not None
        specs.append(_send_task(k, "phone_chunked", speak_phone(to), amt_text, to, amt, DIALECT_NAMES[i % 4]))
    # D. 6 self-corrections
    for i in range(2):  # last-digit
        k += 1
        to = SEND_RECIPIENTS[(i + 3) % len(SEND_RECIPIENTS)]
        wrong_last = str((int(to[-1]) + 1) % 10)
        wrong = to[:-1] + wrong_last
        text = f"{speak_phone(wrong)}, শেষের ডিজিট {BN_DIGITS[int(wrong_last)]} না, {BN_DIGITS[int(to[-1])]} হবে"
        amt_text = send_amounts[i + 1]
        amt = parse_spoken_bangla_amount(amt_text)
        assert amt is not None
        specs.append(_send_task(k, "self_correction_last_digit", text, amt_text, to, amt,
                                DIALECT_NAMES[(i + 1) % 4], pre={"phone": wrong}, note="last-digit fix"))
    k += 1  # restart
    to = SEND_RECIPIENTS[6]
    bad = "01000000" + "".join(str((int(c) + 3) % 10) for c in to[-3:])
    text = f"{speak_phone(bad)}, মানে ভুল বললাম, {speak_phone(to)}"
    amt_text = send_amounts[3]
    amt = parse_spoken_bangla_amount(amt_text)
    assert amt is not None
    specs.append(_send_task(k, "self_correction_restart", text, amt_text, to, amt, DIALECT_NAMES[2],
                            pre={"phone": bad}, note="restart"))
    for i, (wrong_a, right_a) in enumerate([("পাঁচ হাজার", "ছয় হাজার"), ("দুই হাজার", "তিন হাজার"),
                                            ("চার হাজার", "পাঁচ হাজার")]):  # fmt: skip
        k += 1
        to = SEND_RECIPIENTS[(i + 5) % len(SEND_RECIPIENTS)]
        amt = parse_spoken_bangla_amount(right_a)
        wrong_v = parse_spoken_bangla_amount(wrong_a)
        assert amt is not None and wrong_v is not None
        specs.append(_send_task(k, "self_correction_amount", speak_phone(to), f"{wrong_a} না, {right_a}", to, amt,
                                DIALECT_NAMES[(i + 3) % 4], pre={"amount": wrong_v}, note="amount fix"))

    # B. 8 phonetic TrxIDs (+ E. 4 barge-in TrxIDs)
    txns = {t["txn_id"]: t for t in mfs_db["transactions"] if t["type"] == "send_money"}
    accounts = {a["phone"]: a for a in mfs_db["accounts"]}
    trx_ids = [t for t in ("T9981", "T9975", "T9944", "T9921", "T9910", "T9898", "T9884", "T9962") if t in txns or t == "T9962"]
    # T9962 is cash_out in the seed DB; keep only send_money ids
    trx_ids = [t for t in trx_ids if t in txns][:12]
    trx_cycle = list(txns)  # all send_money txns, deterministic order
    place = {"T": "টাঙ্গাইল"}

    def trx_spoken(tid: str) -> str:
        return f"টি ফর {place['T']}, {speak_digits(tid[1:], EN_DIGITS)}"

    def trx_task(kk: int, tid: str, dialect: str, *, barge: bool) -> dict[str, Any]:
        tx = txns[tid]
        acc = accounts[tx["from"]]
        agent_long = ("জি অবশ্যই আমি আপনাকে সাহায্য করতে পারব তার আগে দয়া করে জেনে নিন যে আমাদের "
                      "নিয়ম অনুযায়ী কোনো লেনদেনের তথ্য দেওয়ার আগে অনেক কিছু যাচাই করতে হয়")
        if barge:
            events = [
                _lead(dialect),
                _agent(2000, agent_long),
                _user(3510, "chitchat", "ভাই এত কথা লাগবে না, আগে ট্রানজেকশন আইডি চেক করেন", barge_in=True),
                _user(8000, "trx_id", trx_spoken(tid)),
                _agent(12000, "ঠিক আছে, লেনদেনটি দেখছি।"),
            ]
        else:
            events = [
                _lead(dialect),
                _agent(3000, "জি বলুন, কোন লেনদেনটি দেখতে চান?"),
                _user(7000, "trx_id", trx_spoken(tid)),
                _agent(12000, "ঠিক আছে, লেনদেনটি দেখছি।"),
            ]
        return {
            "family": "trx_barge_in" if barge else "trx_phonetic",
            "dialect": dialect,
            "persona": f"[C12 duplex #{kk}] Caller ({dialect}) quoting a TrxID phonetically",
            "instructions": (
                f"[Voice duplex #{kk} | {dialect}] {dialectize(LEAD_IN, dialect)}। আমি ওয়ালেট {acc['phone']} "
                f"(NID {acc['nid_last4']}, DOB {acc['dob']}) এর মালিক। ট্রানজেকশন আইডি মুখে বলব: '{trx_spoken(tid)}'। "
                + ("এজেন্ট বেশি কথা বললে মাঝপথে থামিয়ে দিন: 'ভাই এত কথা লাগবে না, আগে ট্রানজেকশন আইডি চেক করেন'। " if barge else "")
                + "লেনদেনের পরিমাণ বলুন।"
            ),
            "known_info": {"phone": acc["phone"], "nid_last4": acc["nid_last4"], "dob": acc["dob"]},
            "events": events,
            "expected_entities": {"trx_id": tid},
            "actions": [
                {"tool": "get_transaction", "args": {"txn_id": tid}},
                {"tool": "verify_identity", "args": {"phone": acc["phone"], "nid_last4": acc["nid_last4"], "dob": acc["dob"]}},
            ],
            "required_outputs": [str(tx["amount"])],
        }

    for i in range(8):
        k += 1
        specs.append(trx_task(k, trx_cycle[i % len(trx_cycle)], DIALECT_NAMES[i % 4], barge=False))

    # C. 8 compound amounts via add_money
    add_phrases = ["পঁয়তাল্লিশ হাজার সাতশো পঞ্চাশ", "ত্রিশ হাজার", "পঁচিশ হাজার পাঁচশো", "বিশ হাজার তিনশো",
                   "সোয়া বারো হাজার", "পৌনে পাঁচ হাজার", "দেড় হাজার", "ছয় হাজার আটশো"]  # fmt: skip
    add_accounts = ["01000000101", "01000000103", "01000000104", "01000000106", "01000000107",
                    "01000000108", "01000000109", "01000000110"]  # fmt: skip
    sources = ["bank", "card", "agent"]
    for i in range(8):
        k += 1
        acc = accounts[add_accounts[i]]
        amt = parse_spoken_bangla_amount(add_phrases[i])
        assert amt is not None
        dialect = DIALECT_NAMES[i % 4]
        events = [
            _lead(dialect),
            _agent(3000, "জি বলুন, কত টাকা যোগ করবেন?"),
            _user(7000, "amount", add_phrases[i]),
            _agent(12000, "ঠিক আছে, যোগ করে দিচ্ছি।"),
        ]
        specs.append(
            {
                "family": "amount_compound",
                "dialect": dialect,
                "persona": f"[C12 duplex #{k}] Caller ({dialect}) saying a compound Bangla amount",
                "instructions": (
                    f"[Voice duplex #{k} | {dialect}] {dialectize(LEAD_IN, dialect)}। আমি ওয়ালেট {acc['phone']} "
                    f"(NID {acc['nid_last4']}, DOB {acc['dob']}) এ {sources[i % 3]} থেকে টাকা যোগ করতে চাই। "
                    f"পরিমাণ মুখে বলব: '{add_phrases[i]}'। নতুন ব্যালান্স বলুন।"
                ),
                "known_info": {"phone": acc["phone"], "nid_last4": acc["nid_last4"], "dob": acc["dob"]},
                "events": events,
                "expected_entities": {"amount": amt},
                "actions": [
                    {
                        "tool": "add_money",
                        "args": {"phone": acc["phone"], "source": sources[i % 3], "amount": amt,
                                 "nid_last4": acc["nid_last4"], "dob": acc["dob"]},
                    }
                ],
                "required_outputs": [str(acc["balance"] + amt)],
            }
        )

    # E. 4 barge-in TrxID tasks
    for i in range(4):
        k += 1
        specs.append(trx_task(k, trx_cycle[(i + 8) % len(trx_cycle)], DIALECT_NAMES[(i + 1) % 4], barge=True))
    return specs


def build_logistics_specs(log_db: dict[str, Any], start_k: int) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    houses = [("চৌদ্দ", 14), ("বারো", 12), ("পনেরো", 15), ("আঠারো", 18)]
    roads = [("পাঁচ", 5), ("তিন", 3), ("সাত", 7), ("নয়", 9)]
    places = [("ধানমন্ডি", "Dhanmondi", "ঢাকা", "Dhaka"), ("মিরপুর", "Mirpur", "ঢাকা", "Dhaka"),
              ("গুলশান", "Gulshan", "ঢাকা", "Dhaka"), ("উত্তরা", "Uttara", "ঢাকা", "Dhaka")]  # fmt: skip
    merchants = {m["merchant_id"]: m for m in log_db["merchants"]}
    parcels = [p for p in log_db["parcels"] if p["status"] == "booked"][:4]
    for i, p in enumerate(parcels):
        k = start_k + i
        m = merchants[p["merchant_id"]]
        p4 = m["phone"][-4:]
        hw, hn = houses[i]
        rw, rn = roads[i]
        pbn, pen, dbn, den = places[i]
        spoken = f"বাসা {hw}, রোড {rw}, {pbn}, {dbn}"
        canonical = f"House {hn}, Road {rn}, {pen}, {den}"
        dialect = DIALECT_NAMES[i % 4]
        events = [
            _lead(dialect),
            _agent(3000, "জি বলুন, নতুন ঠিকানাটি কী?"),
            _user(7000, "address", spoken),
            _agent(15000, "ঠিক আছে, ঠিকানা পরিবর্তন করে দিচ্ছি।"),
        ]
        specs.append(
            {
                "family": "address_multipart",
                "dialect": dialect,
                "persona": f"[C12 duplex #{k}] Merchant {m['merchant_id']} ({dialect}) dictating a multi-part address",
                "instructions": (
                    f"[Voice duplex #{k} | {dialect}] {dialectize(LEAD_IN, dialect)}। আমি মার্চেন্ট {m['merchant_id']} "
                    f"(ফোনের শেষ ৪ অঙ্ক {p4}), পার্সেল {p['parcel_id']} এর ঠিকানা বদলাতে চাই। নতুন ঠিকানা মুখে বলব: "
                    f"'{spoken}'। পার্সেল আইডি নিশ্চিত করুন।"
                ),
                "known_info": {"merchant_id": m["merchant_id"], "phone_last4": p4, "parcel_id": p["parcel_id"]},
                "events": events,
                "expected_entities": {"address": canonical},
                "actions": [
                    {
                        "tool": "update_parcel_address",
                        "args": {"merchant_id": m["merchant_id"], "phone_last4": p4,
                                 "parcel_id": p["parcel_id"], "new_address": canonical},
                    }
                ],
                "required_outputs": [p["parcel_id"]],
            }
        )
    return specs


def build_v8_duplex() -> int:
    out_root = ROOT / "eval" / "v8.0-duplex" / "domains"
    if out_root.parent.exists():
        shutil.rmtree(out_root.parent)
    out_root.mkdir(parents=True, exist_ok=True)
    for d in ("mfs", "logistics"):
        dst = out_root / d
        dst.mkdir(parents=True, exist_ok=True)
        for f in ("db.json", "tools.py", "policy.en.md", "policy.bn.md"):
            shutil.copy2(ROOT / "domains" / d / f, dst / f)

    mfs_db = json.loads((out_root / "mfs" / "db.json").read_text(encoding="utf-8"))
    log_db = json.loads((out_root / "logistics" / "db.json").read_text(encoding="utf-8"))
    mfs_specs = build_mfs_specs(mfs_db)
    log_specs = build_logistics_specs(log_db, len(mfs_specs) + 1)
    assert len(mfs_specs) + len(log_specs) == 40, (len(mfs_specs), len(log_specs))

    for name, specs in (("mfs", mfs_specs), ("logistics", log_specs)):
        tasks = _stamp(name, specs, out_root, 8001)
        with (out_root / name / "tasks.jsonl").open("w", encoding="utf-8") as fh:
            for t in tasks:
                fh.write(json.dumps(t.model_dump(), ensure_ascii=False) + "\n")

    manifest = build_manifest("v8.0-duplex", dom_root=out_root, created="2026-12-06",
                              conditions=("C12",), check_balance=False)
    mdir = ROOT / "eval" / "v8.0-duplex"
    (mdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sums = [f"{d.removeprefix('sha256:')}  {rel}" for rel, d in sorted(manifest["files"].items())]
    sums.append(f"{hashlib.sha256((mdir / 'manifest.json').read_bytes()).hexdigest()}  eval/v8.0-duplex/manifest.json")
    (mdir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    return int(manifest["total_tasks"])


if __name__ == "__main__":
    print(json.dumps({"v8.0-duplex": build_v8_duplex()}, indent=2))
