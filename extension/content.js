// PromptForge Universal AI Chat DOM Scraper & Input Injector (Edge & Chrome)
// Extracts multi-turn conversations from ChatGPT, Claude, Gemini, DeepSeek, Perplexity, Grok, Copilot, or generic chat UIs.

(() => {
  if (window.__PROMPTFORGE_CONTENT_LOADED__) return;
  window.__PROMPTFORGE_CONTENT_LOADED__ = true;

  function detectPlatform() {
    const h = location.hostname.toLowerCase();
    // the site or a subdomain of it: "netflix.com" is not "x.com"
    const on = site => h === site || h.endsWith("." + site);
    if (on("chatgpt.com") || on("openai.com")) return "chatgpt";
    if (on("claude.ai")) return "claude";
    if (on("gemini.google.com")) return "gemini";
    if (on("deepseek.com")) return "deepseek";
    if (on("perplexity.ai")) return "perplexity";
    if (on("grok.com") || on("x.com")) return "grok";
    if (on("copilot.microsoft.com")) return "copilot";
    return "generic";
  }

  function cleanNodeText(el) {
    if (!el) return "";
    const clone = el.cloneNode(true);
    // Strip UI chrome AND hidden DOM elements (anti-Prompt-Injection defense against 0px/opacity:0/hidden spans)
    clone.querySelectorAll(
      "button, svg, style, script, nav, .sr-only, .cdk-visually-hidden, [hidden], [aria-hidden='true'], " +
      "[data-beacon-id='no_auth_login_upsell_banner'], [data-conversation-inline-beacon], [data-message-attribution], " +
      "[style*='display:none'], [style*='display: none'], [style*='visibility:hidden'], " +
      "[style*='opacity:0'], [style*='opacity: 0'], [style*='font-size:0'], [style*='font-size: 0']"
    ).forEach(n => n.remove());
    // A detached clone has no layout, so its text runs paragraphs, headings
    // and code blocks together. Put the line breaks back.
    clone.querySelectorAll(
      "p, div, h1, h2, h3, h4, h5, h6, li, ul, ol, pre, blockquote, table, tr, section, article, header, footer, hr"
    ).forEach(n => { n.prepend("\n"); n.append("\n"); });
    clone.querySelectorAll("br").forEach(n => n.append("\n"));
    clone.querySelectorAll("td, th").forEach(n => n.append(" "));
    const raw = (clone.textContent || "").replace(/\n\s*\n/g, "\n\n").trim();
    // Strip invisible Bidi overrides / zero-width chars
    return raw.replace(/[\u0000-\u0008\u000b-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, "");
  }

  function extractGeminiQueryText(node) {
    // Gemini marks the visible query line aria-hidden and repeats it in a
    // visually-hidden "You said ..." heading. Read the visible lines directly.
    const lines = Array.from(node.querySelectorAll(".query-text-line"));
    if (lines.length === 0) return cleanNodeText(node);
    return lines
      .map(line => (line.textContent || "").trim())
      .filter(Boolean)
      .join("\n")
      .replace(/[\u0000-\u0008\u000b-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, "");
  }

  function scrapeTurns() {
    const platform = detectPlatform();
    const turns = [];

    // Tier 1: ChatGPT / OpenAI role attributes (legacy data-message-author-role, current li[data-message-role])
    const rawRoleNodes = Array.from(document.querySelectorAll("[data-message-author-role], li[data-message-role]"));
    const roleNodes = rawRoleNodes.filter(
      n => !rawRoleNodes.some(o => o !== n && o.contains(n)));
    if (roleNodes.length > 0) {
      roleNodes.forEach(node => {
        const rawRole = (node.getAttribute("data-message-author-role") ||
          node.getAttribute("data-message-role") || "").toLowerCase();
        if (rawRole !== "user" && rawRole !== "assistant") return;
        const text = cleanNodeText(node);
        if (text) turns.push({ role: rawRole, text });
      });
      if (turns.length > 0) return { platform, turns };
    }

    // Tier 2: Claude.ai (.font-user-message / .font-claude-message or data-testid)
    if (platform === "claude") {
      const allClaudeNodes = Array.from(document.querySelectorAll(
        '[data-testid="user-message"], .font-user-message, .font-claude-message, .font-claude-response'
      ));
      const claudeNodes = allClaudeNodes.filter(
        n => !allClaudeNodes.some(o => o !== n && o.contains(n)));
      if (claudeNodes.length > 0) {
        claudeNodes.forEach(node => {
          const isUser = node.matches('[data-testid="user-message"], .font-user-message');
          const text = cleanNodeText(node);
          if (text) turns.push({ role: isUser ? "user" : "assistant", text });
        });
        if (turns.length > 0) return { platform, turns };
      }
    }

    // Tier 3: Gemini (user-query / model-response custom elements)
    if (platform === "gemini") {
      const geminiNodes = document.querySelectorAll("user-query, model-response, .user-query, .model-response");
      if (geminiNodes.length > 0) {
        geminiNodes.forEach(node => {
          const tag = node.tagName.toLowerCase();
          const isUser = tag === "user-query" || node.classList.contains("user-query");
          const text = isUser ? extractGeminiQueryText(node) : cleanNodeText(node);
          if (text) turns.push({ role: isUser ? "user" : "assistant", text });
        });
        if (turns.length > 0) return { platform, turns };
      }
    }

    // Tier 4: Generic heuristic across DeepSeek, Perplexity, Grok, Copilot, or custom web chats
    // Nested containers can both match the class heuristic (wrapper + inner bubble) —
    // keep only top-most matches so a turn is never counted twice.
    const rawCandidates = Array.from(document.querySelectorAll(
      '[class*="user-message"], [class*="assistant-message"], [class*="bot-message"], [data-role="user"], [data-role="assistant"]'
    ));
    const genericCandidates = rawCandidates.filter(
      n => !rawCandidates.some(o => o !== n && o.contains(n)));
    if (genericCandidates.length > 0) {
      genericCandidates.forEach(node => {
        const cls = ((node.className || "") + " " + (node.getAttribute("data-role") || "")).toLowerCase();
        const isUser = cls.includes("user") || cls.includes("human");
        const text = cleanNodeText(node);
        if (text) turns.push({ role: isUser ? "user" : "assistant", text });
      });
      if (turns.length > 0) return { platform, turns };
    }

    // Tier 5: Fallback to explicit user text selection, or main container ONLY on known AI platforms (never full-body scrape generic/localhost tabs)
    const sel = window.getSelection ? String(window.getSelection()).trim() : "";
    if (sel) {
      return { platform, turns: [], transcript: sel };
    }
    if (platform !== "generic") {
      const mainEl = document.querySelector("main, [role='main']");
      if (mainEl) {
        const rawText = cleanNodeText(mainEl).slice(-25000);
        return { platform, turns: [], transcript: rawText };
      }
    }
    return { platform, turns: [], transcript: "" };
  }

  function injectIntoChatInput(text) {
    // 1. ProseMirror / ContentEditable (ChatGPT, Claude, Gemini, Perplexity)
    const editables = [
      document.querySelector("#prompt-textarea"),
      document.querySelector("div.ProseMirror[contenteditable='true']"),
      document.querySelector("rich-textarea div[contenteditable='true']"),
      document.querySelector("div[contenteditable='true'][role='textbox']"),
      document.querySelector("div[contenteditable='true']")
    ].filter(Boolean);

    for (const el of editables) {
      if (el.tagName === "TEXTAREA") {
        el.focus();
        el.value = text;
        el.dispatchEvent(new Event("input", { bubbles: true }));
        return { ok: true, method: "textarea" };
      }
      el.focus();
      // Select existing contents and replace via execCommand or paragraph injection
      document.execCommand("selectAll", false, null);
      const inserted = document.execCommand("insertText", false, text);
      if (!inserted) {
        el.innerHTML = "";
        text.split("\n").forEach(line => {
          const p = document.createElement("p");
          p.textContent = line || "\u200B";
          el.appendChild(p);
        });
        el.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: text }));
      }
      return { ok: true, method: "contenteditable" };
    }

    // 2. Standard <textarea> fallback (DeepSeek, Grok, localhost /next)
    const textareas = Array.from(document.querySelectorAll("textarea:not([disabled])"));
    if (textareas.length > 0) {
      const ta = textareas[textareas.length - 1];
      ta.focus();
      const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value")?.set;
      if (nativeSetter) {
        nativeSetter.call(ta, text);
      } else {
        ta.value = text;
      }
      ta.dispatchEvent(new Event("input", { bubbles: true }));
      ta.dispatchEvent(new Event("change", { bubbles: true }));
      return { ok: true, method: "textarea" };
    }

    return { ok: false, error: "Could not find an active chat input box on this page." };
  }

  // Listen for Popup / SidePanel requests
  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (!msg) return;
    if (msg.type === "PF_SCRAPE_CHAT") {
      sendResponse({ ok: true, ...scrapeTurns() });
      return true;
    }
    if (msg.type === "PF_INJECT_PROMPT") {
      sendResponse(injectIntoChatInput(msg.text || ""));
      return true;
    }
  });
})();
