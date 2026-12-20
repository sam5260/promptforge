#!/usr/bin/env python3
"""scripts/check_docs.py — documentation presence and relative-link check.

Verifies that the required documentation set exists and that every relative
Markdown link or image resolves to a real file (and a matching heading slug
when a #fragment is present). Stdlib only. Runs in `make test`, CI, and from
the release stage.

CLI:
    python3 scripts/check_docs.py                 # presence + link check
    python3 scripts/check_docs.py --artifacts     # also check built zips:
                                                  # docs in source zip, none in store zip

`fixtures/` is not walked: real fixtures are private and excluded from
release artifacts. The two tracked format docs there are checked through the
repository copy only and are referenced by URL from shipped docs.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_DOCS = [
    "README.md",
    "CONTRIBUTING.md",
    "ROADMAP.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "PRIVACY.md",
    "STORE_LISTING.md",
    "docs/ARCHITECTURE.md",
    "docs/USER_GUIDE.md",
    "docs/DEVELOPMENT.md",
    "docs/EVALUATION.md",
    "docs/audits/BUGS.md",
    "docs/audits/TODO.md",
    "store/SMOKE_TEST.md",
    "eval/rubric.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
]

REQUIRED_FILES = REQUIRED_DOCS + [
    "LICENSE",
    ".github/social-preview.png",
    ".github/dependabot.yml",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    "scripts/check_docs.py",
    "scripts/make_social_preview.py",
]

SKIP_DIRS = {
    ".git", "dist", "outputs", "prompts", "tmp", "node_modules",
    "__pycache__", ".venv", "venv", ".playwright-mcp", "fixtures",
}

# [text](target) and ![alt](target), optionally with a title.
_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_INLINE_CODE_RE = re.compile(r"`[^`]*`")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_EXTERNAL = ("http://", "https://", "mailto:", "tel:")


def _slugs(text: str) -> set[str]:
    """Approximate GitHub heading slugs for fragment validation."""
    out: set[str] = set()
    for line in text.splitlines():
        m = _HEADING_RE.match(line)
        if not m:
            continue
        h = m.group(2)
        h = re.sub(r"`([^`]*)`", r"\1", h)
        h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h)
        h = h.replace("**", "").replace("__", "").replace("*", "")
        h = h.lower()
        h = "".join(ch for ch in h if ch.isalnum() or ch in " -_")
        out.add(h.strip().replace(" ", "-"))
    return out


def _markdown_files(root: Path) -> list[Path]:
    files = []
    for p in sorted(root.rglob("*.md")):
        parts = p.relative_to(root).parts
        if any(part in SKIP_DIRS for part in parts[:-1]):
            continue
        if parts[0] in SKIP_DIRS:
            continue
        files.append(p)
    return files


def _iter_links(path: Path):
    """Yield (line_no, target) for Markdown links outside code fences."""
    text = path.read_text(encoding="utf-8")
    in_fence = False
    for i, line in enumerate(text.splitlines(), 1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = _INLINE_CODE_RE.sub("", line)
        for m in _LINK_RE.finditer(line):
            yield i, m.group(1)


def check_docs(root: Path) -> tuple[list[str], int, int]:
    """Return (errors, files_checked, links_checked)."""
    errors: list[str] = []
    for rel in REQUIRED_FILES:
        if not (root / rel).exists():
            errors.append(f"missing required file: {rel}")

    files = _markdown_files(root)
    links = 0
    slug_cache: dict[Path, set[str]] = {}

    def slugs_for(p: Path) -> set[str]:
        if p not in slug_cache:
            slug_cache[p] = _slugs(p.read_text(encoding="utf-8"))
        return slug_cache[p]

    for md in files:
        rel_md = md.relative_to(root).as_posix()
        for line_no, target in _iter_links(md):
            raw = target.strip("<>")
            if not raw or raw.startswith(_EXTERNAL):
                continue
            links += 1
            path_part, _, fragment = raw.partition("#")
            path_part = urllib.parse.unquote(path_part)
            fragment = urllib.parse.unquote(fragment)
            if path_part:
                if path_part.startswith("/"):
                    resolved = (root / path_part.lstrip("/")).resolve()
                else:
                    resolved = (md.parent / path_part).resolve()
                try:
                    resolved.relative_to(root.resolve())
                except ValueError:
                    errors.append(
                        f"{rel_md}:{line_no}: link escapes repository: {raw}")
                    continue
                if not resolved.exists():
                    errors.append(
                        f"{rel_md}:{line_no}: broken link: {raw}")
                    continue
            else:
                resolved = md
            if fragment and resolved.is_file() and resolved.suffix == ".md":
                if fragment not in slugs_for(resolved):
                    errors.append(
                        f"{rel_md}:{line_no}: unknown anchor: {raw}")
    return errors, len(files), links


def check_artifacts(root: Path) -> tuple[list[str], int]:
    """Check built zips: source zip carries every required doc; store zip
    carries no Markdown or docs at all."""
    errors: list[str] = []
    dist = root / "dist"
    checked = 0
    source_zips = sorted(p for p in dist.glob("promptforge-*.zip")
                         if "-extension-" not in p.name)
    store_zips = sorted(dist.glob("promptforge-extension-*.zip"))
    for zp in source_zips:
        checked += 1
        with zipfile.ZipFile(zp) as zf:
            names = set(zf.namelist())
        prefix = sorted(names)[0].split("/")[0]
        for rel in REQUIRED_FILES:
            if f"{prefix}/{rel}" not in names:
                errors.append(f"{zp.name}: missing {rel}")
    for zp in store_zips:
        checked += 1
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
        if "manifest.json" not in names:
            errors.append(f"{zp.name}: manifest.json is not at the zip root")
        bad = [n for n in names
               if n.endswith(".md") or n.startswith("docs/")
               or n.startswith(".github/")]
        if bad:
            errors.append(f"{zp.name}: carries documentation: {bad}")
    if not source_zips and not store_zips:
        errors.append("no built zips in dist/ — run scripts/package.sh and "
                      "scripts/build_store.py first")
    return errors, checked


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="check_docs",
        description="Check required documentation and relative Markdown links.")
    p.add_argument("--root", default=str(ROOT), help="repository root")
    p.add_argument("--artifacts", action="store_true",
                   help="also validate built zips in dist/")
    args = p.parse_args(argv)
    root = Path(args.root).resolve()

    errors, files, links = check_docs(root)
    if errors:
        for e in errors:
            print(f"[!] {e}", file=sys.stderr)
        print(f"docs: FAILED ({len(errors)} error(s))", file=sys.stderr)
        return 1
    print(f"docs: OK — {files} files, {links} relative links, "
          f"{len(REQUIRED_FILES)} required files")

    if args.artifacts:
        aerrs, n = check_artifacts(root)
        if aerrs:
            for e in aerrs:
                print(f"[!] {e}", file=sys.stderr)
            print("artifacts: FAILED", file=sys.stderr)
            return 1
        print(f"artifacts: OK — {n} zip(s) checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
