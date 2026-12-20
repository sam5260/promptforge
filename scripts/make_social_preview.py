#!/usr/bin/env python3
"""Generate .github/social-preview.png (1280x640) for the GitHub repository.

Needs Pillow and the built extension icon (run scripts/make_icons.py first).
Run: python3 scripts/make_social_preview.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ICON = ROOT / "extension" / "icons" / "icon512.png"
OUT = ROOT / ".github" / "social-preview.png"

W, H = 1280, 640
BG = (13, 17, 23)        # --bg
EDGE = (45, 54, 70)      # --line
ACC = (77, 163, 255)     # --acc
TEXT = (230, 237, 243)   # --fg
MUTED = (139, 148, 158)  # --muted
CHIP_BG = (22, 27, 34)

BOLD_CANDIDATES = [
    "/system/fonts/DroidSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]
REG_CANDIDATES = [
    "/system/fonts/Roboto-Regular.ttf",
    "/system/fonts/DroidSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
]
MONO_CANDIDATES = [
    "/system/fonts/DroidSansMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "/System/Library/Fonts/Supplemental/Courier New.ttf",
]


def _font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def main() -> None:
    if not ICON.is_file():
        raise SystemExit("[!] missing extension/icons/icon512.png — run "
                         "python3 scripts/make_icons.py first")

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # Left accent bar and a hairline frame, matching the icon palette.
    d.rectangle([0, 0, 9, H], fill=ACC)
    d.rectangle([0, 0, W - 1, H - 1], outline=EDGE, width=2)

    # Icon on the left, vertically centred.
    icon = Image.open(ICON).convert("RGBA").resize((212, 212), Image.LANCZOS)
    img.paste(icon, (86, (H - 212) // 2), icon)

    x = 352
    right = W - 84

    bold_22 = _font(BOLD_CANDIDATES, 22)
    bold_104 = _font(BOLD_CANDIDATES, 104)
    reg_38 = _font(REG_CANDIDATES, 38)
    reg_26 = _font(REG_CANDIDATES, 26)
    reg_22 = _font(REG_CANDIDATES, 22)
    mono_22 = _font(MONO_CANDIDATES, 22)
    mono_20 = _font(MONO_CANDIDATES, 20)

    # Eyebrow, title, tagline.
    d.text((x, 150), "OFFLINE NEXT-MESSAGE ENGINE", font=bold_22, fill=ACC)
    d.text((x, 184), "PromptForge", font=bold_104, fill=TEXT)
    d.text((x, 322), "Infer action. Never invent decisions.", font=reg_38,
           fill=TEXT)
    d.text((x, 382), "Paste a conversation transcript, get the next message",
           font=reg_26, fill=MUTED)
    d.text((x, 418), "to send — with the constraints carried and why.",
           font=reg_26, fill=MUTED)

    # Feature pills.
    labels = ["Python stdlib only", "Deterministic", "Chrome / Edge MV3"]
    px = x
    py = 486
    for label in labels:
        tw = int(d.textlength(label, font=reg_22))
        pw = tw + 36
        if px + pw > right:
            break
        d.rounded_rectangle([px, py, px + pw, py + 44], radius=22,
                            fill=CHIP_BG, outline=EDGE, width=2)
        d.text((px + 18, py + 10), label, font=reg_22, fill=TEXT)
        px += pw + 14

    # Footer line.
    d.text((x, 566), "python3 nextmsg.py chat.txt", font=mono_22, fill=ACC)
    repo = "github.com/sam5260/promptforge"
    rw = int(d.textlength(repo, font=mono_20))
    d.text((right - rw, 568), repo, font=mono_20, fill=MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "PNG", optimize=True)
    size = OUT.stat().st_size
    print(f"wrote {OUT} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
