"""Banglish realism engine (lexicon + deterministic transforms)."""

from banglatau.realism.engine import (
    ADDRESS_MARKERS,
    BanglaRealismEngine,
    RealismProfile,
    address_form_of,
    bangla_digits,
    detect_script,
    script_ratio,
    to_ascii_digits,
)
from banglatau.realism.lexicon import LEXICON, variant_count, variants_for

__all__ = [
    "ADDRESS_MARKERS",
    "LEXICON",
    "BanglaRealismEngine",
    "RealismProfile",
    "address_form_of",
    "bangla_digits",
    "detect_script",
    "script_ratio",
    "to_ascii_digits",
    "variant_count",
    "variants_for",
]
