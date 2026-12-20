# Contributing to PromptForge

Thanks for considering a contribution. PromptForge is an offline,
standard-library tool; the best contributions are small, tested and honest
about limits.

## Ways to contribute

- **Bug reports** — use the bug report issue form. Include the component,
  exact commands or transcript, expected vs. actual, and redact secrets and
  personal data.
- **Feature requests** — use the feature request form. Explain the problem
  first; proposed solutions are welcome but optional.
- **Documentation** — fixes to guides, exact commands, broken links, or
  unclear wording are as valuable as code.
- **Code and tests** — see the workflow below.

Please search existing issues before opening a new one. For a large change
(new engine signal layer, new surface, dependency, schema change), open an
issue first so scope can be agreed before you invest time.

## Ground rules

- Be direct and respectful. Critique code and behavior, never people.
- No fabricated results. A failed run or a tool that did not work is
  reported as such.
- Keep the project offline and stdlib-only. No network imports, no
  third-party Python packages, no telemetry, no accounts.
- Never include real secrets, private chats, `fixtures/` contents,
  `brain.db`, or local absolute paths in issues, commits or pull requests.
- Security vulnerabilities go through GitHub's private vulnerability
  reporting, not public issues — see [Security](#security) below.

A formal Code of Conduct is pending a confirmed enforcement contact; see
[`ROADMAP.md`](ROADMAP.md). Until it exists, this repository's expectations
are the ground rules above and reports go to the maintainer privately through
GitHub ([@sam5260](https://github.com/sam5260)).

## Development setup

Requirements: Python 3.10+ (standard library only). Optional: Node.js for
the extension parity tests, and Pillow for icon/screenshot/social-preview
scripts.

```
git clone https://github.com/sam5260/promptforge.git
cd promptforge
make test
python3 forge.py lint
python3 tools/gen_js_rules.py --check
python3 scripts/check_docs.py
```

On Windows run `py -3 -m unittest discover -s tests` in place of
`make test`. The detailed layout and test map are in
[`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md).

## Making a change

1. Branch from `master`.
2. Write the test that proves the behavior first. Bug fixes get a regression
   test; behavior changes get a test that fails before the change.
3. Keep the change focused. One logical change per commit.
4. Run the four checks above. All four run in CI.
5. If engine signals changed, regenerate the extension rules
   (`python3 tools/gen_js_rules.py`) and commit `extension/rules.json`
   together with `nextmsg.py`.
6. Update docs and `CHANGELOG.md` under `[Unreleased]` when the change is
   user-visible. Move `ROADMAP.md` items only when the code and test exist.

### Standards

- Python 3.10+, standard library only; no new dependencies without explicit
  agreement.
- Keep public functions returning plain JSON types (the extension consumes
  the same card).
- Determinism is a requirement: no wall-clock time, no unseeded randomness,
  no output that depends on set/dict iteration order. `as_of` is the only
  clock.
- Do not weaken, skip or delete an existing assertion to get green. If a
  test is wrong, change it in its own commit with the reason.
- Comments explain the non-obvious. Line lengths follow the surrounding
  file; there is no auto-formatter.
- Commit messages use a short prefix such as `engine:`, `extension:`,
  `website:`, `docs:`, `ci:`, `release:` and a present-tense summary. The
  body states what changed and why.

### Tests

- Everything runs under `python3 -m unittest discover -s tests`; `make test`
  is the source of truth for the count.
- Tests that need private fixtures skip when `fixtures/` is absent. Do not
  add anything that requires network access or a model.
- Extension changes: keep `tests/test_extension_rules.py` green, including the
  manifest permission set and the no-remote-egress checks.
- Packaging changes: `bash scripts/package.sh` must pass end to end;
  `scripts/package.sh` and `tests/test_packaging.py` share the same exclusion
  contract and required-file list — update both.

### Documentation

- Docs are Markdown under `docs/` and at the repository root. Relative links
  are checked by `python3 scripts/check_docs.py`, which also runs in CI.
- State exact commands and numbers. Do not describe behavior that is only
  planned; planned work belongs in `ROADMAP.md`.
- Claims about evaluation must say what kind of evidence they come from (see
  [`docs/EVALUATION.md`](docs/EVALUATION.md)).

## Pull requests

Use the pull request template. A reviewable PR:

- states the problem and the change in two or three lines;
- lists the exact commands run and their results;
- touches one concern, not five;
- adds or updates tests and docs;
- leaves no private data, generated junk, or unrelated reformatting.

Maintainers merge after CI is green and the change is reviewed. Release
tags and release assets are cut by the maintainer only; see
[`ROADMAP.md`](ROADMAP.md) for release gates.

## Security

Do **not** open a public issue for a vulnerability. Use GitHub's private
vulnerability reporting:
<https://github.com/sam5260/promptforge/security/advisories/new>

Include the affected version or commit, the component, reproduction steps
with sanitized data, and any proposed fix. Details and the security
architecture are in [`SECURITY.md`](SECURITY.md).

## License

By contributing, you agree that your contributions are licensed under the
[MIT License](LICENSE). No separate contributor agreement is required.
