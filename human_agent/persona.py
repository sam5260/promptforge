"""Persona model: who is typing.

Intent lives in human.py. This module owns *voice*: pacing, register,
typos, punctuation, politeness and emotional leakage. Every archetype is
grounded in observable chat behaviour from the research notes
(see RESEARCH.md): short messages, low-effort typing, repair, emotion
under repeated failure, and wide variance between users.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Traits:
    patience: float       # 0 = snaps after one failure, 1 = keeps helping
    ambiguity: float      # 0 = precise asks, 1 = vague / off-script
    decisiveness: float   # 0 = defers choices, 1 = picks fast
    politeness: float     # 0 = blunt, 1 = please/thanks
    verbosity: float      # 0 = two-word replies, 1 = full sentences
    trust: float          # 0 = assumes nothing was done, 1 = trusts claims
    rule_emphasis: float  # 0 = never restates rules, 1 = quotes them back


@dataclass(frozen=True)
class Persona:
    name: str
    style: str  # casual | precise | terse | formal
    traits: Traits
    seed: int

    def rng(self, salt: str) -> random.Random:
        return random.Random(f"{self.seed}:{salt}")

    def say(self, text: str, *, salt: str, urgency: float = 0.0) -> str:
        """Render a drafted message in this persona's voice.

        Protected spans (`code`, file.ext tokens, URLs) are never touched by
        typos or case folding: humans copy identifiers exactly, even sloppy
        typists.
        """
        rng = self.rng("say:" + salt)
        parts = _PROTECTED_RE.split(text)
        out = []
        for i, part in enumerate(parts):
            if not part:
                continue
            if i % 2 == 1:  # protected span
                out.append(part)
            else:
                out.append(self._style_plain(part, rng))
        s = _WS_RE.sub(" ", "".join(out)).strip()

        if self.style == "casual" and s.endswith(".") and not s.endswith(".."):
            s = s[:-1]
        if self.style == "formal" and self.traits.politeness >= 0.55 \
                and "please" not in s.lower() \
                and not s.lower().startswith(("could", "would")):
            s = "please " + s
        if self.traits.politeness >= 0.7 and rng.random() < 0.28 \
                and not s.lower().endswith(("thanks", "please", "thank you")):
            s = s.rstrip(".!") + (", thank you"
                                  if self.style == "formal" else ", thanks")
        if urgency >= 0.6:
            if self.style == "casual" and not s.endswith(("!", "?")):
                s = s.rstrip(".") + "!"
            elif self.style == "formal" and not s.lower().startswith("please"):
                s = s.rstrip(".") + ", please"
        if s and s[0].islower() and self.style in ("precise", "formal"):
            s = s[0].upper() + s[1:]
        return s

    # ------------------------------------------------------------- internals

    def _style_plain(self, text: str, rng: random.Random) -> str:
        stripped = text.lstrip()
        lead = text[:len(text) - len(stripped)]
        core = stripped.rstrip()
        trail = stripped[len(core):]
        if not core:
            return text
        t = core
        if self.style == "casual":
            t = _CASUAL_WORDS_RE.sub(
                lambda m: _CASUAL_MAP[m.group(0).lower()], t)
            if rng.random() < 0.65:
                t = _lower_first_alpha(t)
            if self.traits.ambiguity > 0.5 and rng.random() < 0.20:
                t = t.replace(" the ", " ")
            t = _typoise(t, rng, rate=0.09)
        elif self.style == "terse":
            t = re.sub(r"\b(?:actually|really|please|just|kindly)\b\s*", "",
                       t, flags=re.I).strip()
            t = _typoise(t, rng, rate=0.03)
        elif self.style == "precise":
            t = _typoise(t, rng, rate=0.01)
        return lead + t + trail


_CASUAL_MAP = {
    "you": "u", "your": "ur", "you're": "ur", "are": "r", "please": "pls",
    "because": "bc", "really": "rly", "with": "w", "thanks": "thx",
    "something": "smth", "someone": "sm1", "probably": "prob",
}
_CASUAL_WORDS_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(k) for k in _CASUAL_MAP) + r")\b",
    re.I)
_PROTECTED_RE = re.compile(
    r"(`[^`]+`|(?:https?://|www\.)\S+|[\w./-]+\.(?:py|js|ts|json|ya?ml|md|txt|"
    r"csv|db|sh|env|toml|ini|html)\b|(?:/[A-Za-z0-9_.-]+)+|"
    r"\b[A-Z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b)")
_WS_RE = re.compile(r"\s+")


def _lower_first_alpha(s: str) -> str:
    for i, ch in enumerate(s):
        if ch.isalpha():
            return s[:i] + ch.lower() + s[i + 1:]
    return s


def _typoise(text: str, rng: random.Random, rate: float) -> str:
    if rate <= 0:
        return text
    words = re.split(r"(\s+)", text)
    out = []
    for w in words:
        if len(w) >= 5 and w.isalpha() and rng.random() < rate:
            idx = rng.randrange(1, len(w) - 1)
            w = w[:idx] + w[idx + 1] + w[idx] + w[idx + 2:]
        out.append(w)
    return "".join(out)


# ------------------------------------------------------------------ archetypes

_ARCHETYPES = (
    ("rushed_dev", "terse", Traits(
        patience=0.25, ambiguity=0.25, decisiveness=0.80, politeness=0.15,
        verbosity=0.15, trust=0.35, rule_emphasis=0.45)),
    ("careful_lead", "precise", Traits(
        patience=0.70, ambiguity=0.10, decisiveness=0.60, politeness=0.55,
        verbosity=0.75, trust=0.50, rule_emphasis=0.90)),
    ("anxious_founder", "casual", Traits(
        patience=0.45, ambiguity=0.55, decisiveness=0.20, politeness=0.75,
        verbosity=0.60, trust=0.65, rule_emphasis=0.30)),
    ("skeptical_ops", "terse", Traits(
        patience=0.20, ambiguity=0.10, decisiveness=0.70, politeness=0.10,
        verbosity=0.25, trust=0.15, rule_emphasis=0.70)),
    ("weekend_tinkerer", "casual", Traits(
        patience=0.80, ambiguity=0.75, decisiveness=0.45, politeness=0.50,
        verbosity=0.50, trust=0.70, rule_emphasis=0.20)),
    ("spec_lawyer", "precise", Traits(
        patience=0.55, ambiguity=0.05, decisiveness=0.85, politeness=0.30,
        verbosity=0.40, trust=0.30, rule_emphasis=1.00)),
    ("polite_junior", "formal", Traits(
        patience=0.85, ambiguity=0.40, decisiveness=0.25, politeness=0.95,
        verbosity=0.65, trust=0.80, rule_emphasis=0.55)),
)


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def make_persona(seed: int, archetype: str | None = None) -> Persona:
    """Deterministically build a persona; jitter traits so seeds differ."""
    rng = random.Random(f"persona:{seed}:{archetype or ''}")
    pick = None
    if archetype:
        for a in _ARCHETYPES:
            if a[0] == archetype:
                pick = a
                break
        if pick is None:
            raise ValueError(f"unknown archetype: {archetype}")
    else:
        pick = _ARCHETYPES[rng.randrange(len(_ARCHETYPES))]
    name, style, base = pick
    if seed % 5 == 0:  # style drift for part of the population
        style = ("casual", "precise", "terse", "formal")[seed % 4]
    t = replace(
        base,
        patience=_clamp(base.patience + rng.uniform(-0.12, 0.12)),
        ambiguity=_clamp(base.ambiguity + rng.uniform(-0.12, 0.12)),
        decisiveness=_clamp(base.decisiveness + rng.uniform(-0.15, 0.15)),
        politeness=_clamp(base.politeness + rng.uniform(-0.15, 0.15)),
        verbosity=_clamp(base.verbosity + rng.uniform(-0.15, 0.15)),
        trust=_clamp(base.trust + rng.uniform(-0.15, 0.15)),
        rule_emphasis=_clamp(base.rule_emphasis + rng.uniform(-0.12, 0.12)),
    )
    return Persona(name=f"{name}-{seed}", style=style, traits=t,
                   seed=random.Random(f"pseed:{seed}").randrange(10_000_019))


def archetype_names() -> tuple[str, ...]:
    return tuple(a[0] for a in _ARCHETYPES)
