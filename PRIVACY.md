# PromptForge Privacy Policy

Effective: 2026-12-20 · Applies to the PromptForge browser extension (Chrome / Edge) v2.x and the PromptForge web dashboard.

## Short version

PromptForge does not collect, transmit, sell, or store your data anywhere. Everything runs on your own machine.

## What the extension reads

When you open the extension popup or side panel, it reads the visible messages of the AI chat in your current browser tab (ChatGPT, Claude, Gemini, DeepSeek, Perplexity, Grok, Copilot) so it can work out the conversation state and generate a prompt.

That text is processed **only in memory inside your browser** by the bundled offline engine (`engine.js` + `rules.json`). It is never sent to a server, never written to disk, and never shared with any third party. The developer has no way to see it.

## Network access

The store build makes **no network requests at all**. It declares no host permissions, and its content security policy is `connect-src 'self'`.

The source repository also contains an optional local bridge (a Python server on `127.0.0.1`) for the PromptForge desktop/web workflow. That bridge is not part of the store package and is not required by the extension.

## Permissions, and why

| Permission | Use |
|---|---|
| `activeTab` | Read the chat in the tab you are looking at when you click Analyze. |
| `scripting` | Inject the chat reader (content script) into that tab if it is not already loaded. |
| `sidePanel` | Offer the same panel in the browser side panel. |
| `clipboardWrite` | The Copy button, and the fallback when a chat input cannot be written to directly. |

## What is stored

Nothing. No cookies, no analytics, no identifiers, no "brain" database in the store build. Settings such as learned preferences exist only in the developer checkout, not in the store extension.

## Remote code

The extension loads no remote code, no eval, no external scripts. All logic ships inside the package.

## Children

The extension is a writing/productivity tool and is not directed at children.

## Changes

If this policy changes, the effective date above changes and the repository history shows the diff.

## Contact

Open an issue at https://github.com/sam5260/promptforge/issues
