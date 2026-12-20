#!/usr/bin/env node
// tests/parity/run.js - extension JS offline engine vs Python analyze() parity.
//
// Loads extension/engine.js and extension/rules.json through a small chrome
// shim (chrome.runtime.getURL returning a data: URL, exercising the same
// fetch path as the MV3 service worker), runs fixtures/fx*.json through both
// engines and compares the deterministic card fields.
//
// Exits 0 only when every fixture matches on state, your_call, constraint
// count/list, message, violations, decision, why, alternatives, mode, turn
// count and security alerts.

"use strict";

const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const ROOT = path.resolve(__dirname, "..", "..");
const ENGINE_PATH = path.join(ROOT, "extension", "engine.js");
const RULES_PATH = path.join(ROOT, "extension", "rules.json");
const FIXTURES_DIR = path.join(ROOT, "fixtures");

function canon(value) {
  if (Array.isArray(value)) return "[" + value.map(canon).join(",") + "]";
  if (value && typeof value === "object") {
    return "{" + Object.keys(value).sort()
      .map(k => JSON.stringify(k) + ":" + canon(value[k])).join(",") + "}";
  }
  return JSON.stringify(value === undefined ? null : value);
}

function eq(a, b) { return canon(a) === canon(b); }

function brief(value) {
  const s = canon(value);
  return s.length > 140 ? s.slice(0, 137) + "..." : s;
}

function loadFixtures() {
  return fs.readdirSync(FIXTURES_DIR)
    .filter(name => /^fx.*\.json$/.test(name))
    .sort()
    .map(name => {
      const fx = JSON.parse(fs.readFileSync(path.join(FIXTURES_DIR, name), "utf8"));
      return { id: fx.id || name, name, transcript: fx.transcript || "", expected_state: fx.expected_state };
    });
}

function pythonCards() {
  const python = process.env.PYTHON || "python3";
  const code = [
    "import json, sys, pathlib",
    "root = pathlib.Path(sys.argv[1])",
    "sys.path.insert(0, str(root))",
    "import nextmsg",
    "out = []",
    "for p in sorted((root / 'fixtures').glob('fx*.json')):",
    "    fx = json.loads(p.read_text(encoding='utf-8'))",
    "    card = nextmsg.analyze(fx['transcript'])",
    "    out.append({'id': fx.get('id', p.name), 'card': card})",
    "json.dump(out, sys.stdout, ensure_ascii=False)"
  ].join("\n");
  const raw = execFileSync(python, ["-c", code, ROOT], {
    encoding: "utf8",
    maxBuffer: 32 * 1024 * 1024
  });
  const map = new Map();
  for (const row of JSON.parse(raw)) map.set(row.id, row.card);
  return map;
}

async function jsCards(fixtures) {
  const rulesText = fs.readFileSync(RULES_PATH, "utf8");
  globalThis.chrome = {
    runtime: {
      id: "promptforge-parity-harness",
      getURL(resource) {
        if (resource !== "rules.json") {
          throw new Error("parity shim: unexpected packaged resource " + resource);
        }
        return "data:application/json;base64," +
          Buffer.from(rulesText, "utf8").toString("base64");
      }
    }
  };
  const engine = require(ENGINE_PATH);
  await engine.load();
  const expectedHash = JSON.parse(rulesText).rules_hash;
  if (engine.rulesHash !== expectedHash) {
    throw new Error("rules_hash mismatch: engine=" + engine.rulesHash +
      " file=" + expectedHash);
  }
  const map = new Map();
  for (const fx of fixtures) {
    map.set(fx.id, engine.analyze(null, fx.transcript));
  }
  return { map, rulesHash: engine.rulesHash };
}

const CHECKS = [
  "state", "your_call", "message", "violations", "decisions", "why",
  "alternatives", "recommended_mode", "turn_count", "security_alerts"
];

function pad(s, n) { return String(s).padEnd(n).slice(0, n); }

async function main() {
  const fixtures = loadFixtures();
  if (!fixtures.length) {
    console.error("[parity] FAIL: no fx*.json fixtures found in " + FIXTURES_DIR);
    return 1;
  }
  const py = pythonCards();
  const { map: js, rulesHash } = await jsCards(fixtures);

  console.log("PromptForge extension parity — JS engine vs Python nextmsg.analyze()");
  console.log("rules_hash: " + rulesHash);
  console.log(
    pad("id", 6) + pad("expected", 20) + pad("python", 20) + pad("js", 20) +
    pad("call", 8) + pad("cons", 7) + pad("msg", 5) + pad("viol", 6) +
    pad("why", 5) + "result");

  let passed = 0;
  let compiledSame = 0;
  for (const fx of fixtures) {
    const a = py.get(fx.id);
    const b = js.get(fx.id);
    if (!a || !b) {
      console.log(pad(fx.id, 6) + "MISSING card py=" + Boolean(a) + " js=" + Boolean(b));
      continue;
    }
    const stateOk = a.state === b.state;
    const callOk = a.your_call === b.your_call;
    const consOk = a.constraints_carried.length === b.constraints_carried.length &&
      eq(a.constraints_carried, b.constraints_carried);
    const mismatches = [];
    for (const key of CHECKS) {
      if (!eq(a[key], b[key])) mismatches.push(key);
    }
    if (!consOk) mismatches.push("constraints_carried");
    const ok = mismatches.length === 0;
    if (ok) passed++;
    if (eq(a.compiled_prompt, b.compiled_prompt)) compiledSame++;

    console.log(
      pad(fx.id, 6) +
      pad(fx.expected_state || "?", 20) +
      pad(a.state, 20) +
      pad(b.state, 20) +
      pad((a.your_call ? "yes" : "no") + "/" + (b.your_call ? "yes" : "no"), 8) +
      pad(a.constraints_carried.length + "/" + b.constraints_carried.length, 7) +
      pad(eq(a.message, b.message) ? "ok" : "DIFF", 5) +
      pad(eq(a.violations, b.violations) ? "ok" : "DIFF", 6) +
      pad(eq(a.why, b.why) ? "ok" : "DIFF", 5) +
      (ok ? "PASS" : "FAIL"));

    if (!ok) {
      for (const key of mismatches) {
        console.log("  [" + fx.id + "] " + key + " mismatch");
        console.log("    python: " + brief(a[key]));
        console.log("    js:     " + brief(b[key]));
      }
    }
  }

  console.log("-".repeat(94));
  console.log("PARITY: " + passed + "/" + fixtures.length +
    "  (required: state, your_call, constraints, " + CHECKS.join(", ") + ")");
  console.log("compiled_prompt identical: " + compiledSame + "/" + fixtures.length +
    " (big_new_task uses forge locally; JS synthesizes offline sections)");
  console.log("RESULT: " + (passed === fixtures.length ? "PASS" : "FAIL"));
  return passed === fixtures.length ? 0 : 1;
}

main().then(code => process.exit(code)).catch(err => {
  console.error("[parity] FAIL:", err && err.stack ? err.stack : String(err));
  process.exit(1);
});
