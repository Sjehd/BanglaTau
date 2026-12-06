"""Tests for BanglaTau v11.0 (BanglaTau-OS, C15)."""

from __future__ import annotations

import json
import sqlite3
import unicodedata
from pathlib import Path

import pytest
from banglatau.conditions import get_condition
from banglatau.domain_api import ToolError
from banglatau.domains import load_domain
from banglatau.hashing import canonical_csv_text, canonical_file_hash, os_state_hash
from banglatau.oracle import replay
from banglatau.os_env import (
    OSEnvironmentController,
    build_synthetic_bangla_pdf,
    make_os_tools,
)
from banglatau.schema import load_tasks
from banglatau.tasksets import verify_taskset


def test_c14_c15_conditions_registered() -> None:
    c14 = get_condition("C14")
    c15 = get_condition("C15")
    assert c14.key == "crossborder-forge"
    assert c15.key == "os-cli"
    assert get_condition("os").id == "C15"


def test_canonical_csv_and_file_hashing(tmp_path: Path) -> None:
    csv_a = "id,name\r\n2,করিম \r\n1, রহিম\r\n"
    nfd_rahim = unicodedata.normalize("NFD", "রহিম")
    csv_b = f"id,name\n1,{nfd_rahim}\n2,করিম\n"
    assert canonical_csv_text(csv_a) == canonical_csv_text(csv_b)

    f1 = tmp_path / "a.csv"
    f2 = tmp_path / "b.csv"
    f1.write_text(csv_a, encoding="utf-8")
    f2.write_text(csv_b, encoding="utf-8")
    assert canonical_file_hash(f1) == canonical_file_hash(f2)

    j1 = tmp_path / "a.json"
    j2 = tmp_path / "b.json"
    j1.write_text('{"b": 2, "a": 1}', encoding="utf-8")
    j2.write_text('{\n  "a": 1,\n  "b": 2\n}', encoding="utf-8")
    assert canonical_file_hash(j1) == canonical_file_hash(j2)

    dbp = tmp_path / "ledger.sqlite"
    conn = sqlite3.connect(str(dbp))
    conn.execute("CREATE TABLE t (id INT, val TEXT)")
    conn.execute("INSERT INTO t VALUES (1, 'ok')")
    conn.commit()
    conn.close()
    assert canonical_file_hash(dbp).startswith("sha256:")

    h = os_state_hash({"ok": True}, {"out.json": j1})
    assert h.startswith("sha256:")


def test_os_controller_tools_and_path_guards() -> None:
    pdf_bytes = build_synthetic_bangla_pdf(["সার্কুলার ২০২৬", "মার্চেন্ট লেজার যাচাই"])
    ctrl = OSEnvironmentController(
        initial_files={
            "in/ledger.csv": "txn_id,amount,status\nT1,500,settled\nT2,1500,pending\n",
            "ref/circular.pdf": pdf_bytes,
        }
    )
    try:
        ws = ctrl.setup()
        assert ws.is_dir()

        tools = make_os_tools(ctrl)
        pdf_res = tools["parse_bangla_pdf"].fn({}, tools["parse_bangla_pdf"].args_model(path="ref/circular.pdf"))
        assert "সার্কুলার ২০২৬" in pdf_res["text"]

        csv_res = tools["query_csv"].fn(
            {},
            tools["query_csv"].args_model(path="in/ledger.csv", where={"status": "pending"}, sum_column="amount"),
        )
        assert csv_res["row_count"] == 1
        assert csv_res["sum"] == 1500.0

        w_res = tools["write_file"].fn(
            {},
            tools["write_file"].args_model(path="out/summary.json", content=json.dumps({"pending": 1500})),
        )
        assert w_res["sha256"].startswith("sha256:")

        r_res = tools["read_file"].fn({}, tools["read_file"].args_model(path="out/summary.json"))
        assert "1500" in r_res["content"]

        sh_res = tools["run_shell"].fn({}, tools["run_shell"].args_model(command="ls in"))
        assert sh_res["returncode"] == 0
        assert "ledger.csv" in sh_res["stdout"]

        # Path-traversal & shell denylist guards
        with pytest.raises(ToolError):
            ctrl.read_file("../etc/passwd")
        with pytest.raises(ToolError):
            ctrl.read_file("/etc/passwd")
        with pytest.raises(ToolError):
            ctrl.run_shell("curl http://example.com")

        assert ctrl.state_hash({"ok": True}, ["out/summary.json"]).startswith("sha256:")
    finally:
        ctrl.teardown()


def test_v11_os_manifest_and_oracle_replay() -> None:
    res = verify_taskset("v11.0-os")
    assert res["ok"], res
    assert res["total_tasks"] == 100

    os_dom_root = Path("eval/v11.0-os/domains")
    for d in ("mfs", "fcommerce", "bank", "telecom", "civic_gov"):
        dom = load_domain(d)
        tasks = load_tasks(d, root=os_dom_root)
        assert len(tasks) == 20
        for t in tasks[:3]:
            r = replay(t, dom)
            assert r.ok, r
