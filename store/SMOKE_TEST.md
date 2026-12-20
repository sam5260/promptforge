# Extension smoke test — run before store submit

Not yet run: the build machine has no Chrome/Edge. Everything below is the
gap between "packaged" and "known to work". Budget ~30 min.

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
