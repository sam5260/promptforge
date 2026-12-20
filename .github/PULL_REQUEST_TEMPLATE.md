## What changed

<!-- Two or three lines: the problem and the change. -->

## Why

<!-- The failing case or the gap this closes. Link the issue if there is one. -->

## Verification

<!-- Exact commands run and their results. -->

```
make test
python3 forge.py lint
python3 tools/gen_js_rules.py --check
python3 scripts/check_docs.py
```

## Checklist

- [ ] One logical change; no unrelated reformatting or generated junk.
- [ ] A test covers the change (regression test for a bug fix; skip for docs-only).
- [ ] `extension/rules.json` regenerated if `nextmsg.py` signals changed.
- [ ] `CHANGELOG.md` `[Unreleased]` updated for user-visible changes.
- [ ] No secrets, real chat transcripts, `fixtures/`, `brain.db`, or local paths.
- [ ] Docs updated if behavior or commands changed.
