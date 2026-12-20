# PromptForge — TODO (2026-12-19)

## Phase 0 — spawn 4 lanes (parallel, disjoint file ownership)
- [ ] A ENGINE — "Counterfactual Rendering": message sendability 1/10 -> 5+/10.
      Owns nextmsg.py, tests/test_nextmsg.py (lane copy).
- [ ] B PARITY — "Cross-Runtime Symbiosis": rules.json single source of truth,
      engine.js shared, node parity gate. Owns extension/*, tools/gen_js_rules.py,
      tests/test_extension_rules.py, tests/parity/*.
- [ ] C RED TEAM — "Adversarial Eye": adversarial suite + BUGS.md. Owns
      tests/test_adversarial.py only; source read-only.
- [ ] D RELEASE — "Release Alchemy": package.sh, Makefile, run.sh, README,
      packaging tests. Owns those files.

## Phase 1 — merge
- [ ] Merge A/B/C/D lane files into ~/projects/promptforge (disjoint).
- [ ] Regenerate extension/rules.json from merged nextmsg.py; rerun node parity.

## Phase 2 — verification
- [ ] Full unittest suite green.
- [ ] nextmsg.py --score fixtures => PASS (intent 10/10, constraints 10/10, invented 0).
- [ ] node tests/parity/run.js => pass.
- [ ] bash scripts/package.sh => clean zip, sha256.

## Phase 3 — break round
- [ ] Triage BUGS.md from lane C; reproduce each.
- [ ] Own attacks: server host/origin/traversal/body caps, parser edges,
      redaction bypass, IPI evasion, extension message gate, huge-input timing.

## Phase 4 — fix
- [ ] Fix each confirmed bug with a named root cause + regression test.
- [ ] Re-run full suite + score bar after each fix.

## Phase 5 — enhance one level
- [ ] Offline smart-mode scaffold: --analyst emits a ready-to-paste analyst
      prompt when the rule engine is out of depth. No network, no invented
      decisions, deterministic. Surface in CLI/JSON (and web card if cheap).

## Phase 6 — close
- [ ] Final package: clean zip, sha256, file count.
- [ ] Notes + findings updated. Report.
