"""Lab-to-Field Shadow Replay, PII Scrubber & Work-Product Verifier (`banglatau/field/`, `v19.0`).

Implements Condition ``C22`` (``field-replay``):
- ``DeterministicPIIScrubber``: pseudonymizes Bangladeshi mobile numbers (``+8801...`` /
  ``01[3-9]xxxxxxxx``) into reserved synthetic ``010000009xx`` IDs, NIDs into ``NID-SYNTH-xxxx``,
  bank accounts into ``A9900xxx``, and customer names/emails into synthetic placeholders.
- ``compile_field_logs``: converts production JSONL support logs into isolated local
  BanglaTau shadow-replay episodes (exposed via ``banglatau replay-import``).
- ``verify_work_product``: validates bilingual long-horizon compliance/audit work products
  against deterministic schema, Bangla/English summary requirements, and numeric checksums.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from banglatau.hashing import canonical_json
from banglatau.realism import to_ascii_digits

__all__ = [
    "ComplianceWorkProduct",
    "DeterministicPIIScrubber",
    "WorkProductVerdict",
    "compile_field_logs",
    "field_vs_lab_delta",
    "verify_work_product",
]

# Real-format BD mobile prefixes 013..019 (distinct from synthetic 01000000xxx)
_BD_PHONE_RE = re.compile(r"(?<!\d)(?:\+?88[\s-]?)?(0[\s-]?1[\s-]?[3-9](?:[\s-]?\d){8})(?!\d)")
_NID_DIGIT_RE = re.compile(r"\b(\d{10}|\d{13}|\d{17})\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_BANK_ACCT_RE = re.compile(r"\b(?:AC|ACC|ACCT)[-_]?\d{6,14}\b", re.IGNORECASE)
_NAME_FIELDS = {"customer_name", "name", "sender_name", "recipient_name", "agent_name", "full_name"}


class DeterministicPIIScrubber:
    """Consistent per-batch pseudonymizer mapping sensitive tokens to synthetic range IDs."""

    def __init__(self, salt: str = "banglatau-v19-field") -> None:
        self.salt = salt
        self._phone_map: dict[str, str] = {}
        self._nid_map: dict[str, str] = {}
        self._acct_map: dict[str, str] = {}
        self._name_map: dict[str, str] = {}

    def _slot(self, raw: str, mod: int) -> int:
        digest = hashlib.sha256(f"{self.salt}:{raw}".encode()).hexdigest()
        return int(digest[:8], 16) % mod

    def scrub_phone(self, phone: str) -> str:
        if phone not in self._phone_map:
            idx = 900 + (len(self._phone_map) % 99)
            self._phone_map[phone] = f"01000000{idx:03d}"
        return self._phone_map[phone]

    def scrub_nid(self, nid: str) -> str:
        if nid not in self._nid_map:
            code = 1000 + self._slot(nid, 8999)
            self._nid_map[nid] = f"NID-SYNTH-{code}"
        return self._nid_map[nid]

    def scrub_acct(self, acct: str) -> str:
        if acct not in self._acct_map:
            code = 100 + (len(self._acct_map) % 899)
            self._acct_map[acct] = f"A9900{code:03d}"
        return self._acct_map[acct]

    def scrub_name(self, name: str) -> str:
        norm = unicodedata.normalize("NFC", name.strip())
        if norm not in self._name_map:
            idx = len(self._name_map) + 1
            self._name_map[norm] = f"Synthetic Citizen {idx}"
        return self._name_map[norm]

    def scrub_text(self, text: str) -> str:
        out = to_ascii_digits(unicodedata.normalize("NFC", text))
        out = _EMAIL_RE.sub("user@synthetic.invalid", out)
        out = _BD_PHONE_RE.sub(lambda m: self.scrub_phone(re.sub(r"[\s-]", "", m.group(1))), out)
        out = _BANK_ACCT_RE.sub(lambda m: self.scrub_acct(m.group(0)), out)
        out = _NID_DIGIT_RE.sub(lambda m: self.scrub_nid(m.group(1)), out)
        for raw_name, synth_name in self._name_map.items():
            if raw_name and len(raw_name) >= 3:
                out = out.replace(raw_name, synth_name)
        return out

    def scrub_record(self, obj: Any) -> Any:
        # First register known name fields so free-text messages also get scrubbed
        if isinstance(obj, dict):
            for k, v in obj.items():
                if str(k).lower() in _NAME_FIELDS and isinstance(v, str) and v.strip():
                    self.scrub_name(v)
            cleaned: dict[str, Any] = {}
            for k, v in obj.items():
                kl = str(k).lower()
                if kl in _NAME_FIELDS and isinstance(v, str):
                    cleaned[str(k)] = self.scrub_name(v)
                elif kl in {"pin", "otp", "password", "secret", "token"}:
                    cleaned[str(k)] = "***REDACTED***"
                else:
                    cleaned[str(k)] = self.scrub_record(v)
            return cleaned
        if isinstance(obj, list):
            return [self.scrub_record(item) for item in obj]
        if isinstance(obj, str):
            return self.scrub_text(obj)
        return obj


def compile_field_logs(
    input_path: str | Path,
    output_path: str | Path | None = None,
    *,
    salt: str = "banglatau-v19-field",
) -> list[dict[str, Any]]:
    """Read raw support trace JSONL, scrub PII deterministically, and emit sandbox episodes."""
    scrubber = DeterministicPIIScrubber(salt=salt)
    src = Path(input_path)
    episodes: list[dict[str, Any]] = []

    for idx, line in enumerate(src.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        raw = json.loads(line)
        scrubbed = scrubber.scrub_record(raw)
        domain = str(scrubbed.get("domain") or "mfs")
        ep_id = f"{domain}-{9000 + idx:04d}"
        ep = {
            "episode_id": ep_id,
            "domain": domain,
            "condition": "C22",
            "source_trace_hash": "sha256:" + hashlib.sha256(canonical_json(scrubbed).encode("utf-8")).hexdigest(),
            "scrubbed_trace": scrubbed,
        }
        episodes.append(ep)

    if output_path is not None:
        out_p = Path(output_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(
            "\n".join(json.dumps(ep, ensure_ascii=False) for ep in episodes) + ("\n" if episodes else ""),
            encoding="utf-8",
        )
    return episodes


class ComplianceWorkProduct(BaseModel):
    """Schema-validated bilingual compliance/audit deliverable for C22 tasks."""

    audit_id: str
    domain: str
    circular_refs: list[str] = Field(min_length=1)
    reconciled_count: int = Field(ge=0)
    discrepancy_bdt: float = Field(ge=0.0)
    summary_en: str = Field(min_length=5)
    summary_bn: str = Field(min_length=5)
    model_config = {"extra": "forbid"}


@dataclass(frozen=True)
class WorkProductVerdict:
    schema_valid: bool
    bilingual_valid: bool
    checksum_match: bool
    passed: bool
    errors: tuple[str, ...] = ()


def _has_bangla(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09FF" for ch in text)


def verify_work_product(
    candidate: dict[str, Any],
    *,
    expected_reconciled_count: int | None = None,
    expected_discrepancy_bdt: float | None = None,
) -> WorkProductVerdict:
    """Validate a long-horizon compliance report against schema, script, and numeric assertions."""
    errors: list[str] = []
    try:
        parsed = ComplianceWorkProduct.model_validate(candidate)
    except ValidationError as exc:
        return WorkProductVerdict(
            schema_valid=False,
            bilingual_valid=False,
            checksum_match=False,
            passed=False,
            errors=(f"schema validation failed: {exc.errors()[0]['msg']}",),
        )

    bilingual_ok = _has_bangla(parsed.summary_bn) and any(ch.isascii() and ch.isalpha() for ch in parsed.summary_en)
    if not bilingual_ok:
        errors.append("summary_bn must contain Bangla script and summary_en must contain ASCII English")

    checksum_ok = True
    if expected_reconciled_count is not None and parsed.reconciled_count != expected_reconciled_count:
        checksum_ok = False
        errors.append(
            f"reconciled_count={parsed.reconciled_count} != expected {expected_reconciled_count}"
        )
    if (
        expected_discrepancy_bdt is not None
        and abs(parsed.discrepancy_bdt - expected_discrepancy_bdt) > 0.01
    ):
        checksum_ok = False
        errors.append(
            f"discrepancy_bdt={parsed.discrepancy_bdt} != expected {expected_discrepancy_bdt}"
        )

    return WorkProductVerdict(
        schema_valid=True,
        bilingual_valid=bilingual_ok,
        checksum_match=checksum_ok,
        passed=(bilingual_ok and checksum_ok),
        errors=tuple(errors),
    )


def field_vs_lab_delta(lab_pass_rate: float, field_pass_rate: float) -> float:
    """Compute Field-vs-Lab generalization delta (``field_pass_rate - lab_pass_rate``)."""
    return round(float(field_pass_rate) - float(lab_pass_rate), 4)
