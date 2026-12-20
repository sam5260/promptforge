# PromptForge — TODO (audit snapshot, 2026-12-20)

> **Archive.** Snapshot of open work at the `v2.0.0` audit, kept under
> `docs/audits/` for provenance. The forward-looking plan, status and
> release gates live in [`ROADMAP.md`](../../ROADMAP.md).

Audited 2026-12-20 against `v2.0.0` (`d87e554`). This file lists **only work
that is not shipped**. The 2026-12-19 multi-lane execution plan that used to
live here (engine, parity, red-team, release lanes) is complete — its outcome
is recorded under "Implemented — removed from this file" below and in
`CHANGELOG.md`.

Status key: **Pending** = on `master`, not yet in a tag/release ·
**Planned** = agreed, no code · **Blocked** = waiting on something outside the
repo or the build machine.

## Pending next tag

### Release-readiness docs, CI and licensing (master, after `v2.0.0`)

- **What:** `LICENSE` (MIT) added to the tree and to the required-artifact lists
  in `scripts/package.sh` and `tests/test_packaging.py`; `SECURITY.md`,
  `CHANGELOG.md`, rewritten `README.md`; re-audited `BUGS.md` and this file;
  `.github/workflows/ci.yml`; synthetic public parity
  (`tests/test_parity_public.py`, `tests/parity/public_run.js`); nested
  `node_modules` excluded at any depth in the packaging contract.
- **Why open:** the `v2.0.0` tag at `d87e554` predates these docs and the
  `LICENSE` requirement; a clean clone of that tag does not contain `LICENSE`.
  The changes are committed on `master`; a fresh tag/release (`v2.0.1` or
  equivalent) is what makes them part of a tagged artifact.
- **Blocks release?** Only the *next* tag/release; leave `v2.0.0` where it is.
- **Evidence:** `git log --oneline -3`; `bash scripts/package.sh` → 77 files,
  packaging gate OK; `make test` → 292 tests, 1 skip.

## Planned

### 1-Click "Teach Brain" from `/next` and the extension

- **What:** let edits made to `message` or `compiled_prompt` in `/next` or the
  MV3 popup feed `brain.db` directly (`phrasing_override` / `nextmsg_rule`
  events) so the next-message engine learns the user's phrasing.
- **Why open:** not implemented. No `phrasing_override` or `nextmsg_rule` event
  exists in tracked source; `website.py` `/api/brain/action` handles only
  `forget` and `reset`; `extension/popup.js` has no teach/brain write call.
  Depends on connecting the brain to the next-message engine first.
- **Blocks release?** No — documented in README as planned.
- **Evidence:** `grep -rn 'phrasing_override\|nextmsg_rule' --include='*.py' --include='*.js' .`
  → no matches; `website.py` `/api/brain/action`; `nextmsg.py` CLI flags.

### Optional Local "Smart Mode" (Ollama / one-shot analyst)

- **What:** when the rule engine lands on a low-confidence `continue` in a
  complex strategy/architecture thread, optionally query a local model
  (`http://127.0.0.1:11434`) or emit a one-shot analyst prompt (`--analyst`),
  while keeping the zero-invented-decisions gate and the offline default.
- **Why open:** not implemented. No `analyst`, `smart-mode`, `ollama` or
  `11434` code exists in tracked source.
- **Blocks release?** No — README "Honest limits" lists it as planned.
- **Evidence:** `grep -rn 'analyst\|smart.mode\|ollama\|11434' --include='*.py' --include='*.js' .`
  → no matches outside docs; `nextmsg.py` argparse (`source`, `--json`, `--score`).

### Connect `brain.db` state to the next-message engine

- **What:** let the next-message engine read learned rules/state directly;
  today the brain serves the builder (`forge.compile_prompt` via the
  `use_brain` pass-through) and the `nextmsg.py` CLI defaults to
  `use_brain=False` and never opens `brain.db`.
- **Why open:** no next-message-specific learned-state path exists; this is
  the prerequisite for the 1-click Teach Brain item above.
- **Blocks release?** No — documented in README and SECURITY.md.
- **Evidence:** `nextmsg.py:1864-1867` (`analyze(..., use_brain=False)`);
  `nextmsg.py:1770-1799` (`build_contextual_prompt` passes `use_brain`);
  `website.py` `/api/next` forwards `use_brain` from the request body.

## Blocked (external testing / submission)

### Live-browser smoke test on the 7 chat hosts

- **What:** load the store package unpacked in Chrome and Edge, run two turns
  on each of the 7 hosts (chatgpt.com, claude.ai, gemini.google.com,
  chat.deepseek.com, perplexity.ai, grok.com, copilot.microsoft.com), and
  record turn count, prompt text, and inject result with `store/SMOKE_TEST.md`.
- **Why open:** the build machine has no Chrome or Edge. `store/SMOKE_TEST.md`
  says "Not yet run".
- **Blocks release?** Not the GitHub source release; blocks Chrome Web Store
  submission and any claim that the extension works live on the 7 hosts.
- **Evidence:** `store/SMOKE_TEST.md`; README "What's Remaining".

### Chrome Web Store submission

- **What:** upload `dist/promptforge-extension-2.0.0.zip`, listing copy,
  permission justifications, data-use answers and privacy policy URL.
- **Why open:** depends on the smoke test above; listing copy
  (`STORE_LISTING.md`), privacy policy (`PRIVACY.md`), icons and screenshots
  are already built.
- **Blocks release?** No — independent of the GitHub repo release.
- **Evidence:** `README.md` "Chrome Web Store package"; `STORE_LISTING.md`;
  `PRIVACY.md`.

---

## Implemented — removed from this file

Verified on 2026-12-20; details in `CHANGELOG.md` under `v2.0.0`.

- **Engine lane** — `nextmsg.py` next-message engine, pass bar, `/next` UI,
  target-aware short message synthesis (`build_message`, typo-tolerant rule
  path). `python3 nextmsg.py --score fixtures` → PASS (intent 10/10,
  constraints 10/10, invented 0, violations 10/10, 10/10 sendable,
  0 edit-misses).
- **Parity lane** — `extension/rules.json`, `extension/engine.js`, JS/Python
  parity harness. `node tests/parity/run.js` → `PARITY: 10/10 … RESULT: PASS`
  (private fixtures); public synthetic parity added this pass.
- **Red-team lane** — `tests/test_adversarial.py` (67 tests) and `BUGS.md`;
  all 21 bugs closed and verified (`Ran 67 tests … OK`).
- **Release lane** — `run.sh`, `Makefile`, `scripts/package.sh`,
  `tests/test_packaging.py`; `scripts/build_store.py`, icons, screenshots,
  `STORE_LISTING.md`, `PRIVACY.md`, `store/SMOKE_TEST.md`.
- **Test suite** — `make test` → `Ran 292 tests … OK (skipped=1)` (the one skip
  is the stage/zip drift check, which runs inside the release gate).
- **Human-simulation lab** — `human_agent/` harness (`6d94028`).
