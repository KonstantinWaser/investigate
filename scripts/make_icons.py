"""Draws the app icons into src/investigate/icons/ (pure Python, no imaging library).

A paper-colored magnifying glass on an ink-blue tile, the accent of the Case desk look.
Run: python scripts/make_icons.py
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

INK = (0x23, 0x50, 0x8A)
PAPER = (0xFB, 0xFA, 0xF5)
OUT = Path(__file__).resolve().parent.parent / "src" / "investigate" / "icons"
SS = 4  # samples per pixel side


def _segment_distance(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _glass(u, v):
    """True where the magnifier is, in unit-square coordinates (glass scaled to the safe zone)."""
    ring = abs(math.hypot(u - 0.44, v - 0.44) - 0.20) <= 0.045
    handle = _segment_distance(u, v, 0.60, 0.60, 0.77, 0.77) <= 0.055
    return ring or handle


def render(size: int, *, rounded: bool, inset: float = 0.0) -> bytes:
    """RGBA bytes. `inset` shrinks the glass toward the center for maskable icons."""
    radius = 0.22
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            tile = glass = 0
            for sy in range(SS):
                for sx in range(SS):
                    u = (x + (sx + 0.5) / SS) / size
                    v = (y + (sy + 0.5) / SS) / size
                    inside = True
                    if rounded:
                        cx, cy = min(max(u, radius), 1 - radius), min(max(v, radius), 1 - radius)
                        inside = math.hypot(u - cx, v - cy) <= radius
                    if inside:
                        tile += 1
                        gu, gv = (u - 0.5) / (1 - inset) + 0.5, (v - 0.5) / (1 - inset) + 0.5
                        if _glass(gu, gv):
                            glass += 1
            n = SS * SS
            if tile == 0:
                row += bytes((0, 0, 0, 0))
                continue
            mix = glass / tile
            rgb = [round(INK[i] * (1 - mix) + PAPER[i] * mix) for i in range(3)]
            row += bytes((*rgb, round(255 * tile / n)))
        rows.append(bytes(row))
    return _png(size, rows)


def _png(size: int, rows: list[bytes]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = b"".join(b"\0" + r for r in rows)
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _ico(png: bytes, size: int) -> bytes:
    entry = struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(png), 22)
    return struct.pack("<HHH", 0, 1, 1) + entry + png


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    png32 = render(32, rounded=True)
    (OUT / "icon-32.png").write_bytes(png32)
    (OUT / "favicon.ico").write_bytes(_ico(png32, 32))
    (OUT / "icon-192.png").write_bytes(render(192, rounded=True))
    (OUT / "icon-512.png").write_bytes(render(512, rounded=True))
    (OUT / "icon-maskable-512.png").write_bytes(render(512, rounded=False, inset=0.3))
    (OUT / "apple-touch-icon.png").write_bytes(render(180, rounded=False, inset=0.1))


if __name__ == "__main__":
    main()
