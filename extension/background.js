"use strict";

const DEFAULT_SERVER = "https://preview.tashan.ac.cn/quota";
const STORAGE_KEY = "tashan_cloud_state_v1";

function emptyState() {
  return {
    server_url: DEFAULT_SERVER,
    connected: false,
    display_name: "",
    device_id: "",
    device_name: "云端浏览器",
    ingest_token: "",
    last_sync_at: "",
    days: {},
  };
}

async function loadState() {
  const res = await chrome.storage.local.get(STORAGE_KEY);
  return Object.assign(emptyState(), res[STORAGE_KEY] || {});
}

async function saveState(st) {
  await chrome.storage.local.set({ [STORAGE_KEY]: st });
}

function getBeijingToday() {
  const now = new Date();
  const bj = new Date(now.getTime() + (now.getTimezoneOffset() + 480) * 60000);
  return `${bj.getFullYear()}-${String(bj.getMonth() + 1).padStart(2, "0")}-${String(bj.getDate()).padStart(2, "0")}`;
}

function pruneOldDays(days) {
  const keys = Object.keys(days || {}).sort();
  if (keys.length <= 30) return days;
  const keep = {};
  for (const k of keys.slice(-30)) keep[k] = days[k];
  return keep;
}

function buildIngestPayload(st) {
  const today = getBeijingToday();
  const allDays = Object.keys(st.days || {}).sort();
  const last7 = new Set(allDays.slice(-7));

  const sumScope = (filterFn) => {
    let input = 0, output = 0, calls = 0;
    for (const d of allDays) {
      if (!filterFn(d)) continue;
      const rec = st.days[d];
      input += rec.input || 0;
      output += rec.output || 0;
      calls += rec.calls || 0;
    }
    return { input, output, cache_read: 0, total: input + output, calls };
  };

  const byTool = {};
  for (const d of allDays) {
    if (!last7.has(d)) continue;
    const tools = st.days[d].by_tool || {};
    for (const [tid, v] of Object.entries(tools)) {
      if (!byTool[tid]) byTool[tid] = { input: 0, output: 0, cache_read: 0, total: 0, calls: 0 };
      byTool[tid].input += v.input || 0;
      byTool[tid].output += v.output || 0;
      byTool[tid].total += (v.input || 0) + (v.output || 0);
      byTool[tid].calls += v.calls || 0;
    }
  }

  const byDay = allDays.slice(-14).map((d) => {
    const rec = st.days[d];
    return { date: d, input: rec.input || 0, output: rec.output || 0, total: (rec.input || 0) + (rec.output || 0), calls: rec.calls || 0 };
  });

  const activityByDay = allDays.slice(-7).map((d) => {
    const rec = st.days[d];
    return {
      date: d,
      human_min: Number((rec.human_min || 0).toFixed(1)),
      ai_min: Number((rec.ai_min || 0).toFixed(1)),
      ai_only_min: Number(Math.max(0, (rec.ai_min || 0) - (rec.human_min || 0) * 0.4).toFixed(1)),
      turns: rec.calls || 0,
      human_slots: rec.human_slots || new Array(96).fill(0),
      ai_slots: rec.ai_slots || new Array(96).fill(0),
    };
  });

  return {
    platform: "cloud-browser",
    source_kind: "cloud_browser",
    scopes: {
      today: sumScope((d) => d === today),
      "7d": sumScope((d) => last7.has(d)),
      all: sumScope(() => true),
    },
    by_tool: byTool,
    by_day: byDay,
    by_model_7d: Object.entries(byTool).map(([tid, v]) => ({
      model: tid.replace(/^cloud_/, "云端 · "),
      input: v.input,
      output: v.output,
      total: v.total,
      calls: v.calls,
    })),
    activity_by_day: activityByDay,
  };
}

async function syncNow() {
  const st = await loadState();
  if (!st.connected || !st.ingest_token) return { ok: false, error: "not_connected" };
  const base = (st.server_url || DEFAULT_SERVER).replace(/\/+$/, "");
  const payload = buildIngestPayload(st);
  try {
    const r = await fetch(`${base}/api/ingest`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${st.ingest_token}`,
      },
      body: JSON.stringify(payload),
    });
    if (r.ok) {
      st.last_sync_at = new Date().toISOString();
      await saveState(st);
      return { ok: true, last_sync_at: st.last_sync_at };
    }
    return { ok: false, error: `HTTP ${r.status}` };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
}

async function connectAccount(serverUrl) {
  const st = await loadState();
  const base = (serverUrl || st.server_url || DEFAULT_SERVER).replace(/\/+$/, "");
  try {
    const r = await fetch(`${base}/api/my/connect-cloud-device`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ device_name: "云端浏览器" }),
    });
    const d = await r.json().catch(() => ({}));
    if (r.status === 401) {
      return { ok: false, need_login: true, login_url: `${base}/`, error: "请先在浏览器登录「他山之石」账号" };
    }
    if (!r.ok || !d.ingest_token) {
      return { ok: false, error: d.error || `连接失败 (${r.status})` };
    }
    st.server_url = base;
    st.connected = true;
    st.device_id = d.device_id;
    st.device_name = d.device_name || "云端浏览器";
    st.display_name = d.display_name || "";
    st.ingest_token = d.ingest_token;
    await saveState(st);
    await syncNow();
    return { ok: true, state: st };
  } catch (e) {
    return { ok: false, error: `无法连接服务器：${e.message || e}` };
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("tashan_cloud_sync", { periodInMinutes: 1 });
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "tashan_cloud_sync") syncNow();
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || !msg.type) return;
  if (msg.type === "CLOUD_METRIC") {
    (async () => {
      const st = await loadState();
      const day = msg.day || getBeijingToday();
      const slot = Math.max(0, Math.min(95, Number(msg.slot) || 0));
      const tool = String(msg.tool || "cloud_web");
      const rec = st.days[day] || {
        input: 0, output: 0, calls: 0, human_min: 0, ai_min: 0,
        human_slots: new Array(96).fill(0),
        ai_slots: new Array(96).fill(0),
        by_tool: {},
      };
      rec.input += Number(msg.input_tokens) || 0;
      rec.output += Number(msg.output_tokens) || 0;
      rec.calls += Number(msg.calls) || 0;
      rec.human_min += Number(msg.human_min) || 0;
      rec.ai_min += Number(msg.ai_min) || 0;
      if (msg.human_min > 0) rec.human_slots[slot] = (rec.human_slots[slot] || 0) + 1;
      if (msg.ai_min > 0) rec.ai_slots[slot] = (rec.ai_slots[slot] || 0) + 1;
      const tv = rec.by_tool[tool] || { input: 0, output: 0, calls: 0 };
      tv.input += Number(msg.input_tokens) || 0;
      tv.output += Number(msg.output_tokens) || 0;
      tv.calls += Number(msg.calls) || 0;
      rec.by_tool[tool] = tv;
      st.days[day] = rec;
      st.days = pruneOldDays(st.days);
      await saveState(st);
      if (st.connected) syncNow();
      sendResponse({ ok: true });
    })();
    return true;
  }
  if (msg.type === "GET_STATE") {
    loadState().then((st) => sendResponse({ ok: true, state: st, today: getBeijingToday() }));
    return true;
  }
  if (msg.type === "CONNECT_ACCOUNT") {
    connectAccount(msg.server_url).then((res) => sendResponse(res));
    return true;
  }
  if (msg.type === "SYNC_NOW") {
    syncNow().then((res) => sendResponse(res));
    return true;
  }
  if (msg.type === "DISCONNECT") {
    (async () => {
      const st = await loadState();
      st.connected = false;
      st.ingest_token = "";
      await saveState(st);
      sendResponse({ ok: true, state: st });
    })();
    return true;
  }
});
