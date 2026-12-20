#!/usr/bin/env python3
"""Render the web/ Write view as a filled PNG preview (offline, no browser).

Usage: python3 scripts/preview_web.py [outdir]
Feeds a real `forge.py compile` result into web/index.html step 2/3 state,
then weasyprint -> PDF -> pdftoppm -> PNG, bottom-trimmed to content.
"""
from __future__ import annotations

import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SAMPLE = """can you audit the login flow at https://staging.example.com/app/login ? built on next.js + postgres. auth is jwt.
scope: test SQLi only, don't touch /billing
always give me a findings table."""


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def compile_sample() -> dict:
    import forge
    args = forge.make_parser() if hasattr(forge, "make_parser") else None
    if args is not None:
        ns = args.parse_args(["compile", "-", "--format", "json"])
        return ns.func(ns) if hasattr(ns, "func") else _cli()
    return _cli()


def _cli() -> dict:
    p = subprocess.run([sys.executable, str(ROOT / "forge.py"), "compile", "-",
                        "--format", "json"], input=SAMPLE.encode(),
                       capture_output=True, check=True)
    return json.loads(p.stdout.decode())


def trim_bottom(png: Path, bg=(13, 17, 23), pad: int = 18) -> None:
    from PIL import Image
    im = Image.open(png).convert("RGB")
    w, h = im.size
    px = im.load()
    last = 0
    for y in range(h - 1, -1, -1):
        # main column only — the nav rail paints to the bottom of the page
        if any(px[x, y] != bg for x in range(210, w, 9)):
            last = y
            break
    bottom = min(h, last + pad)
    if bottom < h:
        im.crop((0, 0, w, bottom)).save(png)


def main() -> int:
    outdir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outputs" / "preview"
    outdir.mkdir(parents=True, exist_ok=True)
    d = _cli()
    rep = d["report"]
    (outdir / "web_compile.json").write_text(json.dumps(d, indent=2, ensure_ascii=False),
                                             encoding="utf-8")

    src = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    # static render: strip scripts, pin page geometry, fix weasyprint metrics
    src = src.replace("<script>", "<script type=\"text/plain\">")
    src = src.replace("</style>", (
        "@page{size:1440px 4200px;margin:0}\n"
        "button{display:inline-flex;align-items:center;justify-content:center;"
        "line-height:1.25}\n"
        "#layout{min-height:0}\n"
        "pre{max-height:520px;overflow:hidden}\n"
        ".outbar button{padding:7px 12px}\n"
        "</style>"))

    # step 1: textarea holds the sample
    src = src.replace('placeholder="paste what you told the model',
                      'data-ph="1" placeholder="paste what you told the model')
    import re
    src = re.sub(r'(<textarea id="wzText"[^>]*>)(.*?)(</textarea>)',
                 lambda m: m.group(1) + esc(SAMPLE) + m.group(3), src, flags=re.S)

    # step 2: field analysis
    src = src.replace('<div class="card step" id="wzStep2" style="display:none">',
                      '<div class="card step" id="wzStep2">')
    conf = round(rep.get("confidence", 0) * 100)
    head = (f'{esc(rep.get("field"))} <span class="muted">· template '
            f'{esc(rep.get("spec_id"))} · {conf}% sure</span>')
    src = src.replace('<div id="wzField" style="font-weight:700;font-size:15px;margin:2px 0 4px"></div>',
                      f'<div id="wzField" style="font-weight:700;font-size:15px;margin:2px 0 4px">{head}</div>')
    rows = []
    for k, v in (rep.get("inferred") or {}).items():
        rows.append(f"{k}: {v.get('value')}")
    for c in rep.get("constraints") or []:
        rows.append(f"rule · {c.get('text')}")
    for f in rep.get("facts") or []:
        rows.append(f"{f.get('kind')}: {f.get('value')}")
    understood = ('<label class="f" style="margin-top:10px">what we understood</label>'
                  '<ul style="margin:4px 0 0;padding-left:18px">' +
                  "".join('<li style="margin:3px 0;font:12.5px ui-monospace,Consolas,monospace">'
                          + esc(r) + "</li>" for r in rows) + "</ul>")
    src = src.replace('<div id="wzUnderstood"></div>',
                      f'<div id="wzUnderstood">{understood}</div>')

    # step 3: prompt
    src = src.replace('<div class="card step" id="wzStep3" style="display:none">',
                      '<div class="card step" id="wzStep3">')
    score = d.get("score", 0)
    pct_cls = "g" if score >= 90 else ("y" if score >= 60 else "r")
    src = src.replace('<div class="score" id="wzScore"></div>',
                      f'<div class="score" id="wzScore"><span class="pct {pct_cls}">{score}%</span>'
                      f'<span class="frac">{esc(rep.get("field") or rep.get("spec_id"))}</span>'
                      f'<span class="note">structural — verify against a real model output</span></div>')
    src = src.replace('<pre id="wzPrompt"></pre>',
                      f'<pre id="wzPrompt">{esc(d["prompt"])}</pre>')
    src = src.replace('id="wzPath" placeholder=', 'id="wzPath" value="prompts\\cyber_web.txt" placeholder=')

    hp = outdir / "web_write.html"
    hp.write_text(src, encoding="utf-8")
    from weasyprint import HTML
    pdf = outdir / "web_write.pdf"
    HTML(string=src, base_url=str(ROOT)).write_pdf(pdf)
    subprocess.run(["pdftoppm", "-r", "120", "-png", "-singlefile",
                    str(pdf), str(outdir / "web_write")], check=True)
    png = outdir / "web_write.png"
    trim_bottom(png)
    print(png, png.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main())
