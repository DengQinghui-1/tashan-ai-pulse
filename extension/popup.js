"use strict";

const $ = (id) => document.getElementById(id);

function fmtNum(n) {
  n = Number(n) || 0;
  if (n >= 1e6) return (n / 1e6).toFixed(2) + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(1) + "K";
  return String(Math.round(n));
}

function render(st, today) {
  const connected = Boolean(st && st.connected);
  $("statusDot").classList.toggle("on", connected);
  $("statusText").textContent = connected
    ? `已连接 · ${st.display_name || "我的账号"}`
    : "尚未连接账号";
  $("connectBtn").textContent = connected ? "重新同步账号连接" : "一键无感连接我的账号";
  $("syncTime").textContent = st && st.last_sync_at
    ? "已同步 " + new Date(st.last_sync_at).toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
    : "";
  const rec = (st && st.days && st.days[today]) || { input: 0, output: 0, calls: 0 };
  $("todayTokens").textContent = fmtNum((rec.input || 0) + (rec.output || 0));
  $("todayCalls").textContent = String(rec.calls || 0);
}

function refresh() {
  chrome.runtime.sendMessage({ type: "GET_STATE" }, (res) => {
    if (res && res.ok) render(res.state, res.today);
  });
}

$("connectBtn").onclick = () => {
  $("msgBox").textContent = "正在自动识别你的登录态并创建「☁️ 云端浏览器」设备…";
  chrome.runtime.sendMessage({ type: "CONNECT_ACCOUNT" }, (res) => {
    if (res && res.ok) {
      $("msgBox").textContent = "✓ 连接成功！以后使用网页版 AI 将自动无感统计。";
      refresh();
    } else if (res && res.need_login) {
      $("msgBox").textContent = "请先在新打开的官网页面登录一次，再回来点此按钮。";
      chrome.tabs.create({ url: res.login_url });
    } else {
      $("msgBox").textContent = (res && res.error) || "连接失败，请稍后重试。";
    }
  });
};

$("openSpaceBtn").onclick = () => {
  chrome.tabs.create({ url: "https://preview.tashan.ac.cn/quota/#workspace" });
};

$("syncBtn").onclick = () => {
  $("msgBox").textContent = "同步中…";
  chrome.runtime.sendMessage({ type: "SYNC_NOW" }, (res) => {
    $("msgBox").textContent = res && res.ok ? "✓ 已同步至云端看板" : "请先点击上方一键连接账号";
    refresh();
  });
};

refresh();
