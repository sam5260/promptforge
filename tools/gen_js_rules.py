#!/usr/bin/env python3
"""tools/gen_js_rules.py - compile nextmsg.py rule sources into extension/rules.json.

Single source of truth for the offline JS engine: every signal regex, the role
map, state priority, rule word-lists, why-reasons and alternatives are read
from nextmsg.py here. If a symbol moves or disappears this generator fails
loudly instead of letting the extension drift.

CLI:
    python3 tools/gen_js_rules.py            # write extension/rules.json
    python3 tools/gen_js_rules.py --check    # fail if rules.json is stale
    python3 tools/gen_js_rules.py --out PATH
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import inspect
import json
import re
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "extension" / "rules.json"


class ExtractionError(Exception):
    """nextmsg.py no longer exposes a rule the generator depends on."""


class MissingPatternError(ExtractionError):
    """A required compiled pattern (or rule constant) is absent."""


# Compiled patterns the JS engine needs. Keep this list explicit: a missing
# entry is a hard failure, never a silent omission.
REQUIRED_PATTERNS = (
    "ROLE_RE",
    "ROLE_HEADING_RE",
    "ERROR_RE",
    "RESOLVE_RE",
    "CLAIM_RE",
    "VERIFY_RE",
    "PENDING_RE",
    "BIG_RE",
    "CONTINUE_RE",
    "STEP_RE",
    "AGENT_STEP_RE",
    "CONSTR_RE",
    "DIRECTIVE_RE",
    "GENERIC_ACTION_RE",
    "NEG_CLAUSE_RE",
    "_NEG_WORD_RE",
    "_ALWAYS_RE",
    "_CHOICE_DO_RE",
    "_OPT_ALT_RE",
    "_OPT_SPLIT_RE",
    "_OPT_VERB_CUT_RE",
    "_OPT_QUAL_META_RE",
    "_OPT_TAIL_CUT_RE",
    "_INVISIBLE_INJECTION_RE",
    "_BIG_PREFIX_RE",
    "ERROR_HARD_RE",
    "TECH_RE",
    "_NEGATED_TAIL_RE",
    "NOW_STEP_RE",
    "_PROCEED_Q_RE",
    "_FENCE_BLOCK_RE",
    "_NOT_RULE_RE",
    "_NARRATIVE_RE",
    "_HI_NEG_RE",
    "_HI_ONLY_RE",
    "_HI_CLAUSE_RE",
    "_HI_OBJ_TAIL_RE",
    "_REPLY_CLAUSE_RE",
    "_REPLY_NEG_RE",
    "_REVOKE_LEAD_RE",
    "_YES_NO_Q_RE",
    "_WORK_RE",
    "_OPEN_ENDED_RE",
    "_DELIVER_RE",
    "_HARMLESS_INVISIBLE_RE",
    "_NOT_DONE_RE",
    "_REVOKE_RE",
    "_ALLOW_RE",
    "_REVOKE_BLOCK_RE",
    "_ASK_TAIL_RE",
)

REQUIRED_CONSTANTS = (
    "STATES",
    "_ROLE_MAP",
    "ASK_VERBS",
    "_WEAK",
    "_OPT_HEAD_STRIP",
    "_OBJ_DIR_WORDS",
    "_OBJ_ARTICLES",
    "_GENERIC_HEADS",
    "_GENERIC_OBJECTS",
    "_TYPO_DIRECTIVES",
    "_WHY_WHY",
    "_ALTS",
    "_SUMMARY",
    "_FACT_LABELS",
    "_ALERT_TEXT",
    "_PAST_IRREGULAR",
    "_PROMPT_INJECTION_PATS",
    "_SECRET_PATS",
    "classify",
)

_UNSUPPORTED_FLAGS = re.VERBOSE | re.ASCII | re.LOCALE


def _flag_bits(rx: re.Pattern, where: str) -> str:
    if rx.flags & _UNSUPPORTED_FLAGS:
        raise ExtractionError(
            f"{where}: unsupported Python regex flags {rx.flags}; "
            "JS engine only supports I/M/S")
    flags = ""
    if rx.flags & re.IGNORECASE:
        flags += "i"
    if rx.flags & re.MULTILINE:
        flags += "m"
    if rx.flags & re.DOTALL:
        flags += "s"
    return flags


def normalize_pattern(rx: re.Pattern, where: str) -> dict:
    """Python compiled regex -> JS-compatible {source, flags}.

    Strips inline (?i) flags into the flag string and rewrites Python's
    \\UXXXXXXXX escapes to JS \\u{...} (enabling the u flag for that pattern).
    """
    if not isinstance(rx, re.Pattern):
        raise MissingPatternError(f"{where}: expected compiled re.Pattern, got {type(rx).__name__}")
    flags = _flag_bits(rx, where)
    source = rx.pattern
    if not isinstance(source, str) or not source:
        raise ExtractionError(f"{where}: empty pattern source")

    # Inline leading flags like (?i) are invalid in JS regex literals/constructors.
    while True:
        m = re.match(r"^\(\?([aiLmsux]+)\)", source)
        if not m:
            break
        for ch in m.group(1):
            if ch == "i":
                if "i" not in flags:
                    flags += "i"
            elif ch == "m":
                if "m" not in flags:
                    flags += "m"
            elif ch == "s":
                if "s" not in flags:
                    flags += "s"
            else:
                raise ExtractionError(f"{where}: unsupported inline flag (?{ch})")
        source = source[m.end():]

    # Python \U000e0000 -> JS \u{E0000} with the u flag.
    if re.search(r"\\U[0-9A-Fa-f]{8}", source):
        def _u(m: re.Match) -> str:
            cp = int(m.group(1), 16)
            if cp > 0x10FFFF:
                raise ExtractionError(f"{where}: code point out of range U+{m.group(1)}")
            return f"\\u{{{cp:X}}}"
        source = re.sub(r"\\U([0-9A-Fa-f]{8})", _u, source)
        if "u" not in flags:
            flags += "u"

    # Canonical flag order i,m,s,u
    flags = "".join(ch for ch in "imsu" if ch in flags)
    return {"source": source, "flags": flags}


def _require(mod, name: str):
    if not hasattr(mod, name):
        raise MissingPatternError(f"nextmsg.{name} is missing; cannot generate JS rules")
    return getattr(mod, name)


def _role_words(pattern_source: str, where: str) -> list[str]:
    m = re.search(r"\((user(?:\|[a-z]+)+)\)", pattern_source)
    if not m:
        raise ExtractionError(f"{where}: cannot locate role-word alternation group")
    return m.group(1).split("|")


def _extract_state_priority(mod) -> tuple[list[str], list[str]]:
    classify = _require(mod, "classify")
    try:
        src = inspect.getsource(classify)
    except (OSError, TypeError) as exc:
        raise ExtractionError(f"cannot read classify() source: {exc}") from exc
    tree = ast.parse(textwrap.dedent(src))
    if not tree.body or not isinstance(tree.body[0], ast.FunctionDef):
        raise ExtractionError("classify source did not parse to a function")
    fn = tree.body[0]
    guard = None
    for stmt in fn.body:
        if isinstance(stmt, ast.If) and ast.unparse(stmt.test) == "not turns":
            guard = stmt
            break
    if guard is None:
        raise ExtractionError("classify(): empty-turn guard `if not turns:` not found")

    class Collector(ast.NodeVisitor):
        def __init__(self) -> None:
            self.found: list[str] = []

        def visit_If(self, node: ast.If) -> None:  # noqa: N802 (ast API)
            if node is guard:
                return
            self.generic_visit(node)

        def visit_Return(self, node: ast.Return) -> None:  # noqa: N802
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                self.found.append(node.value.value)

    collector = Collector()
    collector.visit(fn)
    priority: list[str] = []
    for state in collector.found:
        if state not in priority:
            priority.append(state)

    states_raw = _require(mod, "STATES")
    states = list(states_raw)
    if not states or any(not isinstance(s, str) for s in states):
        raise ExtractionError("STATES must be a non-empty sequence of state names")
    if len(priority) != len(states) or set(priority) != set(states):
        raise ExtractionError(
            f"classify() return order {priority!r} does not cover STATES {states!r}")
    return priority, states


def _py_replacement_to_js(rep: str, where: str) -> str:
    if not isinstance(rep, str):
        raise ExtractionError(f"{where}: replacement must be a string")
    parts = re.split(r"(\\(?:[1-9][0-9]?))", rep)
    out: list[str] = []
    for part in parts:
        m = re.fullmatch(r"\\([1-9][0-9]?)", part)
        if m:
            out.append("$" + m.group(1))
        else:
            out.append(part.replace("$", "$$"))
    return "".join(out)


def _extract_patterns(mod) -> dict:
    patterns: dict[str, dict] = {}
    for name in REQUIRED_PATTERNS:
        rx = _require(mod, name)
        patterns[name] = normalize_pattern(rx, f"nextmsg.{name}")
    return patterns


def _extract_prompt_injection(mod) -> list[dict]:
    raw = _require(mod, "_PROMPT_INJECTION_PATS")
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ExtractionError("_PROMPT_INJECTION_PATS must be a non-empty list")
    out: list[dict] = []
    for i, pair in enumerate(raw):
        if not (isinstance(pair, (list, tuple)) and len(pair) == 2):
            raise ExtractionError(f"_PROMPT_INJECTION_PATS[{i}] is not a (regex, kind) pair")
        rx, kind = pair
        if not isinstance(kind, str) or not kind:
            raise ExtractionError(f"_PROMPT_INJECTION_PATS[{i}] kind must be a string")
        spec = normalize_pattern(rx, f"_PROMPT_INJECTION_PATS[{i}]")
        spec["kind"] = kind
        out.append(spec)
    return out


def _extract_secret_patterns(mod) -> list[dict]:
    raw = _require(mod, "_SECRET_PATS")
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ExtractionError("_SECRET_PATS must be a non-empty list")
    out: list[dict] = []
    for i, pair in enumerate(raw):
        if not (isinstance(pair, (list, tuple)) and len(pair) == 2):
            raise ExtractionError(f"_SECRET_PATS[{i}] is not a (regex, replacement) pair")
        rx, rep = pair
        spec = normalize_pattern(rx, f"_SECRET_PATS[{i}]")
        spec["replacement"] = _py_replacement_to_js(rep, f"_SECRET_PATS[{i}]")
        out.append(spec)
    return out


def _string_list(value, where: str) -> list[str]:
    if not isinstance(value, (list, tuple, set, frozenset)):
        raise ExtractionError(f"{where} must be an iterable of strings")
    items = [str(v) for v in value]
    if not items or any(not v for v in items):
        raise ExtractionError(f"{where} must not contain empty entries")
    return items


def extract_rules(mod) -> dict:
    """Extract the complete rule payload (without rules_hash) from nextmsg."""
    for name in REQUIRED_CONSTANTS:
        _require(mod, name)

    patterns = _extract_patterns(mod)
    role_map_raw = _require(mod, "_ROLE_MAP")
    if not isinstance(role_map_raw, dict) or not role_map_raw:
        raise ExtractionError("_ROLE_MAP must be a non-empty dict")
    role_map: dict[str, str] = {}
    for k in sorted(role_map_raw):
        v = role_map_raw[k]
        if not isinstance(k, str) or not isinstance(v, str):
            raise ExtractionError("_ROLE_MAP keys and values must be strings")
        if v not in ("user", "assistant", "system") or k != k.lower():
            raise ExtractionError(f"_ROLE_MAP entry {k!r}:{v!r} is not a lowercase user/assistant/system role")
        role_map[k] = v

    role_words = _role_words(patterns["ROLE_RE"]["source"], "ROLE_RE")
    heading_words = _role_words(patterns["ROLE_HEADING_RE"]["source"], "ROLE_HEADING_RE")
    expected_words = set(role_map) | {"user", "assistant"}
    if set(role_words) != expected_words:
        raise ExtractionError(
            f"ROLE_RE role words {role_words!r} do not match _ROLE_MAP + user/assistant")
    if set(heading_words) != expected_words:
        raise ExtractionError(
            f"ROLE_HEADING_RE role words {heading_words!r} do not match _ROLE_MAP + user/assistant")

    states_priority, states = _extract_state_priority(mod)

    why_raw = _require(mod, "_WHY_WHY")
    if not isinstance(why_raw, dict) or set(why_raw) != set(states):
        raise ExtractionError("_WHY_WHY keys must cover every state in STATES")
    why_reasons: dict[str, list] = {}
    for st in sorted(why_raw):
        val = why_raw[st]
        if not (isinstance(val, (list, tuple)) and len(val) == 2
                and all(isinstance(x, str) for x in val)):
            raise ExtractionError(f"_WHY_WHY[{st!r}] must be a (reason, tag) pair of strings")
        why_reasons[st] = list(val)

    alts_raw = _require(mod, "_ALTS")
    if not isinstance(alts_raw, dict) or not alts_raw:
        raise ExtractionError("_ALTS must be a non-empty dict")
    alternatives: dict[str, list] = {}
    for k in sorted(alts_raw):
        alternatives[str(k)] = _string_list(alts_raw[k], f"_ALTS[{k!r}]")

    summary = {k: _string_list(v, f"_SUMMARY[{k!r}]")
               for k, v in sorted(_require(mod, "_SUMMARY").items())}
    fact_labels = dict(sorted(_require(mod, "_FACT_LABELS").items()))

    ask_verbs = _string_list(_require(mod, "ASK_VERBS"), "ASK_VERBS")
    weak_words = sorted(set(_string_list(_require(mod, "_WEAK"), "_WEAK")))
    opt_head_strip = sorted(set(_string_list(_require(mod, "_OPT_HEAD_STRIP"), "_OPT_HEAD_STRIP")))
    obj_dir_words = sorted(set(_string_list(_require(mod, "_OBJ_DIR_WORDS"), "_OBJ_DIR_WORDS")))
    obj_articles = sorted(_string_list(_require(mod, "_OBJ_ARTICLES"), "_OBJ_ARTICLES"))
    generic_heads = sorted(_string_list(_require(mod, "_GENERIC_HEADS"), "_GENERIC_HEADS"))
    generic_objects = sorted(_string_list(_require(mod, "_GENERIC_OBJECTS"), "_GENERIC_OBJECTS"))
    typo_directives = _string_list(_require(mod, "_TYPO_DIRECTIVES"), "_TYPO_DIRECTIVES")
    opt_name_skip = sorted(set(_string_list(_require(mod, "_OPT_NAME_SKIP"), "_OPT_NAME_SKIP")))

    return {
        "schema": 1,
        "source": "nextmsg.py",
        "generator": "tools/gen_js_rules.py",
        "hash_alg": "sha256",
        "states": states,
        "state_priority": states_priority,
        "role_map": role_map,
        "role_words": role_words,
        "patterns": patterns,
        "prompt_injection": _extract_prompt_injection(mod),
        "secret_patterns": _extract_secret_patterns(mod),
        "ask_verbs": ask_verbs,
        "weak_words": weak_words,
        "opt_head_strip": opt_head_strip,
        "obj_dir_words": obj_dir_words,
        "obj_articles": obj_articles,
        "generic_heads": generic_heads,
        "generic_objects": generic_objects,
        "typo_directives": typo_directives,
        "opt_name_skip": opt_name_skip,
        "why_reasons": why_reasons,
        "alternatives": alternatives,
        "summary": summary,
        "fact_labels": fact_labels,
        "alert_text": dict(sorted(_require(mod, "_ALERT_TEXT").items())),
        "past_irregular": dict(
            sorted(_require(mod, "_PAST_IRREGULAR").items())),
    }


def canonical_hash(doc: dict) -> str:
    """sha256 over the canonical JSON payload excluding rules_hash itself."""
    payload = {k: v for k, v in doc.items() if k != "rules_hash"}
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_document(mod) -> dict:
    payload = extract_rules(mod)
    rules_hash = canonical_hash(payload)
    doc = dict(payload)
    doc["rules_hash"] = rules_hash
    return doc


def render_rules(doc: dict) -> str:
    """Deterministic bytes-as-text for extension/rules.json (sorted keys, LF)."""
    return json.dumps(doc, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def load_nextmsg():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import nextmsg  # noqa: PLC0415
    return nextmsg


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gen_js_rules",
        description="Extract nextmsg.py rule sources into extension/rules.json.")
    parser.add_argument("--out", default=str(DEFAULT_OUT),
                        help="output path (default: extension/rules.json)")
    parser.add_argument("--check", action="store_true",
                        help="verify output is byte-identical; do not write")
    args = parser.parse_args(argv)

    out_path = Path(args.out)
    try:
        mod = load_nextmsg()
        doc = build_document(mod)
        text = render_rules(doc)
    except ExtractionError as exc:
        print(f"[gen_js_rules] FAIL: {exc}", file=sys.stderr)
        return 2

    existing = None
    if out_path.exists():
        existing = out_path.read_bytes()
    want = text.encode("utf-8")

    if args.check:
        if existing is None:
            print(f"[gen_js_rules] FAIL: {out_path} is missing; "
                  "run python3 tools/gen_js_rules.py", file=sys.stderr)
            return 1
        if existing != want:
            print(f"[gen_js_rules] FAIL: {out_path} is stale (nextmsg.py drifted); "
                  "run python3 tools/gen_js_rules.py", file=sys.stderr)
            return 1
        print(f"rules.json in sync  rules_hash={doc['rules_hash']}")
        return 0

    if existing != want:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(want)
    print(f"wrote {out_path}  rules_hash={doc['rules_hash']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
