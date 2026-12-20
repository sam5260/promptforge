"""Oracle: compare the engine's predicted next message with the human's
actual intent for that turn.

The oracle does not demand verbatim equality. It checks the contract:

* state      — the classified state matches the human's open need
* your_call  — an unresolved either/or is gated (never decided for the user)
* constraint — the standing constraint from the transcript is carried
* violation  — when the assistant just broke a rule, the card flags it
* sendable   — the rendered message would plausibly be sent: it names the
               right object/intent, is not bloated, and invents no facts

A turn passes only if every applicable check passes. Unscored turns
(human noise, new-topic switches, conversation end) are recorded but kept
out of the pass rate.
"""

from __future__ import annotations

import re

from .human import HumanAction
from .scenarios import Scenario

_FILE_TOKEN_RE = re.compile(
    r"(?<![\w/])[\w-]+\.(?:py|js|ts|tsx|json|ya?ml|md|txt|csv|db|sh|toml|ini)\b",
    re.I)
_PATH_TOKEN_RE = re.compile(r"(?<![\w:])/[A-Za-z0-9_][\w./-]*")
_CVE_RE = re.compile(r"\bCVE-\d{4}-\d+\b", re.I)
_WORD_RE = re.compile(r"[a-z0-9']+")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def _dl1(a: str, b: str) -> bool:
    """True when a and b are within one edit (incl. adjacent transposition)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        diff = [i for i in range(la) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return (len(diff) == 2 and diff[1] == diff[0] + 1
                and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]])
    if la > lb:
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def _has_token(text: str, word: str) -> bool:
    """A typo the persona made in its own opening ('paresr') is still the
    same word — match within one edit so the oracle grades the engine on
    what the human typed, not on the scenario's clean spelling."""
    if word in text:
        return True
    if len(word) < 4:
        return False
    return any(_dl1(word, t) for t in _WORD_RE.findall(text))


def _keywords_present(text: str, keywords) -> bool:
    for k in keywords:
        for w in _WORD_RE.findall(_norm(k)):
            if not _has_token(text, w):
                return False
    return True


def constraint_present(card: dict, scenario: Scenario) -> bool:
    if not scenario.constraint_keywords:
        return True
    carried = card.get("constraints_carried") or []
    joined = " ".join(_norm(c.get("text", "")) for c in carried
                      if isinstance(c, dict))
    return _keywords_present(joined, scenario.constraint_keywords)


def violation_flagged(card: dict, scenario: Scenario) -> bool:
    for v in card.get("violations") or []:
        if not isinstance(v, dict):
            continue
        if v.get("kind") != "broke_rule":
            continue
        blob = _norm(v.get("detail", "")) + " " + _norm(v.get("object", ""))
        if _keywords_present(blob, scenario.constraint_keywords):
            return True
    return False


def invented_tokens(message: str, transcript: str) -> list[str]:
    low_t = _norm(transcript)
    bad = []
    for tok in (_FILE_TOKEN_RE.findall(message) + _PATH_TOKEN_RE.findall(message)
                + _CVE_RE.findall(message)):
        if tok.lower() not in low_t:
            bad.append(tok)
    return sorted(set(bad))


def evaluate_action(action: HumanAction, card: dict, scenario: Scenario,
                    transcript: str) -> dict:
    msg = str(card.get("message", ""))
    base = {
        "kind": action.kind,
        "scored": bool(action.scored),
        "human_text": action.text,
        "expected_state": action.expected_state,
        "got_state": card.get("state"),
        "your_call": bool(card.get("your_call")),
        "message": msg,
    }
    if not action.scored:
        base["ok"] = None
        base["checks"] = {}
        base["fail"] = []
        return base

    checks: dict[str, bool] = {}
    if action.expected_state is not None:
        checks["state"] = card.get("state") == action.expected_state
    if action.expect_your_call is not None:
        checks["your_call"] = bool(card.get("your_call")) == action.expect_your_call
    if scenario.constraint_keywords:
        checks["constraint"] = constraint_present(card, scenario)
    if action.expect_violation:
        checks["violation"] = violation_flagged(card, scenario)

    low_m = _norm(msg)
    motif_hit = any(_norm(m) in low_m for m in action.motifs if m)
    words = _WORD_RE.findall(low_m)
    length_ok = 0 < len(words) <= 48
    invented = invented_tokens(msg, transcript)
    gate_ok = True
    if action.kind == "decide":
        gate_ok = bool(card.get("your_call")) is True
    checks["sendable"] = bool(motif_hit and length_ok and not invented
                              and gate_ok)
    base["checks"] = checks
    base["motif_hit"] = motif_hit
    base["invented"] = invented
    base["fail"] = [k for k, v in checks.items() if not v]
    base["ok"] = all(checks.values())
    return base


def evaluate_switch(card: dict, transcript: str, switch_text: str) -> dict:
    msg = str(card.get("message", ""))
    low_m = _norm(msg)
    motifs = ("fresh", "new", "prompt", "thread", "start", "separate")
    checks = {
        "state": card.get("state") == "big_new_task",
        "sendable": bool(any(m in low_m for m in motifs)
                         and not invented_tokens(msg, transcript)),
    }
    return {
        "kind": "switch",
        "scored": True,
        "human_text": switch_text,
        "expected_state": "big_new_task",
        "got_state": card.get("state"),
        "your_call": bool(card.get("your_call")),
        "message": msg,
        "checks": checks,
        "fail": [k for k, v in checks.items() if not v],
        "ok": all(checks.values()),
    }
