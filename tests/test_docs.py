"""Documentation contract tests.

Required docs exist, every relative Markdown link and anchor resolves, the
release required-file lists in `scripts/package.sh` and `tests/test_packaging.py`
match and carry the documentation set, and the store package cannot pick up
docs. Runs in `make test`, CI, and from the release stage.

Run: python3 -m unittest tests.test_docs -v
"""
import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_check_docs():
    spec = importlib.util.spec_from_file_location(
        "check_docs", ROOT / "scripts" / "check_docs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _literal_list(text: str, marker: str) -> set[str]:
    m = re.search(re.escape(marker) + r"\s*=\s*\[(.*?)\]", text, re.S)
    if not m:
        raise AssertionError(f"{marker} list not found")
    return set(re.findall(r'"([^"]+)"', m.group(1)))


class DocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = _load_check_docs()

    def test_required_docs_exist(self):
        missing = [rel for rel in self.mod.REQUIRED_FILES
                   if not (ROOT / rel).exists()]
        self.assertEqual(missing, [], f"missing required files: {missing}")

    def test_relative_links_and_anchors_resolve(self):
        errors, files, links = self.mod.check_docs(ROOT)
        self.assertGreater(files, 10)
        self.assertGreater(links, 10)
        self.assertEqual(errors, [], "\n".join(errors))

    def test_package_required_lists_match_and_cover_docs(self):
        pkg = _literal_list(
            (ROOT / "scripts" / "package.sh").read_text(encoding="utf-8"),
            "REQUIRED")
        test = _literal_list(
            (ROOT / "tests" / "test_packaging.py").read_text(encoding="utf-8"),
            "REQUIRED")
        self.assertEqual(pkg, test,
                         "scripts/package.sh and tests/test_packaging.py "
                         "REQUIRED lists drifted")
        missing = [rel for rel in self.mod.REQUIRED_DOCS
                   if rel not in pkg]
        self.assertEqual(missing, [],
                         f"docs missing from the packaging required list: {missing}")

    def test_store_package_contains_no_docs(self):
        src = (ROOT / "scripts" / "build_store.py").read_text(encoding="utf-8")
        keep = _literal_list(src, "KEEP")
        self.assertTrue(keep)
        for name in keep:
            self.assertNotIn(name, ("README.md", "SECURITY.md", "PRIVACY.md"))
            self.assertFalse(name.endswith(".md"), name)
        icons = _literal_list(src, "ICONS")
        self.assertTrue(icons)


if __name__ == "__main__":
    unittest.main()
