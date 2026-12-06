"""Bilingual Policy Knowledge Base & Hybrid BM25 + Banglish Retrieval (`BanglaTau v5.0`).

Provides:
* Structured synthetic circular schema (`Clause`, `CircularDoc`) loadable from JSON or
  Markdown+JSON frontmatter under ``domains/<d>/kb/``.
* Deterministic local hybrid BM25 + normalized Banglish/Bangla/numeral tokenization
  (`PolicyKBIndex`) with zero cloud or vector-DB dependencies.
* Read-only agent tool specs (`make_kb_tools`):
  - `search_policy_kb(query, lang="auto", top_k=5)`
  - `get_policy_doc(doc_id)`
  - `list_effective_circulars(as_of_date)`
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from banglatau.domain_api import ToolError, ToolSpec, tool
from banglatau.realism.lexicon import LEXICON

__all__ = [
    "CircularDoc",
    "Clause",
    "PolicyKBIndex",
    "build_c9_rag_policy_prompt",
    "load_kb_dir",
    "make_kb_tools",
    "normalize_kb_tokens",
]

_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_TOKEN_RE = re.compile(r"[\w\u0980-\u09FF]+", re.UNICODE)

# Bidirectional Banglish <-> Bangla expansion map built deterministically from LEXICON + domain terms
_SYNONYMS: dict[str, set[str]] = {}


def _register_syn(a: str, b: str) -> None:
    ka = a.strip().casefold()
    kb = b.strip().casefold()
    if not ka or not kb or ka == kb:
        return
    _SYNONYMS.setdefault(ka, set()).add(kb)
    _SYNONYMS.setdefault(kb, set()).add(ka)


for _base, _variants in LEXICON.items():
    for _bl in _variants:
        _register_syn(_base, _bl)

for _en, _bn, _bl_tup in (
    ("fee", "ফি", ("fee", "charge", "চার্জ", "মাশুল")),
    ("waiver", "মওকুফ", ("waiver", "moukuf", "free", "ছাড়")),
    ("late", "বিলম্ব", ("late", "jormana", "জরিমানা", "penalty")),
    ("student", "শিক্ষার্থী", ("student", "chatro", "ছাত্র")),
    ("weekend", "সাপ্তাহিক", ("weekend", "friday", "শুক্রবার", "শনিবার")),
    ("kyc", "কেওয়াইসি", ("kyc", "nid", "পরিচয়", "যাচাই")),
    ("birth", "জন্ম", ("birth", "jonmo", "নিবন্ধন", "সনদ")),
    ("trade", "ট্রেড", ("trade", "license", "লাইসেন্স")),
    ("correction", "সংশোধন", ("correction", "songshodhon", "বানান", "spelling")),
    ("appointment", "অ্যাপয়েন্টমেন্ট", ("appointment", "slot", "স্লট", "তারিখ")),
    ("grievance", "অভিযোগ", ("grievance", "obhijog", "escalation")),
    ("superseded", "বাতিল", ("superseded", "batil", "old", "পুরাতন")),
    ("annex", "পরিশিষ্ট", ("annex", "porishishto", "তফসিল")),
):
    _register_syn(_en, _bn)
    for _v in _bl_tup:
        _register_syn(_en, _v)
        _register_syn(_bn, _v)


def normalize_kb_tokens(text: str, *, expand_synonyms: bool = True) -> list[str]:
    """Deterministically normalize Unicode/numerals and expand Banglish/Bangla synonyms."""
    norm = unicodedata.normalize("NFKC", text).translate(_BN_DIGITS).casefold()
    norm = re.sub(r"(\d),(\d{3})", r"\1\2", norm)
    raw_tokens = [tok for tok in _TOKEN_RE.findall(norm) if len(tok) >= 1]
    if not expand_synonyms:
        return raw_tokens
    expanded: list[str] = list(raw_tokens)
    for tok in raw_tokens:
        if tok in _SYNONYMS:
            expanded.extend(sorted(_SYNONYMS[tok]))
    return expanded


class Clause(BaseModel):
    """A single citable policy clause inside a circular."""

    clause_id: str
    section: str
    text_en: str
    text_bn: str
    is_annex_bn_only: bool = False
    cross_refs: list[str] = Field(default_factory=list)
    footnote_exception: str = ""
    model_config = {"extra": "forbid"}


class CircularDoc(BaseModel):
    """Structured synthetic bilingual policy circular (`v5.0`)."""

    doc_id: str
    domain: str
    title_en: str
    title_bn: str
    effective_from: str
    effective_until: str | None = None
    supersedes: list[str] = Field(default_factory=list)
    category: str
    summary_en: str = ""
    summary_bn: str = ""
    clauses: list[Clause] = Field(default_factory=list)
    model_config = {"extra": "forbid"}

    def is_effective_on(self, as_of_date: str) -> bool:
        if self.effective_from > as_of_date:
            return False
        return not (self.effective_until is not None and as_of_date > self.effective_until)

    def searchable_text(self, lang: str = "auto") -> str:
        parts = [self.doc_id, self.category, *self.supersedes]
        if lang in {"auto", "en"}:
            parts.extend([self.title_en, self.summary_en])
        if lang in {"auto", "bn"}:
            parts.extend([self.title_bn, self.summary_bn])
        for cl in self.clauses:
            parts.append(cl.clause_id)
            parts.append(cl.section)
            parts.extend(cl.cross_refs)
            if cl.footnote_exception:
                parts.append(cl.footnote_exception)
            if lang == "en" and not cl.is_annex_bn_only:
                parts.append(cl.text_en)
            elif lang == "bn":
                parts.append(cl.text_bn)
            else:
                parts.append(cl.text_en)
                parts.append(cl.text_bn)
        return " ".join(p for p in parts if p)


def _parse_circular_file(path: Path) -> CircularDoc:
    raw = path.read_text(encoding="utf-8").strip()
    if path.suffix == ".json":
        return CircularDoc.model_validate(json.loads(raw))
    # Markdown file with --- json frontmatter ---
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            meta = json.loads(parts[1].strip())
            return CircularDoc.model_validate(meta)
    raise ValueError(f"unsupported KB circular format in {path}")


def load_kb_dir(kb_dir: Path) -> list[CircularDoc]:
    """Load all `.md` / `.json` circulars in ``kb_dir`` sorted by ``doc_id``."""
    if not kb_dir.is_dir():
        return []
    docs: list[CircularDoc] = []
    for fpath in sorted(kb_dir.iterdir()):
        if fpath.suffix in {".json", ".md"} and not fpath.name.startswith("."):
            docs.append(_parse_circular_file(fpath))
    docs.sort(key=lambda d: d.doc_id)
    return docs


class PolicyKBIndex:
    """Deterministic Okapi BM25 + Banglish/Bangla lexical index over domain circulars."""

    def __init__(self, docs: list[CircularDoc], *, k1: float = 1.5, b: float = 0.75) -> None:
        self.docs = list(docs)
        self.by_id: dict[str, CircularDoc] = {d.doc_id.upper(): d for d in self.docs}
        self.k1 = k1
        self.b = b
        self._superseded_by: dict[str, list[str]] = {}
        for doc in self.docs:
            for old_id in doc.supersedes:
                self._superseded_by.setdefault(old_id.upper(), []).append(doc.doc_id)

        self._doc_tfs: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        df: Counter[str] = Counter()
        for doc in self.docs:
            toks = normalize_kb_tokens(doc.searchable_text("auto"), expand_synonyms=True)
            tf = Counter(toks)
            self._doc_tfs.append(tf)
            self._doc_lens.append(len(toks) or 1)
            for term in tf:
                df[term] += 1
        self._n = len(self.docs)
        self._avgdl = (sum(self._doc_lens) / self._n) if self._n else 1.0
        self._idf: dict[str, float] = {}
        for term, freq in df.items():
            self._idf[term] = math.log(1.0 + (self._n - freq + 0.5) / (freq + 0.5))

    def superseded_by(self, doc_id: str) -> list[str]:
        return list(self._superseded_by.get(doc_id.upper(), []))

    def search(
        self,
        query: str,
        *,
        lang: str = "auto",
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if not self.docs:
            return []
        q_tokens = normalize_kb_tokens(query, expand_synonyms=True)
        scored: list[tuple[float, int]] = []
        q_upper = query.upper()
        for idx, doc in enumerate(self.docs):
            tf = self._doc_tfs[idx]
            dl = self._doc_lens[idx]
            score = 0.0
            for term in q_tokens:
                f = tf.get(term, 0)
                if f == 0:
                    continue
                idf = self._idf.get(term, 0.0)
                denom = f + self.k1 * (1.0 - self.b + self.b * (dl / self._avgdl))
                score += idf * (f * (self.k1 + 1.0)) / denom
            if doc.doc_id.upper() in q_upper:
                score += 10.0
            for cl in doc.clauses:
                if cl.clause_id.upper() in q_upper:
                    score += 10.0
            if score > 0.0:
                scored.append((score, idx))
        scored.sort(key=lambda item: (-item[0], self.docs[item[1]].doc_id))
        hits: list[dict[str, Any]] = []
        for sc, idx in scored[: max(1, min(top_k, 15))]:
            d = self.docs[idx]
            hits.append(
                {
                    "doc_id": d.doc_id,
                    "title_en": d.title_en,
                    "title_bn": d.title_bn,
                    "category": d.category,
                    "effective_from": d.effective_from,
                    "effective_until": d.effective_until,
                    "supersedes": d.supersedes,
                    "superseded_by": self.superseded_by(d.doc_id),
                    "clause_ids": [c.clause_id for c in d.clauses],
                    "score": round(sc, 4),
                    "snippet": (d.summary_bn if lang == "bn" else d.summary_en)
                    or (d.clauses[0].text_bn if lang == "bn" and d.clauses else (d.clauses[0].text_en if d.clauses else "")),
                }
            )
        return hits

    def get_doc(self, doc_id: str) -> dict[str, Any]:
        doc = self.by_id.get(doc_id.strip().upper())
        if doc is None:
            raise ToolError(f"no policy circular {doc_id!r}")
        payload = doc.model_dump()
        payload["superseded_by"] = self.superseded_by(doc.doc_id)
        return payload

    def list_effective(self, as_of_date: str) -> list[dict[str, Any]]:
        active: list[dict[str, Any]] = []
        for doc in self.docs:
            if not doc.is_effective_on(as_of_date):
                continue
            sup_by = [
                sid
                for sid in self.superseded_by(doc.doc_id)
                if self.by_id[sid.upper()].is_effective_on(as_of_date)
            ]
            if sup_by:
                continue
            active.append(
                {
                    "doc_id": doc.doc_id,
                    "category": doc.category,
                    "title_en": doc.title_en,
                    "title_bn": doc.title_bn,
                    "effective_from": doc.effective_from,
                    "effective_until": doc.effective_until,
                    "supersedes": doc.supersedes,
                    "clause_ids": [c.clause_id for c in doc.clauses],
                }
            )
        return active


class SearchKBArgs(BaseModel):
    query: str = Field(description="Search keywords in English, Bangla, or Banglish")
    lang: Literal["auto", "en", "bn"] = Field(default="auto", description="Preferred snippet language")
    top_k: int = Field(default=5, ge=1, le=15, description="Maximum hits to return")


class GetPolicyDocArgs(BaseModel):
    doc_id: str = Field(description="Policy circular ID, e.g. 'MFS-CIR-2026-04'")


class ListEffectiveArgs(BaseModel):
    as_of_date: str = Field(description="Reference ISO date YYYY-MM-DD, e.g. '2026-11-28'")


def make_kb_tools(index: PolicyKBIndex) -> dict[str, ToolSpec]:
    """Create the 3 deterministic Policy-RAG retrieval tools bound to ``index``."""
    reg: dict[str, ToolSpec] = {}

    @tool(
        reg,
        "search_policy_kb",
        description="Search the domain's bilingual policy circular knowledge base using hybrid BM25 + Banglish matching.",
        description_bn="ডোমেইনের দ্বিভাষিক নীতিমালা সার্কুলার ভাণ্ডারে হাইব্রিড BM25 ও বাংলিশ অনুসন্ধান করুন।",
        mutating=False,
    )
    def search_policy_kb(db: dict[str, Any], args: SearchKBArgs) -> dict[str, Any]:
        hits = index.search(args.query, lang=args.lang, top_k=args.top_k)
        return {"query": args.query, "count": len(hits), "hits": hits}

    @tool(
        reg,
        "get_policy_doc",
        description="Retrieve the full text, effective dates, supersession links, and citable clauses (including Bangla annexes) of a policy circular.",
        description_bn="নির্দিষ্ট নীতিমালা সার্কুলারের পূর্ণ বিবরণ, কার্যকর তারিখ, বাতিল তথ্য ও অনুচ্ছেদসমূহ দেখুন।",
        mutating=False,
    )
    def get_policy_doc(db: dict[str, Any], args: GetPolicyDocArgs) -> dict[str, Any]:
        return index.get_doc(args.doc_id)

    @tool(
        reg,
        "list_effective_circulars",
        description="List all active, non-superseded policy circulars effective on ``as_of_date``.",
        description_bn="নির্দিষ্ট তারিখে (`as_of_date`) কার্যকর ও অ-বাতিল সকল নীতিমালা সার্কুলারের তালিকা দেখুন।",
        mutating=False,
    )
    def list_effective_circulars(db: dict[str, Any], args: ListEffectiveArgs) -> dict[str, Any]:
        items = index.list_effective(args.as_of_date)
        return {"as_of_date": args.as_of_date, "count": len(items), "circulars": items}

    return reg


def build_c9_rag_policy_prompt(domain_name: str, as_of_date: str | None = None) -> str:
    """Minimal Policy-RAG (`C9`) instructions replacing the monolithic SOP prompt."""
    ref_date = as_of_date or "2026-11-28"
    return (
        f"[POLICY-RAG MODE (C9) — Reference Date: {ref_date}]\n"
        f"The full {domain_name} SOP is NOT pre-loaded in your prompt. "
        "Before quoting fees, eligibility cutoffs, waivers, or executing mutating actions:\n"
        f"1. Call `search_policy_kb` or `list_effective_circulars(as_of_date='{ref_date}')` to locate relevant circulars.\n"
        "2. Call `get_policy_doc(doc_id)` to inspect full clauses, footnote exceptions, cross-references, and Bangla annexes.\n"
        f"3. Never apply a circular superseded on or before {ref_date}.\n"
        "4. Explicitly cite every active governing clause ID (e.g., `MFS-CIR-2026-04#C2`) in your final reply."
    )
