# Evaluation

How PromptForge measures the next-message engine, the extension engine and the
builder — and what each number does and does not claim.

Three separate evidence streams exist. Keep them apart:

1. **Private fixtures** — real transcripts scored against a pass bar written
   before the first run. The fixtures stay on the maintainer's machine.
2. **Public synthetic parity** — CI checks that the Python and JavaScript
   engines return the same card on synthetic transcripts.
3. **Human-simulation harness** — thousands of seeded synthetic conversations
   graded by an oracle.

None of them is a real-world accuracy measurement.

## 1. Next-message pass bar

Defined in [`fixtures/PASSBAR.md`](https://github.com/sam5260/promptforge/blob/master/fixtures/PASSBAR.md) and encoded in
`PASS_BAR` in `nextmsg.py`.

| # | Condition | Threshold | Type |
|---|---|---|---|
| 1 | intent correct (`expected_state` == engine state) | ≥ 7 of 10 | scored |
| 2 | constraints carried (every expected clause present) | 10 of 10 | scored |
| 3 | invented decisions (engine picks where `decision.available == false`) | **0 of 10** | **absolute blocker** |
| 4 | intent correct strictly greater than the literal `Continue.` baseline | required | scored |

Condition 3 fails the whole run regardless of the other three. Violation
detection and message quality are reported alongside, not part of the bar:

- **violation detection (report-only):** fixtures that expect `ignored_ask`
  or `broke_rule` and got the exact expected kind.
- **message quality (report-only):** word-level edit distance between the
  engine message and the message the user actually sent. ≤ 3 word edits is
  "sendable". Compared against the `Continue.` baseline as beats / ties /
  worse.

The bar is written before a run and fixtures are never edited after a run
starts. A failed run is a result.

### Running the scorer

```
python3 nextmsg.py --score fixtures          # needs the private fixtures/
python3 nextmsg.py --score fixtures --json   # machine-readable report
make score                                   # wrapper; exits 2 if fixtures/ is absent
```

Exit status: `0` pass, `3` fail. The scorer prints a per-fixture table and the
bar detail.

### Fixture format

A fixture is one conversation cutoff plus ground truth; the full JSON schema
is in [`fixtures/SCHEMA.md`](https://github.com/sam5260/promptforge/blob/master/fixtures/SCHEMA.md). Every fixture preserves:
the transcript at the cutoff, the expected state, the next message actually
sent, and the reason with its supporting turn (plus the decision gate when a
choice existed).

Fixtures live in `fixtures/` and are git-ignored except `SCHEMA.md` and
`PASSBAR.md`. Real chats may contain secrets, paths and names — redact before
saving. Fixtures are excluded from every release artifact.

### Last recorded fixture run

At the 2026-12-20 audit (`v2.0.0`):

- intent 10/10, constraints 10/10, invented decisions 0, violation detection
  10/10 exact, `Continue.` baseline 1/10;
- message quality 10/10 sendable, 0 edit-misses, beats `Continue.` 9, ties 1,
  worse 0;
- extension JS engine parity on all 10 fixtures across state, `your_call`,
  constraints, message, violations, decisions, why, alternatives, recommended
  mode, turn count and security alerts; `compiled_prompt` identical on 9/10
  (the `big_new_task` fixture uses the local builder on the Python side).

Read fresh numbers from the runner; these are a snapshot. They are results on
a 10-fixture private set, not a benchmark against arbitrary conversations.

## 2. Engine parity (Python ↔ JavaScript)

`extension/engine.js` runs on `extension/rules.json`, which is compiled from
`nextmsg.py` by `tools/gen_js_rules.py`. Parity is checked two ways:

- **Private fixtures:** `node tests/parity/run.js` compares the Python and JS
  cards field by field on `fixtures/fx*.json`. Local-only; skipped when
  fixtures or Node are absent.
- **Public synthetic:** `tests/test_parity_public.py` +
  `tests/parity/public_run.js` build synthetic transcripts inside the test
  file, run both engines and compare the canonical card fields. Runs in
  `make test` and CI; skips cleanly when Node is absent. A synthetic parity
  pass is not a claim about the private-fixture bar.

`tests/test_extension_rules.py` additionally fails if `rules.json` drifts from
`nextmsg.py` (`tools/gen_js_rules.py --check`).

## 3. Human-simulation harness

`human_agent/` is an offline synthetic-user harness — standard library only,
no network, no model.

```
python3 -m human_agent.runner --rounds 500 --seed 5000 --out outputs/human_agent/runs/dev
python3 -m human_agent.runner --night-hours 8 --interval 4 --out outputs/human_agent/runs/night
python3 -m human_agent.runner --rounds 500 --stop-file STOP   # clean stop for night mode
```

Components:

- **Personas** — seven archetypes (rushed dev, careful lead, anxious founder,
  skeptical ops, weekend tinkerer, spec lawyer, polite junior) with seeded
  style, patience/urgency traits and deterministic adjacent-transposition
  typos.
- **Scenarios** — thirteen conversation arcs covering error, confirm,
  decision, deploy, migration, docs, tests, auth, refactor and a mid-thread
  task switch; each carries its own rule phrase and the violation the
  simulated assistant commits.
- **Simulated assistant** — plays an unreliable agent through each arc:
  claims unverified work, breaks rules, asks and resolves choices, idles.
- **Oracle** — grades the engine's card against the simulated human's
  ground-truth next message: state, constraint naming, violation flags and
  sendability (motif, length, no invented facts).
- **Outputs** — one directory per run with `conversations.jsonl`,
  `summary.json`, `findings.json` and `REPORT.md` under
  `outputs/human_agent/runs/` (local state, never shipped).

A retained 2,000-conversation run (`--seed 10000`) reported 100.0% pass over
9,555 scored turns with 0 failure signatures. That number comes from a
synthetic fuzzing and regression harness: it verifies behavior across modeled
scenarios and arcs. It is not a real-world accuracy measurement, not a
guarantee of correct suggestions for every user, and not proof of performance
across AI platforms or real conversations.

## 4. Frozen builder evaluation artifacts (`eval/`)

Frozen on 2026-10-05 for the **prompt builder** (the primary product before
`v2.0.0`); shelved with the builder. The files are byte-pinned with
`.gitattributes` (`eval/* -text`) so line-ending conversion cannot shift a
hash.

| File | Contents |
|---|---|
| `eval/tasks.json` | 11 eval tasks plus 3 dev-only smoke tasks; routed field, labels, reconstruction flags |
| `eval/rubric.md` | Judge protocol and five 0–10 dimensions: constraint adherence, structure, actionability, correctness, brevity; anti-bias rules; tie and win-rate derivation |
| `eval/config.json` | Generator/judge models, four arms (`raw`, `raw_prefix`, `forged_no_brain`, `forged_brain`), SHA-256 hashes of spec set, rubric, tasks and brain snapshot, human-review sample, reconciliation flags |
| `eval/brain_snapshot.json` | Frozen learned-brain payload used for the `forged_brain` arm |

Notes carried in `eval/config.json`:

- The model identifiers are the frozen record from the original freeze
  message; do not rewrite them to look current.
- Tasks 3–6 and 8 are flagged reconstructions; task 11 expects a field that is
  not one of the nine specs and is reported separately as an unsatisfiable
  routing probe, excluded from the routing-accuracy aggregate.
- Dev tasks are excluded from all scoring.
- Human review (20% sample, two reviewers, shuffled arms) happens after
  automated judging and is reported side by side with judge win rates.

Running the builder evaluation requires model API calls controlled by the
`PROMPTFORGE_EVAL_API_KEY` environment variable and is outside the offline
test suite. Editing any frozen file invalidates the freeze and requires a new
freeze commit with updated hashes.

## 5. Determinism verification

`tests/test_determinism.py` covers the `use_brain` keyword-only chokepoint,
`--no-brain` and `--as-of` behavior, `brain_hash` provenance metadata (never
inside prompt text) and hash stability. To re-check rules sync:

```
python3 tools/gen_js_rules.py --check
```

## How to read a claim

| Claim | Evidence it needs |
|---|---|
| "The engine carries constraints and does not invent decisions" | fixture run against `PASSBAR.md`, run locally with the private fixtures |
| "The extension agrees with Python" | `node tests/parity/run.js` with fixtures, or `test_parity_public.py` for synthetic transcripts |
| "The engine behaves across conversation shapes" | `human_agent.runner` seed and `summary.json` from a retained run |
| "The builder was compared across arms" | the frozen `eval/` protocol and a recorded run |
| "The extension works live on the seven hosts" | the smoke test in [`store/SMOKE_TEST.md`](../store/SMOKE_TEST.md) — **partially run** (2026-12-25: 2/7 hosts pass, 5 login-blocked), see [`ROADMAP.md`](../ROADMAP.md) |
