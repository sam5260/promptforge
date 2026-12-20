# PromptForge Privacy Policy

Effective: 2026-12-20 · Applies to the PromptForge browser extension
(Chrome / Edge, v2.x — both the unpacked source build and the store package)
and the PromptForge local web dashboard / CLI.

## Short version

PromptForge does not collect, transmit, sell, or share your data. The
extension runs entirely on your machine; the local web app and CLI run
entirely on your machine.

## What the extension reads

When you open the extension popup or side panel and analyze, it reads the
visible messages of the AI chat in your active browser tab on these supported
sites: ChatGPT (chatgpt.com, chat.openai.com), Claude (claude.ai), Gemini
(gemini.google.com), DeepSeek (chat.deepseek.com), Perplexity
(perplexity.ai), Grok (grok.com, x.com/i/grok) and Copilot
(copilot.microsoft.com). On any other page the content script is not
preloaded — it runs only if you click Analyze — and it reads elements that
carry explicit chat-message class or role markers, or otherwise only text you
explicitly select or paste.

That text is processed **in memory inside your browser** by the bundled
offline engine (`engine.js` + `rules.json`) — or, in the unpacked development
build, by the optional local PromptForge server on `127.0.0.1` when you are
running it. It is never sent to a remote server, never written to disk by the
extension, and never shared with any third party. The developer has no way to
see it.

## Network access

- **Store package** (`dist/promptforge-extension-2.0.0.zip`): makes **no
  network requests at all**. It declares no host permissions, and its content
  security policy is `connect-src 'self'`. The only resource it loads is its
  own bundled `rules.json`.
- **Unpacked development build** (`extension/` in the source repository):
  includes an optional localhost bridge to the local PromptForge web app at
  `http://127.0.0.1:8765` / `http://localhost:8765`, on your own machine.
  Chat text is sent there only while you run that local server, and nowhere
  else. The store package does not include this bridge.

No analytics, no telemetry, no crash reporting, no advertising identifiers,
no cookies, no remote configuration, and no remote code.

## Permissions, and why

| Permission | Use |
|---|---|
| `activeTab` | Read the chat in the tab you are looking at after you click Analyze. |
| `scripting` | Inject the chat reader into that tab if it is not already loaded. |
| `sidePanel` | Offer the same panel in the browser side panel. |
| `clipboardWrite` | The Copy button, and the fallback when a chat input cannot be written to directly. |

The store package declares no `host_permissions`. The unpacked development
manifest additionally declares the two loopback hosts above for the optional
local bridge.

## What is stored

- **Store extension:** nothing. No cookies, no `localStorage`, no
  `chrome.storage`, no identifiers, no database. The analyzed card lives in
  the popup until you close it.
- **Unpacked development build:** the same — chat text and cards are held in
  memory only. Learned "brain" data belongs to the local web app / CLI, not to
  the extension.
- **Local web app and CLI:** state stays on your machine. If you teach the
  builder (`forge learn` or the Teach action), learned patterns are stored in
  a local SQLite file (`brain.db`) in your PromptForge directory. Files you
  save through the local web UI are written inside that directory under its
  save rules. Nothing is uploaded anywhere. You can delete `brain.db` (or use
  `forge brain reset`) at any time.

## Data sharing

None. PromptForge has no servers and no third-party services. Text you
yourself paste into a third-party AI chat afterwards is governed by that
provider's policy, not this one.

## Children

The extension is a writing/productivity tool and is not directed at children.

## Changes

If this policy changes, the effective date above changes and the repository
history shows the diff. Material changes will be noted in the changelog.

## Contact

Questions or concerns: open an issue at
<https://github.com/sam5260/promptforge/issues>. Security vulnerabilities:
report privately at
<https://github.com/sam5260/promptforge/security/advisories/new> (see
[`SECURITY.md`](SECURITY.md)).
