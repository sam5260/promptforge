# Development guide

How to work on PromptForge: run the checks, change the right module, keep the
engine and the extension in step, and cut a release artifact.

## Environment

- Python 3.10+ with the standard library only. The project deliberately has
  no install step and no dependency manifest.
- Optional: Node.js for the extension parity tests
  (`tests/test_parity_public.py`, `tests/parity/run.js`).
- Optional: Pillow for `scripts/make_icons.py`,
  `scripts/preview_popup.py`, `scripts/preview_web.py`,
  `scripts/make_store_shots.py` and `scripts/make_social_preview.py`.
- Optional: `make` on Linux/macOS/Termux. On Windows run the underlying
  commands directly (`py -3 -m unittest discover -s tests`).

## Checks to run before every commit

```
make test                            # full unittest suite
python3 forge.py lint                # validate specs/*.json
python3 tools/gen_js_rules.py --check  # extension/rules.json in sync with nextmsg.py
python3 scripts/check_docs.py        # required docs exist; relative links resolve
```

All four run in CI. `make test` is the source of truth for the test count.

## Repository layout

| Path | What lives there |
|---|---|
| `nextmsg.py` | Next-message engine and scorer (single reference implementation) |
| `forge.py`, `context_parser.py`, `brain.py` | Prompt builder, chat parser, local SQLite brain |
| `website.py`, `web/` | Loopback web UI and JSON API |
| `specs/` | Nine field specs plus universal fallback behavior in `forge.py` |
| `extension/` | MV3 source; `rules.json` is generated, never edited by hand |
| `tools/gen_js_rules.py` | Single source of truth compiler for `rules.json` |
| `human_agent/` | Synthetic-user evaluation harness |
| `eval/` | Frozen evaluation artifacts — see `eval/config.json` hashes |
| `fixtures/` | Fixture format (`SCHEMA.md`, `PASSBAR.md` tracked); real fixtures are git-ignored |
| `tests/` | Suite, parity harnesses, packaging gates, docs check |
| `scripts/` | Packaging, store build, icons, previews, docs check, social preview |
| `docs/`, `docs/audits/` | Guides and archived audit snapshots |
| `store/` | Store smoke checklist, icons, screenshots |

## Test suite map

| Module | Covers |
|---|---|
| `tests/test_nextmsg.py` | Parser, classification, constraints, decision gates, violations, message synthesis, scorer, CLI; fixture blocks skip when `fixtures/` is absent |
| `tests/test_adversarial.py` | 67 security regression tests in eight categories (redaction, injection detection, constraints, decisions, parser edges, brain hardening, slot injection, web boundary); each guards an entry in [`audits/BUGS.md`](audits/BUGS.md) |
| `tests/test_brain.py` | Learning store, deterministic weights, apply layer, export; uses a temporary `PROMPTFORGE_BRAIN_DB` |
| `tests/test_context_parser.py` | Chat-to-slots parser and edge inputs |
| `tests/test_determinism.py` | `use_brain` chokepoint, `brain_hash` provenance, `as_of` pinning |
| `tests/test_extension_rules.py` | `rules.json` drift, manifest permissions, no remote egress or dynamic code, store package validation, private-fixture parity (skipped without `fixtures/` or Node) |
| `tests/test_forge.py` | Builder commands: gen, check, fix, compare, merge, ensemble, parse, lint, brain |
| `tests/test_website.py` | API routes and localhost security guards |
| `tests/test_packaging.py` | Stage and zip cleanliness; runs inside the release gate |
| `tests/test_parity_public.py` | Synthetic Python-vs-JavaScript parity in CI (no fixtures; skips without Node) |
| `tests/test_docs.py` | Required documentation exists, relative links resolve, source/store packaging contract holds |

Fixture-dependent blocks skip with `fixtures/` absent; that is expected in a
clean clone and in CI.

## Changing the engine

`analyze()` in `nextmsg.py` is the only entry point for a card. The pipeline
order is fixed: sanitize/scrub → parse/normalize turns → security alerts →
constraints → decision → state → violations → message → compiled prompt →
why/alternatives → final scrub. See [`ARCHITECTURE.md`](ARCHITECTURE.md).

Rules for changes:

- Keep every output a plain JSON type (extension-safe).
- Keep the card deterministic. No wall-clock time, no randomness, no set
  iteration order leaking into text. The `as_of` date is the only clock.
- Never weaken a test to pass one. A behavior change gets a new test; a bug
  gets a regression test named after what it prevents.
- Do not let `nextmsg.py` import a network module or a third-party package.
- New secrets, injection patterns or role words belong in `nextmsg.py` only.

## Keeping the extension in sync

`extension/rules.json` is generated from `nextmsg.py` by
`tools/gen_js_rules.py`. After any change to patterns, role maps, state
priority, rule word lists, why reasons or alternatives:

```
python3 tools/gen_js_rules.py          # rewrite extension/rules.json
python3 tools/gen_js_rules.py --check  # confirm byte-exact sync
make test                              # drift + parity tests
```

The generator fails loudly if a symbol it extracts disappears. `.gitattributes`
pins `extension/rules.json` to LF so the bytes stay stable across platforms,
and the script writes byte-exact output on Windows as well.

`extension/engine.js` must not hardcode signal regexes; it reads them from
`rules.json`. `tests/test_extension_rules.py` enforces the drift gate, the
manifest permission set, the absence of remote egress/dynamic code, and the
store package contract.

With the private fixtures present, the full parity check is:

```
node tests/parity/run.js
```

## Changing the builder or the brain

- Specs live in `specs/*.json`; run `python3 forge.py lint` after edits.
- `brain.db` is local state. Tests isolate it via `PROMPTFORGE_BRAIN_DB`.
- Builder output scoring is structural (checklist coverage), not a model
  opinion. Do not describe it as quality assessment.
- `use_brain` is keyword-only and has no default in the builder chokepoint;
  determinism tests enforce this.

## Regenerating assets

These scripts need Pillow:

```
python3 scripts/make_icons.py        # extension/icons/* and store/assets/store_icon_128.png
python3 scripts/preview_popup.py     # HTML previews from live analysis
python3 scripts/make_store_shots.py  # store/screenshots/*.png (1280×800)
python3 scripts/make_social_preview.py  # .github/social-preview.png (1280×640)
```

(`make icons` and `make store-shots` wrap the first three.) Commit the
regenerated PNGs; the source scripts are the record.

## Packaging and release

Source release (77+ files, deterministic zip):

```
bash scripts/package.sh                # version read from extension/manifest.json
bash scripts/package.sh --version 2.0.1
```

The script stages a clean tree, runs the full suite from the stage, builds
`dist/promptforge-<version>.zip`, and runs `tests/test_packaging.py` against
the built zip as a gate. A failure deletes the zip.

Chrome Web Store package (extension only, 11 files):

```
python3 scripts/build_store.py         # → dist/promptforge-extension-2.0.0.zip
```

The store builder removes the dev `key` pin and `host_permissions`, rewrites
the CSP to `connect-src 'self'`, validates every referenced file, and requires
`manifest.json` at the zip root. Never add docs, Python or databases to that
package.

Version strings live in `extension/manifest.json` (read by `package.sh`),
`scripts/build_store.py` (`STAGE`, `ZIP_PATH`) and the store listing copy.
Bump them together in the release commit.

## CI

`.github/workflows/ci.yml` runs on pushes to `master` and on pull requests:

- **test** matrix — Ubuntu Python 3.10, Ubuntu Python 3.12, Windows Python
  3.12: docs link check, unit tests (`make test` / `unittest discover`), spec
  lint.
- **package** job — Linux Python 3.12: `scripts/package.sh` (stage tests +
  zip gate) and `scripts/build_store.py`, followed by assertions that the
  source zip carries the docs and the store zip carries none.

Actions are pinned to full commit SHAs with the release tag in a comment.
Dependabot checks `github-actions` weekly. The workflow has read-only
permissions and no release or deploy steps. `master` is protected: force
pushes and deletions are blocked, and the four CI checks are required before
a pull request can merge (admin bypass is enabled for the solo maintainer).

## Adding a feature

1. State the behavior and its failure mode.
2. Write the failing test (engine, extension, or docs/packaging contract).
3. Implement in the smallest module that owns the behavior.
4. Regenerate `extension/rules.json` if engine signals changed.
5. Run the four checks above.
6. Update `CHANGELOG.md`, and move the item in `ROADMAP.md` only when the
   code and test exist.

Security-sensitive changes: read [`SECURITY.md`](../SECURITY.md) first, add a
regression test, and report vulnerabilities privately rather than in a public
issue (see [`CONTRIBUTING.md`](../CONTRIBUTING.md)).
