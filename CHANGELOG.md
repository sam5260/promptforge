# Changelog

All notable changes to PromptForge. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow the
repository's tags. Dates are the commit or tag date from git — never inferred.
Commit hashes are cited where the change is verifiable in history; line
numbers and test counts in older notes are snapshots and may drift.

Tags in this repository: `v2.0-step1` (2026-10-05, determinism milestone) and
`v2.0.0` (2026-12-20). Everything before `v2.0-step1` is grouped under
**Pre-2.0 history** rather than given invented version numbers.

## [Unreleased]

Professionalization pass after the `v2.0.0` tag (`d87e554`): documentation
suite, audit migration, GitHub presentation, CI validation and licensing. Not
part of that tag; ships in the next commit/tag on `master`.

### Changed

- Results are written for people: the card has a `summary` (what happened, the
  evidence, what to do), shown first in the popup, on `/next` and in the CLI.
  Technical details moved into "How this was worked out".
- When the AI asks for a decision, the popup offers the possible answers as
  buttons and leaves the message empty until the user picks or types one.
- Every alternative is now a message that can be sent as it is.

### Fixed

- The extension keeps the line breaks between paragraphs, headings, lists and
  code blocks when it reads a chat. They used to run together into one line.
- "Then" in a story or a how-to answer is no longer reported as the AI's next
  step. The AI has to say that it will do something.
- Next-message engine (`nextmsg.py` and `extension/engine.js`), all covered by
  `tests/test_engine_accuracy.py`:
  - an error the user says is gone ("that did the trick", "problem solved") is
    closed, and "still not fixed" no longer counts as resolved;
  - "Now add X" after a resolved error becomes the next step;
  - a rule the user takes back ("forget the no-Redis rule", "Redis is fine
    now") is no longer carried or reported as broken;
  - "failed" / "failure" as a topic is not an error unless the thread is
    technical;
  - an agent question with no listed options is the user's call instead of
    `Continue.`; plain "Should I proceed?" still gets `Continue.`;
  - "I only started last week" and "I don't know why" are not rules;
  - common Hinglish rules, errors and claims are recognised;
  - "did not touch X", "without changing X" and "X is untouched" are not
    reported as breaking a rule about X;
  - "changed its color" no longer breaks "don't change the API": a general
    verb needs the rule's object in the reply.
- `/api/next` ignores `use_brain` for extension requests, as `/api/compile`
  already did, so learned preferences never reach extension output.
- The extension engine now matches Python on typo tolerance, fenced code,
  preferences and descriptive "no ..." sentences.
- Line-by-line re-audit of the whole engine (`nextmsg.py` / `extension/engine.js`,
  `context_parser.py`, `brain.py`, `forge.py`, `website.py`, the extension's
  popup/background/content scripts), all covered by new or extended tests:
  - a content request the AI actually answered ("Show me a recipe", "Write a
    poem", "Create a study plan") is no longer reported as ignored;
  - a chat pasted from the page ("You said: / ChatGPT said:", "ChatGPT:",
    "Copilot:") is split into separate turns instead of read as one message;
    a JSONL log whose `content` is a list of `{"type":"text","text":...}`
    parts is read as text instead of stringified;
  - "I have not verified it yet" / "Not all tests pass yet" no longer count
    as a verification claim;
  - broken-rule detection now catches irregular verbs ("Never run
    migrations" / "I ran the migrations", "Don't use Redis" / "I used
    Redis"), while "used csv instead of Redis" and "updated cache.py" (no
    second cache) are still not flagged;
  - past tense is now grammatical ("wrote", "dropped", "sent", "made", "ran")
    instead of "writed" / "droped" / "sended"; "never write to prod.db"
    no longer becomes the accusation's object;
  - a step sentence joined to a rule gets its own full stop ("...then run
    the tests. Keep the endpoints unchanged.") instead of running on;
  - once the user's own open question has been answered by the AI, it no
    longer blocks the reply as `your_call`; "neither, use MySQL" resolves an
    either/or question instead of being ignored;
  - false "suspicious text" alerts are gone for CRLF line endings, a file's
    BOM, emoji/Hindi joiner characters, `?id=`/`?utm_source=` in ordinary
    links, `curl http://localhost`, and the user's own "forget the rule
    about Redis"; alert text now reads in plain language instead of regex
    jargon;
  - a thread about a recipe, a poem, an essay or a plain question no longer
    triggers "run the tests" as if it were unverified code;
  - `context_parser`: a template needs a security/ML signal, not one weak
    keyword, so "bakery website login form" no longer picks a cyberattack
    template; `audit ... for sqli` still picks `cyber.web`. Marker words
    ("never", "avoid") now require word boundaries so "nevertheless" and
    "unavoidable" are not misread; the `feature` slot name is corrected;
  - `brain`: a learned preference for an underscore slot (e.g.
    `failure_cost`) now actually applies instead of being silently ignored;
  - the CLI (`nextmsg.py`, `forge.py`) prints a short `[!]` message instead
    of a Python traceback for a missing file or a permission error;
  - `website.py`: a wrong-typed JSON field (e.g. a number where text is
    expected) is a 400, not a 500; `/api/save` rejects a path that uses a
    trailing dot/space or a `:` stream to slip past a protected directory on
    Windows; the local server now reports a busy port instead of crashing,
    and no longer lets a second copy share one silently on Windows;
  - the compiled prompt no longer tells the AI to "honor every standing
    constraint" when there are none;
  - the extension no longer confuses `netflix.com` with `x.com`; nested
    Claude.ai message nodes are no longer read twice; a popup talking to an
    old local server with no `summary` now falls back to the offline engine
    instead of crashing, and the fetch now times out instead of hanging;
    a failed scan clears the previous result instead of leaving it on
    screen; the manual-paste box now reports its own errors instead of
    getting stuck on "Working it out…".

### Added

- `LICENSE` — standard MIT License, `Copyright (c) 2026 sam5260`, added to the
  required-artifact lists in `scripts/package.sh` and `tests/test_packaging.py`
  so every release zip must carry it.
- `SECURITY.md` — code-verified security architecture (P1–P5, 17-pattern DLP,
  Trojan Source/Unicode handling, prompt-injection alerts, transcript
  sanitization, localhost guards, request limits, MV3 sender isolation, store
  package), supported-versions table, implemented-vs-future split, local data
  flow, and GitHub private vulnerability reporting (enabled on the repository).
- `PRIVACY.md` rewritten: explicit store-package vs unpacked-development
  network behavior (store build makes no network requests), permission table,
  and what is and is not stored.
- Documentation suite: `CONTRIBUTING.md`, `ROADMAP.md`,
  `docs/ARCHITECTURE.md`, `docs/USER_GUIDE.md`, `docs/DEVELOPMENT.md`,
  `docs/EVALUATION.md`, guarded by `scripts/check_docs.py` (required files,
  relative links and anchors; `--artifacts` checks built zips) and
  `tests/test_docs.py`.
- GitHub presentation: `.github/ISSUE_TEMPLATE/` (bug form, feature form,
  config with private-reporting link), `.github/PULL_REQUEST_TEMPLATE.md`,
  `.github/dependabot.yml` (weekly `github-actions`), and
  `.github/social-preview.png` generated by `scripts/make_social_preview.py`
  (GitHub repository Settings upload remains a manual UI step). Private
  vulnerability reporting is enabled; `master` branch protection blocks force
  pushes and deletions and requires the four CI checks on pull requests.
- `.github/workflows/ci.yml` — Ubuntu (Python 3.10, 3.12) and Windows (3.12)
  matrix running docs link-check, `gen_js_rules.py --check`, `make test` on
  Ubuntu and `python -m unittest discover -s tests` on Windows (the matrix
  interpreter, not the runner's default `py -3`), plus `python forge.py lint`;
  separate
  Ubuntu `package` job runs `scripts/package.sh` (stage tests + zip gate),
  `scripts/build_store.py` and `scripts/check_docs.py --artifacts`. Actions
  pinned to full commit SHAs (`checkout` v7.0.1, `setup-python` v7.1.0);
  read-only token, no release or deploy steps.
- `tests/test_parity_public.py` + `tests/parity/public_run.js` — public
  synthetic Python-vs-JavaScript parity check (no fixtures; skips when Node is
  absent). The private-fixture `tests/parity/run.js` workflow is unchanged.
- `CHANGELOG.md` (this file), reconstructed from the README history, git tags
  and commit history.

### Changed

- `README.md` rewritten: CI badge, two-line pitch, a real `Input Transcript →
  Output Card` example captured verbatim from `python3 nextmsg.py` on a
  synthetic four-turn transcript, tracked screenshots, documentation index,
  short security and history summaries linking out, honest synthetic-evaluation
  wording, roadmap-linked remaining-work section, and an MIT license section.
  Stale claims corrected: test count (296 with the docs tests), DLP pattern count
  (17, not 16), the actual `nextmsg.py` ↔ `brain.db` relationship, and the
  builder-only `--no-brain` / `--as-of` flags.
- `BUGS.md` and `TODO.md` migrated to `docs/audits/` with archive headers
  preserving the audit history; `ROADMAP.md` is now the forward plan. Every
  bug entry remains classified with its regression test.
- `run.sh` and `scripts/package.sh` keep their executable mode in git
  (`100755`), so a fresh Linux/macOS checkout passes the stage test.
- `scripts/package.sh` and `tests/test_packaging.py`: required-artifact lists
  expanded to the documentation set, `scripts/check_docs.py` and
  `scripts/make_social_preview.py`; `node_modules` is excluded at any depth
  (`DIRS_ANY`), so nested dependency trees can never be staged or zipped.

## [v2.0.0] — 2026-12-20

Tag `v2.0.0` at `d87e554`. The release that makes the next-message engine the
primary product and the prompt builder the secondary surface.

### Added

- **Next-message engine** (`nextmsg.py`, `f779e97`, `7722353`, `dc8578a`) —
  paste a transcript, get the next message to send: state classification
  (new task → unresolved error → unverified work → open question → stated next
  step → continue), constraints carried with the turn they were set on,
  decision gates with recency resolution, violation checks (`ignored_ask`,
  `broke_rule`), alternatives, and a machine-readable card (`--json`).
- **Pass bar and fixtures** (`f779e97`) — the bar is written before the run
  (`fixtures/PASSBAR.md`, 2026-10-05): intent ≥ 7/10, constraints 10/10,
  invented decisions 0 (absolute blocker), strictly better than the literal
  `Continue.` baseline. `python3 nextmsg.py --score fixtures` is the runner.
- **`/next` page** (`f779e97`, `dc8578a`) — one paste box, one card carrying
  both the quick next message and the full compiled prompt.
- **Target-aware short message synthesis** (`build_message()`, `nextmsg.py`)
  — the quick message reuses the ask's own words (artifact, step, rule) and the
  reply's own claim, landing within ≤ 3 word edits of the natural next message.
  A typo-tolerant rule path (`_typo_match`, `_transposed`) keeps a rule attached
  to its object when the user transposes letters (`wrtier`, `nveer`).
  Verified: `--score fixtures` reports 10/10 sendable, 0 edit-misses, beats
  `Continue.` 9, ties 1, worse 0; regression tests
  `test_transposed_directive_typo_still_extracts_rule`,
  `test_transposed_rule_object_still_breaks`,
  `test_typoed_ask_artifact_claimed_is_not_ignored_ask`,
  `test_transposed_readme_claim_is_not_ignored_ask`,
  `test_message_quality_numbers_reported` (`tests/test_nextmsg.py`).
- **Universal AI Prompt Giver** (`06a19a9`) — `compiled_prompt` combines
  `forge.compile_prompt` with live conversation state; transcripts accepted as
  plain text, JSONL, Markdown headings, and structured DOM turns.
- **Browser extension** (`06a19a9`, `d627b8b`) — MV3 popup + side panel +
  offline JS engine for ChatGPT, Claude, Gemini, DeepSeek, Perplexity, Grok and
  Copilot; scrapes the active chat, analyzes it, inserts the next prompt into
  the input box. `node tests/parity/run.js` → 10/10 fixtures agree with the
  Python card (state, your_call, constraints, message, violations, decisions,
  why, alternatives, recommended mode, turn count, security alerts);
  `compiled_prompt` identical on 9/10 (the `big_new_task` fixture uses the
  local forge on the Python side).
- **Adversarial suite** (`tests/test_adversarial.py`, `06a19a9`) — 67 tests in
  8 categories: secret redaction, prompt-injection detection, constraint
  extraction, decision gates, parser edges, brain hardening, forge slot
  injection, website/API boundary. Every failure found in the audit is closed
  and guarded (see `BUGS.md`).
- **Human-simulation lab** (`human_agent/`, `6d94028`) — offline synthetic-user
  harness, stdlib only: 7 personas with deterministic adjacent-transposition
  typos, 13 scenarios, a simulated unreliable assistant, and an oracle that
  grades the card against the ground-truth next message. Writes
  `conversations.jsonl`, `summary.json`, `findings.json`, `REPORT.md` per run
  under `outputs/human_agent/runs/` (local state, never shipped).
- **Frozen evaluation artifacts** (`ddd35a2`, `e2e5483`) — Gate-4 eval
  tasks/rubric/config/brain snapshot pinned byte-for-byte via `.gitattributes`
  (`eval/* -text`) so EOL conversion cannot shift a hash. Shelved with the
  builder.
- **Release lane** (`06a19a9`) — `run.sh`, `Makefile`, `scripts/package.sh`
  (staged clean tree, stage-tested, reproducible zip), `tests/test_packaging.py`,
  and a `.gitignore` that keeps local state out of git and out of the artifact.
- **Chrome Web Store package** (`d627b8b`) — `scripts/build_store.py`,
  extension icons, 1280×800 popup previews, `STORE_LISTING.md`, `PRIVACY.md`,
  and `store/SMOKE_TEST.md`. The store zip strips the dev `key` pin, drops
  `host_permissions` and the localhost CSP, and puts `manifest.json` at the zip
  root (11 files, deterministic).
- **Provenance metadata** (`9de11a2`, `f41e816`) — `brain_hash` (sha256 of the
  effective rule payload + day) and `specs_hash` ride reports and JSON as
  metadata, never inside the prompt text; `schema: 1` on report and gen
  payloads.

### Changed

- **Primary surface is now the next-message card**, not the builder. The
  builder (field specs, generation, scoring, fixing, comparing, merging,
  ensembling, chat parsing) is documented as secondary and unchanged in
  capability.
- **Web UI** — the wizard reads the pasted chat, analyses the field and builds
  the prompt; template, length and category controls were removed in favour of
  a universal no-template fallback (`c757aca`, carried into this release).
- **`nextmsg.py` output objects are extension-safe** (`dc8578a`) — plain JSON
  types throughout, so the MV3 bridge and the offline JS engine consume the
  same card.
- **`as_of` clock semantics** (`f41e816`) — `_as_of_ts` pins to UTC midnight;
  previously auto-tier rules were silently dropped between local midnight and
  UTC midnight.

### Fixed

- **Four defects from the first real-transcript runs** (`7722353`), each with a
  regression test: secrets scrubbed at the output boundary
  (`test_secret_never_reaches_card`), rule sentences kept out of the ask lane
  (`test_rule_sentence_not_double_counted`), option lead-ins stripped
  (`test_option_lead_in_stripped`), and "Next I'll…" recognized as an
  announcement rather than a bare `continue`
  (`test_assistant_next_ill_announced`, `test_user_next_ill_not_bare_continue`).
- **Constraint false positives** (`06a19a9`) — descriptive "no …" statements
  and fenced-code comments no longer become standing rules; `avoid X` rules are
  now violation-checked; the U+2019 apostrophe (`don’t`) is accepted by rule
  extraction and enforcement.
- **Nested Tier-4 message matches double-counted** (`d87e554`) — the extension
  content script now dedupes nested matches so a DOM turn is counted once.
- **All 21 adversarial bugs closed** (`BUGS.md`, fixes landed in `06a19a9` and
  follow-ups), grouped:
  - secret split across newline/turn leaking into card and compiled prompt
    (BUG-01);
  - instruction-override paraphrases, ChatML/bracketed delimiters, Markdown /
    HTML / path / keywordless-query exfil beacons, and `curl.exe` / `wget.exe`
    command cradles not detected (BUG-02–BUG-05);
  - credentials and invisible characters persisted in learned brain rules and
    replayed/exported (BUG-06, BUG-07);
  - pinned extension able to use or force the learned brain (BUG-08);
  - `system` / `developer` roles coerced to `user`, and a system prompt carried
    as a user constraint (BUG-09);
  - smart-apostrophe rules, `avoid` rules, fenced-code comments and descriptive
    "no …" statements mis-extracted (BUG-10–BUG-13);
  - questions without `?` never gating, and `queue:`-prefixed options never
    resolving (BUG-14, BUG-15);
  - JSON `null` slots rendering the literal `None`, including under strict mode
    (BUG-16);
  - newline/heading slot injection forging sections or replacing canonical
    Role/Task, and second-pass slot substitution (BUG-17, BUG-18);
  - slot-injected `## Your preferences` truncating the compiled prompt
    (BUG-19);
  - bold role markers leaving `** ` residue (BUG-20);
  - non-string save text returning 500 and raw Python exception text echoed for
    bad `slots` (BUG-21).
  Each is guarded by a named test in `tests/test_adversarial.py`; the suite
  runs 67/67 green.

### Security

- **P1 — extension impersonation and GET exfiltration** (`06a19a9`): a
  deterministic RSA-2048 public `key` is pinned in `extension/manifest.json`
  (extension ID `chrome-extension://paiodopgkijlbdgomddllnafdkejjkgj`);
  `website.py` locks `PINNED_EXTENSION_ORIGINS` to that ID and adds GET
  `Origin` / `Sec-Fetch-Site: cross-site` guards, so a foreign extension cannot
  read `/api/brain?action=export` or impersonate PromptForge.
- **P2 — supply-chain save jail** (`06a19a9`): `/api/save` blocks root-level
  writes and denies `specs/`, `extension/`, `eval/`, `tests/`, `web/`,
  `fixtures/` (`DENIED_SAVE_DIRS`), so saved text cannot poison specs, manifest
  permissions or frozen eval configs.
- **P3 — resource exhaustion and info leak** (`06a19a9`): `/api/ensemble`
  clamped (`attempts <= 64`, `top <= 20`), negative/malformed `Content-Length`
  rejected, request body capped at 8 MiB, and 500 errors masked to
  `"[!] internal server error"`.
- **P4 — `Open Website.bat` CWD hijack** (`06a19a9`): sets
  `NoDefaultCurrentDirectoryInExePath=1` and resolves `python.exe` via full path
  or `where.exe`, so a dropped `python.bat` cannot hijack startup.
- **P5 — localhost and generic body-scrape leak** (`06a19a9`): removed
  `127.0.0.1` / `localhost` from `manifest.json` `content_scripts.matches`;
  Tier-5 full-body fallback scraping on `generic` pages disabled (explicit text
  selection required on unknown sites).
- **Red-team defenses** (`06a19a9`): indirect prompt-injection and Trojan-Source
  Unicode smuggling detection, secret scrubbing at ingress and egress (17
  credential patterns at audit time), MV3 sender isolation, a dual-factor
  extension header check, and a `.txt` / `.md` / `.json` / `.prompt` save
  allowlist.
- **Localhost server guard** (`f41e816`): DNS-rebinding `Host` allowlist,
  cross-origin POST rejection (CSRF — teach is a write path into the brain),
  JSON-only POST bodies, traversal tests.
- **Brain record sanitization** (`f41e816`): control-character stripping widened
  to ZWSP, BOM, word joiner and ASCII-tag ranges before anything is stored.

### Removed

- `127.0.0.1` and `localhost` from the extension's `content_scripts.matches`
  (P5).
- Tier-5 full-body fallback scraping on generic pages (P5).
- Template, length and category controls from the web UI (`c757aca`) — replaced
  by chat-driven field analysis and a universal fallback.

## [v2.0-step1] — 2026-10-05

Tag `v2.0-step1` at `9de11a2`. Determinism and provenance milestone: the
release gate that made every artifact byte-reproducible.

### Added

- `--as-of YYYY-MM-DD` day-pinning for recency decay, so a run is reproducible
  on any day.
- `brain_hash` provenance (sha256 of the effective rule payload + day) on
  reports and JSON — metadata only, never inside prompt text.
- `--no-brain` on `gen` / `compile` with the `--no-learned` alias; `use_brain`
  is a keyword-only chokepoint with no default (AST-enforced).
- `PROMPTFORGE_BRAIN_DB` environment variable for brain isolation in tests.
- Stderr provenance footers naming the brain state and `as_of` used.
- Determinism test suite (99 tests at that commit).

## Pre-2.0 history

Untagged work that predates the `v2.0-step1` tag. Both layers ship inside every
later release; the dates are the commit dates.

### v1 — offline prompt CLI (2026-10-03, `e044820`, `230e123`)

#### Added

- 12-file standard-library CLI: nine field specs (`specs/*.json`) plus a
  universal fallback.
- `forge gen` (slot values → field-specific prompt), `check` (score against the
  field's checklist), `fix` (graft missing structure, keep the user's wording),
  `compare`, `merge`, `ensemble` (mutate + score search), `parse` (raw chat →
  template, slots, constraints), `compile` (raw chat → finished prompt),
  `lint`, `list`, `show`, `new`.
- `forge learn` / `forge brain` — teach, show, forget, reset, export.

#### Fixed

- Six defects from the first re-check (`230e123`): duplicate sections preserved
  in `fix`, unresolved placeholder names printed, `-o` honored in JSON mode,
  EOF handled on interactive input, `--top 0` rejected, unknown `-s` keys
  warned about.

### v2 — brain, context parser, web app (2026-10-04, `c757aca`)

#### Added

- Local SQLite brain (`brain.db`, WAL): edits taught via `forge learn` or the
  Teach button, deterministic weights (`count × recency decay`, 30-day
  half-life), auto-apply at effective weight ≥ 3.0. Nothing is learned until
  taught; explicit user text always wins.
- Context parser (`context_parser.py`) — turns raw chat text into finished
  prompts.
- Standard-library HTTP server and single-page UI (`website.py`, `web/`), same
  engine as the CLI, localhost-only.
- Full test suite. No LLM anywhere in the stack.
- Wizard redesign: read the chat, analyse the field, build the prompt; template,
  length and category controls removed.

---

Maintained by hand. When you add an entry, cite the commit or test that proves
it; do not move an item from `TODO.md` into a released section until the code
and a regression test exist.
