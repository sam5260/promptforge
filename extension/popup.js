// PromptForge Popup & SidePanel Controller (Edge & Chrome)

const $ = id => document.getElementById(id);
let currentCard = null;
let currentMode = "compiled_prompt"; // "compiled_prompt" | "message"

const esc = s => String(s || "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function setMode(mode) {
  currentMode = mode;
  $("tab-prompt").classList.toggle("active", mode === "compiled_prompt");
  $("tab-msg").classList.toggle("active", mode === "message");
  if (!currentCard) return;
  $("out-box").value = (mode === "compiled_prompt")
    ? (currentCard.compiled_prompt || currentCard.message)
    : currentCard.message;
}

function renderCard(card, platform) {
  currentCard = card;
  $("result-area").hidden = false;
  $("b-state").textContent = (card.state || "continue").replace(/_/g, " ").toUpperCase();
  $("b-turns").textContent = `${card.turn_count || 0} turns`;
  $("b-platform").textContent = platform || card.platform || "chat";
  $("b-call").hidden = !card.your_call;

  const pill = $("engine-pill");
  if (card.engine_source === "local_python") {
    pill.textContent = "python + brain.db";
    pill.classList.add("live");
  } else {
    pill.textContent = "offline engine";
    pill.classList.remove("live");
  }

  setMode(card.recommended_mode === "message" ? "message" : "compiled_prompt");

  const secAlerts = card.security_alerts || [];
  $("sec-alert-sect").hidden = secAlerts.length === 0;
  $("sec-alert-list").innerHTML = secAlerts.map(a =>
    `<li class="viol-item"><span class="q">[${esc(a.kind)}]</span> ${esc(a.detail)}</li>`
  ).join("");

  const viols = card.violations || [];
  $("viol-sect").hidden = viols.length === 0;
  $("viol-list").innerHTML = viols.map(v =>
    `<li class="viol-item"><span class="q">[${esc(v.kind)}]</span> ${esc(v.detail)}</li>`
  ).join("");

  $("why-list").innerHTML = (card.why || []).map(w =>
    `<li><span class="q">turn ${esc(w.turn)}: "${esc(w.quote)}"</span> — ${esc(w.reason)}</li>`
  ).join("");

  const cons = card.constraints_carried || [];
  $("cons-list").innerHTML = cons.length
    ? cons.map(c => `<li><span class="q">turn ${esc(c.turn)}:</span> ${esc(c.text)}</li>`).join("")
    : `<li><span class="q">none detected in thread</span></li>`;

  $("alt-list").innerHTML = (card.alternatives || []).map((a, idx) =>
    `<li style="cursor:pointer;color:var(--acc)" data-alt="${idx}">↳ ${esc(a)}</li>`
  ).join("");

  $("alt-list").querySelectorAll("li[data-alt]").forEach(li => {
    li.onclick = () => {
      const idx = Number(li.getAttribute("data-alt"));
      $("out-box").value = card.alternatives[idx];
    };
  });
}

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs[0] || null;
}

async function analyzeFromActiveTab() {
  $("err").textContent = "";
  $("status").textContent = "Scraping active AI chat tab…";
  try {
    const tab = await getActiveTab();
    if (!tab || !tab.id) throw new Error("No active browser tab found.");

    let scraped = null;
    try {
      scraped = await chrome.tabs.sendMessage(tab.id, { type: "PF_SCRAPE_CHAT" });
    } catch (_) {
      // Inject content script on-the-fly if tab was already open before extension load or on custom domain
      await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        files: ["content.js"]
      });
      scraped = await chrome.tabs.sendMessage(tab.id, { type: "PF_SCRAPE_CHAT" });
    }

    if (!scraped || (!scraped.turns?.length && !scraped.transcript?.trim())) {
      $("manual-drawer").open = true;
      throw new Error("No chat messages detected on this page — paste manually below.");
    }

    $("status").textContent = `Analyzing ${scraped.turns?.length || "raw"} turns (${scraped.platform})…`;
    const res = await chrome.runtime.sendMessage({
      type: "PF_ANALYZE",
      turns: scraped.turns,
      transcript: scraped.transcript || "",
      platform: scraped.platform
    });

    if (!res || !res.ok) throw new Error(res?.error || "Analysis failed");
    renderCard(res.card, scraped.platform);
    $("status").textContent = "Ready — edit if needed, then click Insert into AI Chat.";
  } catch (e) {
    $("status").textContent = "";
    $("err").textContent = "[!] " + e.message;
  }
}

async function analyzeFromManualPaste() {
  $("err").textContent = "";
  const text = $("manual-tx").value.trim();
  if (!text) {
    $("manual-drawer").open = true;
    $("err").textContent = "[!] Paste a transcript in the manual box below first.";
    return;
  }
  $("status").textContent = "Analyzing pasted transcript…";
  const res = await chrome.runtime.sendMessage({
    type: "PF_ANALYZE",
    turns: null,
    transcript: text,
    platform: "manual"
  });
  if (!res || !res.ok) {
    $("err").textContent = "[!] " + (res?.error || "Analysis failed");
    return;
  }
  renderCard(res.card, "manual");
  $("status").textContent = "Analyzed manual paste.";
}

$("scan-btn").onclick = analyzeFromActiveTab;
$("manual-btn").onclick = analyzeFromManualPaste;
$("tab-prompt").onclick = () => setMode("compiled_prompt");
$("tab-msg").onclick = () => setMode("message");

$("copy-btn").onclick = async () => {
  await navigator.clipboard.writeText($("out-box").value);
  $("copy-btn").textContent = "Copied!";
  setTimeout(() => { $("copy-btn").textContent = "Copy"; }, 1200);
};

$("inject-btn").onclick = async () => {
  $("err").textContent = "";
  const text = $("out-box").value;
  if (!text.trim()) return;
  try {
    const tab = await getActiveTab();
    if (!tab || !tab.id) throw new Error("No active tab");
    const res = await chrome.tabs.sendMessage(tab.id, { type: "PF_INJECT_PROMPT", text });
    if (!res || !res.ok) {
      await navigator.clipboard.writeText(text);
      $("inject-btn").textContent = "Copied to Clipboard (Paste in chat)";
    } else {
      $("inject-btn").textContent = "✓ Inserted into Chat!";
    }
    setTimeout(() => { $("inject-btn").textContent = "↳ Insert into AI Chat"; }, 1500);
  } catch (_) {
    await navigator.clipboard.writeText(text);
    $("inject-btn").textContent = "Copied to Clipboard!";
    setTimeout(() => { $("inject-btn").textContent = "↳ Insert into AI Chat"; }, 1500);
  }
};

$("open-sidepanel").onclick = async () => {
  try {
    const tab = await getActiveTab();
    if (chrome.sidePanel && tab) {
      await chrome.sidePanel.open({ windowId: tab.windowId });
    }
  } catch (_) {}
};

// Auto-scan when popup opens
document.addEventListener("DOMContentLoaded", () => {
  analyzeFromActiveTab();
});
