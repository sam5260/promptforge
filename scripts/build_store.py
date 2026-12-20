#!/usr/bin/env python3
"""Build the Chrome Web Store package (extension only, offline engine).

Stages extension/ into dist/store/, strips dev-only manifest fields,
validates every referenced file, zips with manifest.json at the ZIP root.

Run: python3 scripts/build_store.py
Out: dist/promptforge-extension-2.0.0.zip (+ .sha256)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "extension"
DIST = ROOT / "dist"
STAGE = DIST / "store" / "promptforge-extension-2.0.0"
ZIP_PATH = DIST / "promptforge-extension-2.0.0.zip"

KEEP = [
    "manifest.json", "popup.html", "popup.js", "background.js",
    "content.js", "engine.js", "rules.json",
]
ICONS = ["icons/icon16.png", "icons/icon32.png", "icons/icon48.png", "icons/icon128.png"]


def fail(msg: str) -> None:
    print("FAIL:", msg, file=sys.stderr)
    raise SystemExit(1)


def main() -> int:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    (STAGE / "icons").mkdir(parents=True, exist_ok=True)

    m = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))

    # --- store sanitisation ------------------------------------------------
    # 1. dev ID pin is not allowed in a store package
    m.pop("key", None)
    # 2. offline-only build: no localhost host permission, no localhost CSP
    m.pop("host_permissions", None)
    if "content_security_policy" in m and "extension_pages" in m["content_security_policy"]:
        m["content_security_policy"]["extension_pages"] = (
            "script-src 'self'; object-src 'none'; base-uri 'none'; "
            "frame-ancestors 'none'; connect-src 'self'"
        )
    # 3. icons must be declared and present
    for field in ("icons",):
        if field not in m:
            fail("manifest missing icons")
    if "default_icon" not in m.get("action", {}):
        fail("manifest missing action.default_icon")
    for p in list(m.get("icons", {}).values()) + list(m.get("action", {}).get("default_icon", {}).values()):
        if not (EXT / p).is_file():
            fail(f"icon missing on disk: {p}")

    (STAGE / "manifest.json").write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    for f in KEEP[1:]:
        shutil.copy2(EXT / f, STAGE / f)
    for f in ICONS:
        shutil.copy2(EXT / f, STAGE / f)

    # --- validation --------------------------------------------------------
    man = json.loads((STAGE / "manifest.json").read_text(encoding="utf-8"))
    if "key" in man:
        fail("key leaked into store manifest")
    if "host_permissions" in man:
        fail("host_permissions leaked into store manifest")
    if "127.0.0.1" in json.dumps(man):
        fail("localhost reference leaked into store manifest")
    for rel in ["popup.html", "popup.js", "background.js", "content.js",
                "engine.js", "rules.json"] + ICONS:
        if not (STAGE / rel).is_file():
            fail(f"missing staged file: {rel}")
    # every path the extension loads at runtime must exist in the zip
    bg = (STAGE / "background.js").read_text(encoding="utf-8")
    if 'importScripts("engine.js")' not in bg:
        fail("background.js lost its engine import")
    eng = (STAGE / "engine.js").read_text(encoding="utf-8")
    if "rules.json" not in eng:
        fail("engine.js no longer references rules.json")
    for bad in STAGE.rglob("*"):
        if bad.suffix in (".py", ".db", ".md") or "__pycache__" in bad.parts:
            fail(f"unexpected file staged: {bad}")

    # --- zip, manifest at root --------------------------------------------
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(STAGE.rglob("*")):
            if p.is_file():
                zi = zipfile.ZipInfo(p.relative_to(STAGE).as_posix(),
                                     date_time=(1980, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                z.writestr(zi, p.read_bytes())
    sha = hashlib.sha256(ZIP_PATH.read_bytes()).hexdigest()
    (ZIP_PATH.with_suffix(".zip.sha256")).write_text(f"{sha}  {ZIP_PATH.name}\n", encoding="utf-8")

    with zipfile.ZipFile(ZIP_PATH) as z:
        names = z.namelist()
    if "manifest.json" not in names:
        fail("manifest.json is not at zip root")
    print(f"OK {ZIP_PATH.relative_to(ROOT)}")
    print(f"   files={len(names)} bytes={ZIP_PATH.stat().st_size}")
    print(f"   sha256={sha}")
    print("   " + ", ".join(names))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
