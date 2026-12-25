"""Generate tools/app.ico (a 32x32 gradient icon) using only the stdlib.

Cosmetic only: gives the Desktop/Start-menu shortcuts a nicer icon than the
default wscript.exe one. Run: uv run python tools/make_icon.py
"""

from __future__ import annotations

import struct
from pathlib import Path

SIZE = 32


def _lerp(a: int, b: int, t: float) -> int:
    return round(a + (b - a) * t)


def build_ico() -> bytes:
    # Indigo (#4f46e5) -> teal (#14b8a6) diagonal gradient.
    c0 = (0xE5, 0x46, 0x4F)  # BGR
    c1 = (0xA6, 0xB8, 0x14)

    # XOR pixel data: 32-bit BGRA, bottom-up.
    rows: list[bytes] = []
    for y in range(SIZE):
        row = bytearray()
        for x in range(SIZE):
            t = (x + (SIZE - 1 - y)) / (2 * (SIZE - 1))
            b = _lerp(c0[0], c1[0], t)
            g = _lerp(c0[1], c1[1], t)
            r = _lerp(c0[2], c1[2], t)
            row += bytes((b, g, r, 0xFF))  # fully opaque
        rows.append(bytes(row))
    xor = b"".join(reversed(rows))  # bottom-up

    # AND mask: 1 bit/pixel, rows padded to 4 bytes. All zero = fully opaque.
    and_row = b"\x00" * 4  # 32 bits = 4 bytes, already 4-aligned
    and_mask = and_row * SIZE

    # BITMAPINFOHEADER: height is doubled (XOR + AND).
    bih = struct.pack(
        "<IiiHHIIiiII",
        40,
        SIZE,
        SIZE * 2,
        1,
        32,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    image = bih + xor + and_mask

    # ICONDIR + one ICONDIRENTRY.
    icondir = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack(
        "<BBBBHHII",
        SIZE,
        SIZE,
        0,
        0,
        1,
        32,
        len(image),
        6 + 16,
    )
    return icondir + entry + image


def main() -> None:
    out = Path(__file__).resolve().parent / "app.ico"
    out.write_bytes(build_ico())
    print(f"wrote {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
