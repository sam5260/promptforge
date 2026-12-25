# Extension smoke test — run before store submit

**Status: PARTIAL — the `v2.0.1` gate is NOT satisfied.** A live run on
2026-12-25 passed 2 of 7 hosts (`chatgpt.com`, `gemini.google.com`); 5 are
blocked at account login. The original checklist follows verbatim; see the
[Run Record](#run-record--2026-12-25) at the end for results, evidence and
remaining blockers.

## Load

1. `chrome://extensions` → Developer mode → **Load unpacked** → `dist/store/promptforge-extension-2.0.0/`
2. Expect: bolt icon in toolbar, no red "Errors" button on the card, ID shown.
3. Click **Details** → Site access: should list the 7 chat hosts only (no localhost).
4. Open the service worker inspector (`service_worker` link) → console must be clean.

## Per-platform pass (repeat for each; record real numbers)

For each: open a fresh chat, exchange **two turns** (a rule in turn 1, a reply, a follow-up), then click the toolbar icon.

| # | Host | Badges: turns | Prompt text | Inject lands in input | Notes |
|---|---|---|---|---|---|
| 1 | chatgpt.com | 2 | ok / fail | ok / fail | Tier 1 `data-message-author-role` |
| 2 | claude.ai | 2 | ok / fail | ok / fail | Tier 2 `.font-user-message` etc. — most likely to rot |
| 3 | gemini.google.com | 2 | ok / fail | ok / fail | Tier 3 `user-query` / `model-response` |
| 4 | chat.deepseek.com | 2 | ok / fail | ok / fail | Tier 4 heuristic |
| 5 | perplexity.ai | 2 | ok / fail | ok / fail | Tier 4 heuristic |
| 6 | grok.com | 2 | ok / fail | ok / fail | Tier 4 heuristic |
| 7 | copilot.microsoft.com | 2 | ok / fail | ok / fail | Tier 4 heuristic |

Checks on every row:
- **Turn count** equals the messages on screen — not double. Tier 4 matches `[class*="user-message"]`; if nested elements also match, turns will be duplicated. If duplicated → fix in `content.js` (only top-most match in the matched set) before submit.
- **Prompt text** is non-empty and mentions the rule from turn 1 under *Standing Constraints*.
- **Quick Next Message** tab shows a one-line message; tab switch does not blank the box.
- **Insert into AI Chat** puts the text in the composer without sending. If the chat sends by itself, stop and fix.
- **Copy** works; button label returns after ~1.5 s.
- **Why This Prompt** quotes the turn text; **Alternatives** click replaces the box content.

## Other flows

- **Manual paste:** open a non-chat page → click icon → error tells you to paste → paste `user: ... / assistant: ...` in the manual drawer → Analyze Paste → card renders.
- **Side panel:** popup → Side Panel button → panel opens and scans.
- **Tab opened before install:** open a chat tab first, install, reload extension, click icon → `scripting.executeScript` fallback path runs (this is why `scripting` is declared).
- **No console errors** in popup inspector after any action.
- **Offline:** turn off network after page loads; engine is local so analysis must still work.

## Pre-submit gate

All 7 platforms: turns correct (no dupes), prompt non-empty, inject ok.
Any fail → patch `content.js`, bump nothing, rebuild zip, re-run this table.

---

## Run Record — 2026-12-25

**Status: PARTIAL — v2.0.1 gate NOT satisfied.** 2 of 7 hosts passed live
(`chatgpt.com`, `gemini.google.com`); 5 of 7 are BLOCKED at account login.
The checklist sections above are preserved verbatim. Two auxiliary flows are also
BLOCKED by the automation boundary (no real toolbar click / `activeTab` grant).

### Environment and build

- **Date/time:** 2026-12-25, 14:53–15:20 IST (UTC+05:30).
- **OS:** Microsoft Windows 11 Pro, version 10.0.26200.
- **Browser:** Chrome for Testing 159.0.8154.112, headed, dedicated temporary
  profile per run, packaged extension loaded unpacked with `--load-extension`
  from `dist/store/promptforge-extension-2.0.0/`. Extension ID:
  `nnfnoagffceanimenoancbmbihgpmfel`. (Installed branded Chrome 159.0.8154.113
  was not used for the automated unpacked-extension runs.)
- **Repo:** branch `master`, commit `0e8bc3c071486a891eaa740efdefc50ea9ce0f8b`;
  local uncommitted changes present; nothing committed, tagged, or pushed.
- **Build:** `python scripts/build_store.py` →
  `OK dist\promptforge-extension-2.0.0.zip`, `files=11`, `bytes=41673`,
  `sha256=35c1d222c3eaec676952752d08f7efcc887e5563c6859983087ba6ee9429c7c4`.
  The tested `dist/store/promptforge-extension-2.0.0/` folder has 11 files;
  its `content.js` sha256
  (`aab4e592178bfb9c8e6251c8f0717349c007c9df5ecbf659f2dd4600afec548f`)
  matches both the source and the zip entry.
- **Staged manifest:** no `key`, no `host_permissions`; CSP
  `script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; connect-src 'self'`;
  4 icons present; 9 `content_scripts.matches` covering the 7 chat hosts
  (`chatgpt.com`, `chat.openai.com`, `claude.ai`, `gemini.google.com`,
  `chat.deepseek.com`, `www.perplexity.ai`, `grok.com`, `x.com/i/grok*`,
  `copilot.microsoft.com`).
- **Checks after the fix below:** `python -m unittest discover -s tests` →
  `Ran 297 tests in 8.627s`, `OK (skipped=7)` (6 fixture-dependent tests,
  because `fixtures/` is absent on the test machine, plus the stage/zip
  drift gate); `python forge.py lint` →
  `lint: 9 specs, 0 errors, 0 warnings`; `python tools/gen_js_rules.py --check` →
  `rules.json in sync  rules_hash=ef9bfb0975876851c11922970dce5510af1441eb34bc28254b685468fa8c1c1b`;
  `python scripts/check_docs.py` →
  `docs: OK — 16 files, 72 relative links, 24 required files`.
- **Line endings / rebuild note (added on integration, LF checkout):** the
  test machine checked the text files out with CRLF line endings, so its
  Windows build of this tree is `41673` bytes / `35c1d222…`. Rebuilding the
  same fixed tree from an LF checkout yields `41460` bytes /
  `0ce91b3c76f8f8ed7752aab8bee3d7ddf57c8be76c5d6638c4baac5f9d93044f`
  (11 files; zlib output also differs between the Windows and Linux Python
  builds). Every staged file is byte-identical after CRLF→LF normalization.
  The live results below were recorded against the Windows `35c1d222…`
  package.

**Live DOM fix made during this run.** The first build
(`ac1feb20b2d6d826cd227ca2b0dd282bf1d67a55c8739a6cb0e60d5a7bebb480`)
scraped zero ChatGPT turns and returned only screen-reader labels for Gemini.
Live DOM drift: ChatGPT now renders `li[data-message-role="user"]` and
`li[data-message-role="assistant"]` inside `ol[role="list"][aria-label="Conversation"]`
(no `[data-message-author-role]`), and injects a login upsell inside assistant
items; Gemini marks the visible query line `p.query-text-line` as
`aria-hidden="true"` and duplicates it in `h5.cdk-visually-hidden`
("You said …"), while responses include hidden `h6.cdk-visually-hidden`
("Gemini said"). `extension/content.js` was patched with top-most dedupe for
tier 1, extra cleanup selectors (`.cdk-visually-hidden`,
`[data-conversation-inline-beacon]`, `[data-beacon-id='no_auth_login_upsell_banner']`,
`[data-message-attribution]`), and `extractGeminiQueryText()`; regression test
`tests/test_extension_rules.py::TestExtensionWiring::test_content_script_scrapes_live_chatgpt_and_gemini_dom`
failed before the patch and passes after. The package was rebuilt; **all
results below are from the rebuilt package** (sha256 `35c1d222…`).

**Harness-only adjustments during the run (outside repo).** Three early test-script
fails were not extension defects and were fixed in the temp runner before the
final results: (1) popup checks now click the Full Prompt tab to read the
compiled prompt, because the engine's `recommended_mode` was `message` for
CONTINUE/OPEN QUESTION and the popup therefore opened on the Quick Next Message
tab; (2) Gemini sends now click the `Send message` button after one Enter-key
send missed in the test script; (3) the temp clipboard reader now decodes
PowerShell `Get-Clipboard -Raw` as UTF-8 and the check normalizes CRLF, which
resolved one false Gemini clipboard mismatch. Old logs showing those
intermediate failures are retained in the evidence folder; the final rows below
are from the reruns after these fixes.

### Seven-host results (required order)

| # | Host | Result | Turns and prompt | Inject into chat | Popup / SW console errors | Notes and selectors |
|---|---|---|---|---|---|---|
| 1 | chatgpt.com | **PASS** | DOM 2 user + 2 assistant; scrape 4 turns; badge `4 turns`; prompt 398 chars; rule under `## Standing Constraints (Non-Negotiable)` | `✓ Inserted into Chat!`; textarea 398 chars; counts stayed 2/2 after 2.3 s; cleared | 0 / 0 | Tier 1 matched `li[data-message-role="user"]` and `li[data-message-role="assistant"]` inside `ol[role="list"][aria-label="Conversation"]`; `[data-message-author-role]` was absent on this DOM. Assistant no-auth login upsell (`section[data-conversation-inline-beacon][data-beacon-id="no_auth_login_upsell_banner"]`) stripped. |
| 2 | claude.ai | **BLOCKED** | not run | not run | popup not opened | Redirected to `https://claude.ai/login` — title "Sign in or create an account \| Claude.ai"; login required (observed page showed "Continue with Google", "Continue with Apple", "Continue with email"). |
| 3 | gemini.google.com | **PASS** | DOM 2 user + 2 assistant; scrape 4 turns; badge `4 turns`; prompt 403 chars; rule under `## Standing Constraints (Non-Negotiable)` | `✓ Inserted into Chat!`; contenteditable 416 innerText chars (whitespace-equal to prompt); counts stayed 2/2 after 2.3 s; cleared | 0 / 0 | Tier 3 `user-query` / `model-response`. User text read from visible `p.query-text-line` (element itself has `aria-hidden="true"`); hidden `h5.cdk-visually-hidden` ("You said …") and `h6.cdk-visually-hidden` ("Gemini said") stripped. |
| 4 | chat.deepseek.com | **BLOCKED** | not run | not run | popup not opened | Redirected to `https://chat.deepseek.com/sign_in` — title "DeepSeek - Into the Unknown"; sign-in/sign-up page. |
| 5 | perplexity.ai | **BLOCKED** | first query only; second turn blocked | not run | popup not opened | Anonymous first query answered, then sign-in modal "Sign in to continue using Perplexity" and page text "Sign up and repeat your request." Second turn not executable without login. Observed anonymous DOM used `.group/user-bubble` / `.prose`; popup flow was not run because the two-turn prerequisite failed. |
| 6 | grok.com | **BLOCKED** | first query only; second turn blocked | not run | popup not opened | Cookie banner accepted; first message accepted; then page showed "Continue your conversation" and "Sign up to continue seamlessly with Grok's full power". Second turn not executable without an account. |
| 7 | copilot.microsoft.com | **BLOCKED** | not run | not run | popup not opened | Redirected to `https://copilot.com/` — title "Microsoft Copilot \| Sign in"; page text "Sign into Copilot Chat…"; login required. |

### Per-host popup checks observed on both PASS hosts

- **State:** `err` empty; status `Ready — edit if needed, then click Insert into AI Chat.`;
  pill `offline engine`; badge `b-turns` `4 turns` (2 user + 2 assistant = 4
  parsed messages; not doubled); platform `chatgpt` / `gemini`; state `CONTINUE`
  / `OPEN QUESTION`.
- **Prompt:** non-empty (398 / 403 chars). Constraints list showed
  `turn 1: Keep every explanation under three sentences`; compiled prompt
  contained the rule under `## Standing Constraints (Non-Negotiable)`.
  No screen-reader labels or ChatGPT login upsell leaked into prompt,
  constraints, why entries, or alternatives.
- **Quick Next Message:** active tab `msg`; one-line text `Continue.` (9 chars);
  switching back to Full Prompt restored the exact compiled prompt.
- **Why This Prompt:** ChatGPT quoted turn 4
  ("Machine Learning (ML) is a branch of Artificial Intelligence (AI) that enables c …")
  and turn 1; Gemini quoted turn 4
  ("Machine learning trains computer models to spot patterns in data and make predic …")
  and turn 1. All quote prefixes matched the scraped turn text.
- **Alternatives:** 3 entries on each host. Clicking the first replaced
  `#out-box` with `Stop and verify the last step first.` (ChatGPT) /
  `Answer the question directly — it is your call.` (Gemini); switching back
  to Full Prompt restored the compiled prompt.
- **Copy:** label became `Copied!` and returned to `Copy` after 1.28 s.
  Clipboard matched the prompt after CRLF normalization (ChatGPT 399 clipboard
  chars vs 398 prompt; Gemini 415 vs 403, line-ending conversion only).
- **Insert into AI Chat:** label `✓ Inserted into Chat!`; prompt landed in
  ChatGPT textarea (398 chars exact) and Gemini contenteditable (416 innerText
  chars, whitespace-equal to 403-char prompt); after waiting 2.3 s DOM counts
  remained 2 user / 2 assistant (not auto-sent); composer was cleared and
  counts remained 2/2.

### Other flows and checks

| Flow | Result | Observed |
|---|---|---|
| Load unpacked, card, manifest, Site access | **PASS (automated checks)** | `chrome://extensions` card showed "Unpacked extension", name, version 2.0.0, ID `nnfnoagffceanimenoancbmbihgpmfel`, "service worker" inspect link; no Errors button (`#errors-button` absent). Details view Site access listed the 7 hosts as 9 match patterns (`chat.deepseek.com`, `chat.openai.com`, `chatgpt.com`, `claude.ai`, `copilot.microsoft.com`, `gemini.google.com`, `grok.com`, `www.perplexity.ai`, and `x.com/*` displayed for manifest `https://x.com/i/grok*`); no localhost. Staged manifest checks in Environment above. Toolbar bolt icon visual appearance was not captured via CDP (action popup was opened through `chrome.action.openPopup()`); manual visual check remains. |
| Manual paste on non-chat page | **BLOCKED** | Programmatic `chrome.action.openPopup()` on `https://example.com/` does not grant `activeTab`; popup showed `[!] Cannot access contents of the page. Extension manifest must request permission to access the respective host.` and `manualOpen=false`. Partial check inside popup: with the drawer opened manually, a synthetic `user:` / `assistant:` transcript containing "Never touch config.py." was pasted, `#manual-btn` clicked → status `Analyzed manual paste.`, `err` empty, `4 turns`, platform `manual`, state `UNVERIFIED WORK`, pill `offline engine`, constraint `turn 1: Never touch config.py`, and `## Rule & Instruction Violations to Correct First` present in prompt; no popup/SW errors. Real toolbar click needed to verify the checklist's non-chat auto-open error and auto-opened drawer path. |
| Side panel | **PASS** | On live Gemini chat, trusted click of `#open-sidepanel` in popup opened a new target `type=page`, `url=chrome-extension://nnfnoagffceanimenoancbmbihgpmfel/popup.html` (side panel); it auto-scanned. After selecting Full Prompt: status Ready, `err` empty, `4 turns`, platform `gemini`, pill `offline engine`, rule under `## Standing Constraints (Non-Negotiable)`; no console errors. |
| Tab opened before install / reload extension (+ reload tab) | **BLOCKED** | Reloaded the unpacked extension via `chrome://extensions` (Developer mode + Reload) while a live ChatGPT tab stayed open. SW came back (`chrome.runtime.id` = extension ID). `chrome.tabs.sendMessage` to the old tab failed: `Could not establish connection. Receiving end does not exist.` (orphaned content script). Popup auto-scan then fell through to `scripting.executeScript`, which Chrome rejected: `[!] Cannot access contents of the page. Extension manifest must request permission to access the respective host.` — programmatic `chrome.action.openPopup()` does not grant `activeTab`; a real toolbar click is required to verify fallback success. Reloading the tab restored manifest content-script injection, but anonymous ChatGPT did not restore the conversation on reload (`url_after_tab_reload` `https://chatgpt.com/`, counts 0/0); a fresh two-turn chat in the reloaded tab then scanned successfully (popup `4 turns`, platform `chatgpt`, rule present after selecting Full Prompt, no popup/SW errors). |
| No console errors in popup / service worker | **PASS (executed flows)** | Zero popup console errors and zero service-worker console errors across both PASS host runs, side panel, offline, manual partial flow, and reload flow (popup and SW error arrays empty). Blocked hosts did not open the popup. |
| Offline after page load | **PASS** | On a loaded Gemini chat, network was disabled via Playwright context (`set_offline(True)`) after the page loaded; popup opened and rendered the card. After selecting Full Prompt: status Ready, `err` empty, `4 turns`, platform `gemini`, pill `offline engine`, constraint present, compiled prompt contained the turn-1 rule; no popup/SW errors. |

### Evidence

- Run folder: `%TEMP%\pf-smoke\evidence\live-2026-12-25\` — `live-results.json`,
  logs `run-hosts2.log`, `run-gemini2.log`, `run-flows.log`, `run-reload3.log`,
  and screenshots for ChatGPT/Gemini (initial, after two turns, popup,
  injected composer), blocked hosts, manual paste, offline, side panel, and
  reload flow.
- Extension details capture: `%TEMP%\pf-smoke\evidence\extensions-details3.png`.
- Harness and runner (outside repo): `%TEMP%\pf-smoke\pf_harness.py`,
  `%TEMP%\pf-smoke\live_run.py`.
- Fresh disposable browser profiles were used; no account credentials,
  cookies, tokens, or emails were recorded. Screenshots contain only the
  synthetic two-message test prompts and public sign-in/landing pages.

**Gate:** NOT satisfied. Before v2.0.1: log in once and run the per-host pass on
the 5 blocked hosts (`claude.ai`, `chat.deepseek.com`, `perplexity.ai`,
`grok.com`, `copilot.microsoft.com`), and repeat the manual-paste non-chat flow
and the pre-existing-tab `scripting.executeScript` fallback using a real
toolbar click (or a harness that grants `activeTab`). `ROADMAP.md`,
`CHANGELOG.md`, the manifest version, tags, commits, and pushes were not
changed.
