// PromptForge MV3 Background Service Worker (Edge & Chrome)
// Thin router: local Python server (127.0.0.1:8765) first, packaged offline
// JS engine (engine.js + rules.json) when the server is stopped.

const LOCAL_API = "http://127.0.0.1:8765/api/next";
// The local Python bridge is optional. Store builds ship without the
// localhost host permission; the packaged offline engine is the whole
// extension in that build.
const HAS_LOCAL_HOST = ((chrome.runtime.getManifest().host_permissions) || [])
  .some(h => h.includes("127.0.0.1"));

if (typeof importScripts === "function" && typeof PFEngine === "undefined") {
  importScripts("engine.js");
}

chrome.runtime.onInstalled.addListener(() => {
  if (chrome.sidePanel && chrome.sidePanel.setPanelBehavior) {
    chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: false }).catch(() => {});
  }
});

async function offlineAnalyze(turns, rawTranscript) {
  if (typeof PFEngine === "undefined") {
    throw new Error("offline engine script not loaded");
  }
  if (!PFEngine.isLoaded()) {
    await PFEngine.load(chrome.runtime.getURL("rules.json"));
  }
  return PFEngine.analyze(turns, rawTranscript);
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  // Security Gate: Only accept messages from our own extension pages
  // (popup/sidepanel), NEVER from untrusted web tab content scripts.
  if (!sender || sender.id !== chrome.runtime.id || sender.tab) {
    sendResponse({ ok: false, error: "Unauthorized sender context rejected." });
    return false;
  }
  if (msg && msg.type === "PF_ANALYZE") {
    (async () => {
      if (HAS_LOCAL_HOST) {
        try {
          const resp = await fetch(LOCAL_API, {
            method: "POST",
            signal: AbortSignal.timeout(5000),
            headers: {
              "Content-Type": "application/json",
              "X-PromptForge-Client": "mv3-extension"
            },
            body: JSON.stringify({
              turns: (Array.isArray(msg.turns) && msg.turns.length) ? msg.turns : null,
              transcript: msg.transcript || "",
              platform: msg.platform || "web",
              use_brain: false
            })
          });
          const data = await resp.json();
          // an older server has no summary; the popup needs one
          if (resp.ok && data && data.ok && data.card && data.card.summary) {
            data.card.engine_source = "local_python";
            sendResponse({ ok: true, card: data.card });
            return;
          }
        } catch (_) {
          // Local Python server not running -> packaged offline engine fallback.
        }
      }
      try {
        const card = await offlineAnalyze(msg.turns, msg.transcript);
        sendResponse({ ok: true, card });
      } catch (e) {
        sendResponse({
          ok: false,
          error: "Offline engine unavailable: " + (e && e.message ? e.message : String(e))
        });
      }
    })();
    return true; // async response
  }
});
