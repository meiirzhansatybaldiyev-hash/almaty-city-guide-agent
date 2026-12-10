"""Render the PWA PNG icons (192, 512, maskable) from the same shapes as icons/icon.svg.

    python scripts/make_icons.py

Pure Python (zlib only), so no image library is needed.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "guide" / "static" / "icons"
BG, SUN, SNOW, PEAK = (0x3F, 0x7D, 0x6E), (0xF3, 0xDC, 0xA2), (0xF6, 0xF4, 0xEF), (0xCF, 0xE3, 0xDB)
MOUNTAINS = [(40, 400), (196, 182), (268, 282), (330, 214), (472, 410), (40, 410)]
CAPS = [[(196, 182), (232, 232), (214, 226), (196, 246), (176, 226), (160, 232)],
        [(330, 214), (356, 250), (340, 246), (326, 262), (312, 246)]]


def inside(x: float, y: float, poly: list[tuple[int, int]]) -> bool:
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def color(x: float, y: float, rounded: bool) -> tuple[int, int, int, int]:
    r = 112
    if rounded:
        cx, cy = min(max(x, r), 512 - r), min(max(y, r), 512 - r)
        if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
            return (0, 0, 0, 0)
    for poly in CAPS:
        if inside(x, y, poly):
            return (*PEAK, 255)
    if inside(x, y, MOUNTAINS):
        return (*SNOW, 255)
    if (x - 356) ** 2 + (y - 164) ** 2 <= 46 ** 2:
        return (*SUN, 255)
    return (*BG, 255)


def render(size: int, rounded: bool, pad: float = 0.0) -> bytes:
    rows = []
    s = 512 / size
    for j in range(size):
        row = bytearray([0])
        for i in range(size):
            # maskable icons keep the art inside the 80% safe zone
            x = ((i + 0.5) * s - 256) / (1 - pad) + 256
            y = ((j + 0.5) * s - 256) / (1 - pad) + 256
            row += bytes(color(x, y, rounded) if 0 <= x <= 512 and 0 <= y <= 512 else (*BG, 255))
        rows.append(bytes(row))
    raw = zlib.compress(b"".join(rows), 9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "icon-192.png").write_bytes(render(192, True))
    (OUT / "icon-512.png").write_bytes(render(512, True))
    (OUT / "maskable-512.png").write_bytes(render(512, False, pad=0.2))
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
