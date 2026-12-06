"""Cross-Script South Asian Parity & MSPI Engine (`banglatau/multilingual/`, `v18.0`)."""

from banglatau.multilingual.parity import (
    SOUTH_ASIAN_LOCALES,
    MSPIReport,
    compute_mspi,
    normalize_south_asian_text,
    render_isomorphic_utterance,
)

__all__ = [
    "SOUTH_ASIAN_LOCALES",
    "MSPIReport",
    "compute_mspi",
    "normalize_south_asian_text",
    "render_isomorphic_utterance",
]
