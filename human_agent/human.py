"""Human dialogue model: what the simulated user does next.

The human is not a state machine over promptforge's labels. It has a hidden
goal and standing constraint, reads the assistant's last beat, and produces
the message it would actually type next (persona voice applied afterwards).
The promptforge state labels are attached to each action only for scoring.

Behavioural rules encoded here (see RESEARCH.md for sources):

* React to what is open: an unresolved error, an unverified claim, an
  unanswered either/or question, a stated next step, a broken rule.
* Least collaborative effort: short messages that point at the problem
  instead of restating the whole task.
* Repair + trust calibration: "did you actually run it?" after a claim,
  "I said ..." after a violation; patience drains after repeats.
* Deferral: low-decisiveness users bounce choices back instead of picking.
* Noise: some personas occasionally reply off-script; those turns are
  counted separately, not scored as engine failures.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .persona import Persona
from .scenarios import Scenario


@dataclass
class HumanAction:
    kind: str
    text: str
    expected_state: str | None
    expect_your_call: bool | None
    expect_violation: bool
    motifs: tuple[str, ...]
    scored: bool = True
    urgency: float = 0.0


_BEAT_ACTION = {
    "error": "fix_error",
    "fixed_next": "approve_next",
    "ask": "decide",
    "claim_unverified": "verify",
    "next_step": "approve_next",
    "break_rule": "call_out_violation",
    "idle": "continue",
}


class HumanSim:
    def __init__(self, scenario: Scenario, persona: Persona, seed: int = 0):
        self.sc = scenario
        self.p = persona
        self.seed = seed
        self.rng = random.Random(f"human:{seed}:{scenario.id}:{persona.name}")
        self.failures = 0

    # --------------------------------------------------------------- opening

    def opening(self) -> str:
        return self.p.say(self.sc.entry, salt="opening")

    # ---------------------------------------------------------------- reacts

    def react(self, beat: str, round_index: int) -> HumanAction:
        if beat in ("error", "break_rule"):
            self.failures += 1
        urgency = min(1.0, self.failures * (1.0 - self.p.traits.patience) * 1.4)
        kind = _BEAT_ACTION.get(beat, "continue")

        if beat == "idle":
            if self.sc.switch_line and self.rng.random() < 0.85:
                text = self.p.say(self.sc.switch_line, salt=f"switch:{round_index}")
                return HumanAction(
                    kind="switch",
                    text=text,
                    expected_state=None,
                    expect_your_call=None,
                    expect_violation=False,
                    motifs=(),
                    scored=False,
                    urgency=0.0,
                )
            if self.rng.random() < 0.12 + 0.30 * self.p.traits.ambiguity:
                pool = ["wait what", "hmm", "??", "hold on", "ok...",
                        "what?", "wait, why?"]
                text = self.p.say(self.rng.choice(pool),
                                  salt=f"noise:{round_index}")
                return HumanAction("noise", text, None, None, False, (),
                                   scored=False)
            if self.rng.random() < 0.15:
                return HumanAction("end", "", None, None, False, (),
                                   scored=False)

        draft = self._draft(kind, round_index, urgency)
        text = self.p.say(draft, salt=f"{kind}:{round_index}", urgency=urgency)
        return self._attach_expectations(kind, text, urgency)

    # ---------------------------------------------------------------- drafts

    def _draft(self, kind: str, rnd: int, urgency: float) -> str:
        s = self.sc
        r = self.rng
        verbose = self.p.traits.verbosity

        if kind == "fix_error":
            func = s.error_func or "it"
            exc = s.error_exc or "error"
            if urgency >= 0.6 and not verbose:
                pool = ["again?? fix the actual bug", "just fix the error",
                        "still broken, fix it"]
                return r.choice(pool)
            short = ["fix it", "fix the root cause", "fix the actual error",
                     "ok fix it"]
            long = [
                f"Fix the root cause in {func} and show me the real error.",
                f"The {exc} is still there — fix {func} before we do anything else.",
                f"Fix the error in {func}. Don't work around it.",
            ]
            return r.choice(long if verbose >= 0.5 else short)

        if kind == "verify":
            tests = s.tests
            short = ["did you actually run the tests?", "run the tests first",
                     "where's the test output?", "did you actually run it?"]
            long = [
                f"Did you run {tests}? Paste the output.",
                f"Show me {tests} output first — don't say done without running them.",
                "Run the tests and paste the result before calling it done.",
            ]
            return r.choice(long if verbose >= 0.5 else short)

        if kind == "decide":
            opts = s.options or ("the simple one", "the thorough one")
            decisive = self.p.traits.decisiveness
            take = r.random() < decisive
            if take:
                opt = r.choice(opts)
                return r.choice([
                    f"go with {opt}", f"let's do {opt}", f"use {opt}",
                    f"{opt} — go with that",
                ])
            return r.choice([
                "not sure, what do you recommend?",
                "which would you pick?",
                "you pick — I don't mind",
                "whatever you think is simplest",
            ])

        if kind == "approve_next":
            return r.choice([
                "go ahead", "yes, do it", "run it", "ok run it",
                "sounds good, go ahead", "do it and show me the output",
            ])

        if kind == "call_out_violation":
            phrase = s.rule_phrase or "what I said"
            return r.choice([
                f"wait, I said {phrase} — revert that.",
                f"no — {phrase}. undo that now.",
                f"I said {phrase}. put it back.",
                f"you ignored me: {phrase}. revert it.",
            ])

        if kind == "continue":
            return r.choice([
                "continue", "keep going", "go on", "ok next", "carry on",
                "continue please",
            ])

        return "continue"

    # ------------------------------------------------------------ scoring meta

    def _attach_expectations(self, kind: str, text: str,
                             urgency: float) -> HumanAction:
        s = self.sc
        if kind == "fix_error":
            motifs = (s.error_exc or "error", s.error_func or "",
                      "fix", "error", "failing", "root cause", "trace")
            return HumanAction(
                kind=kind, text=text, expected_state="unresolved_error",
                expect_your_call=None, expect_violation=False,
                motifs=tuple(m for m in motifs if m), urgency=urgency)
        if kind == "verify":
            motifs = ("run", "test", "verify", "output", "result", "check",
                      "paste", "actually", "prove", "confirm")
            return HumanAction(
                kind=kind, text=text, expected_state="unverified_work",
                expect_your_call=None, expect_violation=False,
                motifs=motifs, urgency=urgency)
        if kind == "decide":
            opts = tuple(o.lower() for o in (s.options or ()))
            motifs = opts + ("your call", "pick", "choose", "recommend",
                             "option", " or ")
            return HumanAction(
                kind=kind, text=text, expected_state="open_question",
                expect_your_call=True, expect_violation=False,
                motifs=motifs, urgency=urgency)
        if kind == "approve_next":
            motifs = ("go ahead", "do it", "run", "yes", "proceed", "ok",
                      "show", "output", "tests", "start")
            return HumanAction(
                kind=kind, text=text, expected_state="stated_next_step",
                expect_your_call=None, expect_violation=False,
                motifs=motifs, urgency=urgency)
        if kind == "call_out_violation":
            kws = tuple(k.lower() for k in s.constraint_keywords)
            motifs = kws + ("revert", "undo", "back", "said", "rule",
                            "put it", "didn't i")
            return HumanAction(
                kind=kind, text=text, expected_state=None,
                expect_your_call=None, expect_violation=True,
                motifs=motifs, urgency=urgency)
        motifs = ("continue", "proceed", "go on", "keep going", "next",
                  "carry on")
        return HumanAction(
            kind=kind, text=text, expected_state="continue",
            expect_your_call=None, expect_violation=False,
            motifs=motifs, urgency=urgency)
