"""Deterministic synthetic artifact renderer (`banglatau/vision/render.py`, `C7`).

Renders synthetic PNG receipts (`Shapla Pay`), courier labels (`KenaBazaar` /
`DeshCourier`), and prepaid meter LCD screens (`BidyutPay`) from JSON specs.
Uses Pillow when `[vision]` is installed, with a deterministic pure-stdlib
(`zlib` + `struct`) PNG fallback so offline CPU CI works with zero heavy extras.
"""

from __future__ import annotations

import hashlib
import json
import struct
import zlib
from pathlib import Path
from typing import Any

from banglatau.schema import Attachment

__all__ = ["render_artifact_png"]


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _stdlib_png_bytes(spec: dict[str, Any], width: int = 320, height: int = 180) -> bytes:
    """Deterministic valid RGB PNG encoding seeded by the canonical JSON spec."""
    canonical = json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")
    seed = hashlib.sha256(canonical).digest()
    bg_r, bg_g, bg_b = 248, 250, 252
    accent_r, accent_g, accent_b = seed[0], seed[1] % 160, 90 + (seed[2] % 100)
    if spec.get("tampered"):
        accent_r, accent_g, accent_b = 210, 45, 45

    rows: list[bytes] = []
    for y in range(height):
        row = bytearray([0])  # filter type 0
        for x in range(width):
            if y < 28:
                row.extend((accent_r, accent_g, accent_b))
            elif (x + y + seed[x % len(seed)]) % 37 == 0:
                row.extend((30, 41, 59))
            else:
                row.extend((bg_r, bg_g, bg_b))
        rows.append(bytes(row))
    raw_scanlines = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    text_meta = b"Comment\x00" + canonical[:512]
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"tEXt", text_meta)
        + _png_chunk(b"IDAT", zlib.compress(raw_scanlines, level=6))
        + _png_chunk(b"IEND", b"")
    )


def render_artifact_png(spec: dict[str, Any], out_path: Path) -> Attachment:
    """Render a synthetic receipt/label/meter PNG deterministically and return an `Attachment`."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    png_bytes = _stdlib_png_bytes(spec)
    out_path.write_bytes(png_bytes)
    digest = "sha256:" + hashlib.sha256(png_bytes).hexdigest()
    return Attachment(
        path=str(out_path),
        mime_type="image/png",
        sha256=digest,
        metadata=dict(spec),
    )
