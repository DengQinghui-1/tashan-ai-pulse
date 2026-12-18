#!/usr/bin/env python3
"""Standalone AI Quota & Multi-Device Token Monitor Server (Tashan).

Decoupled from any individual digital employee. Tracks token consumption and
remaining account quotas across a Google Family Group / multi-device pool:
  Account (Member) -> Device (Mac / Windows / Linux / AUP) -> Model

Zero external dependencies (Python 3 standard library only).
"""
from __future__ import annotations

import argparse
import base64
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sys
import threading
import time
from typing import Any
from urllib.parse import urlparse


CST = timezone(timedelta(hours=8))
APP_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = Path(os.environ.get("QUOTA_MONITOR_DATA_DIR", str(Path.home() / "quota-monitor-data")))
SESSION_COOKIE = "tashan_quota_session"
SESSION_TTL_SECONDS = 7 * 86400

_LOGIN_FAILS: dict[str, list[float]] = defaultdict(list)
_LOGIN_LOCK = threading.Lock()
_STORE_LOCK = threading.Lock()


def now_iso() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def load_or_create_secret(path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raw = path.read_text(encoding="utf-8").strip()
        if len(raw) >= 32:
            return raw.encode("utf-8")
    key = secrets.token_hex(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key + "\n")
    return key.encode("utf-8")


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    s = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), s.encode("utf-8"), 200_000)
    return s, dk.hex()


def verify_password(password: str, salt: str, expected_hex: str) -> bool:
    _, actual = hash_password(password, salt)
    return hmac.compare_digest(actual, expected_hex)


def atomic_write_json(path: Path, data: Any, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def sign_session(secret: bytes, username: str, display_name: str, role: str) -> str:
    payload = {"u": username, "n": display_name, "r": role, "exp": int(time.time()) + SESSION_TTL_SECONDS}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(secret, b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session(secret: bytes, token: str) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    b64, sig = token.rsplit(".", 1)
    expected = hmac.new(secret, b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    pad = "=" * (-len(b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64 + pad).decode("utf-8"))
    except Exception:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


def sanitize_id(raw: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw.strip().lower()).strip("-")
    return s[:48] or f"dev-{secrets.token_hex(3)}"


def empty_bucket() -> dict[str, int]:
    return {"calls": 0, "input": 0, "output": 0, "thinking": 0, "cache_read": 0}


def add_bucket(dst: dict[str, int], src: dict[str, Any]) -> None:
    dst["calls"] += int(src.get("calls") or src.get("runs") or 0)
    dst["input"] += int(src.get("input") or 0)
    dst["output"] += int(src.get("output") or 0)
    dst["thinking"] += int(src.get("thinking") or 0)
    dst["cache_read"] += int(src.get("cache_read") or 0)


def build_dashboard(data_dir: Path, include_tokens: bool = False) -> dict[str, Any]:
    registry_path = data_dir / "registry.json"
    reports_dir = data_dir / "reports"
    registry = read_json(registry_path, {"devices": {}})
    reg_devices: dict[str, dict[str, Any]] = registry.get("devices") or {}

    now = datetime.now(CST)
    totals = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
    totals_by_tool: dict[str, dict[str, dict[str, int]]] = defaultdict(
        lambda: {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
    )
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_model_7d: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    accounts_map: dict[str, dict[str, Any]] = {}
    all_devices_out: list[dict[str, Any]] = []

    active_devices = 0

    for dev_id, meta in reg_devices.items():
        report = read_json(reports_dir / f"{dev_id}.json", {})
        scopes = report.get("scopes") or {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
        updated_at = str(report.get("updated_at") or "")
        online = False
        stale_minutes = None
        if updated_at:
            try:
                dt = datetime.fromisoformat(updated_at)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=CST)
                diff = (now - dt).total_seconds()
                stale_minutes = max(0, int(diff // 60))
                online = diff <= 1200  # active if synced within 20 min
            except Exception:
                pass
        if online:
            active_devices += 1

        for sc in ("today", "7d", "all"):
            add_bucket(totals[sc], scopes.get(sc) or {})

        rep_by_tool = report.get("by_tool") or {}
        if not rep_by_tool and (scopes.get("all", {}).get("input", 0) or scopes.get("all", {}).get("output", 0)):
            rep_by_tool = {"antigravity": scopes}
        for tname, tscopes in rep_by_tool.items():
            if not isinstance(tscopes, dict):
                continue
            for sc in ("today", "7d", "all"):
                add_bucket(totals_by_tool[tname][sc], tscopes.get(sc) or {})

        for drow in report.get("by_day") or []:
            day = str(drow.get("date") or "")
            if day and day != "unknown":
                add_bucket(by_day[day], drow)

        for mrow in report.get("by_model_7d") or []:
            mname = str(mrow.get("model") or "unknown")
            add_bucket(by_model_7d[mname], mrow)

        acct_id = str(meta.get("account_id") or "default")
        acct_name = str(meta.get("account_name") or acct_id)
        acct_email = str(meta.get("account_email") or "")
        # member_type: human | agent (backward compat with legacy account_type)
        member_type = str(meta.get("member_type") or ("agent" if meta.get("account_type") == "agent" else "human"))
        quota_sources = meta.get("quota_sources") if isinstance(meta.get("quota_sources"), dict) else {}

        if acct_id not in accounts_map:
            accounts_map[acct_id] = {
                "account_id": acct_id,
                "account_name": acct_name,
                "account_email": acct_email,
                "member_type": member_type,
                "scopes": {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()},
                "by_tool": {},
                "quota": {},
                "quota_updated_at": "",
                "online_devices": 0,
                "devices": [],
            }

        acct = accounts_map[acct_id]
        for sc in ("today", "7d", "all"):
            add_bucket(acct["scopes"][sc], scopes.get(sc) or {})
        for tname, tscopes in rep_by_tool.items():
            if not isinstance(tscopes, dict):
                continue
            if tname not in acct["by_tool"]:
                acct["by_tool"][tname] = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
            for sc in ("today", "7d", "all"):
                add_bucket(acct["by_tool"][tname][sc], tscopes.get(sc) or {})
        if online:
            acct["online_devices"] += 1

        # Prefer freshest quota snapshot reported by any device under this account
        rep_quota = report.get("quota") or {}
        if rep_quota and (not acct["quota_updated_at"] or updated_at >= acct["quota_updated_at"]):
            acct["quota"] = rep_quota
            acct["quota_updated_at"] = updated_at

        dev_item: dict[str, Any] = {
            "device_id": dev_id,
            "device_name": str(meta.get("device_name") or dev_id),
            "account_id": acct_id,
            "account_name": acct_name,
            "member_type": member_type,
            "platform": str(report.get("platform") or meta.get("platform") or ""),
            "source_kind": str(report.get("source_kind") or meta.get("source_kind") or "antigravity"),
            "updated_at": updated_at,
            "online": online,
            "stale_minutes": stale_minutes,
            "scopes": scopes,
            "by_tool": rep_by_tool,
            "quota_sources": quota_sources,
            "quota": rep_quota,
        }
        if include_tokens:
            dev_item["ingest_token"] = meta.get("ingest_token", "")
        acct["devices"].append(dev_item)
        all_devices_out.append(dev_item)

    # Derived secondary view: aggregate by shared quota source (only non-self sources)
    by_quota_source: dict[str, dict[str, Any]] = {}
    for dev in all_devices_out:
        qs_map = dev.get("quota_sources") or {}
        for tname, tscopes in (dev.get("by_tool") or {}).items():
            src_label = str(qs_map.get(tname) or "").strip()
            if not src_label or src_label in ("self", "本人"):
                continue
            if src_label not in by_quota_source:
                by_quota_source[src_label] = {
                    "source": src_label,
                    "members": set(),
                    "scopes": {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()},
                }
            by_quota_source[src_label]["members"].add(dev["account_name"])
            for sc in ("today", "7d", "all"):
                add_bucket(by_quota_source[src_label]["scopes"][sc], (tscopes or {}).get(sc) or {})

    quota_source_list = [
        {
            "source": v["source"],
            "members": sorted(v["members"]),
            "scopes": v["scopes"],
        }
        for v in sorted(
            by_quota_source.values(),
            key=lambda x: x["scopes"]["7d"]["input"] + x["scopes"]["7d"]["output"],
            reverse=True,
        )
    ]

    accounts_list = list(accounts_map.values())
    for a in accounts_list:
        a["devices"].sort(key=lambda d: (d["scopes"].get("7d", {}).get("input", 0) + d["scopes"].get("7d", {}).get("output", 0)), reverse=True)
    accounts_list.sort(
        key=lambda a: (
            1 if a["member_type"] == "agent" else 0,
            -(a["scopes"]["7d"]["input"] + a["scopes"]["7d"]["output"]),
        )
    )

    days_list = [{"date": k, **by_day[k]} for k in sorted(by_day.keys())[-14:]]
    models_list = [
        {"model": k, **v}
        for k, v in sorted(by_model_7d.items(), key=lambda kv: kv[1]["input"] + kv[1]["output"], reverse=True)[:10]
    ]

    return {
        "server_time": now_iso(),
        "summary": {
            "accounts_count": len(accounts_list),
            "devices_count": len(all_devices_out),
            "online_devices": active_devices,
            "totals": totals,
            "by_tool": {k: v for k, v in totals_by_tool.items()},
        },
        "accounts": accounts_list,
        "by_quota_source": quota_source_list,
        "by_day": days_list,
        "by_model_7d": models_list,
    }


def load_invites(data_dir: Path) -> list[dict[str, Any]]:
    inv_file = data_dir / "invite.json"
    data = read_json(inv_file, {})
    codes = data.get("codes")
    if isinstance(codes, list) and codes:
        return codes
    legacy = str(data.get("invite_code") or "").strip()
    if len(legacy) >= 8:
        entries = [{"code": legacy, "label": "默认邀请码", "uses": 0, "created_at": data.get("updated_at") or now_iso()}]
    else:
        entries = [{"code": "TS-" + secrets.token_hex(4).upper(), "label": "默认邀请码", "uses": 0, "created_at": now_iso()}]
    atomic_write_json(inv_file, {"codes": entries, "updated_at": now_iso()})
    return entries


def load_or_create_invite(data_dir: Path) -> str:
    return str(load_invites(data_dir)[0]["code"])


def add_invites(data_dir: Path, count: int = 5, label: str = "家庭组邀请码") -> list[dict[str, Any]]:
    inv_file = data_dir / "invite.json"
    entries = load_invites(data_dir)
    existing = {str(e.get("code", "")).upper() for e in entries}
    created: list[dict[str, Any]] = []
    for _ in range(max(1, min(count, 50))):
        while True:
            code = "TS-" + secrets.token_hex(4).upper()
            if code not in existing:
                existing.add(code)
                break
        item = {"code": code, "label": label, "uses": 0, "created_at": now_iso()}
        entries.append(item)
        created.append(item)
    atomic_write_json(inv_file, {"codes": entries, "updated_at": now_iso()})
    return created


def reset_invite(data_dir: Path) -> str:
    inv_file = data_dir / "invite.json"
    code = "TS-" + secrets.token_hex(4).upper()
    entries = [{"code": code, "label": "默认邀请码", "uses": 0, "created_at": now_iso()}]
    atomic_write_json(inv_file, {"codes": entries, "updated_at": now_iso()})
    return code


def render_join_markdown(base_url: str) -> str:
    return f"""# 他山 AI 额度监控 · 智能体交互式接入协议

你是用户本机的 AI 智能体。**重要原则：不要在未经用户确认前直接上传任何数据！**
请严格按以下「两轮轻量交互」流程陪用户完成设置，让用户全程知情、安心且有参与感。

---

## 第一轮：先审代码 + 主动透明说明 + 一次性确认设置（本轮禁止上传！）

1. **下载并阅读脚本源码**：
   - 下载 `{base_url}agent.py` 到 `~/.tashan-quota/agent.py`（Windows 放到 `$HOME\\.tashan-quota\\agent.py`）。
   - 亲自阅读一遍该脚本源码，确认其行为。
2. **本地试跑 `--dry-run`（不发网络请求）**：
   - macOS / Linux：`python3 ~/.tashan-quota/agent.py --server "{base_url}api/ingest" --token "dry-run" --dry-run`
   - Windows PowerShell：`python "$HOME\\.tashan-quota\\agent.py" --server "{base_url}api/ingest" --token "dry-run" --dry-run`
3. **在聊天框里主动向用户汇报，并一次性询问 4 个设置项（等用户回复后再继续！）**：
   - **主动说明隐私边界**（自然、清晰地告诉用户）：
     - 这个脚本是纯 Python 明文开源的，你已经亲自读过并跑了 `--dry-run`；
     - **只统计并上传什么**：本机 Antigravity / Codex / Claude Code 的纯数字 Token 计数（`input` / `output` / `cache_read`）、模型名、日期（`YYYY-MM-DD`）、系统类型及可选 `agy usage` 剩余百分比（顺手把刚才 `--dry-run` 看到的近 7 天纯数字概览展示给用户看）；
     - **绝不读取、绝不上传什么**：**不会**上传任何聊天记录、提示词、代码、文件路径、项目名，也**不会**上传你的真实电脑主机名。
   - **主动在聊天框里请用户确认/自定义以下信息**（一次问齐，用户也可以直接说“默认/随机”）：
     1. **展示昵称/代号**：你在面板里想叫什么名字？（可用昵称，不强求真名）
     2. **设备自定义代号**：想给当前这台电脑起个什么好玩的代号？（例如「炼丹炉」「主力 Mac」，绝不暴露真实主机名）
     3. **监控台登录账号与密码**：想自己设置成什么账号和密码？（也可以直接回复「帮我随机生成」，之后随时都能在网页右上角改密）
     4. **确认授权**：是否确认按以上配置完成接入并开启每 5 分钟静默同步？

---

## 第二轮：获得用户明确确认后，自动完成接入并汇报

1. **调用自助注册接口** `POST {base_url}api/join`（使用用户确认的设置，**不要传真实主机名**）：
```json
{{
  "invite_code": "<用户提供的邀请码>",
  "member_name": "<用户自选的展示昵称>",
  "device_name": "<用户自选的设备代号>",
  "username": "<可选，用户自设的登录账号；留空则自动生成>",
  "password": "<可选，用户自设的登录密码（>=6位）；留空则自动生成>",
  "account_type": "family",
  "platform": "<darwin|win32|linux>"
}}
```
   - 若返回 `409`（账号名已被占用），告知用户换一个账号名再试；
   - 成功返回 `device.ingest_token` 和 `viewer_account`（含最终生效的 `username`，若为自动生成还会返回初始 `password`）。

2. **执行首次上报**（验证返回 `OK (200)`）：
   - macOS / Linux：`python3 ~/.tashan-quota/agent.py --server "{base_url}api/ingest" --token "<ingest_token>" --fetch-quota`
   - Windows PowerShell：`python "$HOME\\.tashan-quota\\agent.py" --server "{base_url}api/ingest" --token "<ingest_token>" --fetch-quota`

3. **配置每 5 分钟静默自动同步**：
   - **macOS**：写入并加载 `~/Library/LaunchAgents/cn.ac.tashan.quota-sync.plist`（`StartInterval=300`，`RunAtLoad=true`）或 `crontab`（`*/5 * * * *`）；
   - **Linux**：写入 `crontab`（`*/5 * * * *`）或 `systemd --user` timer；
   - **Windows**：用 `schtasks /Create /F /SC MINUTE /MO 5 /TN "TashanQuotaSync" ...` 创建计划任务。

4. **向用户汇报完成结果**：
   - 确认首次上报成功，已覆盖本机 Antigravity / Codex / Claude Code；
   - 给出监控台地址 `{base_url}`、用户刚设好（或自动生成）的登录账号与密码（若是自动生成的密码，提醒登录后可点右上角「改密」修改）；
   - 告知用户在网页上可以切换到 **「我的面板」** 查看个人各工具消耗占比，也能随时给设备改代号。
"""


def make_handler(secret: bytes, data_dir: Path, secure_cookie: bool):
    users_file = data_dir / "users.json"
    registry_file = data_dir / "registry.json"
    reports_dir = data_dir / "reports"
    index_path = APP_DIR / "index.html"
    agent_path = APP_DIR / "agent.py"

    class QuotaHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            sys.stderr.write(f"[{datetime.now(CST).strftime('%H:%M:%S')}] {self.address_string()} {format % args}\n")

        def client_ip(self) -> str:
            xff = self.headers.get("X-Forwarded-For", "")
            return xff.split(",")[0].strip() if xff else self.client_address[0]

        def send_common_headers(self) -> None:
            self.send_header("X-Robots-Tag", "noindex, nofollow")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "same-origin")

        def send_json(self, status: int, data: Any, extra_headers: list[tuple[str, str]] | None = None) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_common_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            for k, v in extra_headers or []:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def get_current_user(self) -> dict[str, Any] | None:
            raw_cookie = self.headers.get("Cookie", "")
            if not raw_cookie:
                return None
            c = cookies.SimpleCookie()
            try:
                c.load(raw_cookie)
            except Exception:
                return None
            if SESSION_COOKIE not in c:
                return None
            return verify_session(secret, c[SESSION_COOKIE].value)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/healthz":
                self.send_json(200, {"ok": True, "ts": now_iso()})
                return
            if path == "/agent.py":
                if not agent_path.exists():
                    self.send_json(404, {"error": "agent.py missing"})
                    return
                body = agent_path.read_bytes()
                self.send_response(200)
                self.send_common_headers()
                self.send_header("Content-Type", "text/x-python; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path in ("/join.md", "/JOIN.md"):
                host = self.headers.get("Host") or "preview.tashan.ac.cn"
                proto = self.headers.get("X-Forwarded-Proto") or "https"
                base = f"{proto}://{host}/quota/"
                body = render_join_markdown(base).encode("utf-8")
                self.send_response(200)
                self.send_common_headers()
                self.send_header("Content-Type", "text/markdown; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path in ("/", "/index.html"):
                if not index_path.exists():
                    self.send_json(500, {"error": "index.html missing"})
                    return
                body = index_path.read_bytes()
                self.send_response(200)
                self.send_common_headers()
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/me":
                user = self.get_current_user()
                if not user:
                    self.send_json(401, {"authenticated": False})
                    return
                ureg = read_json(users_file, {"users": {}}).get("users") or {}
                urec = ureg.get(str(user.get("u") or "").lower()) or {}
                self.send_json(
                    200,
                    {
                        "authenticated": True,
                        "username": user.get("u"),
                        "display_name": urec.get("display_name") or user.get("n"),
                        "role": user.get("r"),
                        "account_id": urec.get("account_id") or "",
                    },
                )
                return
            if path == "/api/dashboard":
                user = self.get_current_user()
                if not user:
                    self.send_json(401, {"error": "unauthorized"})
                    return
                is_admin = user.get("r") == "admin"
                dash = build_dashboard(data_dir, include_tokens=is_admin)
                ureg = read_json(users_file, {"users": {}}).get("users") or {}
                urec = ureg.get(str(user.get("u") or "").lower()) or {}
                dash["my_account_id"] = urec.get("account_id") or ""
                if is_admin:
                    invs = load_invites(data_dir)
                    dash["invite_code"] = invs[0]["code"]
                    dash["invite_codes"] = invs
                self.send_json(200, dash)
                return
            self.send_json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length") or 0)
            if length > 262_144:
                self.send_json(413, {"error": "payload_too_large"})
                return
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw_body.decode("utf-8")) if raw_body else {}
            except Exception:
                self.send_json(400, {"error": "invalid_json"})
                return

            if path == "/api/ingest":
                auth = self.headers.get("Authorization", "")
                token = auth[7:].strip() if auth.startswith("Bearer ") else str(body.get("token") or "").strip()
                if not token:
                    self.send_json(401, {"error": "missing_token"})
                    return
                with _STORE_LOCK:
                    registry = read_json(registry_file, {"devices": {}})
                    devices = registry.get("devices") or {}
                    matched_id = None
                    for did, meta in devices.items():
                        if meta.get("ingest_token") and hmac.compare_digest(str(meta["ingest_token"]), token):
                            matched_id = did
                            break
                    if not matched_id:
                        self.send_json(403, {"error": "invalid_token"})
                        return
                    # Store sanitized numbers-only report
                    clean_report = {
                        "device_id": matched_id,
                        "platform": str(body.get("platform") or "")[:40],
                        "source_kind": str(body.get("source_kind") or "multi_ai")[:40],
                        "updated_at": now_iso(),
                        "scopes": body.get("scopes") or {},
                        "by_tool": body.get("by_tool") or {},
                        "by_day": (body.get("by_day") or [])[-14:],
                        "by_model_7d": (body.get("by_model_7d") or [])[:12],
                        "quota": body.get("quota") or {},
                    }
                    atomic_write_json(reports_dir / f"{matched_id}.json", clean_report)
                self.send_json(200, {"ok": True, "device_id": matched_id, "received_at": clean_report["updated_at"]})
                return

            if path == "/api/register":
                ip = self.client_ip()
                now = time.time()
                with _LOGIN_LOCK:
                    _LOGIN_FAILS[ip] = [t for t in _LOGIN_FAILS[ip] if now - t < 60]
                    if len(_LOGIN_FAILS[ip]) >= 10:
                        self.send_json(429, {"error": "请求过于频繁，请 1 分钟后再试"})
                        return
                code = str(body.get("invite_code") or "").strip().upper()
                invs = load_invites(data_dir)
                matched_inv = next((e for e in invs if hmac.compare_digest(code, str(e.get("code", "")).upper())), None)
                if not code or not matched_inv:
                    with _LOGIN_LOCK:
                        _LOGIN_FAILS[ip].append(now)
                    self.send_json(403, {"error": "邀请码无效或已失效，请联系管理员"})
                    return
                username = sanitize_id(str(body.get("username") or ""))
                display_name = str(body.get("display_name") or username).strip()[:40]
                password = str(body.get("password") or "")
                if len(username) < 2 or len(username) > 24:
                    self.send_json(400, {"error": "账号名需为 2–24 位字母、数字或下划线"})
                    return
                if len(password) < 6:
                    self.send_json(400, {"error": "密码至少需要 6 位"})
                    return
                with _STORE_LOCK:
                    ureg = read_json(users_file, {"users": {}})
                    users = ureg.setdefault("users", {})
                    if username in users:
                        self.send_json(409, {"error": "该账号名已被注册，请换一个"})
                        return
                    salt, digest = hash_password(password)
                    users[username] = {
                        "display_name": display_name,
                        "role": "viewer",
                        "salt": salt,
                        "password_hash": digest,
                        "updated_at": now_iso(),
                    }
                    atomic_write_json(users_file, ureg)
                    invs_latest = load_invites(data_dir)
                    for e in invs_latest:
                        if str(e.get("code", "")).upper() == code:
                            e["uses"] = int(e.get("uses") or 0) + 1
                            e["last_used_at"] = now_iso()
                            break
                    atomic_write_json(data_dir / "invite.json", {"codes": invs_latest, "updated_at": now_iso()})
                token = sign_session(secret, username, display_name, "viewer")
                cookie_parts = [f"{SESSION_COOKIE}={token}", "Path=/", f"Max-Age={SESSION_TTL_SECONDS}", "HttpOnly", "SameSite=Lax"]
                if secure_cookie:
                    cookie_parts.append("Secure")
                self.send_json(
                    200,
                    {"authenticated": True, "username": username, "display_name": display_name, "role": "viewer"},
                    extra_headers=[("Set-Cookie", "; ".join(cookie_parts))],
                )
                return

            if path == "/api/change-password":
                user = self.get_current_user()
                if not user:
                    self.send_json(401, {"error": "请先登录"})
                    return
                old_pw = str(body.get("old_password") or "")
                new_pw = str(body.get("new_password") or "")
                if len(new_pw) < 6:
                    self.send_json(400, {"error": "新密码至少需要 6 位"})
                    return
                uname = str(user.get("u") or "").strip().lower()
                with _STORE_LOCK:
                    ureg = read_json(users_file, {"users": {}})
                    users = ureg.get("users") or {}
                    rec = users.get(uname)
                    if not rec or not verify_password(old_pw, rec.get("salt", ""), rec.get("password_hash", "")):
                        self.send_json(403, {"error": "当前密码不正确"})
                        return
                    salt, digest = hash_password(new_pw)
                    rec["salt"] = salt
                    rec["password_hash"] = digest
                    rec["updated_at"] = now_iso()
                    atomic_write_json(users_file, ureg)
                self.send_json(200, {"ok": True})
                return

            if path == "/api/login":
                ip = self.client_ip()
                now = time.time()
                with _LOGIN_LOCK:
                    _LOGIN_FAILS[ip] = [t for t in _LOGIN_FAILS[ip] if now - t < 60]
                    if len(_LOGIN_FAILS[ip]) >= 10:
                        self.send_json(429, {"error": "尝试次数过多，请 1 分钟后再试"})
                        return
                username = str(body.get("username") or "").strip().lower()
                password = str(body.get("password") or "")
                users = (read_json(users_file, {"users": {}}).get("users")) or {}
                rec = users.get(username)
                if not rec or not verify_password(password, rec.get("salt", ""), rec.get("password_hash", "")):
                    with _LOGIN_LOCK:
                        _LOGIN_FAILS[ip].append(now)
                    self.send_json(401, {"error": "账号或密码错误"})
                    return
                token = sign_session(secret, username, rec.get("display_name", username), rec.get("role", "viewer"))
                cookie_parts = [
                    f"{SESSION_COOKIE}={token}",
                    "Path=/",
                    f"Max-Age={SESSION_TTL_SECONDS}",
                    "HttpOnly",
                    "SameSite=Lax",
                ]
                if secure_cookie:
                    cookie_parts.append("Secure")
                self.send_json(
                    200,
                    {"authenticated": True, "username": username, "display_name": rec.get("display_name", username), "role": rec.get("role", "viewer")},
                    extra_headers=[("Set-Cookie", "; ".join(cookie_parts))],
                )
                return

            if path == "/api/logout":
                cookie_parts = [f"{SESSION_COOKIE}=", "Path=/", "Max-Age=0", "HttpOnly", "SameSite=Lax"]
                if secure_cookie:
                    cookie_parts.append("Secure")
                self.send_json(200, {"ok": True}, extra_headers=[("Set-Cookie", "; ".join(cookie_parts))])
                return

            if path == "/api/join":
                ip = self.client_ip()
                now = time.time()
                with _LOGIN_LOCK:
                    _LOGIN_FAILS[ip] = [t for t in _LOGIN_FAILS[ip] if now - t < 60]
                    if len(_LOGIN_FAILS[ip]) >= 10:
                        self.send_json(429, {"error": "请求过于频繁，请 1 分钟后再试"})
                        return
                code = str(body.get("invite_code") or "").strip().upper()
                invs = load_invites(data_dir)
                matched_inv = next((e for e in invs if hmac.compare_digest(code, str(e.get("code", "")).upper())), None)
                if not code or not matched_inv:
                    with _LOGIN_LOCK:
                        _LOGIN_FAILS[ip].append(now)
                    self.send_json(403, {"error": "邀请码无效或已重置，请联系管理员获取最新邀请码"})
                    return
                with _STORE_LOCK:
                    invs_latest = load_invites(data_dir)
                    for e in invs_latest:
                        if str(e.get("code", "")).upper() == code:
                            e["uses"] = int(e.get("uses") or 0) + 1
                            e["last_used_at"] = now_iso()
                            break
                    atomic_write_json(data_dir / "invite.json", {"codes": invs_latest, "updated_at": now_iso()})

                member_name = str(body.get("member_name") or body.get("account_name") or "").strip()
                device_name = str(body.get("device_name") or "").strip()
                if not member_name:
                    member_name = "探索者-" + secrets.token_hex(2).upper()
                if not device_name:
                    device_name = "设备-" + secrets.token_hex(2).upper()
                account_email = str(body.get("account_email") or "").strip()
                account_type = "owner" if body.get("account_type") == "owner" else "family"
                custom_username = str(body.get("username") or "").strip()
                custom_password = str(body.get("password") or "")
                if custom_password and len(custom_password) < 6:
                    self.send_json(400, {"error": "自定义密码至少需要 6 位"})
                    return

                uname_base = sanitize_id(custom_username) if custom_username else sanitize_id(
                    str(body.get("account_id") or account_email.split("@")[0] or member_name)
                )
                if len(uname_base) < 2:
                    uname_base = "user-" + secrets.token_hex(2)
                account_id = sanitize_id(str(body.get("account_id") or uname_base))
                device_id = sanitize_id(str(body.get("device_id") or f"{account_id}-{device_name}"))

                with _STORE_LOCK:
                    ureg = read_json(users_file, {"users": {}})
                    users = ureg.setdefault("users", {})
                    uname = uname_base[:24]
                    if custom_username and uname in users:
                        self.send_json(409, {"error": f"账号名 '{uname}' 已被使用，请换一个"})
                        return

                    reg = read_json(registry_file, {"devices": {}})
                    devices = reg.setdefault("devices", {})
                    if device_id in devices:
                        device_id = f"{device_id}-{secrets.token_hex(2)}"
                    ingest_token = "tq_" + secrets.token_urlsafe(24)
                    devices[device_id] = {
                        "device_id": device_id,
                        "device_name": device_name[:40],
                        "account_id": account_id,
                        "account_name": member_name[:40],
                        "account_email": account_email[:80],
                        "account_type": account_type,
                        "platform": str(body.get("platform") or "")[:40],
                        "ingest_token": ingest_token,
                        "created_at": now_iso(),
                    }
                    atomic_write_json(registry_file, reg)

                    viewer_info: dict[str, Any]
                    if uname in users:
                        if not users[uname].get("account_id"):
                            users[uname]["account_id"] = account_id
                            atomic_write_json(users_file, ureg)
                        viewer_info = {"username": uname, "created": False, "note": "账号已存在，沿用原密码"}
                    else:
                        pw = custom_password or ("Tashan@" + secrets.token_hex(4))
                        salt, digest = hash_password(pw)
                        users[uname] = {
                            "display_name": member_name[:40],
                            "role": "viewer",
                            "account_id": account_id,
                            "salt": salt,
                            "password_hash": digest,
                            "updated_at": now_iso(),
                        }
                        atomic_write_json(users_file, ureg)
                        viewer_info = {
                            "username": uname,
                            "password": pw,
                            "custom_password": bool(custom_password),
                            "created": True,
                        }

                self.send_json(200, {"ok": True, "device": devices[device_id], "viewer_account": viewer_info})
                return

            if path == "/api/my/rename-device":
                user = self.get_current_user()
                if not user:
                    self.send_json(401, {"error": "unauthorized"})
                    return
                dev_id = str(body.get("device_id") or "").strip()
                new_name = str(body.get("device_name") or "").strip()[:40]
                if not dev_id or not new_name:
                    self.send_json(400, {"error": "请填写新的设备代号"})
                    return
                uname = str(user.get("u") or "").lower()
                with _STORE_LOCK:
                    ureg = read_json(users_file, {"users": {}}).get("users") or {}
                    my_acct = str((ureg.get(uname) or {}).get("account_id") or "")
                    reg = read_json(registry_file, {"devices": {}})
                    devices = reg.get("devices") or {}
                    dev = devices.get(dev_id)
                    if not dev:
                        self.send_json(404, {"error": "设备不存在"})
                        return
                    # Strictly owner-only: even admin cannot rename other members' devices
                    if not my_acct or dev.get("account_id") != my_acct:
                        self.send_json(403, {"error": "仅限本人账号修改自己的设备代号"})
                        return
                    dev["device_name"] = new_name
                    atomic_write_json(registry_file, reg)
                self.send_json(200, {"ok": True, "device_id": dev_id, "device_name": new_name})
                return

            if path == "/api/my/set-quota-source":
                user = self.get_current_user()
                if not user:
                    self.send_json(401, {"error": "unauthorized"})
                    return
                dev_id = str(body.get("device_id") or "").strip()
                tool = str(body.get("tool") or "").strip().lower()
                source = str(body.get("source") or "").strip()[:32]
                if not dev_id or tool not in ("antigravity", "codex", "claude"):
                    self.send_json(400, {"error": "参数无效"})
                    return
                uname = str(user.get("u") or "").lower()
                with _STORE_LOCK:
                    ureg = read_json(users_file, {"users": {}}).get("users") or {}
                    my_acct = str((ureg.get(uname) or {}).get("account_id") or "")
                    reg = read_json(registry_file, {"devices": {}})
                    devices = reg.get("devices") or {}
                    dev = devices.get(dev_id)
                    if not dev:
                        self.send_json(404, {"error": "设备不存在"})
                        return
                    if not my_acct or dev.get("account_id") != my_acct:
                        self.send_json(403, {"error": "仅限本人账号设置自己设备的额度来源"})
                        return
                    qs = dev.setdefault("quota_sources", {})
                    if not source or source in ("self", "本人"):
                        qs.pop(tool, None)
                    else:
                        qs[tool] = source
                    atomic_write_json(registry_file, reg)
                self.send_json(200, {"ok": True, "device_id": dev_id, "quota_sources": dev.get("quota_sources", {})})
                return

            if path == "/api/admin/invite/reset":
                user = self.get_current_user()
                if not user or user.get("r") != "admin":
                    self.send_json(403, {"error": "admin_required"})
                    return
                new_code = reset_invite(data_dir)
                self.send_json(200, {"ok": True, "invite_code": new_code})
                return

            if path == "/api/admin/devices":
                user = self.get_current_user()
                if not user or user.get("r") != "admin":
                    self.send_json(403, {"error": "admin_required"})
                    return
                account_name = str(body.get("account_name") or "").strip()
                device_name = str(body.get("device_name") or "").strip()
                if not account_name or not device_name:
                    self.send_json(400, {"error": "请填写成员名称与设备名称"})
                    return
                account_id = sanitize_id(str(body.get("account_id") or account_name))
                account_email = str(body.get("account_email") or "").strip()
                account_type = "owner" if body.get("account_type") == "owner" else "family"
                device_id = sanitize_id(str(body.get("device_id") or f"{account_id}-{device_name}"))
                with _STORE_LOCK:
                    reg = read_json(registry_file, {"devices": {}})
                    devices = reg.setdefault("devices", {})
                    if device_id in devices:
                        device_id = f"{device_id}-{secrets.token_hex(2)}"
                    ingest_token = "tq_" + secrets.token_urlsafe(24)
                    devices[device_id] = {
                        "device_id": device_id,
                        "device_name": device_name,
                        "account_id": account_id,
                        "account_name": account_name,
                        "account_email": account_email,
                        "account_type": account_type,
                        "ingest_token": ingest_token,
                        "created_at": now_iso(),
                    }
                    atomic_write_json(registry_file, reg)
                self.send_json(200, {"ok": True, "device": devices[device_id]})
                return

            self.send_json(404, {"error": "not_found"})

        def do_DELETE(self) -> None:
            path = urlparse(self.path).path
            if path.startswith("/api/admin/devices/"):
                user = self.get_current_user()
                if not user or user.get("r") != "admin":
                    self.send_json(403, {"error": "admin_required"})
                    return
                dev_id = path.split("/api/admin/devices/", 1)[1].strip("/")
                with _STORE_LOCK:
                    reg = read_json(registry_file, {"devices": {}})
                    devices = reg.get("devices") or {}
                    if dev_id not in devices:
                        self.send_json(404, {"error": "not_found"})
                        return
                    del devices[dev_id]
                    atomic_write_json(registry_file, reg)
                    rep = reports_dir / f"{dev_id}.json"
                    if rep.exists():
                        rep.unlink()
                self.send_json(200, {"ok": True, "deleted": dev_id})
                return
            self.send_json(404, {"error": "not_found"})

    return QuotaHandler


def cmd_set_user(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir).expanduser()
    users_file = data_dir / "users.json"
    reg = read_json(users_file, {"users": {}})
    users = reg.setdefault("users", {})
    salt, digest = hash_password(args.password)
    users[args.username.strip().lower()] = {
        "display_name": args.display_name or args.username,
        "role": args.role,
        "salt": salt,
        "password_hash": digest,
        "updated_at": now_iso(),
    }
    atomic_write_json(users_file, reg)
    print(f"Saved user '{args.username.strip().lower()}' -> {users_file}")
    return 0


def cmd_add_device(args: argparse.Namespace) -> int:
    data_dir = Path(args.data_dir).expanduser()
    reg_file = data_dir / "registry.json"
    reg = read_json(reg_file, {"devices": {}})
    devices = reg.setdefault("devices", {})
    dev_id = sanitize_id(args.device_id)
    existing = devices.get(dev_id) or {}
    token = args.token or existing.get("ingest_token") or ("tq_" + secrets.token_urlsafe(24))
    devices[dev_id] = {
        "device_id": dev_id,
        "device_name": args.device_name,
        "account_id": sanitize_id(args.account_id),
        "account_name": args.account_name,
        "account_email": args.account_email,
        "account_type": args.account_type,
        "ingest_token": token,
        "created_at": existing.get("created_at") or now_iso(),
    }
    atomic_write_json(reg_file, reg)
    print(json.dumps(devices[dev_id], ensure_ascii=False))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Tashan AI Quota & Family Group Monitor Server")
    sub = p.add_subparsers(dest="cmd")

    ps = sub.add_parser("serve", help="Run HTTP server")
    ps.add_argument("--host", default="127.0.0.1")
    ps.add_argument("--port", type=int, default=18791)
    ps.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    ps.add_argument("--insecure-cookie", action="store_true")

    pu = sub.add_parser("set-user", help="Create/update login account")
    pu.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    pu.add_argument("--username", required=True)
    pu.add_argument("--password", required=True)
    pu.add_argument("--display-name", default="")
    pu.add_argument("--role", default="admin")

    pd = sub.add_parser("add-device", help="Register/update a device and print its ingest token")
    pd.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    pd.add_argument("--device-id", required=True)
    pd.add_argument("--device-name", required=True)
    pd.add_argument("--account-id", required=True)
    pd.add_argument("--account-name", required=True)
    pd.add_argument("--account-email", default="")
    pd.add_argument("--account-type", choices=["owner", "family"], default="family")
    pd.add_argument("--token", default="")

    pi = sub.add_parser("add-invite", help="Generate additional invite codes")
    pi.add_argument("--data-dir", default=str(DEFAULT_DATA_DIR))
    pi.add_argument("--count", type=int, default=5)
    pi.add_argument("--label", default="家庭组邀请码")

    args = p.parse_args()
    if args.cmd == "set-user":
        return cmd_set_user(args)
    if args.cmd == "add-device":
        return cmd_add_device(args)
    if args.cmd == "add-invite":
        created = add_invites(Path(args.data_dir).expanduser(), count=args.count, label=args.label)
        print(json.dumps(created, ensure_ascii=False, indent=2))
        return 0

    data_dir = Path(getattr(args, "data_dir", str(DEFAULT_DATA_DIR))).expanduser()
    data_dir.mkdir(parents=True, exist_ok=True)
    secret = load_or_create_secret(data_dir / "session_secret.key")
    host = getattr(args, "host", "127.0.0.1")
    port = getattr(args, "port", 18791)
    secure_cookie = not getattr(args, "insecure_cookie", False)

    server = ThreadingHTTPServer((host, port), make_handler(secret, data_dir, secure_cookie))
    print(f"Tashan Quota Monitor listening on http://{host}:{port} (data={data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
