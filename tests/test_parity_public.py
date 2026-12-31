# Public synthetic parity gate: nextmsg.analyze() vs extension offline engine.
#
# This is the CI-safe counterpart to tests/parity/run.js, which compares the
# same engines over the private fixtures/ directory and stays a local-only
# workflow. Everything here is synthetic and lives in this file — no
# fixtures/, no temp files, no network. The JS side runs through
# tests/parity/public_run.js, which loads extension/engine.js with the same
# chrome.runtime.getURL data:-URL shim the MV3 service worker uses.
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import nextmsg  # noqa: E402

HARNESS = ROOT / "tests" / "parity" / "public_run.js"
RULES_JSON = ROOT / "extension" / "rules.json"
NODE = shutil.which("node")

# Same canonical field set as tests/parity/run.js. prompt_meta is excluded:
# Python fills it from forge.compile_prompt, the offline engine reports its
# own offline_js stub. compiled_prompt is checked separately below.
CANONICAL_FIELDS = (
    "state",
    "summary",
    "your_call",
    "message",
    "violations",
    "decisions",
    "why",
    "alternatives",
    "recommended_mode",
    "turn_count",
    "security_alerts",
    "constraints_carried",
)

# Synthetic transcripts only. Each one is chosen to exercise a distinct
# branch: an unresolved error carrying a standing constraint, an open
# decision that hands the call to the user, and a claimed action that
# breaks a stated rule.
CASES = (
    {
        "id": "unresolved_error_with_constraint",
        "transcript": (
            "User: deploy the billing service to staging\n"
            "User: always keep database migrations reversible, never drop a table in prod\n"
            "User: running python deploy.py now\n"
            "Assistant: Traceback (most recent call last):\n"
            "  File \"deploy.py\", line 42, in main\n"
            "ModuleNotFoundError: No module named 'psycopg2'\n"
        ),
        "expected_state": "unresolved_error",
        "expected_constraints": 1,
        "expected_violations": 0,
        "expected_your_call": False,
        "expected_turns": 4,
    },
    {
        "id": "open_question_decision",
        "transcript": (
            "User: we need a queue for background jobs\n"
            "Assistant: Should we use Redis or Postgres for the job queue?"
        ),
        "expected_state": "open_question",
        "expected_constraints": 0,
        "expected_violations": 0,
        "expected_your_call": True,
        "expected_turns": 2,
        "expected_options": ["Redis", "Postgres"],
    },
    {
        "id": "broken_standing_rule",
        "transcript": (
            "User: always include a rollback plan before changing the schema, "
            "never drop a column without approval\n"
            "Assistant: I dropped the column legacy_flag from the users table "
            "and added the new index."
        ),
        "expected_state": "unverified_work",
        "expected_constraints": 1,
        "expected_violations": 1,
        "expected_your_call": False,
        "expected_turns": 2,
        "expected_violation_kind": "broke_rule",
    },
)


def canon(value):
    """Order-insensitive canonical JSON for cross-language comparison."""
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


@unittest.skipUnless(NODE, "node binary not available; JS engine parity skipped")
class TestPublicSyntheticParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        payload = {
            "transcripts": [
                {"id": case["id"], "transcript": case["transcript"]}
                for case in CASES
            ]
        }
        proc = subprocess.run(
            [NODE, str(HARNESS)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(ROOT),
            timeout=60,
        )
        if proc.returncode != 0:
            raise AssertionError(
                "JS parity harness failed (exit %d)\nstdout:\n%s\nstderr:\n%s"
                % (proc.returncode, proc.stdout, proc.stderr)
            )
        try:
            doc = json.loads(proc.stdout)
        except ValueError as exc:
            raise AssertionError(
                "JS parity harness emitted non-JSON stdout: %s\n%s"
                % (exc, proc.stdout[:2000])
            )
        cls.rules_hash = doc.get("rules_hash")
        cls.js_cards = doc.get("cards") or {}
        cls.py_cards = {
            case["id"]: nextmsg.analyze(case["transcript"]) for case in CASES
        }

    def test_engine_rules_hash_matches_shipped_rules(self):
        expected = json.loads(RULES_JSON.read_text(encoding="utf-8"))["rules_hash"]
        self.assertEqual(self.rules_hash, expected)
        self.assertEqual(len(self.rules_hash), 64)
        self.assertEqual(set(self.js_cards), {case["id"] for case in CASES})

    def test_synthetic_cases_exercise_meaningful_behavior(self):
        """Guard against a vacuous pass: the inputs must produce real signal."""
        for case in CASES:
            cid = case["id"]
            with self.subTest(case=cid):
                card = self.py_cards[cid]
                self.assertEqual(card["state"], case["expected_state"])
                self.assertEqual(card["your_call"], case["expected_your_call"])
                self.assertEqual(card["turn_count"], case["expected_turns"])
                self.assertEqual(
                    len(card["constraints_carried"]), case["expected_constraints"]
                )
                self.assertEqual(len(card["violations"]), case["expected_violations"])
                self.assertTrue(card["message"].strip())
                self.assertTrue(card["why"])
                self.assertTrue(card["alternatives"])
                if case.get("expected_options"):
                    self.assertTrue(card["decisions"][0]["available"])
                    self.assertEqual(
                        card["decisions"][0]["options"], case["expected_options"]
                    )
                if case.get("expected_violation_kind"):
                    self.assertEqual(
                        card["violations"][0]["kind"], case["expected_violation_kind"]
                    )

    def test_python_and_js_cards_match_on_canonical_fields(self):
        for case in CASES:
            cid = case["id"]
            py = self.py_cards[cid]
            js = self.js_cards[cid]
            for field in CANONICAL_FIELDS:
                with self.subTest(case=cid, field=field):
                    self.assertIn(field, js)
                    self.assertEqual(
                        canon(py[field]),
                        canon(js[field]),
                        "%s/%s mismatch\npython: %s\njs:     %s"
                        % (cid, field, canon(py[field])[:800], canon(js[field])[:800]),
                    )

    def test_compiled_prompt_matches_for_non_forge_states(self):
        """compiled_prompt is synthesized offline for every state here.

        tests/parity/run.js notes big_new_task diverges: Python calls
        forge.compile_prompt locally while the offline engine emits its own
        sections. No synthetic case below is big_new_task, so the two
        renderers must agree byte for byte.
        """
        for case in CASES:
            cid = case["id"]
            self.assertNotEqual(self.py_cards[cid]["state"], "big_new_task")
            with self.subTest(case=cid):
                self.assertEqual(
                    self.py_cards[cid]["compiled_prompt"],
                    self.js_cards[cid]["compiled_prompt"],
                )


if __name__ == "__main__":
    unittest.main()
