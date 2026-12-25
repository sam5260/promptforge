# PromptForge — Roadmap

What is shipped, what is next, and what is waiting on something outside this
repository. Historical detail lives in [`CHANGELOG.md`](CHANGELOG.md); the
2026-12-20 audit snapshot is archived in
[`docs/audits/`](docs/audits/TODO.md).

## Current state

- **Latest release:** `v2.0.0` (tag `d87e554`, 2026-12-20) — the
  next-message engine is the primary surface, the prompt builder is secondary,
  and the MV3 extension plus its offline store package ship alongside.
- **On `master`, untagged:** the professionalization pass — documentation
  suite, README redesign, security/privacy accuracy pass, audit migration,
  GitHub issue forms and PR template, social preview, CI docs link-check and
  packaging validation, pinned Actions, Dependabot, branch protection. No
  runtime code changed in this pass.
- **Next version:** `v2.0.1`. It is **held** until the seven-host live-browser
  smoke test passes (see [Blocked](#blocked)). The `v2.0.0` tag and its
  release assets are not modified.

## Release gates

A tag is cut only when all of these hold:

1. the full test suite is green on every CI job (Ubuntu Python 3.10/3.12,
   Windows Python 3.12, packaging job);
2. `bash scripts/package.sh` passes its stage tests and zip gate, and
   `python3 scripts/build_store.py` reports the expected store package;
3. `python3 tools/gen_js_rules.py --check` and `python3 forge.py lint` are clean;
4. `CHANGELOG.md` has the entry and `ROADMAP.md` reflects the new state;
5. for `v2.0.1`: the seven-host smoke test in
   [`store/SMOKE_TEST.md`](store/SMOKE_TEST.md) is complete and recorded.

Released tags and their release assets are immutable. Shipped work is removed
from the lists below and recorded in `CHANGELOG.md`.

## Next — v2.0.1

- [x] `LICENSE` (MIT), `SECURITY.md`, `PRIVACY.md`, `CHANGELOG.md` and CI on
      `master` (committed after `v2.0.0`).
- [x] Documentation suite: `CONTRIBUTING.md`, `ROADMAP.md`,
      `docs/ARCHITECTURE.md`, `docs/USER_GUIDE.md`, `docs/DEVELOPMENT.md`,
      `docs/EVALUATION.md`.
- [x] Audit migration: `BUGS.md` and `TODO.md` moved to `docs/audits/` without
      losing history.
- [x] README redesign: project identity, installation paths, verified example,
      documentation index.
- [x] GitHub presentation: issue forms, PR template, social preview image
      (`.github/social-preview.png`; GitHub's repository Settings upload is a
      manual UI step), About description and topics, private vulnerability
      reporting (enabled).
- [x] CI: docs link-check, packaging validation, pinned Action versions,
      Dependabot, branch protection on `master` (no force pushes or deletions;
      the four CI checks are required on pull requests; admin bypass enabled
      for the solo maintainer).
- [ ] **Seven-host live-browser smoke test** — blocks the `v2.0.1` tag. See
      [Blocked](#blocked).

## Planned

Nothing here is implemented; each item states its evidence gap.

### Connect `brain.db` state to the next-message engine

The learned brain serves the builder today (`forge.compile_prompt` via the
`use_brain` pass-through). `nextmsg.py` defaults to `use_brain=False` and the
CLI never opens `brain.db`. No next-message-specific learned-state path exists
in tracked source. This is the prerequisite for the item below.

### 1-Click "Teach Brain" from `/next` and the extension

Let edits made to `message` or `compiled_prompt` in `/next` or the MV3 popup
feed `brain.db` directly (`phrasing_override` / `nextmsg_rule` events) so the
engine learns the user's phrasing. No such event exists in tracked source;
`website.py` `/api/brain/action` handles only `forget` and `reset`, and the
extension popup has no brain write call.

### Optional Local Smart Mode (Ollama / one-shot analyst)

When the rule engine lands on a low-confidence `continue` in a strategy or
architecture thread, optionally query a local model (`http://127.0.0.1:11434`)
or emit a one-shot analyst prompt, while keeping the zero-invented-decisions
gate and the offline default. No `analyst`, `smart-mode`, `ollama` or `11434`
code exists in tracked source.

## Blocked

### Seven-host live-browser smoke test

Load the store package in Chrome and Edge, run the checklist in
[`store/SMOKE_TEST.md`](store/SMOKE_TEST.md) on each of the seven chat hosts
(chatgpt.com, claude.ai, gemini.google.com, chat.deepseek.com, perplexity.ai,
grok.com, copilot.microsoft.com), and record turn counts, prompt text and
inject results. 2026-12-25 partial run: `chatgpt.com` and `gemini.google.com`
pass (4 turns, prompt, all popup checks, inject, console clean); `claude.ai`,
`chat.deepseek.com`, `perplexity.ai`, `grok.com` and `copilot.microsoft.com`
are blocked at account login. The manual-paste non-chat auto-open and the
pre-existing-tab `scripting.executeScript` fallback still need a real toolbar
click (`activeTab`). It blocks the `v2.0.1` tag and any claim that the
extension works live on all seven hosts.

### Chrome Web Store submission

Upload `dist/promptforge-extension-2.0.0.zip` with the copy in
[`STORE_LISTING.md`](STORE_LISTING.md), the policy in
[`PRIVACY.md`](PRIVACY.md), icons and screenshots. Depends on the smoke test.

### `CODE_OF_CONDUCT.md`

Deferred until a real enforcement contact exists. Adding a conduct policy
without a monitored reporting route would be a promise the project cannot
keep. In the meantime, [`CONTRIBUTING.md`](CONTRIBUTING.md) states the behavior
expected in this repository and [`SECURITY.md`](SECURITY.md) is the private
reporting route for vulnerabilities.

## Not planned

- A hosted service, accounts, telemetry, or analytics.
- Remote model calls on the default path (see the optional Smart Mode item —
  local only, opt-in, and never on by default).
- Any claim of immunity to prompt injection or hostile input. The defenses are
  deterministic guards with stated limits in
  [`SECURITY.md`](SECURITY.md).

## How an item moves

Planned → in progress → shipped. An item ships only with code, a regression
test (or a recorded verification for docs/CI), and a `CHANGELOG.md` entry; it
then leaves this file. Audit findings and superseded snapshots stay in
[`docs/audits/`](docs/audits/TODO.md).
