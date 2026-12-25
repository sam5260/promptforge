# Security Policy — PromptForge

Applies to PromptForge v2.0.0 (released) and the unreleased `master` branch.
PromptForge is an offline, stdlib-only prompt tool. It makes no outbound
internet connections. The protections below are deterministic guards verified
in source, not a claim of immunity to prompt injection, malware, browser
attacks, or all threats.

## Supported versions

| Version | Supported |
|---|---|
| 2.0.x | Yes |
| < 2.0 | No |

## 1. Scope

| Component | Security surface |
|---|---|
| `nextmsg.py` | Transcript parser, next-message engine, secret scrubbing, injection/Unicode detection. |
| `forge.py` (+ `context_parser.py`, `brain.py`) | Prompt builder/compiler and local SQLite learning store (`brain.db`). |
| `website.py` + `web/` | Local HTTP dashboard/API bound to `127.0.0.1` (default port 8765). |
| `extension/` (dev build) | MV3 extension with pinned ID, content script on AI sites, optional localhost bridge. |
| `dist/promptforge-extension-*.zip` (store build) | Extension-only package: no host permissions, no localhost bridge, offline engine. |
| `human_agent/` | Offline synthetic-user test harness (no network). |

Out of scope: the third-party AI chat sites the extension reads/injects into,
the user's browser/OS, and data the user later sends to an AI provider.

## 2. Security Architecture

### P1 — Extension impersonation and GET exfiltration

- **Threat:** A foreign extension or cross-origin page impersonates PromptForge or reads local API data.
- **Implemented defense:** `extension/manifest.json:5` pins an RSA-2048 `key` whose derived ID is `chrome-extension://paiodopgkijlbdgomddllnafdkejjkgj` (verified by SHA-256 derivation). `website.py:34-36` (`PINNED_EXTENSION_ORIGINS`) allows only that origin. `website.py:442-489` (`_guard`) rejects GETs whose `Origin` is not the local dashboard origin or the pinned extension (pinned extension only for `/api/fields`, `/api/spec`), and rejects `Sec-Fetch-Site: cross-site` GETs. Cross-origin POSTs from the pinned extension require both `Origin` and `X-PromptForge-Client: mv3-extension`, and are limited to `/api/next`, `/api/compile`, `/api/parse`, `/api/check`, `/api/fix`.
- **Verified by:** `tests/test_adversarial.py:799-816`; `tests/test_website.py` extension-origin tests.
- **Limit:** Requests with no `Origin` header are allowed (non-browser clients/tests). The pinned extension may call `/api/next`; that endpoint does not force `use_brain` off (`website.py:425-431` forces it only for `/api/compile`), and `extension/background.js:53` sends `use_brain: true` in dev builds. The store build has no `key`, so its Chrome-assigned ID differs and it cannot use the localhost bridge.

### P2 — Supply-chain save jail

- **Threat:** `/api/save` writes a spec, manifest, test, eval config, or auto-run file into the repo.
- **Implemented defense:** `website.py:247-272` (`api_save`) requires a nested path (`len(parts) >= 2`), denies `DENIED_SAVE_DIRS = {specs, extension, eval, tests, web, fixtures, __pycache__}` (`website.py:32`), denies any dot-prefixed path component, and allowlists extensions `{.txt, .md, .json, .prompt}` (`ALLOWED_SAVE_EXTS`, `website.py:31`). `within_root` (`website.py:103-110`) resolves paths and rejects anything outside `ROOT` (traversal/symlink escape).
- **Verified by:** `tests/test_adversarial.py:774-797`; `tests/test_website.py:424-443`.
- **Limit:** The directory denylist is checked against the lexical relative path; a pre-existing symlink inside an allowed directory pointing at a protected directory inside the repo is not separately rejected. Any local process that can reach loopback (and sends no `Origin`) can call `/api/save`; this is a single-user localhost trust model, not authentication. Builder outputs and `/api/save` contents do not pass through the `nextmsg.py` secret scrubber.

### P3 — Resource exhaustion and error info leak

- **Threat:** Huge or malformed requests or ensemble parameters exhaust CPU/memory; 500 errors leak internals.
- **Implemented defense:** `website.py:28` sets `MAX_BODY = 8 MiB`; `_dispatch` (`website.py:403-439`) rejects malformed/negative `Content-Length` with 400 and `> MAX_BODY` with 413, parses JSON, and requires a JSON object. `api_ensemble` (`website.py:210-230`) clamps `attempts` to `1..64` (`MAX_ENSEMBLE_ATTEMPTS`) and `top` to `1..20` (`MAX_ENSEMBLE_TOP`). `err_from` (`website.py:56-67`) maps unexpected exceptions to a masked 500 `"[!] internal server error"`.
- **Verified by:** `tests/test_adversarial.py:835-847` (`Content-Length`, JSON shape), `:818-824` (literal `yes` required for brain reset).
- **Limit:** No rate limiting or request timeout; `ThreadingHTTPServer` spawns a thread per connection (`website.py:542`). No authentication. Handled `ValueError` messages are echoed to the client in 400 responses. `nextmsg.py` has no CLI input-size cap; `forge.py` caps CLI input at 1,000,000 bytes (`forge.py:36,179-183`).

### P4 — `Open Website.bat` CWD hijack

- **Threat:** A dropped `python.bat`/`python.exe` in the working directory hijacks double-click startup.
- **Implemented defense:** `Open Website.bat:3` sets `NoDefaultCurrentDirectoryInExePath=1`; lines 11-13 prefer full paths under `%LocalAppData%\Programs\Python\Python314..311\python.exe`; lines 15-21 resolve `where.exe python` and probe `-c "import sys"`; lines 23-29 fall back to `where.exe py` with `-3`; line 5 `cd /d "%~dp0"` and line 40 runs `"%~dp0website.py"`.
- **Verified by:** source inspection only (the `.bat` was not executed in this Android/Termux environment).
- **Limit:** After the full-path candidates, a `python.exe` earlier in `PATH` is trusted if it passes `import sys`; `where.exe` does not validate publisher/signature or Python 3 for the `python.exe` branch. This guard is Windows-specific.

### P5 — Localhost and generic-page body scrape

- **Threat:** The content script scrapes local web pages or arbitrary page bodies, leaking unrelated content.
- **Implemented defense:** `extension/manifest.json:42-57` auto-injects `content.js` only on nine HTTPS AI-chat hosts and `https://x.com/i/grok*`; no `127.0.0.1`/`localhost` entry. In `extension/content.js:97-109` (`scrapeTurns`, Tier 5), only explicit `window.getSelection()` is used on unknown (`generic`) sites; main-container text fallback is restricted to known AI platforms and capped to the last 25,000 chars. Tiers 1-4 use platform-specific selectors.
- **Verified by:** `tests/test_extension_rules.py:216-241` (manifest matches allowlist).
- **Limit:** `extension/popup.js:84-93` can inject `content.js` on the active tab on demand (`activeTab` + `scripting`), and `popup.js:183-185` auto-scans when the popup opens. On non-AI sites Tiers 1-4 selectors still run if the page matches their generic class/attribute heuristics; only the Tier-5 full-body fallback requires a selection on `generic` pages. The manifest list does not constrain `chrome.scripting.executeScript` at runtime.

### DLP — Secret scrubbing (17 patterns, ingress + egress)

- **Threat:** Credential-shaped strings in a transcript are echoed into cards, prompts, learned-brain samples, or exports.
- **Implemented defense:** `nextmsg.py:1671-1709` defines `_SECRET_PATS` with **17** regexes (private key blocks, AWS, GitHub tokens/fine-grained PATs, Slack, Anthropic, `sk-` API keys, Stripe, GitLab, npm, HuggingFace, `sentinel_live_`, Google API keys, JWTs, DB connection URIs, bearer/token, `password`/`token`/key-value assignments). `extension/rules.json` carries the same 17 patterns via `tools/gen_js_rules.py`, enforced by `tests/test_extension_rules.py:149`. Ingress: `analyze` (`nextmsg.py:1864-1882`) sanitizes and `_scrub`s every turn/transcript before parsing. Egress: `_scrub_card` (`nextmsg.py:1760-1767`) recursively scrubs every string in the returned card, including `compiled_prompt` and `why` quotes. `brain.record` and `brain.export_json` also scrub (`brain.py:117-129,268-277`). `_redact_line_split_secrets` (`nextmsg.py:1647-1669`) catches tokens joined across a newline/turn boundary in raw transcripts.
- **Verified by:** `tests/test_adversarial.py:69-133,428-449,896-909`; `tests/test_extension_rules.py:146-150`.
- **Limit:** Regex/shape-based only; false negatives are expected for novel, encoded, or non-credential secrets (`docs/audits/BUGS.md` LIMIT-05). Split-token reassembly runs on the raw-transcript branch but not the pre-parsed `turns` branch (`nextmsg.py:1870-1882`). The scrubber is wired into `nextmsg.analyze` and brain storage, not into the builder endpoints (`/api/gen`, `/api/compile`, `/api/fix`, `/api/merge`, `/api/ensemble`, `/api/parse`, `/api/save`). The README states the same 17-pattern count as the code and `rules.json`.

### Trojan Source / suspicious Unicode handling

- **Threat:** Bidi overrides, zero-width characters, control characters, or Unicode tag smuggling hide instructions or spoof code (CVE-2021-42574 family).
- **Implemented defense:** `nextmsg.py:1586-1590` `_INVISIBLE_INJECTION_RE` strips C0 controls (except tab/newline/CR), DEL, bidi/zero-width ranges (`U+200B-200F`, `U+202A-202E`, `U+2060-2069`, `U+FEFF`) and the ASCII tag block (`U+E0000-E007F`). `sanitize_untrusted_text` (`nextmsg.py:1712-1718`) is applied to transcript/turn input; `_scrub` (`nextmsg.py:1751-1757`) strips again on output; `detect_security_alerts` records `unicode_smuggling_stripped` with the count (`nextmsg.py:1721-1743`). The JS offline engine uses the same pattern compiled from `rules.json` (`extension/engine.js:205-213`); `brain.record` strips controls and tags with `_CTRL` (`brain.py:111-129`).
- **Verified by:** `tests/test_adversarial.py:160-165,450-465`; `tests/test_extension_rules.py:155`.
- **Limit:** Stripping is a fixed character-range allow/deny list, not full Unicode confusable/homoglyph normalization. `extension/content.js:31` strips the same controls/bidi/zero-width subset but not the astral ASCII-tag range directly; it is stripped later by the Python/JS analysis engine. Stripped characters are removed silently from the prompt text (with an alert count), not blocked.

### Indirect prompt-injection defenses

- **Threat:** Text in a pasted transcript, DOM, or page contains instruction overrides, fake role delimiters, exfil beacons (Markdown images/links/HTML images), or command cradles; hidden DOM elements inject invisible instructions.
- **Implemented defense:** `_PROMPT_INJECTION_PATS` (`nextmsg.py:1593-1625`) has six detectors across kinds `instruction_override`, `delimiter_spoofing`, `markdown_image_exfiltration` (two regexes), `markdown_link_exfiltration`, and `command_exfiltration_cradle`. `detect_security_alerts` (`nextmsg.py:1721-1743`) reports `security_alerts` in the card; when alerts exist, `analyze` appends a `Security Guardrail` section to `compiled_prompt` (`nextmsg.py:1897-1901`) and the JS engine mirrors it (`extension/engine.js:1466-1484`). `extension/content.js:20-32` (`cleanNodeText`) clones the node, removes controls (`button, svg, style, script, nav, .sr-only, [hidden], [aria-hidden='true']` and inline-style `display:none`, `visibility:hidden`, `opacity:0`, `font-size:0`), then strips invisible characters. `normalize_turns`/`_ROLE_MAP` keep `system`/`developer`/`tool` roles distinct from `user` (`nextmsg.py:58-78`), and `extract_constraints` only reads user turns (`nextmsg.py:393-398`).
- **Verified by:** `tests/test_adversarial.py:140-210,396-413`; `tests/test_adversarial.py:450-465`.
- **Limit:** Heuristic regexes, not a classifier; paraphrased or encoded injection can evade them. Alerts are informational — they do not block card generation, insertion, or copying. The guardrail block is advisory text appended to the generated prompt. Hidden-element removal in `content.js` is selector/string-based (does not catch CSS-class-hidden nodes, computed styles, shadow DOM, or canvas/image text). These defenses reduce risk; they do not make the tool immune to prompt injection. The tool also sends generated prompts into third-party AI chats when the user chooses to paste/send them; that trust boundary is outside PromptForge.

### Transcript sanitization

- **Threat:** Malformed, hostile, or structured transcripts (JSONL, Markdown headings, fenced code, `system:` roles) confuse role parsing or smuggle rules from non-user content.
- **Implemented defense:** `split_turns` (`nextmsg.py:81+`) treats fenced code as opaque, accepts JSONL/Markdown/role-prefix forms, and falls back to a single user turn without markers. `normalize_turns` (`nextmsg.py:65-78`) validates roles/content and re-indexes turns. `fmt` handles weird input without raising in tests. System/developer/tool content is not extracted as user constraints. Ingress path runs Unicode stripping, split-secret redaction, then `_scrub` before parsing (`nextmsg.py:1869-1882`).
- **Verified by:** `tests/test_adversarial.py:360-418`.
- **Limit:** Rule-based parsing; ambiguous/broken transcripts can be misclassified, and there is no semantic guarantee that quoted user text is trustworthy. Input size is bounded only at the web API (`MAX_BODY = 8 MiB`); the `nextmsg.py` CLI has no explicit size cap.

### Localhost HTTP server guard (Host, Origin, CSRF, JSON-only, headers)

- **Threat:** DNS rebinding, cross-site requests/CSRF, browser pages or foreign extensions reading/writing the local API, drive-by form POSTs, sniffing/framing.
- **Implemented defense:** `website.py:542` binds `ThreadingHTTPServer(("127.0.0.1", port), ...)`. `_guard` (`website.py:442-489`) accepts only `Host` `127.0.0.1` or `localhost` (DNS-rebinding Host allowlist), rejects cross-origin GET (`Origin`/`Sec-Fetch-Site` checks), requires `Content-Type: application/json` for POST (415 otherwise), and rejects cross-origin POSTs unless same-origin dashboard or pinned extension on allowlisted paths with the `X-PromptForge-Client` header. `_dispatch` requires a JSON object body (`website.py:419-421`). No CORS `Access-Control-Allow-Origin` headers are emitted and OPTIONS is not handled. Every response carries `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-origin`, and a restrictive CSP (`website.py:380-400`). Access logging is disabled (`website.py:532-533`). `/static/` paths are resolved and confined to `web/` (`website.py:513-523`).
- **Verified by:** `tests/test_adversarial.py:711-772`; `tests/test_website.py` hardening tests.
- **Limit:** No authentication: any local process (or non-browser client omitting `Origin`) can call the API. `Origin` absence is deliberately allowed for curl/tests. Host parsing splits on the first `:` (IPv6 loopback `[::1]` is not accepted, and the port is not compared to the listening port). The dashboard CSP allows `'unsafe-inline'` scripts/styles for the single-page UI. HTTP only on loopback (no TLS). `ThreadingHTTPServer` has no rate limiting.

### Request-size limits and input validation

- **Threat:** Oversized/malformed bodies, wrong JSON types, negative numeric parameters, or destructive actions triggered by accident.
- **Implemented defense:** `MAX_BODY = 8 MiB`, invalid/negative `Content-Length` → 400, oversized → 413 (`website.py:28,409-421`). Endpoint validators: JSON object required; `_slots_or_400` (`website.py:239-244`) requires a slots object; `/api/save` requires string `text` (`website.py:251-253`); `/api/ensemble` clamps integer `attempts`/`top` (`website.py:215-222`); `/api/brain/action` `reset` requires literal JSON `true` (`website.py:327-331`); `_as_of_or_400` validates dates (`website.py:70-78`); `nextmsg.normalize_turns` coerces/validates turn fields. `brain.record` caps `norm` at 500 chars and `sample` at 400 (`brain.py:117-130`).
- **Verified by:** `tests/test_adversarial.py:818-847,521-528,865-872`.
- **Limit:** Validation is endpoint-specific, not a schema framework; handled `ValueError` messages are returned to clients. No per-IP/client rate limiting or concurrency cap. CLI `nextmsg.py` reads the whole file/stdin without a configured maximum.

### MV3 extension architecture, sender isolation, CSP

- **Threat:** A web page or content script abuses the extension's privileged background service worker; privilege widening via permissions or CSP; hidden remote code.
- **Implemented defense:** `extension/manifest.json` is MV3 with `permissions` exactly `activeTab`, `scripting`, `sidePanel`, `clipboardWrite`; dev `host_permissions` only `http://127.0.0.1:8765/*` and `http://localhost:8765/*`; `web_accessible_resources` absent. `background.js:32-38` rejects any message where `sender` is missing, `sender.id !== chrome.runtime.id`, or `sender.tab` is set — so content scripts and web tabs cannot call the privileged router; only extension pages (popup/sidepanel) pass. `background.js:9-10,41-65` computes `HAS_LOCAL_HOST` from the manifest's `host_permissions` and only then attempts the `127.0.0.1:8765/api/next` bridge, with JSON + `X-PromptForge-Client: mv3-extension`, falling back to the offline engine. Dev CSP: `script-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; connect-src 'self' http://127.0.0.1:8765 http://localhost:8765`. No `eval(`/`new Function`/WebSocket/XHR/sendBeacon or non-loopback URLs in extension JS (tested).
- **Verified by:** `tests/test_extension_rules.py:171-187,216-256`; `extension/popup.js` uses `esc()` for rendered card fields.
- **Limit:** The content script (`content.js:165-175`) trusts messages that match `PF_SCRAPE_CHAT`/`PF_INJECT_PROMPT`; in MV3 only extension contexts can call `chrome.tabs.sendMessage`, so it relies on that browser isolation rather than its own sender check. `popup.js` uses `innerHTML` with `esc()`-escaped card fields; `esc` covers `& < > "` but not single quotes (only double-quoted attributes are emitted). Extension messages pass user chat text through the service worker; in the dev build it can be sent to `127.0.0.1:8765` when the local server runs.

### Store package — zero host permissions, offline only

- **Threat:** Shipping dev-only localhost access or a key pin to the Chrome Web Store, or leaking dev files into the store zip.
- **Implemented defense:** `scripts/build_store.py:42-68` removes `key` and `host_permissions`, rewrites extension CSP to `connect-src 'self'`, requires declared icons and existing files, copies only manifest + 6 JS/HTML/JSON files + 4 icons; validates `key`/`host_permissions`/`127.0.0.1` are absent, `importScripts("engine.js")` and `rules.json` references survive, and no `.py`/`.db`/`.md`/`__pycache__` files are staged (`build_store.py:70-91`); zips with `manifest.json` at the root and fixed timestamps (`build_store.py:93-115`). Verified `dist/promptforge-extension-2.0.0.zip` (11 entries, manifest at root, no `key`, no `host_permissions`, CSP `connect-src 'self'`, permissions `activeTab/scripting/sidePanel/clipboardWrite`). With no `host_permissions`, `background.js`'s `HAS_LOCAL_HOST` is false, so the localhost fetch is skipped; CSP `connect-src 'self'` also blocks it. `engine.js` loads `rules.json` via `chrome.runtime.getURL` (a packaged extension-resource fetch, not network). No `chrome.storage`/`localStorage`/cookies used; chat text is processed in memory and nothing is persisted.
- **Verified by:** `tests/test_extension_rules.py:243-256`; zip inspection (read-only via `zipfile`); `PRIVACY.md`.
- **Limit:** The store zip still contains the string constant `LOCAL_API = "http://127.0.0.1:8765/api/next"` and the `HAS_LOCAL_HOST` gate in `background.js` (dead code in the store manifest); it is blocked by both the missing host permission and CSP. The live-browser smoke test is documented as a partial run (2/7 hosts pass, 5 login-blocked, 2026-12-25) in [`store/SMOKE_TEST.md`](store/SMOKE_TEST.md); browser-level behavior was verified by static inspection and Node tests, not a live browser session. Store extension ID is assigned by the store and differs from the dev pinned ID.

### Offline-first behavior

- **Threat:** Silent data exfiltration or unexpected network dependence.
- **Implemented defense:** `nextmsg.py` imports only stdlib (`argparse`, `json`, `re`, `sys`, `pathlib`) plus a lazy local `forge` import (`nextmsg.py:25-29,1786`); no `socket`/`urllib`/`http` client. `forge.py`, `context_parser.py`, `brain.py` are stdlib-only (`sqlite3` for `brain.db`); `human_agent/` imports stdlib + local modules only. Store extension build has no host permissions and `connect-src 'self'`. Dev extension's only network destination is the loopback bridge at `127.0.0.1:8765/api/next` (plus CSP allowance for `localhost:8765`); the Python server binds `127.0.0.1` only.
- **Verified by:** import/source inspection; `tests/test_extension_rules.py:243-256`; `human_agent/*.py` import scan.
- **Limit:** "Offline" means no outbound internet; `website.py` runs a local loopback HTTP server and calls `webbrowser.open` unless `--no-open` (`website.py:538-549`). The dev extension can transmit chat text to that local Python server when it is running; the user's later use of a third-party AI chat is outside the tool.

## 3. Implemented vs. Design Intentions vs. Not Implemented

**Implemented and verified in source (v2.0.0):** pinned dev extension ID and manifest key; `PINNED_EXTENSION_ORIGINS`; GET `Origin`/`Sec-Fetch-Site` guards; dual-factor extension POST header + path allowlist; localhost Host allowlist; JSON-only POST and JSON object requirement; no CORS approval; security response headers; 8 MiB body cap; Content-Length validation; ensemble clamps; masked 500s; `/api/save` root/protected/dotfile/extension/traversal jail; 17-pattern secret scrubbing in nextmsg cards and brain storage/export; Trojan-Source/Unicode stripping with alert counts; 6 hidden-pattern injection detectors and appended guardrail block; DOM hidden-element/Unicode stripping in `content.js`; role-preserving transcript parsing; MV3 sender isolation (`sender.id` + no `sender.tab`); `HAS_LOCAL_HOST` bridge gate; zero-host-permission store manifest; deterministic store build validation; offline stdlib engines; release packaging excludes private paths (`scripts/package.sh`).

**Design intentions / accepted tradeoffs (not bugs):** localhost-only single-user trust model with no authentication and `Origin`-less non-browser clients allowed; regex/heuristic detection (not a classifier) for secrets and injection; deterministic rule engine with no model; `brain.db` local learning only when taught; extension reads the active AI-chat tab only on user action/popup open; generated prompts are advisory text the user copies/sends; no cloud/telemetry/accounts.

**Not implemented / future work (do not assume):** authentication/authorization or rate limiting on the localhost API; secret scrubbing in the builder/compile/save API responses; full Unicode confusable/homoglyph normalization; computed-style/shadow-DOM hidden-text sanitization; blocking (rather than alerting on) prompt injection; live-browser smoke test of the extension; the optional local "Smart Mode" / Ollama analyst and `nextmsg.py`-specific `phrasing_override`/`nextmsg_rule` learning roadmap items (see [`ROADMAP.md`](ROADMAP.md)); OS-level sandboxing, malware protection, or browser-exploit protection; encryption at rest for `brain.db`; verification that the store extension's future CWS-assigned ID matches the dev pin (store build intentionally has no key).

No component claims immunity to prompt injection, malware, browser attacks, or all threats. This document describes specific, code-verified defenses and their limits.

## 4. Local Data Flow

- **`nextmsg.py`:** Reads a transcript file/stdin (CLI) or HTTP JSON body (via `website.py`). In the CLI, `analyze(text)` uses `use_brain=False` by default (`nextmsg.py:1864-1867,2106`) and does not open `brain.db`. It writes no files and makes no network calls. When called with `use_brain=True` (the dev extension's `background.js:53` sends this to `/api/next`, or any API caller setting it), `build_contextual_prompt` calls `forge.compile_prompt(..., use_brain=True)` (`nextmsg.py:1770-1799`), which imports `brain` and reads `brain.db` via `brain.merge_prefs`/`brain.apply`/`brain_meta` (`forge.py:833-902`). So "does not read brain.db" holds for the default CLI path, not for `use_brain=True` callers. `brain.db` is created/opened only when those brain paths run.
- **`forge.py` / `brain.py` / `context_parser.py`:** Local only. Specs are read from `specs/`; `brain.db` is a local SQLite WAL file at repo root (`brain.py:22-23`, overridable via `PROMPTFORGE_BRAIN_DB`). `/api/gen` and `/api/compile` default `use_brain=True` (`website.py:136,291`); `/api/learn`, `/api/brain`, and `/api/brain/action` read/write/reset the brain. Learned entries are scrubbed on write and export (`brain.py:117-129,268-277`). `brain.db`, WAL/SHM files, `fixtures/`, `outputs/`, `prompts/`, `tmp/`, `my.txt` are local state, excluded by `.gitignore` and `scripts/package.sh` (`DIRS_ANY`, `DIRS_ROOT`, `FILES_ANY` at lines 77-82).
- **Local web dashboard (`website.py`):** Listens on `127.0.0.1` (default `8765`), serves `web/`, keeps state in memory/`brain.db`, writes files only through `/api/save` inside the allowed subdirectories/extensions. Request logging is suppressed. `--no-open` avoids launching a browser. No cookies/sessions.
- **Dev extension (source `extension/`):** Active-tab chat text is scraped by `content.js` only for the active tab after popup/sidepanel use and held in memory; no `chrome.storage`/localStorage. With the local dashboard running and dev `host_permissions` present, `background.js` POSTs turns/transcript to `http://127.0.0.1:8765/api/next` with `use_brain: true`; if unavailable/failing, it falls back to the bundled offline `engine.js` + `rules.json`. Results stay in the popup/sidepanel until the user copies/injects; nothing is persisted.
- **Store extension package:** Processes the scraped chat in memory with `engine.js` + `rules.json`; no host permissions, no localhost bridge, no storage APIs, no network. The only `fetch` is `chrome.runtime.getURL("rules.json")` (packaged local resource). The `LOCAL_API` constant remains in `background.js` but is unreachable (`HAS_LOCAL_HOST` false; CSP `connect-src 'self'`). Nothing is stored.
- **`human_agent/` harness:** Runs offline from the repo; reads local modules only and writes its run artifacts under `outputs/human_agent/runs/` (local state, never shipped). Stdlib only, no network.

## 5. Vulnerability Reporting

GitHub **private vulnerability reporting** is enabled for this repository.
Report through the Security tab (**Report a vulnerability**) or directly at:

<https://github.com/sam5260/promptforge/security/advisories/new>

Do not open a public issue containing exploit details or sensitive data. If
the private form is unavailable to you for any reason, open a minimal public
issue that reveals no exploit details and ask the maintainer to provide a
private channel. No email address is listed for security reports.

Include:

- affected PromptForge version (currently `2.0.0`) or commit hash;
- a concise description of the impact and the component/file;
- clear reproduction steps (input, request, or transcript; use sanitized test data);
- relevant logs or evidence with real secrets/credentials/tokens removed;
- proposed mitigation or patch, if available.

Please keep the report non-public until the maintainer has had a reasonable opportunity to investigate and coordinate a fix or disclosure. Reports are welcome for bypasses of the protections described above and for claims in this document that are inaccurate.
