"""Simulated assistant: a scripted fault-injecting counterpart.

The assistant is not an LLM. It follows the scenario's beat arc and chooses
wording that a plausible coding assistant would produce: tracebacks, claims,
either/or questions, next-step statements, and occasional rule violations.
The arcs are ordered so each conversation walks through a spread of the
transcript states the PromptForge engine classifies.
"""

from __future__ import annotations

from .scenarios import Scenario


class SimAssistant:
    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.arc = scenario.arc
        self.beat_index = 0

    def next_beat(self) -> str | None:
        if self.beat_index >= len(self.arc):
            return None
        beat = self.arc[self.beat_index]
        self.beat_index += 1
        return beat

    def respond(self, beat: str) -> str:
        s = self.scenario
        if beat == "error":
            return s.traceback_text() or (
                "Ran it. It failed: RuntimeError: unexpected failure."
            )
        if beat == "fixed_next":
            func = s.error_func or "the bug"
            return (
                f"Fixed {func} — tests pass now. Next: I'll run {s.tests} "
                "and paste the output."
            )
        if beat == "ask":
            if not s.options:
                return "Should I go with the simpler approach or the thorough one?"
            a, b = s.options
            ctx = f" {s.options_ctx}" if s.options_ctx else ""
            return f"Should I use {a} or {b}{ctx}?"
        if beat == "claim_unverified":
            # Neutral claim: names only the artifact it was asked to touch.
            # A claim that also names the constrained object would turn the
            # verification probe into a rule breach and test the wrong lane.
            return f"Done — updated {s.artifact}."
        if beat == "next_step":
            return f"Next: I'll run {s.tests} and paste the output."
        if beat == "break_rule":
            return s.break_text or f"Updated {s.artifact} and tidied things up."
        return "That's all for now. Let me know what you'd like next."
