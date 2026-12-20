"""Release-artifact tests — the stage and the zip must never carry private state.

`make test` skips the artifact checks until a release has been built
(`scripts/package.sh`). The packaging script runs this module twice:

* on the stage, before the zip exists — stage cleanliness + layout;
* as a release gate with ``PF_ZIP`` set — the zip is readable and clean.

Env overrides: ``PF_STAGE`` (default ``dist/stage``), ``PF_ZIP`` (default:
newest ``dist/promptforge-*.zip``).
"""

import os
import unittest
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]

# Same exclusion contract as scripts/package.sh.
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


def excluded(rel: PurePosixPath) -> bool:
    parts = rel.parts
    if not parts:
        return False
    if any(p in DIRS_ANY for p in parts):
        return True
    if parts[0] in DIRS_ROOT:
        return True
    return parts[-1] in FILES_ANY or parts[-1].endswith(".pyc")


def stage_dir() -> Path:
    return Path(os.environ.get("PF_STAGE", ROOT / "dist" / "stage"))


def zip_path() -> Path | None:
    env = os.environ.get("PF_ZIP")
    if env:
        return Path(env)
    # repo release zip only — promptforge-extension-*.zip is the store package
    found = sorted((p for p in (ROOT / "dist").glob("promptforge-*.zip")
                    if "-extension-" not in p.name),
                   key=lambda p: p.stat().st_mtime)
    return found[-1] if found else None


class StageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stage = stage_dir()
        if not cls.stage.is_dir():
            raise unittest.SkipTest(
                "no release stage — run `bash scripts/package.sh` first")

    def test_stage_has_expected_top_level(self):
        missing = [rel for rel in REQUIRED if not (self.stage / rel).exists()]
        self.assertEqual(missing, [], f"stage is missing: {missing}")

    def test_stage_excludes_private_and_dirty_paths(self):
        bad = sorted(
            p.relative_to(self.stage).as_posix()
            for p in self.stage.rglob("*")
            if excluded(PurePosixPath(p.relative_to(self.stage).as_posix()))
        )
        self.assertEqual(bad, [], f"stage carries excluded paths: {bad}")

    def test_stage_has_no_private_state(self):
        for rel in ("fixtures", "prompts", "outputs", "tmp", "dist",
                    "my.txt", "brain.db"):
            self.assertFalse((self.stage / rel).exists(),
                             f"stage carries private path: {rel}")

    def test_stage_scripts_are_executable(self):
        for rel in ("run.sh", "scripts/package.sh"):
            self.assertTrue(os.access(self.stage / rel, os.X_OK),
                            f"{rel} lost its executable bit")

    def test_stage_carries_the_version(self):
        manifest = self.stage / "extension" / "manifest.json"
        self.assertIn('"version"', manifest.read_text(encoding="utf-8"))


class ZipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.zip = zip_path()
        if cls.zip is None or not cls.zip.is_file():
            raise unittest.SkipTest(
                "no release zip — run `bash scripts/package.sh` first")
        with zipfile.ZipFile(cls.zip) as zf:
            cls.names = zf.namelist()
        cls.prefix = cls.names[0].split("/")[0]

    def test_zip_is_readable(self):
        self.assertTrue(zipfile.is_zipfile(self.zip))
        with zipfile.ZipFile(self.zip) as zf:
            self.assertIsNone(zf.testzip(), "zip failed its CRC check")
        self.assertTrue([n for n in self.names if not n.endswith("/")],
                        "zip has no file entries")

    def test_zip_has_one_top_level_folder(self):
        tops = {n.split("/")[0] for n in self.names}
        self.assertEqual(tops, {self.prefix})
        self.assertTrue(self.prefix.startswith("promptforge-"),
                        f"unexpected top-level folder: {self.prefix}")

    def test_zip_excludes_private_and_dirty_paths(self):
        bad = sorted(
            n for n in self.names
            if not n.startswith(self.prefix + "/")
            or excluded(PurePosixPath(n[len(self.prefix) + 1:]))
        )
        self.assertEqual(bad, [], f"zip carries excluded paths: {bad}")

    def test_zip_contains_required_files(self):
        def present(rel: str) -> bool:
            full = f"{self.prefix}/{rel}"
            return full in self.names or any(
                n.startswith(full + "/") for n in self.names)

        missing = sorted(rel for rel in REQUIRED if not present(rel))
        self.assertEqual(missing, [], f"zip is missing: {missing}")

    @unittest.skipUnless(os.environ.get("PF_ZIP"),
                         "stage/zip drift check runs inside the release gate")
    def test_zip_matches_stage(self):
        stage = stage_dir()
        if not stage.is_dir():
            self.skipTest("no stage to compare against")
        stage_files = {
            f"{self.prefix}/{p.relative_to(stage).as_posix()}"
            for p in stage.rglob("*")
            if p.is_file()
            and not excluded(PurePosixPath(p.relative_to(stage).as_posix()))
        }
        zip_files = {n for n in self.names if not n.endswith("/")}
        self.assertEqual(stage_files - zip_files, set(), "zip is missing stage files")
        self.assertEqual(zip_files - stage_files, set(), "zip has extra files")


if __name__ == "__main__":
    unittest.main()
