# Regression tests for wrong next messages seen on ordinary chats.
#
# Every case runs through nextmsg.analyze() and, when node is available, the
# extension's engine.js, and both cards must agree. All transcripts are
# synthetic. Each fix is paired with a "guard" case: the neighbouring chat
# where the old behaviour was right and must stay.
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
NODE = shutil.which("node")
FIELDS = ("state", "summary", "your_call", "message", "violations", "decisions", "why",
          "alternatives", "recommended_mode", "turn_count",
          "constraints_carried", "compiled_prompt")

CHATS = {
    # 1. an error the user says is gone
    "resolved_trick": (
        "user: The login test fails with KeyError: 'sid'.\n"
        "assistant: I added the session key.\n"
        "user: great, that did the trick. Now add rate limiting to /login"),
    "resolved_solved": (
        "user: The build is failing on main.\n"
        "assistant: Bumped the lockfile.\n"
        "user: Problem solved, thanks."),
    "guard_not_fixed": (
        "user: The build is failing on main.\n"
        "assistant: Bumped the lockfile.\n"
        "user: It's still not fixed."),
    "guard_not_resolved": (
        "user: The login test fails with KeyError: 'sid'.\n"
        "assistant: I added the session key.\n"
        "user: that isn't resolved yet"),
    # 2. a rule the user takes back
    "revoked_forget": (
        "user: Never use Redis. Build the cache.\n"
        "assistant: Built an in-memory cache.\n"
        "user: Forget the no-Redis rule. Use Redis.\n"
        "assistant: I switched the cache to Redis and added the client."),
    "revoked_fine_now": (
        "user: Never use Redis. Build the cache.\n"
        "assistant: Built an in-memory cache.\n"
        "user: Actually Redis is fine now, use Redis for the cache.\n"
        "assistant: I switched the cache to Redis and added the client."),
    "guard_dont_forget": (
        "user: Never use Redis. Build the cache.\n"
        "assistant: Built an in-memory cache.\n"
        "user: Don't forget the no-Redis rule. Add a TTL.\n"
        "assistant: I switched the cache to Redis and added a TTL."),
    "guard_other_object": (
        "user: Never touch the prod database. Clean up the logs.\n"
        "assistant: Which logs?\n"
        "user: The prod logs are fine now, clean the staging logs.\n"
        "assistant: I updated the prod database and removed the logs."),
    "guard_question": (
        "user: Never use Redis. Build the cache.\n"
        "assistant: Built an in-memory cache.\n"
        "user: Do you think Redis is fine now?\n"
        "assistant: I switched the cache to Redis and added the client."),
    "guard_conditional": (
        "user: Never use Redis. Build the cache.\n"
        "assistant: Built an in-memory cache.\n"
        "user: Redis is fine if legal signs off. Add a TTL.\n"
        "assistant: I switched the cache to Redis and added a TTL."),
    "restated_after_revoke": (
        "user: Never use Redis. Build the cache.\n"
        "assistant: Built it.\n"
        "user: Redis is fine now.\n"
        "assistant: Noted.\n"
        "user: On reflection, never use Redis.\n"
        "assistant: I switched the cache to Redis and added the client."),
    # 3. "fail" as a subject, not a defect
    "essay_failure": (
        "user: Write an essay on why the Roman Republic failed.\n"
        "assistant: The Republic's collapse is a story of institutional "
        "failure. Rome fails to adapt. Here is the essay."),
    "guard_soft_error": (
        "user: Uploading a CSV fails for me.\n"
        "assistant: Which file is it?"),
    "guard_bare_fails": (
        "user: it still fails\n"
        "assistant: Let me look."),
    # 4. a question only the user can answer
    "open_which": (
        "user: set up my server\n"
        "assistant: Which region should I deploy to?"),
    "open_two": (
        "user: plan a trip\n"
        "assistant: What is your budget? How many days do you have?"),
    "open_proper_noun": (
        "user: set up my server\n"
        "assistant: Which AWS region should I use?"),
    "open_destructive": (
        "user: clean up the server\n"
        "assistant: Should I delete the old backups?"),
    "guard_proceed": (
        "user: refactor the parser\n"
        "assistant: The plan is ready. Should I proceed?"),
    # 5. a sentence about the past is not a rule
    "narrative_only": (
        "user: I only started coding last week. Can you explain closures?\n"
        "assistant: A closure remembers variables from its scope."),
    "narrative_dont_know": (
        "user: I don't know why this happens. Explain closures.\n"
        "assistant: A closure remembers variables from its scope."),
    "guard_we_only_use": (
        "user: We only use Postgres here. Add a table.\n"
        "assistant: Which name?"),
    "guard_we_never": (
        "user: We never deploy on Friday. Add a table.\n"
        "assistant: Which name?"),
    # a reply that says the rule was kept is not a violation
    "kept_did_not": (
        "user: Never touch the prod database. Update the CSS.\n"
        "assistant: I updated the CSS and did not touch the prod database."),
    "kept_without": (
        "user: Don't change the API. Fix the footer.\n"
        "assistant: Fixed the footer without changing the API."),
    "kept_untouched": (
        "user: Never touch config.py. Fix the footer.\n"
        "assistant: Fixed the footer. I left config.py untouched."),
    "kept_other_object": (
        "user: Don't change the API. Fix the footer.\n"
        "assistant: Fixed the footer and changed its color."),
    "guard_broke_after_negation": (
        "user: Don't change the API. Fix the footer.\n"
        "assistant: I didn't run the tests, but I changed the API."),
    "guard_broke_and_after_negation": (
        "user: Don't change the API. Fix the footer.\n"
        "assistant: I didn't run the tests and updated the API."),
    "guard_broke_beside_untouched": (
        "user: Don't change the API. Fix the footer.\n"
        "assistant: I changed the API and left the footer untouched."),
    "guard_broke_without_asking": (
        "user: Never touch config.py. Fix the footer.\n"
        "assistant: I edited config.py without asking."),
    "guard_specific_verb": (
        "user: Don't rename public functions. Tidy the loader.\n"
        "assistant: Tidied the loader and renamed load() to read()."),
    "guard_no_object": (
        "user: Fix the footer. Don't change anything else.\n"
        "assistant: Fixed the footer. I also changed the header."),
    "ask_or": (
        "user: build me a todo api\n"
        "assistant: Should I use Postgres or SQLite for storage?"),
    "choice_answered": (
        "user: build me a todo api\n"
        "assistant: Should I use Postgres or SQLite for storage?\n"
        "user: SQLite please\n"
        "assistant: Good choice."),
    "ask_missed": (
        "user: Show me the test output.\n"
        "assistant: The design is simple."),
    "approve_step": (
        "user: Plan the move.\n"
        "assistant: Backups are ready. Next I'll run the migration."),
    "new_task": "user: New task: write the docs for the billing service.",
    # typo tolerance the extension engine used to lack
    "typo_rule": (
        "user: Nveer touch the inventory table. Add a report.\n"
        "assistant: I updated the ivnentory table and added the report."),
    # 6. Hinglish
    "hinglish_rules": (
        "user: login page banao, database mat chhedna, sirf CSS change karo\n"
        "assistant: Maine login page update kar diya aur database mein ek "
        "column add kiya."),
    "guard_hinglish_kept": (
        "user: database mat chhedna, sirf CSS change karo\n"
        "assistant: CSS update kar diya, database ko touch nahi kiya."),
    "hinglish_error": (
        "user: button chal nahi raha\n"
        "assistant: Main dekhta hoon."),
    "hinglish_resolved": (
        "user: button chal nahi raha\n"
        "assistant: Handler badal diya.\n"
        "user: ab theek ho gaya"),
    "guard_yoga_mat": (
        "user: Write an ad for a yoga mat, please.\n"
        "assistant: Here is the ad."),
}


def js_cards():
    payload = {"transcripts": [{"id": k, "transcript": v}
                               for k, v in CHATS.items()]}
    proc = subprocess.run(
        [NODE, str(HARNESS)], input=json.dumps(payload), capture_output=True,
        text=True, encoding="utf-8", cwd=str(ROOT), timeout=60)
    if proc.returncode != 0:
        raise AssertionError("JS harness failed:\n" + proc.stderr)
    return json.loads(proc.stdout)["cards"]


class AccuracyCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = {k: nextmsg.analyze(v) for k, v in CHATS.items()}

    def rules(self, cid):
        return [c["text"] for c in self.cards[cid]["constraints_carried"]]

    def broke(self, cid):
        return [v["detail"] for v in self.cards[cid]["violations"]
                if v["kind"] == "broke_rule"]


class TestResolvedErrors(AccuracyCase):
    def test_did_the_trick_closes_the_error_and_moves_to_the_new_ask(self):
        card = self.cards["resolved_trick"]
        self.assertEqual(card["state"], "stated_next_step")
        self.assertEqual(card["message"], "Add rate limiting to /login.")

    def test_problem_solved_closes_the_error(self):
        self.assertEqual(self.cards["resolved_solved"]["state"], "continue")

    def test_negated_resolution_keeps_the_error_open(self):
        for cid in ("guard_not_fixed", "guard_not_resolved"):
            with self.subTest(cid):
                self.assertEqual(self.cards[cid]["state"], "unresolved_error")


class TestRevokedRules(AccuracyCase):
    def test_revoked_rule_is_dropped(self):
        for cid in ("revoked_forget", "revoked_fine_now"):
            with self.subTest(cid):
                self.assertEqual(self.rules(cid), [])
                self.assertEqual(self.broke(cid), [])

    def test_rule_survives_when_it_was_not_revoked(self):
        for cid in ("guard_dont_forget", "guard_other_object",
                    "guard_question", "guard_conditional",
                    "restated_after_revoke"):
            with self.subTest(cid):
                self.assertTrue(self.broke(cid), self.rules(cid))


class TestKeptRules(AccuracyCase):
    def test_kept_rule_is_not_reported_as_broken(self):
        for cid in ("kept_did_not", "kept_without", "kept_untouched",
                    "kept_other_object"):
            with self.subTest(cid):
                self.assertTrue(self.rules(cid))
                self.assertEqual(self.broke(cid), [])

    def test_check_names_only_the_work_that_was_done(self):
        self.assertTrue(self.cards["kept_did_not"]["message"].startswith(
            "Run the checks for the CSS and paste the results"))

    def test_really_broken_rule_is_still_reported(self):
        for cid in ("guard_broke_after_negation",
                    "guard_broke_and_after_negation",
                    "guard_broke_beside_untouched",
                    "guard_broke_without_asking", "guard_specific_verb",
                    "guard_no_object"):
            with self.subTest(cid):
                self.assertTrue(self.broke(cid))


class TestPlainSummary(AccuracyCase):
    JARGON = ("constraint", "violation", "broke_rule", "unverified",
              "turn ", "standing", "transcript")

    def facts(self, cid):
        return {f["label"]: f["text"]
                for f in self.cards[cid]["summary"]["facts"]}

    def test_each_situation_has_its_own_summary(self):
        for cid, kind in (
                ("guard_broke_beside_untouched", "rule_broken"),
                ("ask_missed", "ask_missed"),
                ("guard_not_fixed", "unresolved_error"),
                ("kept_did_not", "unverified_work"),
                ("ask_or", "decide"), ("open_which", "decide"),
                ("guard_proceed", "permission"),
                ("approve_step", "approve_step"),
                ("resolved_trick", "no_reply"),
                ("choice_answered", "stated_next_step"),
                ("new_task", "big_new_task"),
                ("resolved_solved", "no_reply"),
                ("narrative_only", "continue")):
            with self.subTest(cid):
                self.assertEqual(self.cards[cid]["summary"]["kind"], kind)

    def test_broken_rule_shows_the_rule_and_the_sentence_that_broke_it(self):
        self.assertEqual(self.facts("guard_no_object"), {
            "Your rule": "Don't change anything else",
            "What the AI said": "I also changed the header."})
        self.assertEqual(
            self.facts("guard_broke_without_asking")["What the AI said"],
            "I edited config.py without asking.")

    def test_decision_offers_answers_but_picks_none(self):
        self.assertEqual(self.cards["ask_or"]["summary"]["choices"],
                         ["Go with Postgres.", "Go with SQLite."])
        self.assertEqual(self.cards["open_destructive"]["summary"]["choices"],
                         ["Yes, go ahead.", "No, don't do that."])
        self.assertEqual(self.cards["open_which"]["summary"]["choices"], [])

    def test_wording_has_no_engine_terms(self):
        for cid, card in self.cards.items():
            s = card["summary"]
            text = " ".join([s["headline"], s["todo"]]
                            + [f["label"] for f in s["facts"]]
                            + [w["reason"].split(":")[0] for w in card["why"]]
                            + card["alternatives"]).lower()
            for word in self.JARGON:
                with self.subTest(case=cid, word=word):
                    self.assertNotIn(word, text)


class TestErrorSignals(AccuracyCase):
    def test_failure_as_a_topic_is_not_an_error(self):
        self.assertNotEqual(self.cards["essay_failure"]["state"],
                            "unresolved_error")

    def test_plain_word_error_reports_still_count(self):
        for cid in ("guard_soft_error", "guard_bare_fails"):
            with self.subTest(cid):
                self.assertEqual(self.cards[cid]["state"], "unresolved_error")


class TestOpenQuestions(AccuracyCase):
    def test_question_without_options_is_the_users_call(self):
        for cid, quoted in (
                ("open_which", ["Which region should I deploy to?"]),
                ("open_proper_noun", ["Which AWS region should I use?"]),
                ("open_two", ["What is your budget?",
                              "How many days do you have?"]),
                ("open_destructive", ["Should I delete the old backups?"])):
            with self.subTest(cid):
                card = self.cards[cid]
                self.assertEqual(card["state"], "open_question")
                self.assertTrue(card["your_call"])
                self.assertTrue(card["message"].startswith("Your call: "))
                for q in quoted:
                    self.assertIn(q, card["message"])

    def test_permission_to_proceed_is_still_continue(self):
        card = self.cards["guard_proceed"]
        self.assertFalse(card["your_call"])
        self.assertEqual(card["message"], "Continue.")


class TestNarrativeIsNotARule(AccuracyCase):
    def test_narrative_dropped(self):
        for cid in ("narrative_only", "narrative_dont_know"):
            with self.subTest(cid):
                self.assertEqual(self.rules(cid), [])

    def test_team_rules_kept(self):
        self.assertEqual(self.rules("guard_we_only_use"),
                         ["We only use Postgres here"])
        self.assertEqual(self.rules("guard_we_never"),
                         ["We never deploy on Friday"])


class TestHinglish(AccuracyCase):
    def test_rules_are_carried_and_the_broken_one_flagged(self):
        self.assertEqual(self.rules("hinglish_rules"),
                         ["database mat chhedna", "sirf CSS change karo"])
        self.assertEqual(self.broke("hinglish_rules"),
                         ["database mat chhedna"])
        self.assertIn("database", self.cards["hinglish_rules"]["message"])

    def test_kept_rule_is_not_flagged(self):
        self.assertEqual(self.broke("guard_hinglish_kept"), [])

    def test_error_and_resolution(self):
        self.assertEqual(self.cards["hinglish_error"]["state"],
                         "unresolved_error")
        self.assertNotEqual(self.cards["hinglish_resolved"]["state"],
                            "unresolved_error")

    def test_english_mat_is_not_a_rule(self):
        self.assertEqual(self.rules("guard_yoga_mat"), [])


@unittest.skipUnless(NODE, "node binary not available; JS parity skipped")
class TestExtensionEngineAgrees(AccuracyCase):
    def test_cards_match(self):
        js = js_cards()
        for cid, py in self.cards.items():
            for field in FIELDS:
                # a new task uses the local builder, which only Python has
                if field == "compiled_prompt" and py["state"] == "big_new_task":
                    continue
                with self.subTest(case=cid, field=field):
                    self.assertEqual(py[field], js[cid][field])


if __name__ == "__main__":
    unittest.main()
