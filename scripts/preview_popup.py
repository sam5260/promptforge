#!/usr/bin/env python3
"""Render extension/popup.html as a filled PNG preview (offline, no browser).

Usage: python3 scripts/preview_popup.py [outdir]
Feeds a real card from nextmsg.analyze into the popup's static markup,
then weasyprint -> PDF -> pdftoppm -> PNG.
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import nextmsg  # noqa: E402

TRANSCRIPT = """user: Refactor the login handler into a service class. Only touch auth/, do not add new dependencies, and never change the DB schema.
assistant: Done. I also updated the session model and added pyjwt to requirements.txt.
user: I told you not to add dependencies and not to touch the schema.
assistant: Understood. Should I revert the schema change or keep the migration?"""


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def li(text: str, cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    return f"<li{c}>{text}</li>"


def render_filled(card: dict, platform: str = "claude.ai",
                  mode: str = "compiled_prompt", engine: str = "local") -> str:
    src = (ROOT / "extension" / "popup.html").read_text(encoding="utf-8")
    # drop the controller script: nothing executes in a static render
    src = src.replace('<script src="popup.js"></script>', "")

    # page geometry so weasyprint crops to the popup, not A4
    # (fixups below only correct weasyprint's button/textarea metrics —
    #  browser layout is the reference, this keeps the preview faithful)
    src = src.replace(
        "</style>",
        "@page{size:430px 1480px;margin:0}\n"
        "body{min-height:0}\n"
        "#result-area[hidden]{display:none}\n"
        "button{display:inline-flex;align-items:center;justify-content:center;"
        "line-height:1.25;white-space:nowrap;padding:9px 13px}\n"
        ".brand{flex:0 0 auto}\n"
        "#open-sidepanel{flex:0 0 auto;padding:6px 12px}\n"
        ".out-box{display:block;white-space:pre-wrap;min-height:0}\n"
        "</style>",
    )
    src = src.replace('id="result-area" hidden', 'id="result-area"')

    def fill(ident: str, text: str) -> None:
        nonlocal src
        marker = f'id="{ident}"></'
        if src.count(marker) != 1:
            raise SystemExit(f"popup.html no longer has an empty #{ident}")
        src = src.replace(marker, f'id="{ident}">{text}</')

    summary = card["summary"]
    src = src.replace('id="summary"', f'id="summary" data-tone="{esc(summary["tone"])}"')
    fill("sum-headline", esc(summary["headline"]))
    fill("sum-facts", "".join(
        f'<p class="fact"><b>{esc(f["label"])}</b>{esc(f["text"])}</p>'
        for f in summary["facts"]))
    fill("sum-todo", esc(summary["todo"]))
    if summary["choices"]:
        src = src.replace('id="sum-choices" hidden></div>', 'id="sum-choices">' + "".join(
            f"<button>{esc(c)}</button>" for c in summary["choices"]) + "</div>")

    if mode == "message":
        body = "" if summary["kind"] == "decide" else card.get("message", "")
    else:
        body = card.get("compiled_prompt") or card.get("message", "")
        src = src.replace('class="tab active" id="tab-msg"', 'class="tab" id="tab-msg"')
        src = src.replace('class="tab" id="tab-prompt"', 'class="tab active" id="tab-prompt"')
    src = src.replace('<textarea class="out-box" id="out-box" spellcheck="false"></textarea>',
                      f'<div class="out-box" id="out-box">{esc(body)}</div>')

    alerts = card.get("security_alerts") or []
    if alerts:
        src = src.replace('id="sec-alert-sect" hidden', 'id="sec-alert-sect"')
        fill("sec-alert-list", "".join(li(esc(a.get("detail")), "viol-item") for a in alerts))
    fill("alt-list", "".join(
        li(f'<button class="alt">{esc(a)}</button>')
        for a in card.get("alternatives") or [] if a != card.get("message")))
    fill("cons-list", "".join(
        li(esc(t)) for t in dict.fromkeys(
            c.get("text") for c in card.get("constraints_carried") or [])))
    fill("b-state", esc(card.get("state", "continue").replace("_", " ")))
    fill("b-turns", f'{card.get("turn_count", 0)} messages')
    fill("b-platform", esc(platform))
    fill("engine-pill", "local python" if engine == "local" else "offline engine")
    fill("why-list", "".join(
        li(f'<span class="q">Message {esc(w.get("turn"))}: "{esc(w.get("quote"))}"</span>'
           f'<br>{esc(w.get("reason"))}')
        for w in card.get("why") or []))

    return src


def trim_png(png: Path, pad: int = 24) -> None:
    from PIL import Image
    im = Image.open(png).convert("RGB")
    w, h = im.size
    bg = (13, 17, 23)
    last = 0
    for y in range(h - 2, -1, -1):   # skip the 1px white page edge
        c = sum(1 for x in range(0, w, 4) if im.getpixel((x, y)) != bg)
        if c > 50:
            last = y
            break
    bottom = min(h, last + pad)
    if bottom < h:
        im.crop((0, 0, w, bottom)).save(png)


def to_png(html_path: Path, png_base: Path) -> Path:
    from weasyprint import HTML  # imported late so --help stays cheap
    pdf = png_base.with_suffix(".pdf")
    HTML(string=html_path.read_text(encoding="utf-8"), base_url=str(ROOT)).write_pdf(pdf)
    subprocess.run(["pdftoppm", "-r", "200", "-png", "-singlefile",
                    str(pdf), str(png_base)], check=True)
    png = png_base.with_suffix(".png")
    trim_png(png)
    return png


def main() -> int:
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outputs" / "preview"
    outdir.mkdir(parents=True, exist_ok=True)
    card = nextmsg.analyze(TRANSCRIPT)
    (outdir / "card.json").write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    for engine, suffix in (("local", ""), ("offline", "_offline")):
        for mode, name in (("compiled_prompt", "popup"), ("message", "popup_message")):
            hp = outdir / f"{name}{suffix}_{mode}.html"
            hp.write_text(render_filled(card, mode=mode, engine=engine), encoding="utf-8")
            png = to_png(hp, outdir / f"{name}{suffix}")
            print(png, png.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
