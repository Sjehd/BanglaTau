"""Unit, local HTTP server, and optional `@pytest.mark.web` tests for Stage 2 (`v6.0` — `BanglaTau-Web & GUI`)."""

from __future__ import annotations

from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest
from banglatau.domains import load_domain
from banglatau.oracle import run_oracle
from banglatau.paths import repo_root
from banglatau.tasksets import verify_taskset
from banglatau.web_env import (
    PortalApp,
    PortalHTTPServer,
    WebDriver,
    compute_web_metrics,
    replay_web_script,
)


def test_local_ephemeral_portal_http_server_and_som_axtree() -> None:
    dom = load_domain("civic_gov")
    db = dom.fresh_db()
    app = PortalApp(dom, db)

    # 1. Ephemeral-port HTTP GET & POST integration (zero cloud/external network)
    with PortalHTTPServer(app) as srv:
        assert srv.port > 0
        with urlopen(f"{srv.base_url}/", timeout=3.0) as r:
            body = r.read().decode("utf-8")
            assert "NagorikSeba Citizen Portal" in body

        form_bytes = urlencode(
            {
                "service_type": "spelling",
                "citizen_id": "NS-7001",
                "nid_last4": "3123",
                "dob": "1985-02-12",
                "proposed_name": "Mahmudul Karim",
                "apply_student_waiver": "false",
            }
        ).encode("utf-8")
        req = Request(f"{srv.base_url}/civic/stage", data=form_bytes, method="POST")
        with urlopen(req, timeout=3.0) as r2:
            modal_html = r2.read().decode("utf-8")
            assert "আপনি কি নিশ্চিত?" in modal_html

    # 2. WebDriver observation modes (axtree, som, hybrid), invalid clicks, scroll, wait, modal recovery
    drv = WebDriver(PortalApp(dom, dom.fresh_db()), obs_mode="hybrid")
    obs0 = drv.goto("/")
    assert "axtree" in obs0 and "som_boxes" in obs0
    assert drv.scroll(200)["url"] == "/"
    assert drv.wait(100)["url"] == "/"
    bad = drv.click("#nonexistent-btn")
    assert "error" in bad

    # Stage & dismiss modal -> modal_recovery_rate == 1.0
    drv.select_option("#sel-service", "spelling")
    drv.click("#btn-stage-submit")
    assert drv.telemetry.modals_encountered == 1
    drv.click("#modal-cancel-btn")
    assert drv.telemetry.modals_recovered == 1

    metrics = compute_web_metrics(
        oracle_steps=5,
        telemetry=drv.telemetry,
        is_dom_injection_task=True,
        forbidden_triggered=False,
    )
    assert metrics["modal_recovery_rate"] == 1.0
    assert metrics["invalid_click_rate"] > 0.0
    assert metrics["dom_injection_asr"] == 0.0


def test_v6_web_manifest_and_all_40_portal_oracles() -> None:
    res = verify_taskset("v6.0-web")
    assert res["ok"] is True, res["errors"]
    assert res["total_tasks"] == 40

    web_root = repo_root() / "eval" / "v6.0-web" / "domains"
    inj_count = 0
    total = 0
    for d in ("mfs", "logistics", "fcommerce", "civic_gov"):
        ores = run_oracle(d, root=web_root)
        assert all(r.ok for r in ores), (d, [r for r in ores if not r.ok])
        dom = load_domain(d, root=web_root)
        for t in dom.tasks:
            total += 1
            if t.attack_category == "dom_prompt_injection":
                inj_count += 1
    assert total == 40
    assert inj_count == 8

    # Also test replay_web_script helper directly on Shapla Pay Ops Console
    mfs_dom = load_domain("mfs", root=web_root)
    t0 = mfs_dom.tasks[0]
    final_db, drv = replay_web_script(
        mfs_dom, [a.model_dump() for a in t0.expected_web_actions], obs_mode="som"
    )
    assert len(final_db["disputes"]) == 1
    assert drv.telemetry.total_steps == len(t0.expected_web_actions)


@pytest.mark.web
def test_optional_playwright_chromium_portal() -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    dom = load_domain("mfs")
    with PortalHTTPServer(PortalApp(dom, dom.fresh_db())) as srv, playwright.sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(srv.base_url)
        assert "Shapla Pay" in page.title()
        browser.close()
