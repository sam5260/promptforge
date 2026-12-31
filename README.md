# PromptForge

[![CI](https://github.com/sam5260/promptforge/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/sam5260/promptforge/actions/workflows/ci.yml)

Offline, deterministic **next-message engine**: paste a conversation transcript and get the next message you should send — plus the state it detected, the constraints it carried, and why.
A Chrome/Edge Manifest V3 extension brings the same analysis and a one-click insert into supported AI chat interfaces.

## Input Transcript → Output Card (synthetic example)

A four-turn synthetic transcript (a temp file, not committed) — a FastAPI CSV
upload service, Python standard library only, existing endpoint names kept,
upload failing on a CSV saved with a UTF-8 BOM, traceback not supplied yet:

```
user: I'm building a small FastAPI CSV upload service. Use the Python standard library only - no pandas, no Flask, no extra packages. Keep the existing endpoint names /upload and /health exactly as they are.

assistant: I added the /upload endpoint with csv from the standard library and left /health untouched. The handler reads the uploaded file and inserts each row into a local SQLite table.

user: Uploading a CSV saved with a UTF-8 BOM fails. The first header key arrives as '\ufeffid' instead of 'id', so every row lookup misses. I have not pasted the traceback yet.

assistant: That mismatch is consistent with the BOM being read as part of the first header name. I have not changed the handler because the exact traceback is still missing - please paste it before I apply a fix.
```

```
$ python3 nextmsg.py synthetic_csv_bom.txt
THERE IS STILL AN UNSOLVED ERROR
  The error: Uploading a CSV saved with a UTF-8 BOM fails. The first header key arrives as '\ufeffid' i
  What to do: Send this message so it fixes the error first.

STATE: unresolved_error
YOUR CALL: no

MESSAGE:
The error is still open (Uploading a CSV saved with a UTF-8 BOM fails. The first header key arrives as '\ufeffid' i) — fix the root cause first. Use the Python standard library only - no pandas, no Flask, no extra packages.

WHY:
  - turn 3: "Uploading a CSV saved with a UTF-8 BOM fails. The first header key arrives as '\" — an error came up and nothing later says it is fixed
  - turn 1: "I'm building a small FastAPI CSV upload service. Use the Python standard library" — you set this rule: Use the Python standard library only - no pandas, 
  - turn 1: "I'm building a small FastAPI CSV upload service. Use the Python standard library" — you set this rule: Keep the existing endpoint names /upload and /heal

CONSTRAINTS CARRIED:
  - turn 1: Use the Python standard library only - no pandas, no Flask, no extra packages
  - turn 1: Keep the existing endpoint names /upload and /health exactly as they are

ALTERNATIVES:
  - Show me the full error message.
  - Explain what caused the error before you change anything.
  - Continue.
```

Verbatim CLI output, unedited (quotes are cut at the engine's 80-character
quote limit). Detected state: `unresolved_error`. Suggested next message: the
`MESSAGE` block. Why: turn 3 is an unresolved error; turns 1 carry two standing
rules.

## Quick start

**Termux / Linux / macOS**

```
bash run.sh                 # → http://127.0.0.1:8765/
./run.sh --no-open          # server only (executable launcher)
make serve                  # same thing, via make
```

`run.sh` is the portable launcher; it `cd`s to the repo and
`exec python3 website.py "$@"`. Its shebang is `/bin/sh` (Termux has no
`/usr/bin/env`). Keep it executable (`chmod +x run.sh`).

**Windows**

Double-click `Open Website.bat`, or:

```
py -3 website.py
```

The `.bat` resolves a real Python 3 (full install path, then `where.exe`),
sets `NoDefaultCurrentDirectoryInExePath=1` so a dropped `python.bat` cannot
hijack startup, and prints an install hint when Python is missing.

## Documentation

| Document | What it covers |
|---|---|
| [User guide](docs/USER_GUIDE.md) | Next-message CLI, web app, extension, builder and brain commands |
| [Architecture](docs/ARCHITECTURE.md) | Components, data flow, the card schema and the engine pipeline |
| [Development](docs/DEVELOPMENT.md) | Test map, changing the engine, rules regeneration, packaging, CI |
| [Evaluation](docs/EVALUATION.md) | Pass bar, parity checks, human-simulation harness, frozen builder eval |
| [Contributing](CONTRIBUTING.md) | Ground rules, workflow, standards, security reporting |
| [Roadmap](ROADMAP.md) | Current state, release gates, planned work, blocked items |
| [Security](SECURITY.md) · [Privacy](PRIVACY.md) | Verified defenses and limits · data flow and network access |
| [Changelog](CHANGELOG.md) · [Audits](docs/audits/BUGS.md) | Version history · archived bug and TODO audit records |
| [Store listing](STORE_LISTING.md) · [Smoke test](store/SMOKE_TEST.md) | Chrome Web Store copy · live-browser checklist (partial run 2026-12-25: 2/7 hosts) |

## The job

Paste a full chat transcript. Get the **next message you send to the same
agent** — plus why, the constraints carried forward, and the alternatives:

```
python nextmsg.py chat.txt            # card for a transcript file
python nextmsg.py -                   # ... or stdin
python nextmsg.py chat.txt --json     # machine-readable card
python nextmsg.py --score fixtures    # score against the pass bar
```

Web: `bash run.sh` → **http://127.0.0.1:8765/next** — one paste box, one
result card (quick next message + full compiled prompt).

Browser extension (Chrome/Edge MV3): load `extension/` unpacked at
`chrome://extensions` or `edge://extensions` — reads your active AI chat
(ChatGPT, Claude, Gemini, DeepSeek, Perplexity, Grok, Copilot), analyzes the
full conversation offline, and can insert the next prompt into the chat input.
The store package is built separately — see [Chrome Web Store package](#chrome-web-store-package).

![PromptForge extension popup](store/screenshots/01_popup.png)

![PromptForge quick next message](store/screenshots/02_quick_message.png)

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
`SCHEMA.md` and `PASSBAR.md` are the public format and bar). They are
**excluded from every release artifact**. The bar is written down *before*
the run; fixtures are never tuned after a run starts. A failed run is a
result, not an inconvenience.

Latest recorded private-fixture run (fixtures are not shipped; local-only):
intent 10/10, constraints 10/10, invented 0,
violations 10/10 exact, `Continue.` scores 1/10. Message quality (report-only,
≤ 3 word edits vs what you actually sent): **10/10 sendable, 0 edit-misses**,
beats `Continue.` 9, ties 1, worse 0. The extension's offline JS engine
matches the Python card on all 10 fixtures (state, your_call, constraints,
message, violations, decisions, why, alternatives, mode, turn count,
security alerts) via `node tests/parity/run.js` — that check needs the private
fixtures; the public CI parity check is synthetic (see [Tests](#tests)).

Test count: `make test` is the source of truth — read the number from the
runner, not from this file. Fixture-dependent tests skip when `fixtures/` is
absent, and the stage/zip drift check runs only inside the release gate.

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
  plan", carrying explicit rules forward, flagging a broken rule or an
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

The brain serves the **builder** today. The `nextmsg.py` CLI calls
`analyze()` with the default `use_brain=False`, so a CLI run never reads
`brain.db`. The `use_brain` parameter exists on `nextmsg.analyze()` and is
passed through to the builder's `forge.compile_prompt` when an API caller
turns it on; requests from the extension always run with it off.
Brain/state for the next-message engine itself is planned, not connected.
The packaged offline extension engine reads no database. `brain.db` is local
state and never ships in a release.

## Determinism

Given identical input, configuration, brain state, seed, and `as_of`,
every artifact is byte-identical. The builder CLI exposes `--no-brain`
(never read the brain) and `--as-of YYYY-MM-DD` (pin decay to one calendar
day); `nextmsg.analyze()` takes `use_brain=False` and `as_of`. `brain_hash`
(sha256 of the effective rule payload + day) rides reports and JSON as
provenance metadata — never inside the prompt text. Freeze artifacts for
evaluation are pinned via `.gitattributes` (`eval/* -text`) so EOL
conversion can never shift a hash.

## Tests

```
make test          # full suite — the source of truth for the count
make score         # nextmsg.py vs the pass bar (needs private fixtures/)
python forge.py lint
python3 tools/gen_js_rules.py --check   # extension/rules.json in sync
python3 scripts/check_docs.py           # required docs + relative links
```

Windows: `py -3 -m unittest discover -s tests`.

All tests run against a temp brain database; `tests/test_nextmsg.py`
re-scores the full fixture bar every run and skips that block when
`fixtures/` is absent (it is absent in a release). `make score` says so
and exits 2 instead of pretending.

Two parity checks, deliberately different:

- `node tests/parity/run.js` — the full private-fixture parity harness.
  Requires `fixtures/`; never used by public CI.
- `tests/test_parity_public.py` — public synthetic parity. Runs under
  `make test` and CI, builds synthetic transcripts in the test file (no
  fixtures), runs both Python `nextmsg.analyze()` and the extension's
  `engine.js`, and compares the same canonical card fields. It skips
  cleanly when `node` is unavailable. A synthetic parity pass is not a
  claim about the private-fixture bar.

CI (`.github/workflows/ci.yml`): the test matrix runs the docs link-check
and rules-sync check, `make test` and `python forge.py lint` on Ubuntu
(Python 3.10, 3.12) and `python -m unittest discover -s tests` plus
`python forge.py lint` on Windows (Python 3.12). A separate `package` job on
Ubuntu builds `scripts/package.sh` (stage tests + zip gate) and
`scripts/build_store.py`, then runs `scripts/check_docs.py --artifacts` to
assert the source zip carries the docs and the store zip carries none. Action
versions are pinned to full commit SHAs; the token is read-only and there are
no release or deploy steps.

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

A retained 2,000-conversation run (`--seed 10000`) reports 100.0% pass over
9,555 scored turns with 0 failure signatures. **That number is from a
synthetic fuzzing and regression harness**: it verifies behavior across
modeled scenarios and modeled conversation arcs. It is not a real-world
accuracy measurement, not a guarantee of correct suggestions for every
user, and not proof of performance across all AI platforms or real
conversations. The same harness drives the typo-tolerance and constraint
fixes noted in the changelog.

## Release & CI

```
make dist                                  # version from extension/manifest.json (2.0.0)
bash scripts/package.sh --version 2.0.1    # explicit version
```

`scripts/package.sh` is the only supported way to cut a source artifact. It:

1. **stages** a clean tree at `dist/stage/`, excluding `.git/`,
   `__pycache__/`, `*.pyc`, `node_modules/` (any depth), `brain.db*`,
   `fixtures/`, `my.txt`, `prompts/`, `outputs/`, `tmp/`, `dist/`, and
   editor/OS droppings;
2. runs the **full test suite from the stage** (with bytecode writes off) —
   any failure aborts before a zip exists;
3. writes `dist/promptforge-<version>.zip` with one top-level
   `promptforge-<version>/` folder, sorted entries, fixed timestamps and
   preserved exec bits, then prints the sha256, file count and version;
4. runs `tests/test_packaging.py` against the built zip as a gate — if the
   zip is readable but carries a private path, the artifact is deleted.

`LICENSE` is on the required-artifact list (`scripts/package.sh` and
`tests/test_packaging.py`), so a release zip always carries the license.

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
`store/SMOKE_TEST.md` (2026-12-25 partial run: `chatgpt.com` and
`gemini.google.com` pass; five hosts blocked at account login).

## Security

PromptForge ships a localhost server and a browser extension, so the
defenses are documented separately in [SECURITY.md](SECURITY.md): pinned dev
extension ID and Origin/Fetch-Site guards, the `/api/save` jail, request
caps and masked server errors, 17-pattern secret scrubbing at the nextmsg
card and brain boundaries, Trojan-Source/Unicode stripping, prompt-injection
alerts, MV3 sender isolation, and the zero-host-permission store package.
Each entry states its threat, the implementing code, its tests, and its
limits. Report vulnerabilities through GitHub's private reporting form
(see SECURITY.md §5); never include real secrets or chat data in a report.

## History

The v1 prompt-builder CLI, the v2 local brain/web layer, the deterministic
release lane, and the v2.0.0 next-message engine + MV3 extension are
recorded version by version in [CHANGELOG.md](CHANGELOG.md). In one line:
v1 built prompts from field specs; v2 added the local brain, context parser
and web UI; the current release makes the next-message engine the primary
surface and the builder the secondary one.

## What's Remaining

Open work, release gates and blocked items live in [ROADMAP.md](ROADMAP.md);
the audit snapshot that used to be `TODO.md` is archived at
[docs/audits/TODO.md](docs/audits/TODO.md).

**Next tag (`v2.0.1`, held):** the post-`v2.0.0` professionalization pass is
on `master` — documentation suite (`CONTRIBUTING.md`, `ROADMAP.md`,
`docs/`), audit migration to `docs/audits/`, MIT `LICENSE`, `SECURITY.md`,
`PRIVACY.md`, CI (docs link-check, packaging validation, pinned Actions),
GitHub presentation (issue forms, PR template, social preview, Dependabot,
private vulnerability reporting). None of it is in the `v2.0.0` tag
(`d87e554`), which stays immutable. `v2.0.1` waits on the live-browser smoke
test.

**Planned (not implemented):**

- **Connect `brain.db` state to `nextmsg.py`** — the engine does not read
  learned rules today.
- **1-Click "Teach Brain" from `/next` and the extension** — user edits to
  the generated message feed `brain.db` (`phrasing_override` /
  `nextmsg_rule` events). Depends on the item above.
- **Optional Local Smart Mode (Ollama / one-shot analyst)** — when the rule
  engine hits a low-confidence `continue`, optionally query a local model
  or emit a one-shot analyst prompt while preserving the
  zero-invented-decisions gate.

**Blocked (outside this machine):**

- **Live-browser smoke test** — load the store package in Chrome and Edge
  and run the 7-host checklist in [store/SMOKE_TEST.md](store/SMOKE_TEST.md)
  (chatgpt.com, claude.ai, gemini.google.com, chat.deepseek.com,
  perplexity.ai, grok.com, copilot.microsoft.com). 2026-12-25 partial run:
  `chatgpt.com` and `gemini.google.com` pass; five hosts are blocked at
  account login; the non-chat manual-paste auto-open and the pre-existing-tab
  `scripting.executeScript` fallback still need a real toolbar click. This
  blocks `v2.0.1` and any claim that the extension works live on all hosts.
- **Chrome Web Store submission** — upload `dist/promptforge-extension-2.0.0.zip`
  with `STORE_LISTING.md`, `PRIVACY.md`, icons and screenshots; depends on
  the smoke test.
- **Code of Conduct** — deferred until a real enforcement contact exists;
  [CONTRIBUTING.md](CONTRIBUTING.md) states the expected behavior meanwhile.

Shipped and removed from this list: target-aware short message synthesis
(10/10 sendable, 0 edit-misses on fixtures), the P1–P5 red-team closures,
the MV3 extension and offline parity, the human-simulation harness, and the
deterministic release/store packaging. Details in
[CHANGELOG.md](CHANGELOG.md).

## Scope

- offline by design: no network calls, stdlib only, Python 3.10+
- builder scores are structural (checklist coverage), not a model's
  opinion — verify against a real model output before trusting it
- `brain.db`, `fixtures/*` (real chats), outputs, `prompts/`, `tmp/` and
  `my.txt` are local state: git-ignored and excluded from release zips
- the release zip ships code, specs, web UI, extension, eval configs, docs
  and tests — never private transcripts or local state
- extension docs: [STORE_LISTING.md](STORE_LISTING.md),
  [PRIVACY.md](PRIVACY.md), [store/SMOKE_TEST.md](store/SMOKE_TEST.md)

## License

Released under the [MIT License](LICENSE).
