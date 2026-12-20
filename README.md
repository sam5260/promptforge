# PromptForge

Free, offline, private **next-message engine** with a prompt-builder
workbench behind it. Pure Python standard library — no accounts, no cloud,
no telemetry, ₹0.

## Quick start

**Termux / Linux / macOS**

```
bash run.sh                 # → http://127.0.0.1:8765/
./run.sh --no-open          # server only (executable launcher)
make serve                  # same thing, via make
```

`run.sh` is the portable launcher; it `cd`s to the repo and
`exec python3 website.py "$@"`. Its shebang is `/bin/sh`, which exists on
both Termux and Linux (Termux has no `/usr/bin/env`). Keep it executable
(`chmod +x run.sh`).

**Windows**

Double-click `Open Website.bat`, or:

```
py -3 website.py
```

The `.bat` resolves a real Python 3 (full install path, then `where.exe`),
sets `NoDefaultCurrentDirectoryInExePath=1` so a dropped `python.bat`
cannot hijack startup, and prints an install hint when Python is missing.

## The job

Paste a full chat transcript. Get the **next message you send to the same
agent** — plus why, the constraints carried forward, and the alternatives:

```
python nextmsg.py chat.txt            # card for a transcript file
python nextmsg.py -                   # ... or stdin
python nextmsg.py chat.txt --json     # machine-readable card
python nextmsg.py --score fixtures    # score against the pass bar
```

Web: `bash run.sh` → **http://127.0.0.1:8765/next** — one paste box,
one result card (with both the quick next-message and the full compiled prompt).

Browser Extension (Edge & Chrome MV3): load `extension/` unpacked at
`edge://extensions` or `chrome://extensions` — scrapes your active AI chat
(ChatGPT, Claude, Gemini, DeepSeek, Perplexity, Grok, Copilot), analyzes the
full conversation, and inserts the next prompt directly into the AI input box.

## The invariant

**Infer action. Never invent decisions.**

If the transcript leaves an A/B unresolved, the card says *your call* and
picks nothing — that is a hard gate, not a score. The pass bar:

| condition | bar |
|---|---|
| state classification (intent) | ≥ 7 / 10 fixtures |
| constraints carried | 10 / 10 fixtures |
| invented decisions | **0 — absolute blocker** |
| beats the `Continue.` baseline | strictly better |

Fixtures live in `fixtures/` (git-ignored — real chats carry secrets;
`SCHEMA.md` and `PASSBAR.md` are the public format and bar). They are also
**excluded from every release artifact**. The bar is written down *before*
the run; fixtures are never tuned after a run starts. A failed run is a
result, not an inconvenience.

Latest: intent 10/10, constraints 10/10, invented 0, violations 10/10
exact, `Continue.` scores 1/10. Message quality (report-only, ≤ 3 word
edits vs what you actually sent): **10/10 sendable, 0 edit-misses**, beats
`Continue.` 9, ties 1, worse 0. The MV3 extension's offline JS engine
matches the Python card on all 10 fixtures (state, your_call, constraints,
message, violations, decisions, why, alternatives, mode, turn count,
security alerts) — `node tests/parity/run.js`.

Test count: `make test` is the source of truth. At the time of writing the
working tree runs **288 tests** (1 skipped: the stage/zip drift check,
which runs only inside the release gate). Without the private `fixtures/`
the release stage runs the same suite with the fixture-dependent tests
skipped. Read the number from the runner, not from this line.

## How it reads a chat

1. **Split** — `user:` / `assistant:` markers (bracketed too); code fences
   are opaque, so colons inside code never start a turn. No markers? The
   paste is one user turn.
2. **Classify** — compound priority: a new task the user just redirected
   to, then *unresolved error* > *unverified work* > *open question* >
   *stated next step*, else *continue*.
3. **Extract** — standing rules (constraints) with the turn they were set
   on; posed decisions (options + which user turn resolved them, recency:
   a later "actually B" beats an earlier "A").
4. **Check** — violations: an ask the agent's last reply didn't cover, and
   a negated rule whose object the reply touched. Fresh-error and
   pending-agent suppression keep the false-positive rate honest.
5. **Render** — message, why (each claim cites its turn), constraints
   carried, alternatives.

## Honest limits

Offline and rule-based — deterministic, auditable, and dumb in a known
way:

- **good at**: "fix the error", "answer the question", "continue the
  plan", carrying explicit rules forward, flagging a broken rule or a
  ignored ask.
- **poor at**: strategy calls, judging whether a plan is any good,
  anything needing world knowledge the transcript doesn't contain.
- **not yet**: an optional smart mode (a one-shot analyst prompt you can
  point at any local or remote model) for when the rule engine knows it's
  out of its depth. Planned, not implemented.

## Prompt builder (secondary)

When the next step is a *big new task*, the older builder takes over —
field specs, generation, scoring, fixing, comparing, merging, ensembling,
and a parser that turns raw chat text into finished prompts:

| Command | Purpose |
|---|---|
| `forge gen` | build a field-specific prompt from slot values |
| `forge compile` | turn raw chat text into a finished prompt |
| `forge parse` | read chat text: detect template, slots, constraints |
| `forge check` | score a prompt against the field's checklist |
| `forge fix` | patch gaps: graft missing structure, keep your wording |
| `forge compare` / `merge` / `ensemble` | score, union, mutate+search |
| `forge learn` / `brain` | teach the local brain; show/forget/reset |
| `forge lint` / `list` / `show` / `new` | spec maintenance |

Nine field specs ship (`specs/*.json`) plus a universal fallback.

## Web app

```
bash run.sh                # opens http://127.0.0.1:8765/
bash run.sh --no-open      # server only
python website.py --port 9000
```

On Windows, double-click `Open Website.bat` (or `py -3 website.py`). `/` is
the builder UI, `/next` is the next-message card. Same engine as the CLI,
same localhost-only guard (DNS-rebinding Host allowlist, JSON-only POSTs,
cross-origin POST rejection).

## The brain (local learning)

Edits you teach (`forge learn` or the Teach button) are stored in a local
`brain.db` (SQLite, WAL). Weights are deterministic: `count × recency
decay`, 30-day half-life. At effective weight ≥ 3.0 a rule starts applying
itself: learned boilerplate gets suppressed, learned constraints get
appended, learned slot preferences fill absent slots (your explicit text
always wins). Nothing is learned until you teach it.

The brain serves the **builder** only today — `nextmsg.py` does not read
`brain.db` yet. Brain/state for the next-message engine is planned, not
connected. `brain.db` is local state and never ships in a release.

## Determinism

Given identical input, configuration, brain state, seed, and `as_of`,
every artifact is byte-identical. `--no-brain` never reads the brain;
`--as-of YYYY-MM-DD` pins decay to one calendar day; `brain_hash` (sha256
of the effective rule payload + day) rides reports and JSON as provenance
metadata — never inside the prompt text. Freeze artifacts for evaluation
are pinned via `.gitattributes` (`eval/* -text`) so EOL conversion can
never shift a hash.

## Tests

```
make test          # full suite — the source of truth for the count
make score         # nextmsg.py vs the pass bar (needs private fixtures/)
python forge.py lint
```

Windows: `py -3 -m unittest discover -s tests`.

All tests run against a temp brain database; `tests/test_nextmsg.py`
re-scores the full fixture bar every run and skips that block when
`fixtures/` is absent (it is absent in a release). `make score` says so
and exits 2 instead of pretending.

## Human-simulation lab

`human_agent/` is an offline synthetic-user harness for evaluating the
next-message engine at conversational scale — stdlib only, no network, no
model:

```
python3 -m human_agent.runner --rounds 500 --seed 5000 --out outputs/human_agent/runs/dev
python3 -m human_agent.runner --night-hours 8 --interval 4 --out outputs/human_agent/runs/night
```

- **personas** — 7 archetypes (rushed dev, careful lead, anxious founder,
  skeptical ops, weekend tinkerer, spec lawyer, polite junior) with
  deterministic adjacent-transposition typos, style and patience/urgency
  traits seeded per conversation.
- **scenarios** — 13 arcs covering error, confirm, decision, deploy,
  migration, docs, tests, auth, refactor and a mid-thread task switch;
  each carries its own rule phrase and the violation the agent commits.
- **simulated assistant** — plays the unreliable agent through each arc
  (claims verified work, breaks rules, asks and resolves choices, idles).
- **oracle** — grades the engine's card against the human's ground-truth
  next message: state, constraint naming, violation flags, sendability
  (motif, no bloated length, no invented facts).
- **outputs** — `conversations.jsonl`, `summary.json`, `findings.json`,
  `REPORT.md` per run under `outputs/human_agent/runs/` (local state,
  never shipped).

Latest batch: 2,000 conversations / 9,555 scored turns — 100.0% pass,
0 failure signatures (`--seed 10000`). The same harness drives the field
runs that produced the typo-tolerance and constraint fixes above.

## Release

```
make dist                                  # version from extension/manifest.json (2.0.0)
bash scripts/package.sh --version 2.0.1    # explicit version
```

`scripts/package.sh` is the only supported way to cut an artifact. It:

1. **stages** a clean tree at `dist/stage/`, excluding `.git/`,
   `__pycache__/`, `*.pyc`, `brain.db*`, `fixtures/`, `my.txt`, `prompts/`,
   `outputs/`, `tmp/`, `dist/`, and editor/OS droppings;
2. runs the **full test suite from the stage** (with bytecode writes off) —
   any failure aborts before a zip exists;
3. writes `dist/promptforge-<version>.zip` with one top-level
   `promptforge-<version>/` folder, sorted entries, fixed timestamps and
   preserved exec bits, then prints the sha256, file count and version;
4. runs `tests/test_packaging.py` against the built zip as a gate — if the
   zip is readable but carries a private path, the artifact is deleted.

Windows: run it from Git Bash or WSL (`bash scripts/package.sh`); the zip
itself is platform-neutral.

The same tree and version produce the same bytes on the same Python/zlib
build. Release zips are deterministic in layout everywhere: no host paths,
no mtimes, no bytecode, no private state.

## Chrome Web Store package

```
python3 scripts/make_icons.py   # extension/icons/* + store/assets/store_icon_128.png
make store-shots                # popup previews -> store/screenshots/*.png (1280x800)
make store                      # dist/promptforge-extension-2.0.0.zip (11 files, deterministic)
```

`scripts/build_store.py` stages the extension only: strips the dev `key`
pin, drops `host_permissions` and the localhost CSP (`background.js` skips
the local bridge when no host permission is declared), requires icons, puts
`manifest.json` at the zip root, and prints the sha256. Listing copy,
permission justifications and data-use answers live in `STORE_LISTING.md`;
the privacy policy is `PRIVACY.md`; the live-browser smoke checklist is
`store/SMOKE_TEST.md` (not yet run — the build machine has no browser).

## History

- **v1** (`e044820`, `230e123`) — 12-file CLI: field specs, prompt
  generation, scoring, fixing, comparing, merging, ensembling, chat
  parser.
- **v2** (`c757aca`) — the brain (local SQLite learning), context parser,
  stdlib HTTP server + single-page UI, full test suite. No LLM anywhere.
- **Determinism** (`f41e816`) — `as_of` day-pinning, `brain_hash`
  provenance, the `use_brain` chokepoint.
- **This round** — pivot to the next-message engine: `nextmsg.py`,
  fixtures + pass bar, `/next` page. The builder is now the secondary
  surface; Gate-4 evaluation artifacts are frozen and shelved.
- **Hardening** — the four bugs found in the first real-transcript runs
  fixed with regressions (secret scrub at the output boundary, rule
  sentences out of the ask lane, option lead-ins stripped, "Next I'll…"
  recognized), plus two report-only message measures (word-edit distance
  vs what you sent, beats-`Continue.` per fixture).
- **Universal AI Prompt Giver + Edge/Chrome Extension + Red-Team Hardening** —
  `nextmsg.py` now synthesizes both a quick operator steer (`message`) and a
  full context-aware prompt (`compiled_prompt`) combining `forge.compile_prompt`
  with live conversation state; supports JSONL, Markdown headings, and structured
  DOM turns; ships `extension/` (MV3 Popup + Side Panel + offline JS fallback);
  and enforces red-team defenses (Indirect Prompt Injection & Trojan-Source
  Unicode smuggling detection, 16-pattern ingress/egress DLP secret scrubbing,
  MV3 sender isolation, dual-factor extension header check, and `.txt/.md/.json/.prompt`
  save allowlist).
- **P1–P5 Red-Team Attack-Path Closure** —
  1. **P1 (Extension Impersonation & GET Exfil)**: Pinned a deterministic RSA-2048
     public `key` in `extension/manifest.json` (`chrome-extension://paiodopgkijlbdgomddllnafdkejjkgj`),
     locked `website.py` (`PINNED_EXTENSION_ORIGINS`) to that exact extension ID,
     and added GET `Origin` / `Sec-Fetch-Site: cross-site` guards so foreign
     extensions cannot read `/api/brain?action=export` or impersonate PromptForge.
  2. **P2 (Supply-Chain Save Jail)**: `/api/save` now blocks root-level file
     writes and denies `specs/`, `extension/`, `eval/`, `tests/`, `web/`, and
     `fixtures/` (`DENIED_SAVE_DIRS`) so `/api/save` can never poison specs,
     manifest permissions, or frozen eval configs.
  3. **P3 (Resource Exhaustion & Info Leak)**: Clamped `/api/ensemble` (`attempts <= 64`,
     `top <= 20`), rejected negative/malformed `Content-Length`, and masked 500
     errors to `"[!] internal server error"`.
  4. **P4 (`Open Website.bat` CWD Hijack)**: Set `NoDefaultCurrentDirectoryInExePath=1`
     and resolved `python.exe` via full path / `where.exe` so a dropped `python.bat`
     in the working directory cannot hijack startup.
  5. **P5 (Localhost & Generic Body Scrape Leak)**: Removed `127.0.0.1`/`localhost`
     from `manifest.json` `content_scripts.matches` and disabled Tier-5 full-body
     fallback scraping on `generic` pages (requires explicit text selection on
     unknown sites).
- **Release lane** — `run.sh`, `Makefile`, `scripts/package.sh` (staged,
  stage-tested, reproducible zip), packaging tests, and a `.gitignore` that
  keeps local state out of git and out of the artifact.

## What's Remaining (Roadmap & Backlog)

- [ ] **1-Click "Teach Brain" from `/next` & Extension**: Allow user edits to
  `message` or `compiled_prompt` inside `/next` and the Edge/Chrome extension
  to feed `brain.db` directly (`phrasing_override` / `nextmsg_rule` events) so
  the next-message engine learns your exact phrasing style.
- [x] **Target-Aware Short Message Synthesis (Closed the 9/10 Edit-Miss Gap)**:
  `build_message()` reuses the ask's own words (artifact, step, rule) and the
  reply's own claim, so the quick message lands within `<= 3` word edits of
  the natural next message: 10/10 sendable, 0 edit-misses on fixtures, and a
  typo-tolerant rule path so the user's transposed spelling ("wrtier", "nveer")
  never splits a rule from its object.
- [ ] **Optional Local "Smart Mode" (Ollama / One-Shot Analyst)**: When the rule
  engine hits a low-confidence `continue` state on complex strategy/architecture
  threads, optionally query a local model (`http://127.0.0.1:11434`) or emit a
  one-shot meta-analyst prompt while preserving the zero-invented-decisions gate.

## Scope

- offline by design: no network calls, stdlib only, Python 3.10+
- builder scores are structural (checklist coverage), not a model's
  opinion — verify against a real model output before trusting it
- `brain.db`, `fixtures/*` (real chats), outputs, `prompts/`, `tmp/` and
  `my.txt` are local state: git-ignored and excluded from release zips
- the release zip ships code, specs, web UI, extension, eval configs and
  tests — never private transcripts or local state
