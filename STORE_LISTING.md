# Chrome Web Store submission pack

Everything to paste into the developer console for `dist/promptforge-extension-2.0.0.zip`.
Store build = offline engine only: no `key`, no `host_permissions`, no localhost CSP.

## Item

- **Package:** `dist/promptforge-extension-2.0.0.zip` (manifest at ZIP root)
- **Store icon:** `store/assets/store_icon_128.png`
- **Screenshots (1280×800):** `store/screenshots/01_popup.png`, `store/screenshots/02_quick_message.png`
- **Privacy policy URL:** `https://github.com/sam5260/promptforge/blob/master/PRIVACY.md`
- **Category:** Productivity → Tools (alt: Developer Tools)
- **Language:** English

## Name (45/45 chars)

```
PromptForge — AI Chat Analyzer & Prompt Giver
```

## Short description (max 132 chars)

```
Reads your active AI chat and gives you the exact next prompt to send. Catches broken rules, errors, open questions. 100% local.
```

## Long description

```
PromptForge reads the AI chat you already have open and tells you the exact next message to send — with the reason.

It is not a prompt library and it does not call any AI model. A deterministic offline engine reads the turns of your conversation and works out what state the thread is in:

• Unexpected error — the run crashed or a tool failed and nobody fixed it
• Open question — the agent asked you something; your call is pending
• Broken rule — you said "never do X" and the chat did X
• Continue — nothing pending

Then it writes the prompt:

• Full prompt — objective, violations to correct, decision gate, the standing constraints you set (quoted with the turn they came from), and an output contract
• Quick next message — one copy-paste line when you do not need the full structure
• Alternatives — other angles, one click each
• Why this prompt — every claim traced to the turn it came from

Supports the chat surfaces you already use: ChatGPT, Claude, Gemini, DeepSeek, Perplexity, Grok and Copilot pages. A manual paste box covers everything else.

Privacy: there is no server. Nothing leaves your browser, no account, no telemetry, no remote code. The engine and its rules ship inside the extension.

Also in the repo (not part of this package): a web dashboard and a Python CLI that build structured prompts for many fields, score prompts, and learn from your edits.
```

## Single purpose statement

```
Analyze the AI chat in the active tab and generate the next prompt for the user to send.
```

## Permission justifications

- **activeTab** — "When the user clicks the Analyze button, the extension reads the visible chat messages from the active tab to generate a prompt. No background access; only on click."
- **scripting** — "Injects the bundled chat reader (content.js) into the active tab when the declared content script is not loaded yet (tab was open before install, or the page is a supported chat host)."
- **sidePanel** — "Lets the user keep the analyzer open in Chrome's side panel instead of the popup."
- **clipboardWrite** — "Copy button copies the generated prompt; also used as fallback when injecting into the chat input is not possible."
- **Host permission** — none requested in the store package.

## Remote code

```
No. The extension makes no network requests. All logic is bundled: engine.js, rules.json, content.js, background.js, popup.js. No eval, no external scripts.
```

## Data-use form (Privacy tab)

- Does the extension collect or use any of the listed user data categories? **No.**
- Chat content read? Processed locally in memory only; not collected, not stored, not transmitted.
- Data sold? No.
- Data transmitted to third parties? No.
- Data used for purposes unrelated to the single purpose? No.
- Data used to determine creditworthiness? No.
- Justification for handling personal/sensitive data: n/a — no collection.

## Test instructions for reviewers

```
1. Install the extension. Open https://chatgpt.com (or claude.ai) and start a chat.
2. Send: "Write the dockerfile for the api. pin every version. no latest tags." — wait for the reply.
3. Click the PromptForge toolbar icon. The popup auto-scans the active chat.
4. The prompt box shows a generated prompt; badges show the state, turn count and platform.
5. Switch to "Quick Next Message" to see the one-line version. Use Copy or Insert into AI Chat.
6. Manual path: paste any "user: ... / assistant: ..." transcript into the box under "Or paste raw chat transcript manually" and press Analyze Paste.
```

## Pre-submit checklist

- [x] `python3 scripts/build_store.py` → `OK`, 11 files, manifest at zip root
- [x] manifest: no `key`, no `host_permissions`, CSP `connect-src 'self'`
- [x] icons 16/32/48/128 declared and present; 128px store icon
- [x] 2 screenshots 1280×800 RGB, offline-engine variant only
- [ ] **Live browser smoke test — NOT DONE on the build machine (no Chrome/Edge available). See `store/SMOKE_TEST.md`; run it before clicking Submit.**
- [ ] Upload zip, paste listing text, set privacy policy URL, fill privacy tab, submit
