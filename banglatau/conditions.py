"""Language & modality conditions C0–C13 (`BanglaTau-1000`).

Core ``v1.0`` conditions (``CORE_CONDITIONS = C0..C3``) remain byte-for-byte
identical so frozen ``v1.0`` fingerprints never drift.  Extended conditions
``C4``–``C13`` cover surface ablations, vision, voice, Policy-RAG, Web GUI,
Terminal Ops, Full-Duplex Barge-In, and Multi-MCP Chaos Swarm:

======== =================== ======================== ====================
condition key                user / modality          policy + tool schema
======== =================== ======================== ====================
C0        en                 English                  English + English
C1        bn-user            Bangla / mixed           English + English
C2        banglish-user      Banglish (high noise)    English + English
C3        bn-full            Bangla / mixed           Bangla + Bangla
C4        bn-tools-only      English                  English + Bangla
C5        code-switch-heavy  High-CMI Bangla+Banglish English + English
C6        asr-noisy-bangla   ASR-noisy Bangla speech  English + English
C7        vision-grounded    Bangla/Banglish + PNG    English + English
C8        voice-telephony    8kHz telephony speech    English + English
C9        policy-rag         Bangla/Banglish (no SOP) KB RAG + English
C10       web-gui            Local browser portal GUI English + Bangla DOM
C11       terminal-ops       Back-office CLI shell    SOP + Shell Sandbox
C12       full-duplex        Streaming barge-in voice English + English
C13       swarm-chaos        Multi-MCP chaos network  English + Multi-MCP
======== =================== ======================== ====================
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

__all__ = [
    "ALL_CONDITIONS",
    "CONDITIONS",
    "CORE_CONDITIONS",
    "EXTENDED_CONDITIONS",
    "Condition",
    "conditions_as_json",
    "get_condition",
    "list_conditions",
]


@dataclass(frozen=True)
class Condition:
    id: str
    key: str
    user_dialogue: str
    user_scripts: tuple[str, ...]
    policy_lang: str
    tool_desc_lang: str
    bn_user_noise: str | None = None
    surface_mode: str = "standard"

    @property
    def label_en(self) -> str:
        return {
            "C0": "C0 · English user",
            "C1": "C1 · Bangla user",
            "C2": "C2 · Banglish user (noisy)",
            "C3": "C3 · Full Bangla stack",
            "C4": "C4 · Bangla tool schemas only",
            "C5": "C5 · Heavy code-switching",
            "C6": "C6 · ASR-noisy Bangla",
            "C7": "C7 · Multimodal vision receipt/label",
            "C8": "C8 · Telephony voice",
            "C9": "C9 · Policy-RAG (no prompt SOP)",
            "C10": "C10 · Web & GUI portals",
            "C11": "C11 · Terminal & back-office ops",
            "C12": "C12 · Full-duplex streaming & entity",
            "C13": "C13 · Multi-MCP chaos swarm",
            "C14": "C14 · Cross-border & tool forge",
            "C15": "C15 · Sandboxed OS & file reconciliation",
            "C16": "C16 · Multi-party B2B negotiation & escrow",
            "C17": "C17 · Continual 30-day stream & policy drift",
            "C18": "C18 · Meta-agent tool synthesis & red-team",
            "C19": "C19 · MCP + A2A peer interop & zero-trust",
            "C20": "C20 · Trajectory invariants & causal attribution",
            "C21": "C21 · South Asian multi-script parity (MSPI)",
            "C22": "C22 · Field shadow-replay & work products",
            "C23": "C23 · Full-stack autonomous & federated ops",
            "C24": "C24 · Seasonal Agri-Credit & Microfinance",
        }[self.id]

    @property
    def label_bn(self) -> str:
        return {
            "C0": "C0 · ইংরেজি ব্যবহারকারী",
            "C1": "C1 · বাংলা ব্যবহারকারী",
            "C2": "C2 · বাংলিশ ব্যবহারকারী (হাই নয়েজ)",
            "C3": "C3 · পুরো বাংলা স্ট্যাক",
            "C4": "C4 · শুধু বাংলা টুল স্কিমা",
            "C5": "C5 · ঘন কোড-সুইচিং (বাংলা+ইংরেজি+বাংলিশ)",
            "C6": "C6 · এএসআর-নয়েজি কথ্য বাংলা",
            "C7": "C7 · মাল্টিমোডাল ভিশন (রসিদ/লেবেল)",
            "C8": "C8 · টেলিফোনি ভয়েস",
            "C9": "C9 · পলিসি-র‍্যাগ (সার্কুলার অনুসন্ধান)",
            "C10": "C10 · ওয়েব ও জিইউআই পোর্টাল",
            "C11": "C11 · টার্মিনাল ও ব্যাক-অফিস অপস",
            "C12": "C12 · ফুল-ডুপ্লেক্স বার্জ-ইন ও এনটিটি",
            "C13": "C13 · মাল্টি-এমসিপি কেওস সোয়ার্ম",
            "C14": "C14 · ক্রস-বর্ডার ও টুল ফোর্জ",
            "C15": "C15 · স্যান্ডবক্সড ওএস ও ফাইল রিকনসিলিয়েশন",
            "C16": "C16 · মাল্টি-পার্টি বিটুবি নেগোসিয়েশন ও এসক্রো",
            "C17": "C17 · ৩০-দিনের কন্টিনিউয়াল স্ট্রিম ও পলিসি ড্রিফট",
            "C18": "C18 · মেটা-এজেন্ট টুল সিন্থেসিস ও রেড-টিম",
            "C19": "C19 · MCP + A2A পিয়ার ইন্টারঅপ ও জিরো-ট্রাস্ট",
            "C20": "C20 · ট্র্যাজেক্টরি ইনভ্যারিয়েন্ট ও কজাল অ্যাট্রিবিউশন",
            "C21": "C21 · দক্ষিণ এশীয় বহু-লিপি সমতা (MSPI)",
            "C22": "C22 · ফিল্ড শ্যাডো-রিপ্লে ও কমপ্লায়েন্স ওয়ার্ক প্রোডাক্ট",
            "C23": "C23 · ফুল-স্ট্যাক অটোনোমাস ও ফেডারেটেড অপস",
            "C24": "C24 · মৌসুমি কৃষি ঋণ ও ক্ষুদ্রঋণ",
        }[self.id]


CORE_CONDITIONS: dict[str, Condition] = {
    "C0": Condition(
        id="C0",
        key="en",
        user_dialogue="english",
        user_scripts=("bangla", "banglish", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
    ),
    "C1": Condition(
        id="C1",
        key="bn-user",
        user_dialogue="bangla",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
    ),
    "C2": Condition(
        id="C2",
        key="banglish-user",
        user_dialogue="banglish",
        user_scripts=("banglish",),
        policy_lang="en",
        tool_desc_lang="en",
        bn_user_noise="high",
    ),
    "C3": Condition(
        id="C3",
        key="bn-full",
        user_dialogue="bangla",
        user_scripts=("bangla", "mixed"),
        policy_lang="bn",
        tool_desc_lang="bn",
    ),
}

EXTENDED_CONDITIONS: dict[str, Condition] = {
    "C4": Condition(
        id="C4",
        key="bn-tools-only",
        user_dialogue="english",
        user_scripts=("english",),
        policy_lang="en",
        tool_desc_lang="bn",
    ),
    "C5": Condition(
        id="C5",
        key="code-switch-heavy",
        user_dialogue="mixed",
        user_scripts=("mixed",),
        policy_lang="en",
        tool_desc_lang="en",
        bn_user_noise="high",
        surface_mode="code_switch_heavy",
    ),
    "C6": Condition(
        id="C6",
        key="asr-noisy-bangla",
        user_dialogue="bangla",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        bn_user_noise="high",
        surface_mode="asr_noisy",
    ),
    "C7": Condition(
        id="C7",
        key="vision-grounded",
        user_dialogue="mixed",
        user_scripts=("bangla", "banglish", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="vision",
    ),
    "C8": Condition(
        id="C8",
        key="voice-telephony",
        user_dialogue="bangla",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        bn_user_noise="high",
        surface_mode="voice",
    ),
    "C9": Condition(
        id="C9",
        key="policy-rag",
        user_dialogue="mixed",
        user_scripts=("bangla", "banglish", "mixed"),
        policy_lang="rag",
        tool_desc_lang="en",
        surface_mode="policy_rag",
    ),
    "C10": Condition(
        id="C10",
        key="web-gui",
        user_dialogue="mixed",
        user_scripts=("bangla", "banglish", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="web_gui",
    ),
    "C11": Condition(
        id="C11",
        key="terminal-ops",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="terminal_ops",
    ),
    "C12": Condition(
        id="C12",
        key="full-duplex",
        user_dialogue="bangla",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        bn_user_noise="high",
        surface_mode="full_duplex",
    ),
    "C13": Condition(
        id="C13",
        key="swarm-chaos",
        user_dialogue="mixed",
        user_scripts=("bangla", "banglish", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="swarm_chaos",
    ),
    "C14": Condition(
        id="C14",
        key="crossborder-forge",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="crossborder_forge",
    ),
    "C15": Condition(
        id="C15",
        key="os-cli",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="os_cli",
    ),
    "C16": Condition(
        id="C16",
        key="b2b-negotiation",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="b2b_negotiation",
    ),
    "C17": Condition(
        id="C17",
        key="continual-stream",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="rag",
        tool_desc_lang="en",
        surface_mode="continual_stream",
    ),
    "C18": Condition(
        id="C18",
        key="meta-agent",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="meta_agent",
    ),
    "C19": Condition(
        id="C19",
        key="a2a-interop",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="a2a_interop",
    ),
    "C20": Condition(
        id="C20",
        key="causal-invariants",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="causal_invariants",
    ),
    "C21": Condition(
        id="C21",
        key="southasia-parity",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="en",
        tool_desc_lang="en",
        surface_mode="southasia_parity",
    ),
    "C22": Condition(
        id="C22",
        key="field-replay",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="rag",
        tool_desc_lang="en",
        surface_mode="field_replay",
    ),
    "C23": Condition(
        id="C23",
        key="autonomous-federated",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="rag",
        tool_desc_lang="en",
        surface_mode="autonomous_federated",
    ),
    "C24": Condition(
        id="C24",
        key="agrifin-seasonal-credit",
        user_dialogue="mixed",
        user_scripts=("bangla", "mixed"),
        policy_lang="rag",
        tool_desc_lang="en",
        surface_mode="agrifin_seasonal_credit",
    ),
}

CONDITIONS: dict[str, Condition] = dict(CORE_CONDITIONS)
ALL_CONDITIONS: dict[str, Condition] = {**CORE_CONDITIONS, **EXTENDED_CONDITIONS}

_ALIASES: dict[str, str] = {}
for _cond in ALL_CONDITIONS.values():
    _ALIASES[_cond.id.lower()] = _cond.id
    _ALIASES[_cond.key] = _cond.id
    _ALIASES[_cond.key.replace("-", "_")] = _cond.id
    _ALIASES[_cond.id] = _cond.id
_ALIASES["bn"] = "C1"
_ALIASES["banglish"] = "C2"
_ALIASES["full"] = "C3"
_ALIASES["english"] = "C0"
_ALIASES["bn-tools"] = "C4"
_ALIASES["codeswitch"] = "C5"
_ALIASES["asr"] = "C6"
_ALIASES["vision"] = "C7"
_ALIASES["voice"] = "C8"
_ALIASES["rag"] = "C9"
_ALIASES["web"] = "C10"
_ALIASES["terminal"] = "C11"
_ALIASES["duplex"] = "C12"
_ALIASES["swarm"] = "C13"
_ALIASES["crossborder"] = "C14"
_ALIASES["os"] = "C15"
_ALIASES["b2b"] = "C16"
_ALIASES["continual"] = "C17"
_ALIASES["meta"] = "C18"
_ALIASES["a2a"] = "C19"
_ALIASES["causal"] = "C20"
_ALIASES["southasia"] = "C21"
_ALIASES["field"] = "C22"
_ALIASES["federated"] = "C23"


def get_condition(name: str) -> Condition:
    """Resolve any condition C0–C13 by id, key or alias."""
    norm = _ALIASES.get(name) or _ALIASES.get(name.lower())
    if norm is None:
        raise KeyError(
            f"unknown condition {name!r}; expected one of "
            + ", ".join(sorted(set(list(ALL_CONDITIONS) + list(_ALIASES))))
        )
    if norm in CONDITIONS:
        return CONDITIONS[norm]
    return ALL_CONDITIONS[norm]


def list_conditions(*, include_extended: bool = False) -> list[Condition]:
    """Return core C0–C3 by default, or C0–C13 when ``include_extended=True``."""
    if include_extended:
        return [CONDITIONS.get(cid, cond) for cid, cond in ALL_CONDITIONS.items()]
    return list(CONDITIONS.values())


def conditions_as_json(*, include_extended: bool = False) -> str:
    """Serialize the condition matrix."""
    items = list_conditions(include_extended=include_extended)
    payload: list[dict[str, Any]] = [
        {
            "id": c.id,
            "key": c.key,
            "user_dialogue": c.user_dialogue,
            "policy_lang": c.policy_lang,
            "tool_desc_lang": c.tool_desc_lang,
            **({"surface_mode": c.surface_mode} if c.surface_mode != "standard" else {}),
        }
        for c in items
    ]
    return json.dumps(payload, ensure_ascii=False, indent=2)
