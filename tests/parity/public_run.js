#!/usr/bin/env node
// tests/parity/public_run.js - public synthetic parity harness.
//
// Companion to tests/parity/run.js (which needs the private fixtures/ dir).
// This harness never touches fixtures/: it reads transcripts from stdin,
// loads extension/engine.js through the same chrome shim the MV3 service
// worker uses, and writes the resulting cards to stdout as JSON.
//
// stdin:  {"transcripts": [{"id": "case", "transcript": "..."}]}
// stdout: {"rules_hash": "...", "cards": {"case": { ...card... }}}
//
// Loaded by tests/test_parity_public.py. Exits non-zero on any load error.

"use strict";

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const ENGINE_PATH = path.join(ROOT, "extension", "engine.js");
const RULES_PATH = path.join(ROOT, "extension", "rules.json");

function readStdin() {
  return new Promise((resolve, reject) => {
    let buf = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", chunk => { buf += chunk; });
    process.stdin.on("end", () => resolve(buf));
    process.stdin.on("error", reject);
  });
}

async function main() {
  const raw = await readStdin();
  let request;
  try {
    request = JSON.parse(raw || "{}");
  } catch (err) {
    throw new Error("stdin is not JSON: " + err.message);
  }
  const cases = Array.isArray(request.transcripts) ? request.transcripts : [];
  if (!cases.length) throw new Error("no transcripts supplied on stdin");

  const rulesText = fs.readFileSync(RULES_PATH, "utf8");
  globalThis.chrome = {
    runtime: {
      id: "promptforge-public-parity-harness",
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

  const cards = {};
  for (const item of cases) {
    if (!item || typeof item.id !== "string" || typeof item.transcript !== "string") {
      throw new Error("each case needs string id + transcript");
    }
    cards[item.id] = engine.analyze(null, item.transcript);
  }
  process.stdout.write(JSON.stringify({
    rules_hash: engine.rulesHash,
    cards
  }));
}

// no process.exit() here: it drops piped output past 64 KB on Linux
main().catch(err => {
  process.stderr.write("[public-parity] FAIL: " +
    (err && err.stack ? err.stack : String(err)) + "\n");
  process.exit(1);
});
