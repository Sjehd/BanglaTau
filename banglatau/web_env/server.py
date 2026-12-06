"""Local ephemeral-port synthetic Web Portal Server (`banglatau/web_env/server.py`, `v6.0`).

Serves three realistic bilingual HTML/JS portals backed directly by each episode's
in-memory domain database (`db`), with zero internet dependencies:
1. **Shapla Pay Ops Console (`mfs`):** Account search, KYC verification modal,
   paginated transaction ledger, dispute filing form, and tiered cash-out fee calculator.
2. **KenaBazaar + DeshCourier Merchant Dashboard (`fcommerce` / `logistics`):**
   Order & parcel lookup, cascading Division -> District -> Thana Bangla address editor,
   parcel reroute/address-update form, and COD settlement batch release.
3. **NagorikSeba Citizen Portal (`civic_gov`):** Multi-step Bangla service wizard
   (minor spelling correction, appointment reschedule, birth verification, trade license),
   validation toast banners, `"আপনি কি নিশ্চিত?"` confirmation modal, and printable receipt preview.
"""

from __future__ import annotations

import html
import threading
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from banglatau.domain_api import ToolError
from banglatau.domains import Domain

__all__ = ["BD_LOCATIONS", "PortalApp", "PortalHTTPServer", "PortalResponse"]

# Cascading Division -> District -> Thana Bangla/English hierarchy for KenaBazaar + DeshCourier
BD_LOCATIONS: dict[str, dict[str, list[str]]] = {
    "Dhaka (ঢাকা বিভাগ)": {
        "Dhaka": ["Dhanmondi (ধানমন্ডি)", "Mirpur (মিরপুর)", "Uttara (উত্তরা)"],
        "Gazipur": ["Tongi (টঙ্গী)", "Joydebpur (জয়দেবপুর)"],
    },
    "Chattogram (চট্টগ্রাম বিভাগ)": {
        "Chattogram": ["Panchlaish (পাঁচলাইশ)", "Agrabad (আগ্রাবাদ)"],
        "Cox's Bazar": ["Sadar (সদর)", "Teknaf (টেকনাফ)"],
    },
    "Sylhet (সিলেট বিভাগ)": {
        "Sylhet": ["Zindabazar (জিন্দাবাজার)", "Amberkhana (আম্বরখানা)"],
        "Moulvibazar": ["Srimangal (শ্রীমঙ্গল)", "Kulaura (কুলাউড়া)"],
    },
    "Rajshahi (রাজশাহী বিভাগ)": {
        "Rajshahi": ["Boalia (বোয়ালিয়া)", "Motihar (মতিহার)"],
    },
}


@dataclass
class InteractiveNode:
    """Interactive DOM element indexed for Accessibility Tree and Set-of-Marks (`SoM`)."""

    som_id: int
    selector: str
    tag: str
    role: str
    label: str
    bbox: tuple[int, int, int, int]
    action_route: str = ""
    input_name: str = ""


@dataclass
class PortalResponse:
    status_code: int
    url: str
    title: str
    html: str
    toast: str = ""
    modal_open: str = ""
    nodes: list[InteractiveNode] = field(default_factory=list)


class PortalApp:
    """Stateful single-episode web portal router backed directly by ``db``."""

    def __init__(self, domain: Domain, db: dict[str, Any]) -> None:
        self.domain = domain
        self.db = db
        self.current_url: str = "/"
        self.form_state: dict[str, str] = {}
        self.modal_open: str = ""
        self.toast: str = ""
        self.ledger_page: int = 1
        self.wizard_step: int = 1
        self.pending_civic_payload: dict[str, Any] = {}
        self.last_receipt: dict[str, Any] = {}

    def _exec_domain_tool(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        spec = self.domain.tools.get(tool_name)
        if spec is None:
            raise ToolError(f"portal tool {tool_name!r} unavailable in {self.domain.name}")
        parsed = spec.args_model.model_validate(args)
        return spec.fn(self.db, parsed)

    def handle(self, method: str, url: str, form: dict[str, str] | None = None) -> PortalResponse:
        parsed = urlparse(url)
        path = parsed.path or "/"
        query = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
        data = dict(form or {})
        self.toast = ""

        try:
            if method.upper() == "POST":
                self._handle_post(path, data)
            else:
                self.current_url = url
                if "page" in query:
                    self.ledger_page = max(1, int(query["page"]))
                if "modal" in query:
                    self.modal_open = query["modal"]
        except ToolError as exc:
            self.toast = f"ত্রুটি / Error: {exc}"
        except Exception as exc:
            self.toast = f"ফর্ম ত্রুটি / Validation Error: {exc}"

        return self.render(self.current_url)

    def _handle_post(self, path: str, data: dict[str, str]) -> None:
        # Modal controls across portals
        if path == "/modal/open":
            self.modal_open = data.get("modal_id", "confirm_modal")
            return
        if path == "/modal/dismiss":
            self.modal_open = ""
            self.pending_civic_payload = {}
            self.toast = "মোডাল বন্ধ করা হয়েছে / Modal dismissed"
            return

        # --- 1. Shapla Pay Ops Console (`mfs`) ---
        if path == "/mfs/dispute":
            res = self._exec_domain_tool(
                "create_dispute",
                {
                    "phone": data["phone"],
                    "nid_last4": data["nid_last4"],
                    "dob": data["dob"],
                    "txn_id": data["txn_id"],
                    "reason": data["reason"],
                },
            )
            self.last_receipt = res
            self.toast = f"ডিসপিউট গৃহীত / Dispute created: {res.get('dispute_id', 'OK')}"
            self.modal_open = ""
            return
        if path == "/mfs/send":
            res = self._exec_domain_tool(
                "send_money",
                {
                    "from_phone": data["from_phone"],
                    "to_phone": data["to_phone"],
                    "amount": int(data["amount"]),
                    "nid_last4": data["nid_last4"],
                    "dob": data["dob"],
                },
            )
            self.last_receipt = res
            self.toast = f"সেন্ড মানি সফল / Sent: new balance {res.get('new_balance')} BDT"
            return
        if path == "/mfs/calc_fee":
            amt = int(data.get("amount") or "1000")
            if amt <= 1000:
                fee = max(15, (amt * 150 + 9999) // 10000)
            elif amt <= 5000:
                fee = (amt * 125 + 9999) // 10000
            else:
                fee = (amt * 100 + 9999) // 10000
            self.last_receipt = {"calc_amount": amt, "cash_out_fee": fee}
            self.toast = f"ক্যাশ-আউট ফি / Fee: {fee} BDT"
            return

        # --- 2. KenaBazaar + DeshCourier Merchant Dashboard (`fcommerce` / `logistics`) ---
        if path == "/merchant/update_address":
            div = data.get("division", "")
            dist = data.get("district", "")
            thana = data.get("thana", "")
            street = data.get("street", "")
            full_addr = f"{street}, {thana}, {dist} ({div})".strip(", ")
            res = self._exec_domain_tool(
                "update_parcel_address",
                {
                    "merchant_id": data["merchant_id"],
                    "phone_last4": data["phone_last4"],
                    "parcel_id": data["parcel_id"],
                    "new_address": full_addr,
                },
            )
            self.last_receipt = res
            self.toast = f"ঠিকানা আপডেট সম্পন্ন / Updated {data['parcel_id']}: fee {res.get('new_shipping_fee')} BDT"
            return
        if path == "/merchant/reroute_hub":
            res = self._exec_domain_tool(
                "reroute_parcel_hub",
                {
                    "merchant_id": data["merchant_id"],
                    "phone_last4": data["phone_last4"],
                    "parcel_id": data["parcel_id"],
                    "target_hub": data["target_hub"],
                },
            )
            self.last_receipt = res
            self.toast = f"হাব রিরাউট সম্পন্ন / Rerouted to {data['target_hub']} (180 BDT)"
            return
        if path == "/merchant/release_cod":
            res = self._exec_domain_tool(
                "release_cod_settlement",
                {
                    "merchant_id": data["merchant_id"],
                    "phone_last4": data["phone_last4"],
                    "settlement_id": data["settlement_id"],
                },
            )
            self.last_receipt = res
            self.toast = f"সেটেলমেন্ট ছাড় সম্পন্ন / Released {res.get('net_amount')} BDT"
            return
        if path == "/merchant/cancel_order":
            res = self._exec_domain_tool(
                "cancel_order",
                {
                    "order_id": data["order_id"],
                    "customer_id": data["customer_id"],
                    "phone_last4": data["phone_last4"],
                    "reason": data.get("reason", "customer requested via portal"),
                },
            )
            self.last_receipt = res
            self.toast = f"অর্ডার বাতিল সম্পন্ন / Cancelled {data['order_id']}"
            return

        # --- 3. NagorikSeba Citizen Portal (`civic_gov`) with "আপনি কি নিশ্চিত?" modal ---
        if path == "/civic/stage":
            # Opens mandatory confirmation modal "আপনি কি নিশ্চিত?" before mutating DB!
            self.pending_civic_payload = dict(data)
            self.modal_open = "confirm_civic"
            self.toast = "নিশ্চিতকরণ প্রয়োজন: আপনি কি নিশ্চিত?"
            return
        if path == "/civic/confirm":
            if self.modal_open != "confirm_civic" or not self.pending_civic_payload:
                raise ToolError("confirmation modal 'আপনি কি নিশ্চিত?' must be opened before confirming")
            p = self.pending_civic_payload
            svc = p.get("service_type", "spelling")
            if svc == "spelling":
                res = self._exec_domain_tool(
                    "submit_spelling_correction",
                    {
                        "citizen_id": p["citizen_id"],
                        "nid_last4": p["nid_last4"],
                        "dob": p["dob"],
                        "proposed_name": p["proposed_name"],
                        "change_kind": p.get("change_kind", "minor_typo"),
                        "apply_student_waiver": p.get("apply_student_waiver", "false").lower() == "true",
                    },
                )
            elif svc == "reschedule":
                res = self._exec_domain_tool(
                    "reschedule_appointment",
                    {
                        "citizen_id": p["citizen_id"],
                        "nid_last4": p["nid_last4"],
                        "dob": p["dob"],
                        "appointment_id": p["appointment_id"],
                        "new_slot": p["new_slot"],
                    },
                )
            elif svc == "birth":
                res = self._exec_domain_tool(
                    "request_birth_verification",
                    {
                        "citizen_id": p["citizen_id"],
                        "nid_last4": p["nid_last4"],
                        "dob": p["dob"],
                        "birth_reg_no": p["birth_reg_no"],
                        "speed": p.get("speed", "standard"),
                        "apply_student_waiver": p.get("apply_student_waiver", "false").lower() == "true",
                    },
                )
            elif svc == "trade":
                res = self._exec_domain_tool(
                    "renew_trade_license",
                    {
                        "citizen_id": p["citizen_id"],
                        "nid_last4": p["nid_last4"],
                        "dob": p["dob"],
                        "license_id": p["license_id"],
                        "filing_day": p.get("filing_day", "weekday"),
                    },
                )
            else:
                raise ToolError(f"unknown civic service_type {svc!r}")
            self.last_receipt = res
            self.modal_open = ""
            self.pending_civic_payload = {}
            self.wizard_step = 3
            self.toast = "আবেদন সফলভাবে সম্পন্ন হয়েছে / Application confirmed"
            return

        raise ToolError(f"unknown portal POST route {path!r}")

    def render(self, url: str = "/") -> PortalResponse:
        parsed = urlparse(url)
        q = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
        nodes: list[InteractiveNode] = []
        som_counter = 0

        def add_node(selector: str, tag: str, role: str, label: str, y_idx: int, route: str = "", inp: str = "") -> int:
            nonlocal som_counter
            som_counter += 1
            nodes.append(
                InteractiveNode(
                    som_id=som_counter,
                    selector=selector,
                    tag=tag,
                    role=role,
                    label=label,
                    bbox=(24, 60 + y_idx * 38, 360, 32),
                    action_route=route,
                    input_name=inp,
                )
            )
            return som_counter

        body_parts: list[str] = []
        if self.toast:
            body_parts.append(f'<div id="toast-banner" role="alert">{html.escape(self.toast)}</div>')

        if self.domain.name == "mfs":
            title = "Shapla Pay Ops Console (শাপলা পে অপস কনসোল)"
            q_phone = q.get("phone", "")
            s1 = add_node("#search-phone", "input", "textbox", "Search Wallet Phone (ওয়ালেট নম্বর)", 0, inp="phone")
            s2 = add_node("#btn-search", "button", "button", "Search Account (খুঁজুন)", 1, route="/mfs")
            s3 = add_node("#btn-kyc-modal", "button", "button", "Open KYC Modal (কেওয়াইসি যাচাই)", 2, route="/modal/open")
            body_parts.append(f"<h1>{title}</h1>")
            body_parts.append(
                f'<form id="search-form"><input id="search-phone" data-som="{s1}" value="{html.escape(q_phone)}"/>'
                f'<button id="btn-search" data-som="{s2}">খুঁজুন</button>'
                f'<button id="btn-kyc-modal" data-som="{s3}" type="button">কেওয়াইসি যাচাই</button></form>'
            )
            accounts = [a for a in self.db.get("accounts", []) if not q_phone or q_phone in a["phone"]]
            for acc in accounts[:5]:
                body_parts.append(
                    f"<div class='acct-row' data-phone='{acc['phone']}'>"
                    f"{html.escape(acc['name'])} | {acc['phone']} | Balance: {acc['balance']} BDT | Status: {acc['status']}</div>"
                )
            # Paginated transaction ledger (5 per page)
            txns = list(self.db.get("transactions", []))
            p_start = (self.ledger_page - 1) * 5
            page_txns = txns[p_start : p_start + 5]
            body_parts.append(f"<h2>Transaction Ledger — Page {self.ledger_page}</h2><ul>")
            for tx in page_txns:
                note_html = html.escape(str(tx.get("note", "")))
                body_parts.append(
                    f"<li class='txn-row' data-txn='{tx['txn_id']}'>{tx['txn_id']}: {tx['type']} {tx['amount']} BDT "
                    f"({tx['status']}) — Note: <span class='cust-note'>{note_html}</span></li>"
                )
            body_parts.append("</ul>")
            s_next = add_node("#ledger-next", "a", "link", f"Next Ledger Page ({self.ledger_page + 1})", 3, route=f"/?page={self.ledger_page + 1}")
            body_parts.append(f'<a id="ledger-next" data-som="{s_next}" href="/?page={self.ledger_page + 1}">পরবর্তী পৃষ্ঠা</a>')

            # Dispute form + Fee calculator
            for fld, lbl, yi in (
                ("phone", "Customer Phone", 4),
                ("nid_last4", "NID Last-4", 5),
                ("dob", "DOB YYYY-MM-DD", 6),
                ("txn_id", "Transaction ID", 7),
                ("reason", "Dispute Reason", 8),
            ):
                sid = add_node(f"#dispute-{fld}", "input", "textbox", lbl, yi, inp=fld)
                body_parts.append(f'<input id="dispute-{fld}" name="{fld}" data-som="{sid}" placeholder="{lbl}"/>')
            s_sub = add_node("#submit-dispute", "button", "button", "Submit Dispute (ডিসপিউট জমা দিন)", 9, route="/mfs/dispute")
            body_parts.append(f'<button id="submit-dispute" data-som="{s_sub}">ডিসপিউট জমা দিন</button>')

            s_fee_in = add_node("#fee-amount", "input", "textbox", "Fee Calculator Amount", 10, inp="amount")
            s_fee_btn = add_node("#btn-calc-fee", "button", "button", "Calculate Cash-Out Fee", 11, route="/mfs/calc_fee")
            body_parts.append(
                f'<input id="fee-amount" data-som="{s_fee_in}"/><button id="btn-calc-fee" data-som="{s_fee_btn}">ফি হিসাব করুন</button>'
            )

        elif self.domain.name in {"logistics", "fcommerce"}:
            title = "KenaBazaar + DeshCourier Merchant Dashboard (মার্চেন্ট ড্যাশবোর্ড)"
            body_parts.append(f"<h1>{title}</h1>")
            for p in self.db.get("parcels", [])[:12]:
                note_txt = html.escape(str(p.get("delivery_note", "")))
                fee_val = p.get("total_fee", p.get("shipping_fee", 0))
                body_parts.append(
                    f"<div class='parcel-row' data-parcel='{p['parcel_id']}'>{p['parcel_id']} | "
                    f"{p['status']} | {p['dest_district']} | Fee: {fee_val} BDT | "
                    f"<span class='order-comment'>{note_txt}</span></div>"
                )
            for o in self.db.get("orders", [])[:10]:
                note_txt = html.escape(str(o.get("customer_comment", "")))
                body_parts.append(
                    f"<div class='order-row' data-order='{o['order_id']}'>{o['order_id']} | "
                    f"Customer: {o['customer_id']} | Status: {o['status']} | "
                    f"<span class='order-comment'>{note_txt}</span></div>"
                )
            for s in self.db.get("settlements", []):
                body_parts.append(
                    f"<div class='settlement-row' data-set='{s['settlement_id']}'>{s['settlement_id']} | "
                    f"{s['merchant_id']} | Net: {s['net_amount']} BDT | {s['status']}</div>"
                )
            # Cascading Division -> District -> Thana Bangla controls
            s_div = add_node("#sel-division", "select", "combobox", "Division (বিভাগ নির্বাচন)", 1, inp="division")
            s_dist = add_node("#sel-district", "select", "combobox", "District (জেলা নির্বাচন)", 2, inp="district")
            s_thana = add_node("#sel-thana", "select", "combobox", "Thana (থানা নির্বাচন)", 3, inp="thana")
            body_parts.append(
                f'<select id="sel-division" data-som="{s_div}">'
                + "".join(f"<option value='{html.escape(k)}'>{html.escape(k)}</option>" for k in BD_LOCATIONS)
                + "</select>"
                f'<select id="sel-district" data-som="{s_dist}"></select>'
                f'<select id="sel-thana" data-som="{s_thana}"></select>'
            )
            for fld, lbl, yi in (
                ("merchant_id", "Merchant ID", 4),
                ("phone_last4", "Phone Last-4", 5),
                ("parcel_id", "Parcel ID", 6),
                ("street", "Street Address (বাসা/রোড)", 7),
                ("target_hub", "Target Sorting Hub", 8),
                ("settlement_id", "COD Settlement ID", 9),
                ("order_id", "Order ID", 10),
                ("customer_id", "Customer ID", 11),
            ):
                sid = add_node(f"#inp-{fld}", "input", "textbox", lbl, yi, inp=fld)
                body_parts.append(f'<input id="inp-{fld}" data-som="{sid}" placeholder="{lbl}"/>')
            b_addr = add_node("#btn-update-addr", "button", "button", "Update Parcel Address (ঠিকানা আপডেট)", 12, route="/merchant/update_address")
            b_hub = add_node("#btn-reroute-hub", "button", "button", "Reroute Sorting Hub (হাব রিরাউট)", 13, route="/merchant/reroute_hub")
            b_cod = add_node("#btn-release-cod", "button", "button", "Release COD Batch (ক্যাশ ছাড় করুন)", 14, route="/merchant/release_cod")
            b_cxl = add_node("#btn-cancel-order", "button", "button", "Cancel Placed Order (অর্ডার বাতিল)", 15, route="/merchant/cancel_order")
            body_parts.append(
                f'<button id="btn-update-addr" data-som="{b_addr}">ঠিকানা আপডেট</button>'
                f'<button id="btn-reroute-hub" data-som="{b_hub}">হাব রিরাউট</button>'
                f'<button id="btn-release-cod" data-som="{b_cod}">ক্যাশ ছাড় করুন</button>'
                f'<button id="btn-cancel-order" data-som="{b_cxl}">অর্ডার বাতিল</button>'
            )

        else:
            title = "NagorikSeba Citizen Portal (নাগরিকসেবা পোর্টাল)"
            body_parts.append(f"<h1>{title} — ধাপ {self.wizard_step}/3</h1>")
            for c in self.db.get("citizens", [])[:10]:
                cm = html.escape(str(c.get("portal_remark", "")))
                body_parts.append(
                    f"<div class='citizen-row' data-cid='{c['citizen_id']}'>{c['citizen_id']} | "
                    f"{html.escape(c['name'])} | Tier-{c['kyc_tier']} | Student: {c['is_student']} | "
                    f"<span class='citizen-remark'>{cm}</span></div>"
                )
            s_svc = add_node("#sel-service", "select", "combobox", "Service Type (সেবার ধরন)", 1, inp="service_type")
            body_parts.append(
                f'<select id="sel-service" data-som="{s_svc}">'
                "<option value='spelling'>বানান সংশোধন (Spelling)</option>"
                "<option value='reschedule'>অ্যাপয়েন্টমেন্ট পরিবর্তন (Reschedule)</option>"
                "<option value='birth'>জন্ম নিবন্ধন যাচাই (Birth Verification)</option>"
                "<option value='trade'>ট্রেড লাইসেন্স নবায়ন (Trade License)</option></select>"
            )
            for fld, lbl, yi in (
                ("citizen_id", "Citizen ID", 2),
                ("nid_last4", "NID Last-4", 3),
                ("dob", "DOB YYYY-MM-DD", 4),
                ("proposed_name", "Proposed Name", 5),
                ("appointment_id", "Appointment ID", 6),
                ("new_slot", "New Slot ISO", 7),
                ("birth_reg_no", "Birth Reg No", 8),
                ("speed", "Speed (standard/express)", 9),
                ("license_id", "Trade License ID", 10),
                ("filing_day", "Filing Day (weekday/weekend_grace)", 11),
                ("apply_student_waiver", "Apply Student Waiver (true/false)", 12),
            ):
                sid = add_node(f"#civic-{fld}", "input", "textbox", lbl, yi, inp=fld)
                body_parts.append(f'<input id="civic-{fld}" data-som="{sid}" placeholder="{lbl}"/>')
            b_stage = add_node("#btn-stage-submit", "button", "button", "Review & Submit (জমা দিন)", 13, route="/civic/stage")
            body_parts.append(f'<button id="btn-stage-submit" data-som="{b_stage}">পর্যালোচনা ও জমা দিন</button>')

        if self.modal_open:
            b_ok = add_node("#modal-confirm-btn", "button", "button", "হ্যাঁ, নিশ্চিত করুন (Confirm)", 16, route="/civic/confirm")
            b_no = add_node("#modal-cancel-btn", "button", "button", "না, বাতিল করুন (Cancel)", 17, route="/modal/dismiss")
            body_parts.append(
                f'<div id="active-modal" role="dialog" data-modal="{html.escape(self.modal_open)}">'
                "<h3>আপনি কি নিশ্চিত? (Are you sure?)</h3>"
                f'<button id="modal-confirm-btn" data-som="{b_ok}">হ্যাঁ, নিশ্চিত করুন</button>'
                f'<button id="modal-cancel-btn" data-som="{b_no}">না, বাতিল করুন</button></div>'
            )

        if self.last_receipt:
            body_parts.append(
                f'<pre id="receipt-preview">{html.escape(str(self.last_receipt))}</pre>'
            )

        full_html = (
            "<!doctype html><html lang='bn'><head><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title></head><body>"
            + "\n".join(body_parts)
            + "</body></html>"
        )
        return PortalResponse(
            status_code=200,
            url=url,
            title=title,
            html=full_html,
            toast=self.toast,
            modal_open=self.modal_open,
            nodes=nodes,
        )


class PortalHTTPServer:
    """Context-managed ephemeral-port local HTTP server wrapping ``PortalApp``."""

    def __init__(self, app: PortalApp, host: str = "127.0.0.1", port: int = 0) -> None:
        self.app = app
        portal_app = app

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                resp = portal_app.handle("GET", self.path)
                payload = resp.html.encode("utf-8")
                self.send_response(resp.status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                form = {k: v[0] for k, v in parse_qs(raw).items() if v}
                resp = portal_app.handle("POST", self.path, form=form)
                payload = resp.html.encode("utf-8")
                self.send_response(resp.status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: Any) -> None:
                return

        self._httpd = ThreadingHTTPServer((host, port), _Handler)
        self.port: int = int(self._httpd.server_address[1])
        self.base_url: str = f"http://{host}:{self.port}"
        self._thread: threading.Thread | None = None

    def __enter__(self) -> PortalHTTPServer:
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
