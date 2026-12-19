(() => {
  "use strict";

  // Privacy-First Cloud AI Local Counter
  // Strictly counts ONLY character-length estimated tokens and timestamps locally in RAM.
  // NEVER stores, logs, or transmits any prompt or response text.

  const HOST = location.hostname.toLowerCase();
  const TOOL_MAP = [
    ["chatgpt.com", "cloud_chatgpt"],
    ["chat.openai.com", "cloud_chatgpt"],
    ["claude.ai", "cloud_claude"],
    ["gemini.google.com", "cloud_gemini"],
    ["deepseek.com", "cloud_deepseek"],
    ["kimi.", "cloud_kimi"],
    ["doubao.com", "cloud_doubao"],
    ["aliyun.com", "cloud_qwen"],
    ["perplexity.ai", "cloud_perplexity"],
  ];

  const found = TOOL_MAP.find(([k]) => HOST.includes(k));
  if (!found) return;
  const TOOL_ID = found[1];

  function estimateTokensFromLen(text) {
    if (!text) return 0;
    const s = String(text).trim();
    if (!s) return 0;
    let cjk = 0;
    for (let i = 0; i < s.length; i++) {
      if (s.charCodeAt(i) > 0x2e80) cjk++;
    }
    const ascii = s.length - cjk;
    return Math.max(1, Math.round(cjk * 0.65 + ascii * 0.28));
  }

  function beijingDayAndSlot() {
    const now = new Date();
    const bj = new Date(now.getTime() + (now.getTimezoneOffset() + 480) * 60000);
    const y = bj.getFullYear();
    const m = String(bj.getMonth() + 1).padStart(2, "0");
    const d = String(bj.getDate()).padStart(2, "0");
    const slot = Math.min(95, Math.floor((bj.getHours() * 60 + bj.getMinutes()) / 15));
    return { day: `${y}-${m}-${d}`, slot };
  }

  function sendMetric(payload) {
    try {
      chrome.runtime.sendMessage({ type: "CLOUD_METRIC", ...payload });
    } catch {}
  }

  // 1) Detect human prompt submission (Enter without Shift or clicking Send)
  let lastSubmitTs = 0;
  function captureInputEl(el) {
    if (!el) return "";
    if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") return el.value || "";
    if (el.isContentEditable) return el.innerText || el.textContent || "";
    return "";
  }

  function findActivePromptText() {
    const active = document.activeElement;
    const t1 = captureInputEl(active);
    if (t1.trim()) return t1;
    const candidates = document.querySelectorAll('textarea, div[contenteditable="true"][role="textbox"], div[contenteditable="true"]');
    for (const c of candidates) {
      const t = captureInputEl(c);
      if (t.trim()) return t;
    }
    return "";
  }

  function onHumanSubmit(rawText) {
    const now = Date.now();
    if (now - lastSubmitTs < 800) return;
    lastSubmitTs = now;
    const inTok = estimateTokensFromLen(rawText) || 24;
    const { day, slot } = beijingDayAndSlot();
    sendMetric({
      tool: TOOL_ID,
      day,
      slot,
      input_tokens: inTok,
      output_tokens: 0,
      calls: 1,
      human_min: 1.0,
      ai_min: 0,
    });
    startAiStreamWatch();
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      const txt = findActivePromptText();
      if (txt.trim().length > 0) onHumanSubmit(txt);
    }
  }, true);

  document.addEventListener("click", (e) => {
    const btn = e.target && e.target.closest && e.target.closest('button, [role="button"]');
    if (!btn) return;
    const label = ((btn.getAttribute("aria-label") || "") + " " + (btn.innerText || "")).toLowerCase();
    if (/send|submit|发送|提交|提问/.test(label)) {
      const txt = findActivePromptText();
      if (txt.trim().length > 0) onHumanSubmit(txt);
    }
  }, true);

  // 2) Lightweight AI streaming response observer (measures delta length + duration only)
  let watchTimer = null;
  let streamStartTs = 0;
  let lastBodyLen = 0;
  let deltaChars = 0;
  let idleTicks = 0;

  function currentMainLength() {
    const root = document.querySelector("main") || document.body;
    return root ? (root.innerText || "").length : 0;
  }

  function startAiStreamWatch() {
    if (watchTimer) clearInterval(watchTimer);
    streamStartTs = Date.now();
    lastBodyLen = currentMainLength();
    deltaChars = 0;
    idleTicks = 0;

    watchTimer = setInterval(() => {
      const curLen = currentMainLength();
      const diff = curLen - lastBodyLen;
      if (diff > 2) {
        deltaChars += diff;
        lastBodyLen = curLen;
        idleTicks = 0;
      } else {
        idleTicks++;
      }
      const elapsedSec = (Date.now() - streamStartTs) / 1000;
      if (idleTicks >= 4 || elapsedSec >= 90) {
        clearInterval(watchTimer);
        watchTimer = null;
        if (deltaChars > 8) {
          const outTok = Math.max(12, Math.round(deltaChars * 0.48));
          const aiMin = Math.max(0.25, Math.min(15, Number((elapsedSec / 60).toFixed(2))));
          const { day, slot } = beijingDayAndSlot();
          sendMetric({
            tool: TOOL_ID,
            day,
            slot,
            input_tokens: 0,
            output_tokens: outTok,
            calls: 0,
            human_min: 0,
            ai_min: aiMin,
          });
        }
      }
    }, 1000);
  }
})();
