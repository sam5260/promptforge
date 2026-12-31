# User guide

How to run PromptForge's three surfaces — the next-message CLI, the local web
app, and the Chrome/Edge extension — plus the prompt builder and the
evaluation harness. Everything runs offline with Python 3.10 or newer and no
third-party packages.

## Requirements

- Python 3.10+ on `PATH` (`python3` on Linux/macOS/Termux, `py -3` on Windows).
- Optional: Node.js, only for the extension parity tests and the private
  fixture parity harness.
- Optional: Pillow, only if you regenerate icons, screenshots or the social
  preview image.

No installation step, no virtual environment, no network access.

## Get the code

```
git clone https://github.com/sam5260/promptforge.git
cd promptforge
```

## 1. Next-message engine (primary)

Paste a transcript and get the next message to send, the state the engine
detected, the constraints carried forward, and why.

```
python3 nextmsg.py chat.txt              # text card for a transcript file
python3 nextmsg.py - < chat.txt          # read the transcript from stdin
python3 nextmsg.py chat.txt --json       # machine-readable card
python3 nextmsg.py --score <dir>         # score a fixtures directory
```

A transcript is plain text with `user:` and `assistant:` markers (bracketed
markers, JSONL lines and Markdown headings are also accepted). Fenced code is
ignored when locating markers, and text without markers is treated as one
user turn.

### Example

Given this four-turn transcript (a synthetic sample, saved as a temp file):

```
user: I'm building a small FastAPI CSV upload service. Use the Python standard library only - no pandas, no Flask, no extra packages. Keep the existing endpoint names /upload and /health exactly as they are.

assistant: I added the /upload endpoint with csv from the standard library and left /health untouched. The handler reads the uploaded file and inserts each row into a local SQLite table.

user: Uploading a CSV saved with a UTF-8 BOM fails. The first header key arrives as '\ufeffid' instead of 'id', so every row lookup misses. I have not pasted the traceback yet.

assistant: That mismatch is consistent with the BOM being read as part of the first header name. I have not changed the handler because the exact traceback is still missing - please paste it before I apply a fix.
```

`python3 nextmsg.py transcript.txt` prints:

```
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

Quotes in `WHY` are cut at 80 characters.

### Card fields (`--json`)

| Field | Meaning |
|---|---|
| `state` | `big_new_task`, `unresolved_error`, `unverified_work`, `open_question`, `stated_next_step`, or `continue` |
| `message` | The short message to send next |
| `your_call` | `true` when a decision is open and the user has not resolved it; the engine never picks |
| `compiled_prompt` | Full copy-ready prompt combining the builder and the live conversation state |
| `recommended_mode` | `message` or `compiled_prompt` |
| `prompt_meta` | Spec id, field name and structural score of the compiled prompt |
| `violations` | `ignored_ask` / `broke_rule` findings with the turns involved |
| `security_alerts` | Prompt-injection or Unicode-smuggling indicators found in the transcript |
| `decisions` | The tracked decision gate: `available`, `options`, `resolved_by_turn`, `choice` |
| `constraints_carried` | Standing rules with the turn that set each one |
| `why` | One entry per claim, each citing a turn and a quote |
| `alternatives` | Up to two alternatives plus `Continue.` |
| `turn_count` | Parsed turns |
| `schema` | Card schema version (`1`) |

### The invariant

**Infer action. Never invent decisions.** When a choice is on the table and no
user turn has resolved it, `your_call` is `true` and the message does not pick
an option. The pass bar and fixture format are documented in
[`EVALUATION.md`](EVALUATION.md).

## 2. Local web app

```
bash run.sh                    # http://127.0.0.1:8765/ (opens a browser)
bash run.sh --no-open          # server only
python3 website.py --port 9000
```

- `/` — the prompt builder UI.
- `/next` — one paste box, one card with the quick next message and the full
  compiled prompt.

On Windows, double-click `Open Website.bat` or run `py -3 website.py`. The
server binds `127.0.0.1` only, opens no port to the network, and has no
authentication — it is a single-user local tool. Do not expose it through a
proxy.

## 3. Chrome / Edge extension

The extension reads the chat in your active browser tab, runs the same
analysis offline, and can insert the next prompt into the chat input without
sending it.

### Supported chat sites

chatgpt.com and chat.openai.com, claude.ai, gemini.google.com,
chat.deepseek.com, perplexity.ai, grok.com and x.com/i/grok,
copilot.microsoft.com.

### Load the development build (unpacked)

1. Start the optional local bridge if you want the full compiled prompt:
   `bash run.sh --no-open` (or just open the extension without it — it falls
   back to the bundled offline engine).
2. Open `chrome://extensions` (or `edge://extensions`), enable **Developer
   mode**, choose **Load unpacked**, and select the `extension/` folder.
3. Open a supported chat and click the extension icon. The top of the popup
   says in plain words what happened, shows the lines it is based on, and says
   what to do. **Message to send** has a **Short** and a **Detailed** version.
   When the AI asks you to choose, the popup offers the answers and leaves the
   choice to you. **How this was worked out** holds the technical details.
4. **Insert into chat** writes the text into the composer without sending it.
   **Copy** copies the text. **Side panel** opens the same UI beside the chat.
   On an unsupported page, open **Paste a chat instead** and press
   **Analyze pasted chat**.

The development manifest pins an extension ID (`key`), allows the loopback
bridge on `127.0.0.1:8765` / `localhost:8765`, and is not the package you
publish.

### Build the store package

```
python3 scripts/build_store.py
# → dist/promptforge-extension-2.0.0.zip (11 files, manifest.json at the root)
```

The store package strips the dev key pin, drops `host_permissions`, rewrites
the CSP to `connect-src 'self'`, and ships only the extension runtime and
icons. It makes no network requests. The listing copy is in
[`STORE_LISTING.md`](../STORE_LISTING.md), the privacy policy in
[`PRIVACY.md`](../PRIVACY.md), and the live-browser checklist in
[`store/SMOKE_TEST.md`](../store/SMOKE_TEST.md). The extension has not yet
been submitted to the Chrome Web Store; see [`ROADMAP.md`](../ROADMAP.md).

## 4. Prompt builder (secondary)

When the next step is a large new task, PromptForge can build and score a
field-structured prompt. Nine field specs ship in `specs/` (`aiml.llm`,
`aiml.model`, `cyber.api`, `cyber.binary`, `cyber.cloud`, `cyber.malware`,
`cyber.network`, `cyber.osint`, `cyber.web`), plus a universal fallback.

```
python3 forge.py list                        # list field specs
python3 forge.py show cyber.web              # slots and methodology
python3 forge.py gen cyber.web -s target=https://app.example -s scope="staging web app, no DoS" -s auth="JWT bearer"
python3 forge.py compile chat.txt            # chat text → finished prompt
python3 forge.py parse chat.txt              # chat text → detected field + slots
python3 forge.py check cyber.web prompt.txt  # score against the checklist
python3 forge.py fix cyber.web prompt.txt    # graft missing structure, keep wording
python3 forge.py compare cyber.web a.txt b.txt
python3 forge.py merge cyber.web a.txt b.txt
python3 forge.py ensemble cyber.web prompt.txt --attempts 8 --seed 7
python3 forge.py lint                        # validate specs
```

Builder flags of note: `--no-brain` (never read the local learning store),
`--as-of YYYY-MM-DD` (pin recency decay to a day), `--strict` on `gen`
(fail on empty or placeholder slots), `--format json` on most commands.
Pass slot values with `-s KEY=VALUE` (repeat `-s` per slot).

`forge.py new` scaffolds a spec for the `cyber` or `aiml` families.

## 5. Local brain

The builder can learn from your edits. Nothing is learned until you teach it.

```
python3 forge.py learn generated.txt corrected.txt   # record an edit pair
python3 forge.py brain show                          # list learned patterns
python3 forge.py brain forget 3                      # forget one pattern
python3 forge.py brain export -o brain-export.json   # export learned patterns
python3 forge.py brain reset --yes                   # clear the store
```

Patterns live in `brain.db` (SQLite, WAL) in the repository root, or at
`$PROMPTFORGE_BRAIN_DB`. Weights are `count × recency decay` with a 30-day
half-life; at effective weight ≥ 3.0 a rule starts applying itself. Learned
records are scrubbed of secrets and invisible characters before storage.
`brain.db` is local state and never ships in any release artifact.

**Current scope:** the brain serves the builder. `nextmsg.py` defaults to
`use_brain=False` and its CLI never reads `brain.db`; an API caller may set
`use_brain: true` on `/api/next`, which is forwarded to the builder. See
[`ROADMAP.md`](../ROADMAP.md) for the planned connection.

## 6. Human-simulation harness

An offline synthetic-user harness for evaluating the engine over many
conversations. Results are written under `outputs/human_agent/runs/` (local
state, never shipped).

```
python3 -m human_agent.runner --rounds 500 --seed 5000 --out outputs/human_agent/runs/dev
python3 -m human_agent.runner --night-hours 8 --interval 4 --out outputs/human_agent/runs/night
```

Use `--stop-file <path>` to stop night mode cleanly. The harness is described
in [`EVALUATION.md`](EVALUATION.md); its numbers are synthetic and are not a
claim of real-world accuracy.

## 7. Tests and checks

```
make test         # full unittest suite (the source of truth for the count)
make score        # score nextmsg.py against private fixtures/ (if present)
python3 forge.py lint
python3 tools/gen_js_rules.py --check
python3 scripts/check_docs.py
```

On Windows: `py -3 -m unittest discover -s tests`.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `python3: command not found` | Install Python 3.10+; on Windows use `py -3`. |
| `Address already in use` | Another server holds the port: `python3 website.py --port 9000`. |
| `make score` exits 2 | `fixtures/` is private and absent in a clean clone. Point the scorer at your own directory: `python3 nextmsg.py --score <dir>`. |
| Tests report several skips | The fixture-dependent tests skip when `fixtures/` is absent, and the stage/zip drift check runs only inside the release gate. |
| Extension says no chat found | Check the tab is one of the supported sites, reload it after installing the extension, or use **Analyze Paste**. |
| `./run.sh: Permission denied` | `chmod +x run.sh`, or run `bash run.sh`. |
| Extension analysis differs from the CLI | Run `python3 tools/gen_js_rules.py` and rebuild; the JS rules file must be regenerated from `nextmsg.py`. |

## Data and privacy

PromptForge collects nothing. The CLI and web app store only what you place
in the repository (`brain.db` when you teach it, saved files, outputs). The
store extension processes chat text in memory and makes no network requests.
See [`PRIVACY.md`](../PRIVACY.md) and [`SECURITY.md`](../SECURITY.md).
