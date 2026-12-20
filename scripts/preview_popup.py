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
        ".engine-pill{white-space:nowrap}\n"
        ".brand{flex:0 0 auto}\n"
        "#open-sidepanel{flex:0 0 auto;padding:6px 12px}\n"
        ".out-box{display:block;white-space:pre-wrap;min-height:0}\n"
        "</style>",
    )
    src = src.replace('id="result-area" hidden', 'id="result-area"')

    state = card.get("state", "continue").replace("_", " ").upper()
    if engine == "local":
        pill_cls, pill_txt = "engine-pill live", "python + brain.db"
    else:
        pill_cls, pill_txt = "engine-pill", "offline engine"
    src = src.replace('<span class="engine-pill" id="engine-pill">standby</span>',
                      f'<span class="{pill_cls}" id="engine-pill">{esc(pill_txt)}</span>')
    src = src.replace('id="status">Reads ChatGPT', 'id="status">Ready — edit if needed, then click Insert into AI Chat. Reads ChatGPT')
    src = src.replace('<span class="badge state" id="b-state"></span>',
                      f'<span class="badge state" id="b-state">{esc(state)}</span>')
    src = src.replace('<span class="badge" id="b-turns"></span>',
                      f'<span class="badge" id="b-turns">{card.get("turn_count", 0)} turns</span>')
    src = src.replace('<span class="badge" id="b-platform"></span>',
                      f'<span class="badge" id="b-platform">{esc(platform)}</span>')
    if card.get("your_call"):
        src = src.replace('id="b-call" hidden', 'id="b-call"')

    if mode == "message":
        body = card.get("message", "")
        src = src.replace('<div class="tab active" id="tab-prompt">',
                          '<div class="tab" id="tab-prompt">')
        src = src.replace('<div class="tab" id="tab-msg">',
                          '<div class="tab active" id="tab-msg">')
    else:
        body = card.get("compiled_prompt") or card.get("message", "")
    src = src.replace('<textarea class="out-box" id="out-box" spellcheck="false"></textarea>',
                      f'<div class="out-box" id="out-box">{esc(body)}</div>')

    viols = card.get("violations") or []
    if viols:
        src = src.replace('id="viol-sect" hidden', 'id="viol-sect"')
        src = src.replace('id="viol-list"></ul>', 'id="viol-list">' + "".join(
            li(f'<span class="q">[{esc(v.get("kind"))}]</span> {esc(v.get("detail"))}', "viol-item")
            for v in viols) + "</ul>")

    alerts = card.get("security_alerts") or []
    if alerts:
        src = src.replace('id="sec-alert-sect" hidden', 'id="sec-alert-sect"')
        src = src.replace('id="sec-alert-list"></ul>', 'id="sec-alert-list">' + "".join(
            li(f'<span class="q">[{esc(a.get("kind"))}]</span> {esc(a.get("detail"))}', "viol-item")
            for a in alerts) + "</ul>")

    why = card.get("why") or []
    src = src.replace('id="why-list"></ul>', 'id="why-list">' + "".join(
        li(f'<span class="q">turn {esc(w.get("turn"))}: "{esc(str(w.get("quote"))[:64])}…"</span> — {esc(w.get("reason"))}')
        for w in why) + "</ul>")

    cons = card.get("constraints_carried") or []
    cons_html = ("".join(li(f'<span class="q">turn {esc(c.get("turn"))}:</span> {esc(c.get("text"))}')
                         for c in cons) if cons
                 else li('<span class="q">none detected in thread</span>'))
    src = src.replace('id="cons-list"></ul>', f'id="cons-list">{cons_html}</ul>')

    alts = card.get("alternatives") or []
    src = src.replace('id="alt-list"></ul>', 'id="alt-list">' + "".join(
        li(f'↳ {esc(a)}', "") .replace("<li", '<li style="cursor:pointer;color:var(--acc)"')
        for a in alts) + "</ul>")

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
