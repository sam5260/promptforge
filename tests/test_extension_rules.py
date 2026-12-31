# Drift gate + parity gate for the PromptForge MV3 extension offline engine.
# - tools/gen_js_rules.py must regenerate extension/rules.json byte-identically
#   from nextmsg.py (a stale rules.json fails the suite).
# - engine.js must carry no hardcoded signal regexes; background.js is a thin
#   router with the sender security gate and local-only network surface intact.
# - tests/parity/run.js must prove JS vs Python analyze() parity on fixtures.
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
EXT = ROOT / "extension"
FIXTURES = ROOT / "fixtures"
HAVE_FIXTURES = (FIXTURES / "fx01.json").exists()
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TOOLS))

import gen_js_rules  # noqa: E402
import nextmsg  # noqa: E402


def fake_nextmsg(**overrides):
    ns = types.SimpleNamespace(**nextmsg.__dict__)
    for name, value in overrides.items():
        setattr(ns, name, value)
    return ns


class TestRulesSingleSource(unittest.TestCase):
    def test_rules_json_is_byte_identical_to_regenerated(self):
        doc = gen_js_rules.build_document(nextmsg)
        expected = gen_js_rules.render_rules(doc).encode("utf-8")
        path = EXT / "rules.json"
        self.assertTrue(path.exists(),
                        "extension/rules.json missing; run tools/gen_js_rules.py")
        actual = path.read_bytes()
        self.assertEqual(
            actual, expected,
            "extension/rules.json drifted from nextmsg.py; "
            "run `python3 tools/gen_js_rules.py` and commit the result")

    def test_cli_check_reports_in_sync(self):
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "gen_js_rules.py"), "--check"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("in sync", proc.stdout)
        doc = json.loads((EXT / "rules.json").read_text(encoding="utf-8"))
        self.assertIn(doc["rules_hash"], proc.stdout)

    def test_cli_check_fails_when_rules_json_is_stale(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "rules.json"
            gen = subprocess.run(
                [sys.executable, str(TOOLS / "gen_js_rules.py"), "--out", str(out)],
                cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(gen.returncode, 0, gen.stdout + gen.stderr)
            self.assertEqual(out.read_bytes(), (EXT / "rules.json").read_bytes())
            out.write_text(out.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            stale = subprocess.run(
                [sys.executable, str(TOOLS / "gen_js_rules.py"),
                 "--check", "--out", str(out)],
                cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("stale", stale.stderr.lower())

    def test_generator_fails_loudly_when_pattern_or_rule_missing(self):
        for missing in ("ERROR_RE", "ROLE_RE", "_INVISIBLE_INJECTION_RE",
                        "_ROLE_MAP", "_WHY_WHY", "_ALTS", "_SECRET_PATS",
                        "_PROMPT_INJECTION_PATS", "ASK_VERBS", "STATES"):
            with self.subTest(missing=missing):
                fake = fake_nextmsg()
                delattr(fake, missing)
                with self.assertRaises(gen_js_rules.ExtractionError):
                    gen_js_rules.build_document(fake)
        fake = fake_nextmsg(ERROR_RE="not a compiled regex")
        with self.assertRaises(gen_js_rules.ExtractionError):
            gen_js_rules.build_document(fake)

    def test_generator_fails_on_role_map_or_state_priority_drift(self):
        fake = fake_nextmsg()
        fake._ROLE_MAP = dict(nextmsg._ROLE_MAP, zalgo="assistant")
        with self.assertRaises(gen_js_rules.ExtractionError):
            gen_js_rules.build_document(fake)
        fake = fake_nextmsg()
        fake.STATES = tuple(nextmsg.STATES) + ("mystery_state",)
        with self.assertRaises(gen_js_rules.ExtractionError):
            gen_js_rules.build_document(fake)

    def test_rules_hash_is_canonical_deterministic_and_content_sensitive(self):
        doc_a = gen_js_rules.build_document(nextmsg)
        doc_b = gen_js_rules.build_document(nextmsg)
        self.assertEqual(gen_js_rules.render_rules(doc_a),
                         gen_js_rules.render_rules(doc_b))
        rules_hash = doc_a["rules_hash"]
        self.assertRegex(rules_hash, r"^[0-9a-f]{64}$")
        payload = {k: v for k, v in doc_a.items() if k != "rules_hash"}
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")
        self.assertEqual(rules_hash,
                         hashlib.sha256(canonical).hexdigest())

        changed = fake_nextmsg()
        changed.CLAIM_RE = re.compile(
            nextmsg.CLAIM_RE.pattern + "|extra_claim",
            nextmsg.CLAIM_RE.flags)
        doc_c = gen_js_rules.build_document(changed)
        self.assertNotEqual(doc_c["rules_hash"], rules_hash)
        self.assertNotEqual(doc_c["patterns"]["CLAIM_RE"]["source"],
                            doc_a["patterns"]["CLAIM_RE"]["source"])

    def test_rules_document_covers_engine_contract(self):
        doc = json.loads((EXT / "rules.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["schema"], 1)
        self.assertEqual(doc["hash_alg"], "sha256")
        self.assertEqual(doc["source"], "nextmsg.py")
        for key in ("states", "state_priority", "role_map", "role_words",
                    "patterns", "prompt_injection", "secret_patterns",
                    "ask_verbs", "weak_words", "opt_head_strip",
                    "obj_dir_words", "why_reasons", "alternatives",
                    "rules_hash"):
            self.assertIn(key, doc)
        self.assertEqual(doc["states"], list(nextmsg.STATES))
        self.assertEqual(doc["state_priority"],
                         ["big_new_task", "unresolved_error",
                          "unverified_work", "open_question",
                          "stated_next_step", "continue"])
        self.assertEqual(set(doc["state_priority"]), set(doc["states"]))
        self.assertEqual(doc["role_map"], nextmsg._ROLE_MAP)
        self.assertEqual(set(doc["role_words"]),
                         set(nextmsg._ROLE_MAP) | {"user", "assistant"})
        self.assertTrue(set(gen_js_rules.REQUIRED_PATTERNS) <= set(doc["patterns"]))
        for name, spec in doc["patterns"].items():
            self.assertIsInstance(spec["source"], str, name)
            self.assertTrue(spec["source"], name)
            self.assertRegex(spec["flags"], r"^[imsu]*$", name)
        self.assertEqual(
            [p["kind"] for p in doc["prompt_injection"]],
            [kind for _, kind in nextmsg._PROMPT_INJECTION_PATS])
        self.assertEqual(len(doc["secret_patterns"]), len(nextmsg._SECRET_PATS))
        self.assertEqual(set(doc["why_reasons"]), set(doc["states"]))
        self.assertEqual(set(doc["states"]),
                         {k for k in doc["alternatives"] if k != "unresolved_error_violation"})
        self.assertEqual(doc["weak_words"], sorted(set(nextmsg._WEAK)))
        self.assertEqual(doc["ask_verbs"], list(nextmsg.ASK_VERBS))
        self.assertIn("u", doc["patterns"]["_INVISIBLE_INJECTION_RE"]["flags"])
        self.assertNotIn("(?i)", doc["secret_patterns"][-1]["source"])


class TestExtensionWiring(unittest.TestCase):
    def test_engine_has_no_hardcoded_signal_regex_literals(self):
        engine = (EXT / "engine.js").read_text(encoding="utf-8")
        self.assertIn("doc.patterns", engine)
        self.assertIn("REQUIRED_PATTERN_NAMES", engine)
        for literal in ("Traceback", "ModuleNotFoundError", "ImportError",
                        "new topic", "different project", "fresh project",
                        "new task", "flaky", "tests? pass"):
            self.assertNotIn(
                literal, engine,
                f"engine.js hardcodes signal text {literal!r}; source it from rules.json")

    def test_background_is_thin_router_with_security_gates(self):
        bg = (EXT / "background.js").read_text(encoding="utf-8")
        self.assertIn('importScripts("engine.js")', bg)
        self.assertIn("PFEngine", bg)
        self.assertIn('"rules.json"', bg)
        self.assertIn("localhost", (EXT / "manifest.json").read_text(encoding="utf-8"))
        self.assertIn("http://127.0.0.1:8765/api/next", bg)
        self.assertIn("sender.id !== chrome.runtime.id", bg)
        self.assertIn("sender.tab", bg)
        self.assertIn("Unauthorized sender context rejected.", bg)
        self.assertIn("X-PromptForge-Client", bg)
        self.assertIn('data.card.engine_source = "local_python"', bg)
        self.assertIn("PFEngine.analyze(turns, rawTranscript)", bg)
        self.assertIn("data.card.summary", bg)
        self.assertIn("AbortSignal.timeout", bg)
        for leaked in ("Traceback", "ModuleNotFoundError", "new topic",
                       "ERROR_RE", "errorRe", "resolveRe", "const claimRe"):
            self.assertNotIn(leaked, bg)
        self.assertLess(len(bg.splitlines()), 90)

    def test_engine_configure_and_analyze_under_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        script = r"""
const fs = require("fs");
const path = require("path");
const root = process.argv[1];
const rules = JSON.parse(fs.readFileSync(path.join(root, "extension", "rules.json"), "utf8"));
const engine = require(path.join(root, "extension", "engine.js"));
let threw = false;
try { engine.analyze("user: hi"); } catch (e) { threw = true; }
if (!threw) { console.error("analyze before load must throw"); process.exit(1); }
engine.configure(rules);
const card = engine.analyze(null, "user: Fix the login bug. Don't touch auth.py.\nassistant: Build is failing: ImportError");
if (card.state !== "unresolved_error") { console.error("state", card.state); process.exit(1); }
if (card.your_call !== false) { console.error("your_call", card.your_call); process.exit(1); }
if (card.constraints_carried.length !== 1) { console.error("constraints", card.constraints_carried); process.exit(1); }
if (card.rules_hash !== rules.rules_hash) { console.error("hash"); process.exit(1); }
console.log(card.state, card.rules_hash);
"""
        proc = subprocess.run(
            [node, "-e", script, str(ROOT)], cwd=str(ROOT),
            capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("unresolved_error", proc.stdout)

    def test_content_script_scrapes_live_chatgpt_and_gemini_dom(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        script = r"""
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const root = process.argv[1];
const code = fs.readFileSync(path.join(root, "extension", "content.js"), "utf8");

class El {
  constructor(tag, attrs, kids, text) {
    this.tag = tag;
    this.attrs = Object.assign({}, attrs || {});
    this.children = [];
    this.text = text || "";
    for (const k of (kids || [])) { k.parent = this; this.children.push(k); }
  }
  get tagName() { return this.tag.toUpperCase(); }
  get className() { return this.attrs.class || ""; }
  get classList() { return { contains: c => this.className.split(/\s+/).includes(c) }; }
  getAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? this.attrs[n] : null; }
  hasAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n); }
  get textContent() { return this.text + this.children.map(c => c.textContent).join(""); }
  cloneNode() {
    const c = new El(this.tag, this.attrs, [], this.text);
    for (const k of this.children) { const kc = k.cloneNode(); kc.parent = c; c.children.push(kc); }
    return c;
  }
  prepend(text) { this.text = text + this.text; }
  append(text) { const k = new El("#text", {}, [], text); k.parent = this; this.children.push(k); }
  remove() {
    if (!this.parent) return;
    const i = this.parent.children.indexOf(this);
    if (i >= 0) this.parent.children.splice(i, 1);
    this.parent = null;
  }
  contains(n) { let cur = n; while (cur) { if (cur === this) return true; cur = cur.parent; } return false; }
  querySelectorAll(sel) { return queryAll(this, sel); }
  matches(sel) { return sel.split(",").map(parseCompound).some(p => matches(this, p)); }
  querySelector(sel) { return queryAll(this, sel)[0] || null; }
}
Object.defineProperty(El.prototype, "innerText", { get() { return this.textContent; } });

function parseCompound(sel) {
  let rest = sel.trim();
  const out = { tag: null, classes: [], attrs: [] };
  const m = rest.match(/^[a-zA-Z][\w-]*/);
  if (m) { out.tag = m[0].toUpperCase(); rest = rest.slice(m[0].length); }
  while (rest.length) {
    if (rest[0] === ".") {
      const mm = rest.slice(1).match(/^[\w-]+/);
      if (!mm) break;
      out.classes.push(mm[0]);
      rest = rest.slice(1 + mm[0].length);
    } else if (rest[0] === "[") {
      const end = rest.indexOf("]");
      const inner = rest.slice(1, end);
      let name, op = null, val = null;
      const eq = inner.indexOf("=");
      if (eq >= 0) {
        name = inner.slice(0, eq).trim();
        if (name.endsWith("*")) { op = "*="; name = name.slice(0, -1).trim(); }
        else { op = "="; }
        val = inner.slice(eq + 1).trim().replace(/^['"]|['"]$/g, "");
      } else {
        name = inner.trim();
      }
      out.attrs.push({ name, op, val });
      rest = rest.slice(end + 1);
    } else {
      break;
    }
  }
  return out;
}

function matches(el, p) {
  if (p.tag && el.tagName !== p.tag) return false;
  for (const c of p.classes) if (!el.className.split(/\s+/).includes(c)) return false;
  for (const a of p.attrs) {
    const has = Object.prototype.hasOwnProperty.call(el.attrs, a.name);
    if (a.op === null) { if (!has) return false; continue; }
    const v = String(el.attrs[a.name] === undefined ? "" : el.attrs[a.name]);
    if (a.op === "=" && v !== a.val) return false;
    if (a.op === "*=" && !v.includes(a.val)) return false;
  }
  return true;
}

function queryAll(rootEl, selector) {
  const parsed = selector.split(",").map(parseCompound);
  const out = [];
  (function walk(n) {
    for (const c of n.children) {
      if (parsed.some(p => matches(c, p))) out.push(c);
      walk(c);
    }
  })(rootEl);
  return Array.from(new Set(out));
}

function scrape(host, tree) {
  const docRoot = new El("body", {}, [tree]);
  const document = {
    querySelectorAll: s => queryAll(docRoot, s),
    querySelector: s => queryAll(docRoot, s)[0] || null,
  };
  const listeners = [];
  const chrome = { runtime: { onMessage: { addListener: fn => listeners.push(fn) } } };
  const window = { getSelection: () => ({ toString: () => "" }) };
  const ctx = vm.createContext({ window, document, location: { hostname: host }, chrome, console });
  vm.runInContext(code, ctx);
  if (listeners.length !== 1) throw new Error("content listener not registered");
  let result = null;
  listeners[0]({ type: "PF_SCRAPE_CHAT" }, {}, r => { result = r; });
  return result;
}

// ChatGPT live DOM (Nov 2025+): ol > li[data-message-role], plus no-auth login upsell.
const chatgpt = scrape("chatgpt.com", new El("main", {}, [
  new El("ol", { role: "list", "aria-label": "Conversation" }, [
    new El("li", { "data-message-role": "user" }, [
      new El("h4", { "data-message-attribution": "" }, [], ""),
      new El("div", {}, [], "Keep every explanation under three sentences."),
    ]),
    new El("li", { "data-message-role": "assistant" }, [
      new El("h4", { "data-message-attribution": "" }, [], ""),
      new El("div", {}, [], "Understood. I will keep every explanation under three sentences."),
      new El("section", {
        "data-conversation-inline-beacon": "",
        "data-beacon-id": "no_auth_login_upsell_banner",
      }, [], "Log in for a more personalized ChatGPT experience."),
    ]),
    new El("li", { "data-message-role": "user" }, [
      new El("div", {}, [], "Explain machine learning."),
    ]),
    new El("li", { "data-message-role": "assistant" }, [
      new El("div", {}, [], "Machine learning trains models on data to make predictions."),
    ]),
  ]),
]));
if (!chatgpt || chatgpt.turns.length !== 4) throw new Error("chatgpt turns: " + JSON.stringify(chatgpt));
if (chatgpt.turns.map(t => t.role).join(",") !== "user,assistant,user,assistant") throw new Error("chatgpt roles");
if (chatgpt.turns[0].text !== "Keep every explanation under three sentences.") throw new Error("chatgpt user text: " + chatgpt.turns[0].text);
if (/Log in for a more personalized/.test(chatgpt.turns[1].text)) throw new Error("chatgpt assistant leaked upsell: " + chatgpt.turns[1].text);

// Headings, paragraphs, lists and code blocks must not run together.
const rich = scrape("chatgpt.com", new El("main", {}, [
  new El("div", { "data-message-author-role": "assistant" }, [
    new El("p", {}, [], "He has a rose."),
    new El("h2", {}, [], "Advanced prompt"),
    new El("ul", {}, [new El("li", {}, [], "Keep the model."), new El("li", {}, [], "Generate a test.")]),
    new El("pre", {}, [new El("code", {}, [], "anime couple")]),
    new El("p", {}, [new El("strong", {}, [], "One"), new El("span", {}, [], " note")]),
  ]),
]));
const richLines = rich.turns[0].text.split("\n").filter(Boolean).join("|");
if (richLines !== "He has a rose.|Advanced prompt|Keep the model.|Generate a test.|anime couple|One note") throw new Error("blocks glued: " + richLines);

// Legacy ChatGPT DOM (data-message-author-role) must keep working.
const chatgptLegacy = scrape("chatgpt.com", new El("main", {}, [
  new El("div", { "data-message-author-role": "user" }, [], "Legacy question"),
  new El("div", { "data-message-author-role": "assistant" }, [], "Legacy answer"),
]));
if (!chatgptLegacy || chatgptLegacy.turns.length !== 2) throw new Error("legacy chatgpt: " + JSON.stringify(chatgptLegacy));

// Gemini live DOM: visible query line is aria-hidden while the heading is cdk-visually-hidden.
const gemini = scrape("gemini.google.com", new El("main", {}, [
  new El("user-query", {}, [
    new El("span", { class: "user-query-container" }, [
      new El("div", { class: "query-content" }, [
        new El("h5", { class: "cdk-visually-hidden screen-reader-user-query-label" }, [], "You said Keep every explanation under three sentences."),
        new El("p", { class: "query-text-line", "aria-hidden": "true" }, [
          new El("span", {}, [], "Keep every explanation under three sentences."),
        ]),
      ]),
    ]),
  ]),
  new El("model-response", {}, [
    new El("h6", { class: "cdk-visually-hidden screen-reader-model-response-label" }, [], "Gemini said"),
    new El("div", { class: "response-content" }, [], "Got it. Every explanation will stay under three sentences."),
  ]),
  new El("user-query", {}, [
    new El("div", { class: "query-content" }, [
      new El("h5", { class: "cdk-visually-hidden screen-reader-user-query-label" }, [], "You said Explain machine learning."),
      new El("p", { class: "query-text-line", "aria-hidden": "true" }, [
        new El("span", {}, [], "Explain machine learning."),
      ]),
    ]),
  ]),
  new El("model-response", {}, [
    new El("h6", { class: "cdk-visually-hidden screen-reader-model-response-label" }, [], "Gemini said"),
    new El("div", { class: "response-content" }, [], "Machine learning lets computers learn patterns from data."),
  ]),
]));
if (!gemini || gemini.turns.length !== 4) throw new Error("gemini turns: " + JSON.stringify(gemini));
if (gemini.turns.map(t => t.role).join(",") !== "user,assistant,user,assistant") throw new Error("gemini roles");
if (gemini.turns[0].text !== "Keep every explanation under three sentences.") throw new Error("gemini user text: " + JSON.stringify(gemini.turns[0].text));
if (gemini.turns[2].text !== "Explain machine learning.") throw new Error("gemini user2 text: " + JSON.stringify(gemini.turns[2].text));
if (/You said|Gemini said/.test(gemini.turns.map(t => t.text).join(" "))) throw new Error("gemini leaked screen-reader labels: " + JSON.stringify(gemini.turns));
// Claude nests one matching node in another; each message is read once.
const claude = scrape("claude.ai", new El("main", {}, [
  new El("div", { "data-testid": "user-message" }, [
    new El("div", { class: "font-user-message" }, [], "Name a colour."),
  ]),
  new El("div", { class: "font-claude-response" }, [], "Blue."),
]));
if (claude.turns.length !== 2) throw new Error("claude: " + JSON.stringify(claude));
if (scrape("www.netflix.com", new El("main", {}, [])).platform !== "generic") throw new Error("netflix.com read as x.com");
if (scrape("www.x.com", new El("main", {}, [])).platform !== "grok") throw new Error("x.com");
console.log("content-script scrape ok", chatgpt.turns.length, chatgptLegacy.turns.length, gemini.turns.length);
"""
        proc = subprocess.run(
            [node, "-e", script, str(ROOT)], cwd=str(ROOT),
            capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("content-script scrape ok 4 2 4", proc.stdout)

    def test_manifest_valid_mv3_local_only_no_permission_widening(self):
        manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_version"], 3)
        self.assertEqual(manifest["background"]["service_worker"], "background.js")
        self.assertIn(manifest["background"].get("type"), (None, "classic"))
        self.assertEqual(sorted(manifest["permissions"]),
                         sorted(["activeTab", "scripting", "sidePanel", "clipboardWrite"]))
        self.assertEqual(sorted(manifest["host_permissions"]),
                         sorted(["http://127.0.0.1:8765/*",
                                 "http://localhost:8765/*"]))
        csp = manifest["content_security_policy"]["extension_pages"]
        connect = re.search(r"connect-src ([^;]+)", csp).group(1).split()
        self.assertTrue(set(connect) <= {"'self'", "http://127.0.0.1:8765",
                                         "http://localhost:8765"}, connect)
        self.assertIn("script-src 'self'", csp)
        self.assertNotIn("web_accessible_resources", manifest)
        allowed_sites = {
            "https://chatgpt.com/*", "https://chat.openai.com/*",
            "https://claude.ai/*", "https://gemini.google.com/*",
            "https://chat.deepseek.com/*", "https://www.perplexity.ai/*",
            "https://grok.com/*", "https://x.com/i/grok*",
            "https://copilot.microsoft.com/*",
        }
        for cs in manifest["content_scripts"]:
            self.assertIn("content.js", cs["js"])
            self.assertTrue(set(cs["matches"]) <= allowed_sites, cs["matches"])

    def test_extension_js_has_no_remote_egress_or_dynamic_code(self):
        for path in sorted(EXT.glob("*.js")):
            text = path.read_text(encoding="utf-8")
            for url in re.findall(r"https?://[^\s\"'`<>)]+", text):
                host = re.sub(r"^https?://", "", url).split("/")[0].split(":")[0]
                self.assertIn(host, ("127.0.0.1", "localhost"),
                              f"remote URL in {path.name}: {url}")
            for banned in ("XMLHttpRequest", "WebSocket", "sendBeacon",
                           "eval(", "new Function(", "wss://", "ws://"):
                self.assertNotIn(banned, text, f"{banned} in {path.name}")
        rules = (EXT / "rules.json").read_text(encoding="utf-8")
        self.assertNotIn("chrome.runtime.getURL", rules)
        self.assertNotIn("http://127.0.0.1", rules)

    @unittest.skipUnless(HAVE_FIXTURES, "fixtures/ not present")
    def test_parity_harness_js_vs_python_fixtures(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        proc = subprocess.run(
            [node, str(ROOT / "tests" / "parity" / "run.js")],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", timeout=120)
        output = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, output)
        match = re.search(r"PARITY: (\d+)/(\d+)", output)
        self.assertIsNotNone(match, output)
        self.assertEqual(match.group(1), match.group(2), output)
        self.assertEqual(int(match.group(2)),
                         len(sorted(FIXTURES.glob("fx*.json"))), output)
        self.assertIn("RESULT: PASS", output)
        self.assertIn("rules_hash:", output)


if __name__ == "__main__":
    unittest.main()
