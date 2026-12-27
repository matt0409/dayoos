#!/usr/bin/env python3
"""Generate Dayo OS branding PNGs deterministically (stdlib only).

Writes:
  branding/grub-theme/background.png   (1920x1080, GRUB menu backdrop)
  branding/wallpaper.png               (1920x1080, desktop wallpaper)
Original geometric artwork in the Dayo palette: midnight gradient,
cyan/violet glow. Re-run to regenerate; output is byte-deterministic.
"""

import struct
import zlib
from pathlib import Path

W, H = 1920, 1080


def _gradient(x, y):
    # Diagonal midnight -> deep blue, violet glow upper-right, cyan lower-left.
    t = (x + y) / (W + H)
    r = int(5 + (10 - 5) * t)
    g = int(9 + (27 - 9) * t)
    b = int(27 + (77 - 27) * t)
    dc = ((x - 300) ** 2 + (y - (H - 250)) ** 2) ** 0.5
    glow_c = max(0.0, 1.0 - dc / 900.0) * 60
    b = min(255, int(b + glow_c))
    g = min(255, int(g + glow_c * 0.7))
    dv = ((x - (W - 350)) ** 2 + (y - 220) ** 2) ** 0.5
    glow_v = max(0.0, 1.0 - dv / 1000.0) * 70
    r = min(255, int(r + glow_v * 0.55))
    b = min(255, int(b + glow_v * 0.45))
    return r, g, b


def _png(path, pixel_fn):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        for x in range(W):
            raw.extend(pixel_fn(x, y))
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    Path(path).write_bytes(png)
    return len(png)


def main():
    root = Path(__file__).resolve().parents[1] / "branding"
    (root / "grub-theme").mkdir(parents=True, exist_ok=True)
    n1 = _png(root / "grub-theme" / "background.png", _gradient)
    n2 = _png(root / "wallpaper.png", _gradient)
    print(f"background.png {n1} bytes; wallpaper.png {n2} bytes")


if __name__ == "__main__":
    main()
