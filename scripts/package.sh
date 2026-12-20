#!/bin/sh
# scripts/package.sh — build a clean, reproducible PromptForge release.
#
# Usage:
#   bash scripts/package.sh                 # version from extension/manifest.json
#   bash scripts/package.sh --version X.Y.Z # override the artifact version
#
# Pipeline:
#   1. stage a clean tree in dist/stage/ (private + dirty paths excluded)
#   2. run the full test suite FROM THE STAGE — no green suite, no artifact
#   3. zip dist/promptforge-<version>.zip (sorted entries, fixed timestamps)
#   4. run tests/test_packaging.py against the built zip as a release gate
#
# The zip is written only after the stage passes. A failed gate deletes it.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
STAGE="$ROOT/dist/stage"
VERSION=""

usage() {
    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --version)
            [ "$#" -ge 2 ] || { echo "[!] --version needs a value" >&2; exit 2; }
            VERSION="$2"; shift 2 ;;
        --version=*)
            VERSION="${1#--version=}"; shift ;;
        -h|--help)
            usage; exit 0 ;;
        *)
            echo "[!] unknown argument: $1" >&2
            usage >&2
            exit 2 ;;
    esac
done

command -v "$PYTHON" >/dev/null 2>&1 || {
    echo "[!] python3 not found (set PYTHON=...)" >&2
    exit 2
}

if [ -z "$VERSION" ]; then
    VERSION="$("$PYTHON" - "$ROOT/extension/manifest.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1], encoding="utf-8"))["version"])
PY
)" || { echo "[!] cannot read version from extension/manifest.json" >&2; exit 1; }
fi

case "$VERSION" in
    *[!0-9A-Za-z.+-]*|"")
        echo "[!] bad version: '$VERSION'" >&2; exit 2 ;;
esac

ZIP="$ROOT/dist/promptforge-$VERSION.zip"

# ---------------------------------------------------------------------------
# helper: staging, pruning, zipping, verification (stdlib only)
# ---------------------------------------------------------------------------
run_py() {
    "$PYTHON" - "$@" <<'PY'
import hashlib
import os
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath

# Private or dirty paths that must never reach a release artifact.
DIRS_ANY = {".git", "__pycache__", "fixtures", ".playwright-mcp",
            ".pytest_cache", ".mypy_cache", "node_modules"}
DIRS_ROOT = {"outputs", "tmp", "prompts", "dist", ".venv", "venv",
             "node_modules"}
FILES_ANY = {"my.txt", "brain.db", "brain.db-wal", "brain.db-shm",
             ".DS_Store", "Thumbs.db"}

REQUIRED = [
    "LICENSE", "README.md", "CONTRIBUTING.md", "ROADMAP.md", "CHANGELOG.md",
    "SECURITY.md", "PRIVACY.md", "STORE_LISTING.md",
    "docs/ARCHITECTURE.md", "docs/USER_GUIDE.md", "docs/DEVELOPMENT.md",
    "docs/EVALUATION.md", "docs/audits/BUGS.md", "docs/audits/TODO.md",
    "store/SMOKE_TEST.md", "eval/rubric.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "Makefile", "run.sh", "nextmsg.py", "forge.py",
    "website.py", "brain.py", "context_parser.py", ".gitignore",
    "Open Website.bat", "scripts/package.sh", "scripts/check_docs.py",
    "scripts/make_social_preview.py",
    "tests/test_packaging.py",
    "extension/manifest.json", "specs", "web", "eval",
]


def is_excluded(rel: Path) -> bool:
    parts = rel.parts
    if not parts:
        return False
    if any(p in DIRS_ANY for p in parts):
        return True
    if parts[0] in DIRS_ROOT:
        return True
    name = parts[-1]
    return name in FILES_ANY or name.endswith(".pyc")


def copy_stage(root: Path, stage: Path) -> None:
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    for dirpath, dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        dirnames[:] = sorted(
            d for d in dirnames if not is_excluded((base / d).relative_to(root))
        )
        for name in sorted(filenames):
            rel = (base / name).relative_to(root)
            if is_excluded(rel):
                continue
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / rel, dst)


def prune(stage: Path) -> None:
    for p in sorted(stage.rglob("*"), key=lambda x: len(x.parts), reverse=True):
        if p.is_dir():
            if p.name in DIRS_ANY or (p.parent == stage and p.name in DIRS_ROOT):
                shutil.rmtree(p, ignore_errors=True)
        elif p.name in FILES_ANY or p.name.endswith(".pyc"):
            p.unlink(missing_ok=True)


def offenders(root: Path) -> list[str]:
    return sorted(
        p.relative_to(root).as_posix()
        for p in root.rglob("*")
        if is_excluded(p.relative_to(root))
    )


def zip_offenders(names, prefix: str) -> list[str]:
    bad = []
    for name in names:
        rel = name[len(prefix) + 1:] if name.startswith(prefix + "/") else name
        parts = PurePosixPath(rel).parts
        if not name.startswith(prefix + "/"):
            bad.append(name)
        elif any(p in DIRS_ANY for p in parts):
            bad.append(name)
        elif parts[0] in DIRS_ROOT:
            bad.append(name)
        elif parts[-1] in FILES_ANY or parts[-1].endswith(".pyc"):
            bad.append(name)
    return bad


def build_zip(stage: Path, zip_path: Path, version: str) -> tuple[int, str]:
    prefix = f"promptforge-{version}"
    files = sorted(
        (p for p in stage.rglob("*") if p.is_file()),
        key=lambda p: p.relative_to(stage).as_posix(),
    )
    missing = [r for r in REQUIRED if not (stage / r).exists()]
    if missing:
        raise SystemExit("[!] stage is missing required paths: " + ", ".join(missing))

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in files:
            rel = p.relative_to(stage).as_posix()
            info = zipfile.ZipInfo(f"{prefix}/{rel}", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix, so the mode bits below are honoured
            mode = p.stat().st_mode & 0o777
            info.external_attr = (0o100000 | (0o755 if mode & 0o111 else 0o644)) << 16
            zf.writestr(info, p.read_bytes())

    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        if zf.testzip() is not None:
            raise SystemExit("[!] zip failed its own CRC check")
        bad = zip_offenders(names, prefix)
        if bad:
            raise SystemExit("[!] zip contains excluded paths: " + ", ".join(bad))
        entries = [n for n in names if not n.endswith("/")]
        if not entries:
            raise SystemExit("[!] zip is empty")

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return len(entries), digest


def main() -> None:
    cmd = sys.argv[1]
    if cmd == "stage":
        root, stage = Path(sys.argv[2]), Path(sys.argv[3])
        copy_stage(root, stage)
        bad = offenders(stage)
        if bad:
            raise SystemExit("[!] stage picked up excluded paths: " + ", ".join(bad))
        files = sum(1 for p in stage.rglob("*") if p.is_file())
        print(f"staged {files} files in {stage}")
    elif cmd == "finish":
        stage, zip_path, version = Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
        prune(stage)
        bad = offenders(stage)
        if bad:
            raise SystemExit("[!] stage still has excluded paths: " + ", ".join(bad))
        count, digest = build_zip(stage, zip_path, version)
        print(f"files: {count}")
        print(f"sha256: {digest}")
    else:
        raise SystemExit(f"[!] unknown helper command: {cmd}")


if __name__ == "__main__":
    main()
PY
}

# ---------------------------------------------------------------------------
# 1. clean stage
# ---------------------------------------------------------------------------
echo "PromptForge release — version $VERSION"
echo "[1/4] staging clean tree at dist/stage/"
run_py stage "$ROOT" "$STAGE"

# ---------------------------------------------------------------------------
# 2. the full suite must pass from the stage, with no bytecode writes
# ---------------------------------------------------------------------------
echo "[2/4] full test suite from the stage (no __pycache__ writes)"
if ! ( cd "$STAGE" && PYTHONDONTWRITEBYTECODE=1 PF_STAGE="$STAGE" \
        "$PYTHON" -m unittest discover -s tests ); then
    echo "[!] TEST FAILURE — no artifact written. Fix the tree, run again." >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# 3. zip (prune first, so a test-written artifact cannot ride along)
# ---------------------------------------------------------------------------
echo "[3/4] building $ZIP"
mkdir -p "$ROOT/dist"
run_py finish "$STAGE" "$ZIP" "$VERSION"

# ---------------------------------------------------------------------------
# 4. release gate: packaging tests against the built zip
# ---------------------------------------------------------------------------
echo "[4/4] release gate — packaging tests against the zip"
if ! ( cd "$STAGE" && PYTHONDONTWRITEBYTECODE=1 PF_STAGE="$STAGE" PF_ZIP="$ZIP" \
        "$PYTHON" -m unittest discover -s tests -p 'test_packaging.py' ); then
    rm -f "$ZIP"
    echo "[!] packaging gate failed — artifact deleted" >&2
    exit 1
fi

# leave the stage exactly as it went into the zip
run_py stage "$ROOT" "$STAGE" >/dev/null

SHA="$( "$PYTHON" - "$ZIP" <<'PY'
import hashlib, sys
print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())
PY
)"
COUNT="$( "$PYTHON" - "$ZIP" <<'PY'
import sys, zipfile
print(sum(1 for n in zipfile.ZipFile(sys.argv[1]).namelist() if not n.endswith("/")))
PY
)"
BYTES="$( "$PYTHON" - "$ZIP" <<'PY'
import os, sys
print(os.path.getsize(sys.argv[1]))
PY
)"

echo
echo "release: OK"
echo "  version: $VERSION"
echo "  zip    : $ZIP"
echo "  files  : $COUNT"
echo "  bytes  : $BYTES"
echo "  sha256 : $SHA"
