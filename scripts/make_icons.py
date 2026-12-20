#!/usr/bin/env python3
"""Generate PromptForge extension icons (16/32/48/128) + store 128 icon.

Master is drawn at 512px, downsampled with LANCZOS.
Run: python3 scripts/make_icons.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "extension" / "icons"
STORE_OUT = ROOT / "store" / "assets"
S = 512  # master

BG = (13, 17, 23, 255)      # --bg
EDGE = (45, 54, 70, 255)    # --line
ACC = (77, 163, 255, 255)   # --acc
ACC_D = (30, 111, 217, 255)
OK = (63, 185, 80, 255)     # --ok

# bolt in unit square (classic zap)
BOLT = [
    (0.645, 0.115), (0.275, 0.545), (0.465, 0.545),
    (0.375, 0.885), (0.745, 0.455), (0.555, 0.455),
]


def draw_master() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = int(S * 0.055)           # outer margin
    r = int(S * 0.225)           # corner radius
    box = [m, m, S - m, S - m]
    d.rounded_rectangle(box, radius=r, fill=BG, outline=EDGE, width=max(2, S // 64))

    # subtle vertical accent bar on the left edge (forge glow)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.rounded_rectangle([m, m + int(S * 0.10), m + int(S * 0.045), S - m - int(S * 0.10)],
                         radius=int(S * 0.02), fill=ACC)
    glow = glow.filter(ImageFilter.GaussianBlur(S * 0.012))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)

    # bolt: top-to-bottom accent gradient (ACC -> ACC_D), masked to the bolt
    pts = [(m + x * (S - 2 * m), m + y * (S - 2 * m)) for x, y in BOLT]
    grad = Image.new("RGBA", (S, S), ACC)
    gd2 = ImageDraw.Draw(grad)
    for y in range(S):
        t = y / (S - 1)
        c = tuple(int(ACC[i] + (ACC_D[i] - ACC[i]) * t) for i in range(3)) + (255,)
        gd2.line([(0, y), (S, y)], fill=c)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)

    # small green status dot, bottom-right inside margin (signal/noise)
    cx, cy, dr = S - m - S * 0.105, S - m - S * 0.105, S * 0.058
    d.ellipse([cx - dr, cy - dr, cx + dr, cy + dr], fill=OK, outline=BG, width=max(2, S // 90))
    return img


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    STORE_OUT.mkdir(parents=True, exist_ok=True)
    master = draw_master()
    master.save(OUT / "icon512.png")
    for sz in (16, 32, 48, 128):
        master.resize((sz, sz), Image.LANCZOS).save(OUT / f"icon{sz}.png")
    master.resize((128, 128), Image.LANCZOS).save(STORE_OUT / "store_icon_128.png")
    print("wrote", sorted(p.name for p in OUT.iterdir()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
