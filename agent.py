#!/usr/bin/env python3
"""Lightweight cross-platform Antigravity token & quota reporter (numbers only).

Privacy guarantee:
  - Reads ONLY numeric token counters (input_tokens, output_tokens, cache_read_tokens),
    model names, timestamps, and optional `agy usage` remaining percentages.
  - NEVER reads or uploads conversation text, prompts, code, or file contents.

Supports:
  - Antigravity Desktop (macOS / Windows / Linux): ~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl
  - Antigravity CLI Ledger (e.g. AUP Wuyuan): --ledger /path/to/usage_ledger.jsonl
  - Optional live quota snapshot via `agy usage` (--fetch-quota)

Zero external dependencies (Python 3 standard library only).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
from typing import Any
import urllib.request


CST = timezone(timedelta(hours=8))


def empty_bucket() -> dict[str, int]:
    return {"calls": 0, "input": 0, "output": 0, "thinking": 0, "cache_read": 0}


def parse_agy_usage_output(raw: str) -> dict[str, Any]:
    quota: dict[str, Any] = {}
    for line in raw.splitlines():
        parts = [p.strip() for p in re.split(r"\t+|\s{2,}", line.strip()) if p.strip()]
        if len(parts) < 3:
            continue
        family, metric, val = parts[0].lower(), parts[1].lower(), parts[2]
        reset = parts[3] if len(parts) >= 4 else None
        pct_match = re.match(r"^(\d+)%$", val)
        pct = int(pct_match.group(1)) if pct_match else None
        if "gemini" in family and "weekly" in metric:
            quota["gemini_weekly_remaining_pct"] = pct
            if reset:
                quota["gemini_weekly_reset"] = reset
        elif "gemini" in family and "five hour" in metric:
            quota["gemini_5h_remaining_pct"] = pct
            if reset:
                quota["gemini_5h_reset"] = reset
        elif ("claude" in family or "gpt" in family) and "weekly" in metric:
            quota["claude_gpt_weekly_remaining_pct"] = pct
            if reset:
                quota["claude_gpt_weekly_reset"] = reset
    return quota


def fetch_agy_quota(proxy: str = "") -> dict[str, Any]:
    env = os.environ.copy()
    env.pop("DBUS_SESSION_BUS_ADDRESS", None)
    env.setdefault("SSH_CONNECTION", "127.0.0.1 0 127.0.0.1 22")
    local_bin = str(Path.home() / ".local" / "bin")
    env["PATH"] = f"{local_bin}:/usr/local/bin:/usr/bin:/bin:{env.get('PATH', '')}"
    if proxy:
        for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY"):
            env[k] = proxy
        env.setdefault("NO_PROXY", "127.0.0.1,localhost")
    try:
        proc = subprocess.run(["agy", "usage"], capture_output=True, text=True, timeout=10, env=env)
        if proc.returncode == 0 and proc.stdout.strip():
            return parse_agy_usage_output(proc.stdout)
    except Exception:
        pass
    return {}


def collect_from_desktop_brain(brain_dir: Path) -> dict[str, Any]:
    now = datetime.now(CST)
    today_str = now.strftime("%Y-%m-%d")
    cutoff_7d = now - timedelta(days=7)

    scopes = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_model_7d: dict[str, dict[str, int]] = defaultdict(empty_bucket)

    if brain_dir.exists():
        for tfile in brain_dir.glob("*/.system_generated/logs/transcript.jsonl"):
            try:
                with tfile.open("r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if "input_tokens" not in line and "output_tokens" not in line:
                            continue
                        try:
                            o = json.loads(line)
                        except Exception:
                            continue
                        it = int(o.get("input_tokens") or 0)
                        ot = int(o.get("output_tokens") or 0)
                        ct = int(o.get("cache_read_tokens") or 0)
                        if it == 0 and ot == 0 and ct == 0:
                            continue
                        ts_raw = o.get("created_at") or ""
                        dt = None
                        try:
                            dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00")).astimezone(CST)
                        except Exception:
                            pass
                        day = dt.strftime("%Y-%m-%d") if dt else "unknown"
                        model = str(o.get("model") or "unknown")

                        def add(b: dict[str, int]) -> None:
                            b["calls"] += 1
                            b["input"] += it
                            b["output"] += ot
                            b["cache_read"] += ct

                        add(scopes["all"])
                        if day != "unknown":
                            add(by_day[day])
                        if day == today_str:
                            add(scopes["today"])
                        if dt and dt >= cutoff_7d:
                            add(scopes["7d"])
                            add(by_model_7d[model])
            except Exception:
                continue

    return {
        "source_kind": "antigravity_desktop",
        "scopes": scopes,
        "by_day": [{"date": k, **by_day[k]} for k in sorted(by_day.keys())[-14:]],
        "by_model_7d": [
            {"model": k, **v}
            for k, v in sorted(by_model_7d.items(), key=lambda kv: kv[1]["input"] + kv[1]["output"], reverse=True)[:10]
        ],
    }


def collect_from_ledger(ledger_path: Path) -> dict[str, Any]:
    now = datetime.now(CST)
    today_str = now.strftime("%Y-%m-%d")
    cutoff_7d = now - timedelta(days=7)

    scopes = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_model_7d: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    last_quota: dict[str, Any] = {}

    if ledger_path.exists():
        with ledger_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("quota"):
                    last_quota = r["quota"]
                d = r.get("delta") or {}
                it = int(d.get("input_tokens") or 0)
                ot = int(d.get("output_tokens") or 0)
                tt = int(d.get("thinking_tokens") or 0)
                ct = int(d.get("cache_read_tokens") or 0)
                ts_str = str(r.get("timestamp") or "")
                day = ts_str[:10] if len(ts_str) >= 10 else "unknown"
                dt = None
                try:
                    dt = datetime.fromisoformat(ts_str)
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=CST)
                except Exception:
                    pass

                def add(b: dict[str, int]) -> None:
                    b["calls"] += 1
                    b["input"] += it
                    b["output"] += ot
                    b["thinking"] += tt
                    b["cache_read"] += ct

                add(scopes["all"])
                if day != "unknown":
                    add(by_day[day])
                if day == today_str:
                    add(scopes["today"])
                if dt and dt >= cutoff_7d:
                    add(scopes["7d"])
                    add(by_model_7d["agy-cli-gemini"])

    return {
        "source_kind": "agy_cli_ledger",
        "scopes": scopes,
        "by_day": [{"date": k, **by_day[k]} for k in sorted(by_day.keys())[-14:]],
        "by_model_7d": [{"model": k, **v} for k, v in by_model_7d.items()],
        "fallback_quota": last_quota,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Report local Antigravity token/quota stats (numbers only).")
    p.add_argument("--server", required=True, help="Ingest endpoint URL, e.g. https://preview.tashan.ac.cn/quota/api/ingest")
    p.add_argument("--token", required=True, help="Device ingest token (tq_...)")
    p.add_argument("--brain-dir", default=str(Path.home() / ".gemini" / "antigravity" / "brain"))
    p.add_argument("--ledger", default="", help="Optional agy CLI usage_ledger.jsonl path (instead of desktop brain)")
    p.add_argument("--fetch-quota", action="store_true", help="Also run `agy usage` if installed")
    p.add_argument("--agy-proxy", default="", help="Optional HTTP proxy for `agy usage`")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    if args.ledger:
        data = collect_from_ledger(Path(args.ledger).expanduser())
    else:
        data = collect_from_desktop_brain(Path(args.brain_dir).expanduser())

    quota = fetch_agy_quota(args.agy_proxy) if args.fetch_quota else {}
    if not quota and data.get("fallback_quota"):
        quota = data["fallback_quota"]

    payload = {
        "hostname": socket.gethostname(),
        "platform": sys.platform,
        "source_kind": data["source_kind"],
        "scopes": data["scopes"],
        "by_day": data["by_day"],
        "by_model_7d": data["by_model_7d"],
        "quota": quota,
    }

    if args.dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    req = urllib.request.Request(
        args.server,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {args.token}",
            "User-Agent": "tashan-quota-agent/1.0",
        },
        method="POST",
    )
    # Bypass local proxy for direct HTTPS to tashan.ac.cn unless user explicitly wants it
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"OK ({resp.status}): {body}")
            return 0
    except Exception:
        # Fallback with system proxy if direct failed
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"OK ({resp.status}): {body}")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
