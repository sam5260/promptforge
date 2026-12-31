# Architecture

PromptForge is an offline, deterministic, Python-standard-library tool.
Given a conversation transcript it reconstructs the conversation state and
proposes the next message to send, with the evidence for why. A Manifest V3
browser extension runs the same analysis in JavaScript for seven AI chat
sites. There is no model, no network call, no account, and no telemetry on the
default path.

This document describes the components and the data flow. Security properties
and their limits are documented separately in [`SECURITY.md`](../SECURITY.md);
the test and evaluation design is in [`EVALUATION.md`](EVALUATION.md).

## Design contract

- **Offline.** No module imports a network client. The only server is an
  optional loopback HTTP UI bound to `127.0.0.1`.
- **Deterministic.** Same input, configuration, brain state and `as_of` day
  produce the same card and the same artifacts. No randomness is used outside
  seeded evaluation tooling.
- **No invented decisions.** If the transcript does not contain a user reply
  that resolves a choice, the card sets `your_call` and picks nothing.
- **Standard library only.** Python 3.10+. Node is optional and used only by
  the parity checks and the extension tests.
- **One engine, two runtimes.** `nextmsg.py` is the reference implementation;
  `extension/engine.js` + `extension/rules.json` are the offline browser
  mirror, generated from `nextmsg.py` and parity-checked against it.

## Repository map

| Path | Role |
|---|---|
| `nextmsg.py` | Next-message engine: transcript parsing, state classification, constraints, decision gates, violations, message synthesis, compiled prompt, scoring |
| `forge.py` | Prompt builder: field specs, generation, checklist scoring, fixing, compare, merge, ensemble, lint, learn, brain |
| `context_parser.py` | Turns raw chat text into builder slots and constraints |
| `brain.py` | Local SQLite (WAL) learning store: `brain.db`, deterministic recency-weighted rules, export/import |
| `website.py`, `web/` | Loopback web UI and JSON API (`/` builder, `/next` next-message card) |
| `specs/*.json` | Nine field specs, plus the universal fallback |
| `extension/` | MV3 extension source (dev build with pinned ID and optional loopback bridge) |
| `tools/gen_js_rules.py` | Compiles `nextmsg.py` rule sources into `extension/rules.json` |
| `human_agent/` | Offline synthetic-user evaluation harness |
| `eval/` | Frozen evaluation artifacts: tasks, rubric, config, brain snapshot |
| `fixtures/` | Private fixture format (`SCHEMA.md`, `PASSBAR.md` tracked; real fixtures git-ignored) |
| `tests/` | Full test suite, parity harnesses, packaging gates |
| `scripts/` | Release packaging, store package builder, icons, screenshots, previews |
| `store/` | Chrome Web Store smoke checklist, icons, screenshots |
| `docs/`, `docs/audits/` | Guides and archived audit records |

## Next-message engine (`nextmsg.py`)

`analyze()` is the single entry point. It accepts a raw transcript string or
pre-parsed DOM turns and returns a card:

```json
{
  "summary": {"kind": "...", "tone": "...", "headline": "...",
              "facts": [{"label": "...", "text": "..."}],
              "todo": "...", "choices": ["..."]},
  "state": "...", "message": "...", "compiled_prompt": "...",
  "recommended_mode": "message | compiled_prompt", "prompt_meta": {...},
  "your_call": false, "violations": [], "security_alerts": [],
  "decisions": [{"available": false, "resolved_by_turn": null}],
  "constraints_carried": [{"text": "...", "turn": 1}],
  "why": [{"turn": 3, "quote": "...", "reason": "..."}],
  "alternatives": ["...", "..."], "turn_count": 4, "schema": 1
}
```

Pipeline, in order:

1. **Sanitize and scrub.** Untrusted text is stripped of bidi overrides,
   zero-width characters, control characters and Unicode tag ranges. Text is
   scrubbed for 17 credential patterns (secrets are masked at ingress and
   again on the whole card before return).
2. **Split and normalize turns.** `user:` / `assistant:` markers (plain or
   bracketed), JSONL, Markdown headings and role-prefixed lines are accepted.
   Fenced code is opaque to splitting. `system` / `developer` / `tool` roles
   are preserved and never treated as user constraints. No markers means the
   paste is one user turn.
3. **Extract constraints.** Standing rules are taken from user turns only,
   with the turn that set them; descriptive statements and code comments are
   rejected.
4. **Extract the decision gate.** A posed choice between options is tracked,
   and a later user reply resolves it (recency: a later answer wins). Only a
   user turn can resolve a decision.
5. **Classify state.** Priority: `big_new_task` → `unresolved_error` →
   `unverified_work` → `open_question` → `stated_next_step` → `continue`.
6. **Check violations.** `ignored_ask` (an ask the last reply did not cover)
   and `broke_rule` (a negated/avoid rule whose object the reply touched),
   with fresh-error and pending-agent suppression.
7. **Synthesize the message.** `build_message()` reuses the transcript's own
   words (artifact, rule, claimed change) for a sendable short message.
8. **Compile the full prompt.** `build_contextual_prompt()` combines
   `forge.compile_prompt()` with the live state — violations, error anchor,
   verification gate, decision gate, standing constraints, output contract,
   and a security guardrail section when injection indicators were detected.
   `recommended_mode` is `compiled_prompt` for a new task, an unresolved
   error, any violation, or two or more carried constraints.
9. **Render why and alternatives.** Every `why` item cites a turn number and
   a quote; alternatives exclude the chosen message and end with `Continue.`

## Builder, parser and local brain

- `forge.py` reads `specs/*.json`, renders slot-checked prompts, scores
  checklist coverage, fixes gaps, compares, merges, ensembles with a seeded
  mutation search, and lints specs. Builder scores are structural coverage of
  a checklist, not a model judgement.
- `context_parser.py` maps raw chat text to a field and slot values
  deterministically and never raises on malformed input.
- `brain.py` stores taught edits in `brain.db` (SQLite WAL). Rules weight as
  `count × recency decay` with a 30-day half-life and auto-apply at effective
  weight ≥ 3.0. Explicit user text always wins. Records are length-capped
  and scrubbed of secrets and control characters. `PROMPTFORGE_BRAIN_DB`
  relocates the database.
- `nextmsg.analyze()` defaults to `use_brain=False`. The CLI never opens
  `brain.db`; an API caller may pass `use_brain: true`, which is forwarded to
  `forge.compile_prompt`. Connecting brain state to the engine is listed in
  [`ROADMAP.md`](../ROADMAP.md).

## Web app (`website.py`, `web/`)

A `ThreadingHTTPServer` bound to `127.0.0.1` (default port 8765) serves two
pages and a JSON API:

| Route | Purpose |
|---|---|
| `/` | Builder UI (`web/index.html`) |
| `/next` | Next-message card UI (`web/next.html`) |
| `/api/fields`, `/api/spec`, `/api/gen`, `/api/check`, `/api/fix` | Builder operations |
| `/api/compare`, `/api/merge`, `/api/ensemble`, `/api/lint` | Evaluation and composition |
| `/api/parse`, `/api/compile`, `/api/save` | Chat parsing, compilation, scratch saves |
| `/api/learn`, `/api/brain`, `/api/brain/action` | Local brain read/learn/forget/reset/export |
| `/api/next` | Next-message card |

Request handling is guarded by a loopback `Host` allowlist (DNS-rebinding),
`Origin` and `Sec-Fetch-Site` checks, a pinned extension origin, JSON-only
POST bodies, an 8 MiB body cap, ensemble parameter clamps, masked 500 errors,
security response headers, access-log suppression, and a save-path jail.
The full control list and its limits are in [`SECURITY.md`](../SECURITY.md).

## Extension (`extension/`)

Manifest V3. Permissions: `activeTab`, `scripting`, `sidePanel`,
`clipboardWrite`. The content script is declared for nine HTTPS match
patterns covering seven chat platforms (ChatGPT, Claude, Gemini, DeepSeek,
Perplexity, Grok, Copilot) and no loopback host.

- **`content.js`** — detects the platform, scrapes turns in tiers, removes
  hidden UI nodes and invisible characters, injects the chosen prompt into
  the composer without sending. On unknown pages it only uses an explicit
  text selection.
- **`background.js`** — message router. Rejects messages whose sender is not
  the extension itself or that come from a tab. Dev builds POST to the
  loopback bridge when it is declared and reachable; otherwise they use the
  offline engine.
- **`engine.js` + `rules.json`** — offline analysis engine loaded in the
  service worker via `importScripts`. `rules.json` is generated from
  `nextmsg.py` by `tools/gen_js_rules.py`; the test suite fails if it drifts.
- **`popup.html` / `popup.js`** — popup and side panel UI. Renders the full
  compiled prompt or the quick next message, with why, constraints,
  alternatives, violations and security alerts. Uses `esc()` on rendered
  fields.
- **Store build (`scripts/build_store.py`)** — copies only the extension
  runtime files, strips the dev `key` pin and `host_permissions`, rewrites
  the CSP to `connect-src 'self'`, validates every referenced file, and writes
  a deterministic zip with `manifest.json` at the root. With no host
  permission, the bridge code path is unreachable and no network request is
  possible.

## Evaluation harnesses

- `nextmsg.py --score <dir>` scores private fixtures against the written
  pass bar (see [`EVALUATION.md`](EVALUATION.md)).
- `tests/parity/run.js` compares the Python card with the JS engine over the
  private fixtures; `tests/test_parity_public.py` does the same on synthetic
  transcripts in CI.
- `human_agent/` drives the engine through simulated conversations with
  seeded personas, scenarios, a simulated unreliable assistant, and an
  oracle that grades the card against a ground-truth next message.

## Packaging and release artifacts

`scripts/package.sh` is the only supported source release path: it stages a
clean tree (private and local-state paths excluded), runs the full test suite
from the stage, zips deterministic entries, and runs the packaging tests
against the built zip as a gate. `scripts/build_store.py` builds the
extension-only store package. Both exclude `fixtures/`, `brain.db*`,
`outputs/`, `prompts/`, `tmp/`, `dist/`, `node_modules/` at any depth and
bytecode.

## Local state vs. shipped files

Never committed and never shipped: `fixtures/*` (except `SCHEMA.md` and
`PASSBAR.md`), `brain.db*`, `outputs/`, `prompts/`, `tmp/`, `dist/`,
`my.txt`, `node_modules/`, `__pycache__/`, `.playwright-mcp/`. The store zip
contains only the extension runtime and icons — no docs, Python, or database.
