// PromptForge Popup & SidePanel Controller (Edge & Chrome)

const $ = id => document.getElementById(id);
let currentCard = null;
let currentMode = "message"; // "compiled_prompt" | "message"

const esc = s => String(s || "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function setMode(mode) {
  currentMode = mode;
  $("tab-prompt").classList.toggle("active", mode === "compiled_prompt");
  $("tab-msg").classList.toggle("active", mode === "message");
  $("tab-prompt").setAttribute("aria-pressed", String(mode === "compiled_prompt"));
  $("tab-msg").setAttribute("aria-pressed", String(mode === "message"));
  if (!currentCard) return;
  // A decision belongs to the user: leave the box empty for their answer.
  const decide = currentCard.summary.kind === "decide";
  $("out-box").placeholder = !decide ? ""
    : currentCard.summary.choices.length ? "Pick an answer above or type your own"
    : "Type your answer here";
  $("out-box").value = (mode === "compiled_prompt")
    ? (currentCard.compiled_prompt || currentCard.message)
    : (decide ? "" : currentCard.message);
}

function useText(text) {
  setMode("message");
  $("out-box").value = text;
  $("out-box").focus();
}

// An old result must not stay on screen: it could be inserted into another chat.
function startReading(status) {
  currentCard = null;
  $("result-area").hidden = true;
  $("err").textContent = "";
  $("status").textContent = status;
}

const countMessages = n => `${n || 0} ${n === 1 ? "message" : "messages"}`;

function renderCard(card, platform) {
  currentCard = card;
  $("result-area").hidden = false;

  const sum = card.summary;
  $("summary").dataset.tone = sum.tone;
  $("sum-headline").textContent = sum.headline;
  $("sum-facts").innerHTML = sum.facts.map(f =>
    `<p class="fact"><b>${esc(f.label)}</b>${esc(f.text)}</p>`
  ).join("");
  $("sum-todo").textContent = sum.todo;
  $("sum-choices").hidden = sum.choices.length === 0;
  $("sum-choices").innerHTML = sum.choices.map(c => `<button>${esc(c)}</button>`).join("");
  $("sum-choices").querySelectorAll("button").forEach((btn, i) => {
    btn.onclick = () => useText(sum.choices[i]);
  });

  setMode(sum.kind === "big_new_task" ? "compiled_prompt" : "message");

  const secAlerts = card.security_alerts || [];
  $("sec-alert-sect").hidden = secAlerts.length === 0;
  $("sec-alert-list").innerHTML = secAlerts.map(a =>
    `<li class="viol-item">${esc(a.detail)}</li>`
  ).join("");

  const alts = (card.alternatives || []).filter(a => a !== card.message);
  $("alt-sect").hidden = alts.length === 0;
  $("alt-list").innerHTML = alts.map(a => `<li><button class="alt">${esc(a)}</button></li>`).join("");
  $("alt-list").querySelectorAll("button").forEach((btn, i) => {
    btn.onclick = () => useText(alts[i]);
  });

  const rules = Array.from(new Set((card.constraints_carried || []).map(c => c.text)));
  $("cons-sect").hidden = rules.length === 0;
  $("cons-list").innerHTML = rules.map(r => `<li>${esc(r)}</li>`).join("");

  $("b-state").textContent = (card.state || "continue").replace(/_/g, " ");
  $("b-turns").textContent = countMessages(card.turn_count);
  $("b-platform").textContent = platform || card.platform || "chat";
  $("engine-pill").textContent =
    card.engine_source === "local_python" ? "local python" : "offline engine";
  $("why-list").innerHTML = (card.why || []).map(w =>
    `<li><span class="q">Message ${esc(w.turn)}: "${esc(w.quote)}"</span><br>${esc(w.reason)}</li>`
  ).join("");
}

async function getActiveTab() {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  return tabs[0] || null;
}

async function analyzeFromActiveTab() {
  startReading("Reading this chat…");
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
      throw new Error("No chat found on this page. Open an AI chat, or paste one below.");
    }

    $("status").textContent = "Working it out…";
    const res = await chrome.runtime.sendMessage({
      type: "PF_ANALYZE",
      turns: scraped.turns,
      transcript: scraped.transcript || "",
      platform: scraped.platform
    });

    if (!res || !res.ok) throw new Error(res?.error || "Analysis failed");
    renderCard(res.card, scraped.platform);
    $("status").textContent = `Read ${countMessages(res.card.turn_count)}. Nothing left your computer.`;
  } catch (e) {
    $("status").textContent = "";
    $("err").textContent = e.message;
  }
}

async function analyzeFromManualPaste() {
  const text = $("manual-tx").value.trim();
  if (!text) {
    $("manual-drawer").open = true;
    $("err").textContent = "Paste a chat in the box first.";
    return;
  }
  startReading("Working it out…");
  try {
    const res = await chrome.runtime.sendMessage({
      type: "PF_ANALYZE",
      turns: null,
      transcript: text,
      platform: "manual"
    });
    if (!res || !res.ok) throw new Error(res?.error || "Analysis failed");
    renderCard(res.card, "pasted");
    $("status").textContent = `Read ${countMessages(res.card.turn_count)}. Nothing left your computer.`;
  } catch (e) {
    $("status").textContent = "";
    $("err").textContent = e.message;
  }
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
  if (!text.trim()) {
    $("err").textContent = "Pick an answer or type one first.";
    return;
  }
  try {
    const tab = await getActiveTab();
    if (!tab || !tab.id) throw new Error("No active tab");
    const res = await chrome.tabs.sendMessage(tab.id, { type: "PF_INJECT_PROMPT", text });
    if (!res || !res.ok) {
      await navigator.clipboard.writeText(text);
      $("inject-btn").textContent = "Copied. Paste it in the chat.";
    } else {
      $("inject-btn").textContent = "Inserted. Read it, then send.";
    }
    setTimeout(() => { $("inject-btn").textContent = "Insert into chat"; }, 1500);
  } catch (_) {
    await navigator.clipboard.writeText(text);
    $("inject-btn").textContent = "Copied. Paste it in the chat.";
    setTimeout(() => { $("inject-btn").textContent = "Insert into chat"; }, 1500);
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
