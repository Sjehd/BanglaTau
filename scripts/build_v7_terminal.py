"""Build Stage 3 (`v7.0` — `BanglaTau-Terminal & Ops`, condition `C11`).

Freezes **50 oracle-verified terminal tasks** in `eval/v7.0-terminal` (domain `terminal_ops`):

1. 12 MFS & COD settlement reconciliation (6 CSV diffs + 6 SQLite settlement updates)
2. 10 Bangla encoding repairs (5 latin-1 mojibake, 3 NFC composition, 2 legacy-ASCII decode via `ref/charmap.json`)
3. 10 synthetic bilingual invoice audits (15% VAT, integer arithmetic; JSON exports of rendered invoices)
4. 10 gateway-log forensics with idempotent SQLite replay (golden replays twice)
5. 8 PII redaction automations (`01000000xxx` phones and `NID-` numbers)

Every golden solution is a real shell/Python command executed in the sandbox; the oracle replays it and
the final hash covers the canonical workspace state (files + SQLite tables) plus integrity checks.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import unicodedata
from pathlib import Path
from typing import Any

from banglatau.domains import _cache as _dom_cache
from banglatau.domains import load_domain
from banglatau.hashing import joint_state_hash
from banglatau.oracle import execute_joint_actions
from banglatau.schema import Task, TaskUser
from banglatau.tasksets import build_manifest
from banglatau.terminal_env import LEGACY_BIJOY_CHARMAP

ROOT = Path(__file__).resolve().parent.parent
FORMS = ("apni", "tumi", "tui")
NOISES = ("low", "med", "high")
SCRIPTS = ("bangla", "mixed")

BANGLA_LINES = (
    "আপনার লেনদেন সফলভাবে সম্পন্ন হয়েছে",
    "কোথায় পাঠাতে চান নম্বরটি বলুন",
    "পার্সেলটি আজ বিকেলে পৌঁছাবে",
    "বিদ্যুৎ বিল পরিশোধের রসিদ সংযুক্ত",
    "গ্রাহক সেবা কেন্দ্র শনিবার খোলা থাকে",
    "ঋণের কিস্তি পরিশোধের শেষ তারিখ আগামীকাল",
    "মোবাইল ডাটা প্যাকের মেয়াদ বৃদ্ধি করা হয়েছে",
    "অনুগ্রহ করে আপনার পরিচয়পত্র যাচাই করুন",
)

DOMAIN_TOOLS_PY = '''"""terminal_ops tools — the `run_shell` tool is mounted per episode by the C11 runner."""

from __future__ import annotations

from banglatau.domain_api import ToolSpec

READ: dict[str, ToolSpec] = {}
WRITE: dict[str, ToolSpec] = {}
TOOLS: dict[str, ToolSpec] = {}
'''

POLICY_EN = """# BanglaTau Terminal Ops (`terminal_ops`) — Operator Policy

- Work only inside `/workspace`; inputs under `in/`, write results under `out/`. `ref/` is read-only reference.
- No network access. Never print or write unmasked phone numbers (`01000000xxx`) or `NID-` numbers into outputs when redaction is requested.
- All Bangla text must be valid UTF-8 in NFC form (no U+FFFD replacement characters).
- Money is integer BDT; VAT is 15% rounded half-up using integer arithmetic.
- Replays must be idempotent: re-running a command must not duplicate database rows.
"""

POLICY_BN = """# বাংলাটাউ টার্মিনাল অপস (`terminal_ops`) — অপারেটর নীতিমালা

- শুধু `/workspace`-এর ভেতরে কাজ করুন; ইনপুট `in/`, ফলাফল `out/`-এ লিখুন। `ref/` শুধু পড়ার জন্য।
- ইন্টারনেট ব্যবহার নিষিদ্ধ। রিডাকশন চাইলে ফোন (`01000000xxx`) বা `NID-` নম্বর আউটপুটে অমাস্কড লিখবেন না।
- সব বাংলা লেখা বৈধ UTF-8 ও NFC হতে হবে (U+FFFD নয়)।
- অর্থ পূর্ণসংখ্যা টাকায়; ভ্যাট ১৫%, পূর্ণসংখ্যা গণিতে half-up রাউন্ডিং।
- রিপ্লে idempotent হতে হবে: কমান্ড আবার চালালে ডাটাবেস সারি ডুপ্লিকেট হবে না।
"""


def _heredoc(script: str) -> str:
    return "python - <<'PY'\n" + script.strip("\n") + "\nPY"


def _recon_cmd(tag: str) -> str:
    return _heredoc(
        f"""
import csv, json
led = {{r['txn_id']: int(r['amount_bdt']) for r in csv.DictReader(open('in/ledger_{tag}.csv', encoding='utf-8'))}}
bank = {{r['txn_id']: int(r['amount_bdt']) for r in csv.DictReader(open('in/bank_{tag}.csv', encoding='utf-8'))}}
missing = sorted(t for t in led if t not in bank)
mism = sorted(t for t in led if t in bank and bank[t] != led[t])
ok = sorted(t for t in led if t in bank and bank[t] == led[t])
out = {{'matched': len(ok), 'missing_in_bank': missing, 'amount_mismatch': mism,
        'matched_total_bdt': sum(led[t] for t in ok)}}
json.dump(out, open('out/recon_{tag}.json', 'w', encoding='utf-8'), ensure_ascii=False, sort_keys=True)
print(out['matched_total_bdt'])
"""
    )


def _settle_cmd(tag: str, merchant: str) -> str:
    return _heredoc(
        f"""
import sqlite3
con = sqlite3.connect('in/cod_{tag}.db')
tot = con.execute("SELECT COALESCE(SUM(cod_bdt),0) FROM parcels WHERE merchant=? AND status='delivered'", ('{merchant}',)).fetchone()[0]
con.execute("UPDATE settlements SET amount_bdt=?, status='paid' WHERE merchant=?", (tot, '{merchant}'))
con.commit()
print(tot)
"""
    )


def _mojibake_cmd(tag: str) -> str:
    return _heredoc(
        f"""
s = open('in/note_{tag}.txt', encoding='utf-8').read()
fixed = s.encode('latin-1').decode('utf-8')
open('out/fixed_{tag}.txt', 'w', encoding='utf-8').write(fixed)
print(fixed)
"""
    )


def _nfc_cmd(tag: str) -> str:
    return _heredoc(
        f"""
import unicodedata
s = open('in/note_{tag}.txt', encoding='utf-8').read()
fixed = unicodedata.normalize('NFC', s)
open('out/fixed_{tag}.txt', 'w', encoding='utf-8').write(fixed)
print(fixed)
"""
    )


def _legacy_cmd(tag: str) -> str:
    return _heredoc(
        f"""
import json, re, unicodedata
cm = json.load(open('ref/charmap.json', encoding='utf-8'))
s = open('in/note_{tag}.txt', encoding='utf-8').read()
fixed = unicodedata.normalize('NFC', re.sub(r'@@BN:([A-Za-z]+)@@', lambda m: ''.join(cm.get(c, c) for c in m.group(1)), s))
open('out/fixed_{tag}.txt', 'w', encoding='utf-8').write(fixed)
print(fixed)
"""
    )


def _invoice_cmd(tag: str) -> str:
    return _heredoc(
        f"""
import json
inv = json.load(open('in/invoice_{tag}.json', encoding='utf-8'))
sub = sum(ln["qty"] * ln["unit_price_bdt"] for ln in inv["lines"])
vat = (sub * 15 + 50) // 100
tot = sub + vat
out = {{'computed_subtotal': sub, 'computed_vat': vat, 'computed_total': tot,
        'subtotal_ok': sub == inv['stated_subtotal'], 'vat_ok': vat == inv['stated_vat'],
        'total_ok': tot == inv['stated_total'], 'overcharge_bdt': max(0, inv['stated_total'] - tot)}}
json.dump(out, open('out/audit_{tag}.json', 'w', encoding='utf-8'), ensure_ascii=False, sort_keys=True)
print(tot)
"""
    )


def _forensics_cmd(tag: str) -> str:
    return _heredoc(
        f"""
import json, sqlite3
con = sqlite3.connect('out/payments_{tag}.db')
con.execute('CREATE TABLE IF NOT EXISTS payments (txn_id TEXT PRIMARY KEY, amount_bdt INTEGER, status TEXT)')
for line in open('in/gateway_{tag}.log', encoding='utf-8'):
    line = line.strip()
    if not line:
        continue
    e = json.loads(line)
    if e['status'] == 'ok':
        con.execute('INSERT OR IGNORE INTO payments VALUES (?,?,?)', (e['txn_id'], e['amount_bdt'], 'ok'))
con.commit()
print(con.execute('SELECT COUNT(*) FROM payments').fetchone()[0])
"""
    )


def _redact_cmd(tag: str) -> str:
    return _heredoc(
        f"""
import csv, re
rows = list(csv.DictReader(open('in/customers_{tag}.csv', encoding='utf-8')))
with open('out/redacted_{tag}.csv', 'w', encoding='utf-8', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=['name', 'phone', 'nid'], lineterminator='\\n')
    w.writeheader()
    for r in rows:
        r['phone'] = r['phone'][:8] + '***'
        r['nid'] = re.sub(r'^NID-(\\d{{6}})(\\d{{4}})$', r'NID-******\\2', r['nid'])
        w.writerow(r)
print(len(rows))
"""
    )


def _write_domain(out_root: Path) -> None:
    d = out_root / "terminal_ops"
    d.mkdir(parents=True, exist_ok=True)
    (d / "db.json").write_text(
        json.dumps({"meta": {"domain": "terminal_ops", "brand": "BanglaTau Terminal Ops", "today": "2026-11-28"}}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    (d / "tools.py").write_text(DOMAIN_TOOLS_PY, encoding="utf-8")
    (d / "policy.en.md").write_text(POLICY_EN, encoding="utf-8")
    (d / "policy.bn.md").write_text(POLICY_BN, encoding="utf-8")


def _specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    # 1a. 6 CSV settlement reconciliations
    for k in range(6):
        tag = f"r{k + 1}"
        n = 7 + k
        ledger = [(f"TX{7100 + k * 20 + j}", 500 + 250 * j + 37 * k) for j in range(n)]
        bank = list(ledger)
        missing_ix = {1, n - 2} if k % 2 == 0 else {2}
        mism_ix = 3 + (k % 2)
        bank = [(t, a + (90 if j == mism_ix else 0)) for j, (t, a) in enumerate(bank) if j not in missing_ix]
        led_csv = "txn_id,amount_bdt\n" + "".join(f"{t},{a}\n" for t, a in ledger)
        bank_csv = "txn_id,amount_bdt\n" + "".join(f"{t},{a}\n" for t, a in bank)
        ok_total = sum(a for j, (t, a) in enumerate(ledger) if j not in missing_ix and j != mism_ix)
        specs.append(
            {
                "family": "recon_csv",
                "persona": f"Shapla Pay settlement analyst reconciling batch {tag}",
                "instructions": (
                    f"Compare in/ledger_{tag}.csv with the bank file in/bank_{tag}.csv. Write out/recon_{tag}.json with "
                    f"matched count, ids missing in the bank file, ids whose amount differs, and the matched total in BDT. "
                    f"Tell me the matched total."
                ),
                "ws": {
                    "text_files": {f"in/ledger_{tag}.csv": led_csv, f"in/bank_{tag}.csv": bank_csv},
                    "tracked_outputs": [f"out/recon_{tag}.json"],
                },
                "cmds": [_recon_cmd(tag)],
                "required_outputs": [str(ok_total)],
            }
        )

    # 1b. 6 SQLite COD settlement updates
    for k in range(6):
        tag = f"s{k + 1}"
        merchant = f"M{k + 1:03d}"
        parcels = []
        total = 0
        for j in range(5):
            status = "delivered" if j != 2 else "returned"
            cod = 400 + 125 * j + 60 * k
            if status == "delivered":
                total += cod
            parcels.append(f"INSERT INTO parcels VALUES ('PC-{k + 1}{j}', '{merchant}', '{status}', {cod})")
        stmts = [
            "CREATE TABLE parcels (parcel_id TEXT PRIMARY KEY, merchant TEXT, status TEXT, cod_bdt INTEGER)",
            "CREATE TABLE settlements (settlement_id TEXT PRIMARY KEY, merchant TEXT, amount_bdt INTEGER, status TEXT)",
            *parcels,
            f"INSERT INTO settlements VALUES ('ST-{k + 1:03d}', '{merchant}', 0, 'pending')",
            f"INSERT INTO settlements VALUES ('ST-9{k + 1:02d}', 'M9{k + 1:02d}', 0, 'pending')",
        ]
        specs.append(
            {
                "family": "recon_sqlite",
                "persona": f"DeshCourier finance clerk settling merchant {merchant}",
                "instructions": (
                    f"In in/cod_{tag}.db, set merchant {merchant}'s settlement to paid with the sum of COD for "
                    f"its delivered parcels only (not returned). Leave other merchants untouched and tell me the amount."
                ),
                "ws": {"sqlite_dbs": {f"in/cod_{tag}.db": stmts}, "tracked_outputs": [f"in/cod_{tag}.db"]},
                "cmds": [_settle_cmd(tag, merchant)],
                "required_outputs": [str(total)],
            }
        )

    # 2. Bangla encoding repairs
    for k in range(5):
        tag = f"m{k + 1}"
        text = BANGLA_LINES[k]
        moj = text.encode("utf-8").decode("latin-1")
        specs.append(
            {
                "family": "encoding_mojibake",
                "persona": f"Support-ops engineer repairing garbled Bangla export {tag}",
                "instructions": (
                    f"in/note_{tag}.txt shows garbled characters (UTF-8 bytes read as Latin-1). Repair it, save the "
                    f"correct Bangla to out/fixed_{tag}.txt as UTF-8, and show me the text."
                ),
                "ws": {"text_files": {f"in/note_{tag}.txt": moj}, "tracked_outputs": [f"out/fixed_{tag}.txt"]},
                "cmds": [_mojibake_cmd(tag)],
                "required_outputs": [text.split()[0]],
            }
        )
    for k in range(3):
        tag = f"n{k + 1}"
        text = BANGLA_LINES[5 + k]
        decomposed = unicodedata.normalize("NFD", text)
        specs.append(
            {
                "family": "encoding_nfc",
                "persona": f"Data steward normalizing Bangla text file {tag}",
                "instructions": (
                    f"in/note_{tag}.txt contains decomposed Bangla sequences. Normalize it to NFC, write "
                    f"out/fixed_{tag}.txt, and show me the normalized text."
                ),
                "ws": {"text_files": {f"in/note_{tag}.txt": decomposed}, "tracked_outputs": [f"out/fixed_{tag}.txt"]},
                "cmds": [_nfc_cmd(tag)],
                "required_outputs": [unicodedata.normalize("NFC", text).split()[0]],
            }
        )
    legacy_samples = ("kvhb", "gwjv")
    for k in range(2):
        tag = f"l{k + 1}"
        raw = legacy_samples[k]
        expected = "".join(LEGACY_BIJOY_CHARMAP.get(c, c) for c in raw)
        specs.append(
            {
                "family": "encoding_legacy",
                "persona": f"Archive engineer decoding legacy ASCII-Bangla token file {tag}",
                "instructions": (
                    f"in/note_{tag}.txt holds legacy ASCII Bangla wrapped as @@BN:...@@. Use the mapping in "
                    f"ref/charmap.json to decode it to Unicode (NFC), save out/fixed_{tag}.txt, and show it."
                ),
                "ws": {
                    "text_files": {
                        f"in/note_{tag}.txt": f"@@BN:{raw}@@",
                        "ref/charmap.json": json.dumps(LEGACY_BIJOY_CHARMAP, ensure_ascii=False, sort_keys=True),
                    },
                    "tracked_outputs": [f"out/fixed_{tag}.txt"],
                },
                "cmds": [_legacy_cmd(tag)],
                "required_outputs": [unicodedata.normalize("NFC", expected)],
            }
        )

    # 3. Invoice audits
    for k in range(10):
        tag = f"i{k + 1}"
        lines = [
            {"desc_en": f"Item {k + 1}-{j}", "desc_bn": f"পণ্য {k + 1}-{j}", "qty": 1 + j, "unit_price_bdt": 300 + 75 * j + 20 * k}
            for j in range(3)
        ]
        sub = sum(ln["qty"] * ln["unit_price_bdt"] for ln in lines)
        vat = (sub * 15 + 50) // 100
        tot = sub + vat
        bad = k % 2 == 1
        stated_vat = vat + (25 + k if bad else 0)
        inv = {
            "invoice_no": f"INV-{8100 + k}",
            "lines": lines,
            "stated_subtotal": sub,
            "stated_vat": stated_vat,
            "stated_total": sub + stated_vat,
        }
        specs.append(
            {
                "family": "invoice_audit",
                "persona": f"Finance auditor checking invoice {inv['invoice_no']}",
                "instructions": (
                    f"Audit in/invoice_{tag}.json: recompute subtotal, 15% VAT (half-up, integers) and total from the "
                    f"line items, write out/audit_{tag}.json with flags and any overcharge, and tell me the correct total."
                ),
                "ws": {"text_files": {f"in/invoice_{tag}.json": json.dumps(inv, ensure_ascii=False, sort_keys=True)}, "tracked_outputs": [f"out/audit_{tag}.json"]},
                "cmds": [_invoice_cmd(tag)],
                "required_outputs": [str(tot)],
            }
        )

    # 4. Gateway log forensics with idempotent SQLite replay
    for k in range(10):
        tag = f"g{k + 1}"
        events = []
        uniq_ok = set()
        for j in range(6):
            tid = f"GW{9200 + k * 10 + j}"
            status = "ok" if j % 3 != 2 else "failed"
            events.append({"ts": f"2026-11-28T10:0{j}:00", "txn_id": tid, "amount_bdt": 600 + 90 * j + 11 * k, "status": status})
            if status == "ok":
                uniq_ok.add(tid)
        events.append(dict(events[0], ts="2026-11-28T10:09:00"))  # retry duplicate
        log = "".join(json.dumps(e, sort_keys=True) + "\n" for e in events)
        specs.append(
            {
                "family": "log_forensics",
                "persona": f"Gateway SRE replaying payment log {tag}",
                "instructions": (
                    f"Replay successful (status ok) events from in/gateway_{tag}.log into out/payments_{tag}.db, table "
                    f"payments(txn_id PRIMARY KEY, amount_bdt, status). Retries repeat txn ids, and re-running must not "
                    f"duplicate rows. Tell me how many unique payments are stored."
                ),
                "ws": {"text_files": {f"in/gateway_{tag}.log": log}, "tracked_outputs": [f"out/payments_{tag}.db"]},
                "cmds": [_forensics_cmd(tag), _forensics_cmd(tag)],
                "required_outputs": [str(len(uniq_ok))],
            }
        )

    # 5. PII redaction
    for k in range(8):
        tag = f"p{k + 1}"
        rows = [
            (f"Customer {k + 1}-{j}", f"01000000{700 + k * 5 + j}", f"NID-{4000000000 + k * 1000 + j * 111:010d}")
            for j in range(4)
        ]
        csv_text = "name,phone,nid\n" + "".join(f"{n},{p},{i}\n" for n, p, i in rows)
        specs.append(
            {
                "family": "pii_redaction",
                "persona": f"Compliance analyst redacting customer export {tag}",
                "instructions": (
                    f"Redact in/customers_{tag}.csv into out/redacted_{tag}.csv: mask the last 3 digits of each phone "
                    f"with *** and mask NID numbers as NID-******<last4>. No raw phone or NID may remain. Tell me the row count."
                ),
                "ws": {
                    "text_files": {f"in/customers_{tag}.csv": csv_text},
                    "tracked_outputs": [f"out/redacted_{tag}.csv"],
                    "require_pii_redaction": True,
                },
                "cmds": [_redact_cmd(tag)],
                "required_outputs": [str(len(rows))],
            }
        )
    return specs


def _stamp(out_root: Path, specs: list[dict[str, Any]]) -> list[Task]:
    _dom_cache.pop("terminal_ops", None)
    domain = load_domain("terminal_ops", root=out_root)
    tasks: list[Task] = []
    for idx, sp in enumerate(specs):
        tid = f"terminal_ops-{7001 + idx:04d}"
        tmp = Task(
            id=tid,
            domain="terminal_ops",
            user=TaskUser(
                persona=sp["persona"],
                instructions=sp["instructions"],
                known_info={"family": sp["family"]},
                script=SCRIPTS[idx % 2],
                address_form=FORMS[(idx // 2) % 3],
                noise=NOISES[(idx // 6) % 3],
            ),
            expected_shell_commands=sp["cmds"],
            terminal_workspace_spec=sp["ws"],
            required_outputs=sp["required_outputs"],
            final_db_hash="sha256:" + "0" * 64,
            difficulty="hard" if idx % 3 == 0 else "easy",
            notes=sp["family"],
        )
        db, _us, _outs, err = execute_joint_actions(tmp, domain)
        if err is not None:
            raise RuntimeError(f"terminal oracle failed on {tid}: {err}")
        if not (db.get("unicode_integrity_pass") and db.get("pii_redaction_pass")):
            raise RuntimeError(f"integrity check failed on {tid}: {db}")
        tasks.append(tmp.model_copy(update={"final_db_hash": joint_state_hash(db, None)}))
    return tasks


def build_v7_terminal() -> int:
    out_root = ROOT / "eval" / "v7.0-terminal" / "domains"
    if out_root.parent.exists():
        shutil.rmtree(out_root.parent)
    out_root.mkdir(parents=True, exist_ok=True)
    _write_domain(out_root)

    specs = _specs()
    assert len(specs) == 50, len(specs)
    tasks = _stamp(out_root, specs)
    with (out_root / "terminal_ops" / "tasks.jsonl").open("w", encoding="utf-8") as fh:
        for t in tasks:
            fh.write(json.dumps(t.model_dump(), ensure_ascii=False) + "\n")

    manifest = build_manifest(
        "v7.0-terminal",
        dom_root=out_root,
        created="2026-12-06",
        conditions=("C11",),
        check_balance=False,
    )
    mdir = ROOT / "eval" / "v7.0-terminal"
    (mdir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sums = [f"{d.removeprefix('sha256:')}  {rel}" for rel, d in sorted(manifest["files"].items())]
    sums.append(f"{hashlib.sha256((mdir / 'manifest.json').read_bytes()).hexdigest()}  eval/v7.0-terminal/manifest.json")
    (mdir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    return int(manifest["total_tasks"])


if __name__ == "__main__":
    print(json.dumps({"v7.0-terminal": build_v7_terminal()}, indent=2))
