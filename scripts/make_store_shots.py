#!/usr/bin/env python3
"""Compose Chrome Web Store screenshots (1280x800, RGB PNG) from previews.

Run after scripts/preview_popup.py and scripts/preview_web.py.
Out: store/screenshots/01_popup.png, 02_web_write.png, 02_quick_message.png
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PREV = ROOT / "outputs" / "preview"
OUT = ROOT / "store" / "screenshots"

W, H = 1280, 800
BG_T, BG_B = (13, 17, 23), (22, 27, 34)
FG = (230, 237, 243)
DIM = (139, 152, 169)
ACC = (77, 163, 255)
LINE = (45, 54, 70)

F_BOLD = "/system/fonts/DroidSans-Bold.ttf"
F_REG = "/system/fonts/Roboto-Regular.ttf"
F_MONO = "/system/fonts/DroidSansMono.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def gradient_bg() -> Image.Image:
    im = Image.new("RGB", (W, H), BG_T)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(BG_T[i] + (BG_B[i] - BG_T[i]) * t) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    return im


def rounded(im: Image.Image, r: int = 16) -> Image.Image:
    im = im.convert("RGBA")
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], radius=r, fill=255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


def popup_panel(src: Path, width: int = 430, crop_h: int = 720, fade: int = 70) -> Image.Image:
    im = Image.open(src).convert("RGB")
    scale = width / im.size[0]
    h = int(im.size[1] * scale)
    im = im.resize((width, h), Image.LANCZOS)
    if h > crop_h:
        im = im.crop((0, 0, width, crop_h))
    else:
        crop_h = h
    # bottom fade into bg so the screenshot reads as "scrolls"
    fade_alpha = Image.new("L", (width, fade), 0)
    for y in range(fade):
        ImageDraw.Draw(fade_alpha).line([(0, y), (width, y)], fill=int(255 * y / fade))
    base = im.convert("RGBA")
    bg = Image.new("RGBA", (width, fade), (13, 17, 23, 255))
    base.paste(bg, (0, crop_h - fade), fade_alpha)
    panel = rounded(base.convert("RGB"), r=18)
    # hairline border
    d = ImageDraw.Draw(panel)
    d.rounded_rectangle([0, 0, width - 1, crop_h - 1], radius=18, outline=(45, 54, 70, 255), width=2)
    return panel


def text_block(img: Image.Image, title: str, sub: str, bullets: list[str],
               x: int = 70, y: int = 190, tw: int = 560) -> None:
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x, y - 26, x + 56, y - 20], radius=3, fill=ACC)
    d.text((x, y), title, font=font(F_BOLD, 64), fill=FG)
    # wrap sub manually by words
    fsub = font(F_REG, 28)
    words, line, ly = sub.split(), "", y + 96
    for w in words:
        test = (line + " " + w).strip()
        if d.textlength(test, font=fsub) > tw:
            d.text((x, ly), line, font=fsub, fill=DIM)
            ly += 38
            line = w
        else:
            line = test
    if line:
        d.text((x, ly), line, font=fsub, fill=DIM)
        ly += 46
    fbul = font(F_MONO, 19)
    for b in bullets:
        d.text((x, ly + 18), "› " + b, font=fbul, fill=FG)
        ly += 34


def shot_hero() -> None:
    img = gradient_bg()
    text_block(
        img,
        "PromptForge",
        "Reads your AI chat and tells you the exact next prompt to send.",
        ["catches broken rules and unresolved errors",
         "spots the open question — your call",
         "full prompt or quick next message",
         "100% local · no network · no account"],
    )
    panel = popup_panel(PREV / "popup_offline.png")
    img.paste(panel, (760, 40), panel)
    img.save(OUT / "01_popup.png")


def shot_message() -> None:
    img = gradient_bg()
    text_block(
        img,
        "Quick Next Message",
        "One tab, one copy-paste: the next message only, reason included.",
        ["standing constraints carried forward",
         "violations flagged with the turn they broke",
         "alternatives when you want a different angle",
         "offline engine · deterministic output"],
    )
    panel = popup_panel(PREV / "popup_message_offline.png", crop_h=720)
    img.paste(panel, (760, 40), panel)
    img.save(OUT / "02_quick_message.png")


# The web dashboard (web/index.html) is NOT part of the extension package,
# so it is deliberately not used as a store screenshot.


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    shot_hero()
    shot_message()
    for p in sorted(OUT.iterdir()):
        im = Image.open(p)
        print(p.name, im.size, im.mode, p.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
