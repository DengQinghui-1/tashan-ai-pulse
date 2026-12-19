#!/usr/bin/env python3
"""Lightweight cross-platform multi-AI token & quota reporter (numbers only).

Collects local token usage across:
  - Antigravity / Gemini (Desktop brain transcripts or AUP agy CLI ledger)
  - Codex CLI (~/.codex/sessions/**/*.jsonl)
  - Claude Code (~/.claude/projects/**/*.jsonl)

Privacy guarantee:
  - Reads ONLY numeric token counters, model names, timestamps, and optional
    `agy usage` remaining percentages.
  - NEVER reads or uploads conversation text, prompts, code, or file contents.

Uses a local file-fingerprint cache (~/.tashan-quota/scan_cache.json) so
periodic 5-minute runs only re-scan modified files (< 0.5s).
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
import tempfile
import sys
import time
from typing import Any
import urllib.request


CST = timezone(timedelta(hours=8))
CACHE_VERSION = 2
MAX_FILE_BYTES = 250 * 1024 * 1024  # Skip pathological >250MB single logs to stay fast
LOOKBACK_DAYS = 30  # Only scan files modified within last 30 days on desktop


def merge_minute_intervals(minutes: set[int] | list[int], max_gap: int) -> set[int]:
    """Expand sorted minute-of-day marks (0..1439) by bridging gaps <= max_gap minutes."""
    if not minutes:
        return set()
    pts = sorted(m for m in set(minutes) if 0 <= m < 1440)
    if not pts:
        return set()
    covered: set[int] = set()
    start = prev = pts[0]
    for m in pts[1:]:
        if m - prev <= max_gap:
            prev = m
        else:
            covered.update(range(start, prev + 1))
            start = prev = m
    covered.update(range(start, prev + 1))
    return covered


def build_slots_96(covered_minutes: set[int]) -> str:
    """Encode 0..1439 active minutes into 96 x 15-min intensity digits ('0'..'9')."""
    counts = [0] * 96
    for m in covered_minutes:
        if 0 <= m < 1440:
            counts[m // 15] += 1
    # Map 0 -> '0', 1..15 -> '1'..'9'
    out = []
    for c in counts:
        if c <= 0:
            out.append("0")
        else:
            lvl = min(9, max(1, (c * 9 + 14) // 15))
            out.append(str(lvl))
    return "".join(out)


def empty_bucket() -> dict[str, int]:
    return {"calls": 0, "input": 0, "output": 0, "thinking": 0, "cache_read": 0}


def add_bucket(dst: dict[str, int], src: dict[str, int]) -> None:
    dst["calls"] += int(src.get("calls") or 0)
    dst["input"] += int(src.get("input") or 0)
    dst["output"] += int(src.get("output") or 0)
    dst["thinking"] += int(src.get("thinking") or 0)
    dst["cache_read"] += int(src.get("cache_read") or 0)


def parse_iso_cst(ts_raw: Any) -> datetime | None:
    if not ts_raw:
        return None
    try:
        dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CST)
        return dt.astimezone(CST)
    except Exception:
        return None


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


def scan_antigravity_file(path: Path) -> dict[str, Any]:
    """Return {by_day, by_day_model, human_mins, ai_mins, human_turns}."""
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_day_model: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    human_mins: dict[str, set[int]] = defaultdict(set)
    ai_mins: dict[str, set[int]] = defaultdict(set)
    human_turns: dict[str, int] = defaultdict(int)
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            has_tok = ("input_tokens" in line or "output_tokens" in line)
            has_evt = ('"USER_INPUT"' in line or '"MODEL"' in line)
            if not has_tok and not has_evt:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            dt = parse_iso_cst(o.get("created_at"))
            day = dt.strftime("%Y-%m-%d") if dt else "unknown"
            mod = (dt.hour * 60 + dt.minute) if dt else -1
            src = o.get("source")
            typ = o.get("type")
            if dt and src == "USER_EXPLICIT" and typ == "USER_INPUT":
                human_mins[day].add(mod)
                human_turns[day] += 1
            elif dt and src == "MODEL":
                ai_mins[day].add(mod)

            if not has_tok:
                continue
            it = int(o.get("input_tokens") or 0)
            ot = int(o.get("output_tokens") or 0)
            ct = int(o.get("cache_read_tokens") or 0)
            if it == 0 and ot == 0 and ct == 0:
                continue
            if dt:
                ai_mins[day].add(mod)
            model = str(o.get("model") or "gemini-unknown")
            rec = {"calls": 1, "input": it, "output": ot, "thinking": 0, "cache_read": ct}
            add_bucket(by_day[day], rec)
            add_bucket(by_day_model[f"{day}|{model}"], rec)
    return {
        "by_day": dict(by_day),
        "by_day_model": dict(by_day_model),
        "human_mins": {k: sorted(v) for k, v in human_mins.items()},
        "ai_mins": {k: sorted(v) for k, v in ai_mins.items()},
        "human_turns": dict(human_turns),
    }


def scan_codex_file(path: Path) -> dict[str, Any]:
    """Parse Codex rollout JSONL using event_msg(token_count).last_token_usage + human/AI activity timestamps.
    Normalizes input = max(0, input_tokens - cached_input_tokens) so口径 aligns with Antigravity/Claude.
    """
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_day_model: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    human_mins: dict[str, set[int]] = defaultdict(set)
    ai_mins: dict[str, set[int]] = defaultdict(set)
    human_turns: dict[str, int] = defaultdict(int)
    current_model = "codex-unknown"
    prev_total_sig: tuple[int, int, int] | None = None

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"turn_context"' in line and '"model"' in line:
                try:
                    o = json.loads(line)
                    m = (o.get("payload") or {}).get("model")
                    if m:
                        current_model = str(m)
                except Exception:
                    pass
                continue
            is_tok = '"token_count"' in line
            is_resp = '"response_item"' in line
            if not is_tok and not is_resp:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            payload = o.get("payload") or {}
            if not isinstance(payload, dict):
                continue
            dt = parse_iso_cst(o.get("timestamp"))
            day = dt.strftime("%Y-%m-%d") if dt else "unknown"
            mod = (dt.hour * 60 + dt.minute) if dt else -1

            if o.get("type") == "response_item":
                pt = payload.get("type")
                role = payload.get("role")
                if dt and pt == "message" and role == "user":
                    human_mins[day].add(mod)
                    human_turns[day] += 1
                elif dt and (pt in ("reasoning", "custom_tool_call", "function_call") or (pt == "message" and role == "assistant")):
                    ai_mins[day].add(mod)
                continue

            if payload.get("type") != "token_count":
                continue
            info = payload.get("info") or {}
            tot = info.get("total_token_usage") or {}
            last = info.get("last_token_usage") or {}
            if not last:
                continue
            # Deduplicate identical consecutive token_count snapshots
            sig = (int(tot.get("input_tokens") or 0), int(tot.get("output_tokens") or 0), int(tot.get("cached_input_tokens") or 0))
            if sig == prev_total_sig:
                continue
            prev_total_sig = sig

            raw_in = int(last.get("input_tokens") or 0)
            cached = int(last.get("cached_input_tokens") or 0)
            new_in = max(0, raw_in - cached)
            out_tok = int(last.get("output_tokens") or 0)
            think_tok = int(last.get("reasoning_output_tokens") or 0)
            if new_in == 0 and out_tok == 0 and cached == 0:
                continue
            if dt:
                ai_mins[day].add(mod)
            rec = {"calls": 1, "input": new_in, "output": out_tok, "thinking": think_tok, "cache_read": cached}
            add_bucket(by_day[day], rec)
            add_bucket(by_day_model[f"{day}|{current_model}"], rec)
    return {
        "by_day": dict(by_day),
        "by_day_model": dict(by_day_model),
        "human_mins": {k: sorted(v) for k, v in human_mins.items()},
        "ai_mins": {k: sorted(v) for k, v in ai_mins.items()},
        "human_turns": dict(human_turns),
    }


def scan_claude_file(path: Path) -> dict[str, Any]:
    """Parse Claude Code session JSONL, deduplicating streaming assistant updates by message.id + human/AI activity."""
    by_msg: dict[str, tuple[str, str, dict[str, int]]] = {}
    human_mins: dict[str, set[int]] = defaultdict(set)
    ai_mins: dict[str, set[int]] = defaultdict(set)
    human_turns: dict[str, int] = defaultdict(int)
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            has_asst = ('"usage"' in line and '"assistant"' in line)
            has_user = ('"type":"user"' in line or '"type": "user"' in line)
            if not has_asst and not has_user:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            dt = parse_iso_cst(o.get("timestamp"))
            day = dt.strftime("%Y-%m-%d") if dt else "unknown"
            mod = (dt.hour * 60 + dt.minute) if dt else -1
            if o.get("type") == "user" and dt:
                msg = o.get("message") or {}
                content = msg.get("content") if isinstance(msg, dict) else None
                # Exclude tool_result blocks so only genuine human inputs are counted
                is_tool_res = isinstance(content, list) and any(
                    isinstance(b, dict) and b.get("type") == "tool_result" for b in content
                )
                if not is_tool_res:
                    human_mins[day].add(mod)
                    human_turns[day] += 1
                else:
                    ai_mins[day].add(mod)
                continue
            if not has_asst:
                continue
            msg = o.get("message") or {}
            if not isinstance(msg, dict) or not msg.get("usage"):
                continue
            if dt:
                ai_mins[day].add(mod)
            u = msg["usage"]
            it = int(u.get("input_tokens") or 0) + int(u.get("cache_creation_input_tokens") or 0)
            ot = int(u.get("output_tokens") or 0)
            ct = int(u.get("cache_read_input_tokens") or 0)
            if it == 0 and ot == 0 and ct == 0 and isinstance(u.get("iterations"), list):
                for item in u["iterations"]:
                    if isinstance(item, dict):
                        it += int(item.get("input_tokens") or 0) + int(item.get("cache_creation_input_tokens") or 0)
                        ot += int(item.get("output_tokens") or 0)
                        ct += int(item.get("cache_read_input_tokens") or 0)
            if it == 0 and ot == 0 and ct == 0:
                continue
            mid = str(msg.get("id") or o.get("uuid") or f"line-{len(by_msg)}")
            model = str(msg.get("model") or "claude-unknown")
            by_msg[mid] = (day, model, {"calls": 1, "input": it, "output": ot, "thinking": 0, "cache_read": ct})

    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_day_model: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    for day, model, rec in by_msg.values():
        add_bucket(by_day[day], rec)
        add_bucket(by_day_model[f"{day}|{model}"], rec)
    return {
        "by_day": dict(by_day),
        "by_day_model": dict(by_day_model),
        "human_mins": {k: sorted(v) for k, v in human_mins.items()},
        "ai_mins": {k: sorted(v) for k, v in ai_mins.items()},
        "human_turns": dict(human_turns),
    }


def write_today_summary(cache_path: Path, day: str, totals: dict, activities: list) -> None:
    """Only today's numeric aggregates, never identifiers, file paths or minute grids."""
    target = cache_path.with_name("today_summary.json")
    if target == cache_path:
        return
    active = next((row for row in activities if row["date"] == day), {})
    member = {f"today_{field}": int(totals.get(field, 0)) for field in ("calls", "input", "output")}
    member["today_cache"] = int(totals.get("cache_read", 0))
    for field in ("human_min", "ai_min", "ai_only_min", "human_turns"):
        member["today_" + field] = int(active.get(field, 0))
    summary = {"version": 1, "date": day, "member": member}
    temp = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=target.parent, prefix=".pet-", suffix=".tmp",
                                         encoding="utf-8", delete=False) as handle:
            temp = Path(handle.name)
            json.dump(summary, handle, separators=(",", ":"))
        os.replace(temp, target)
    except OSError:
        # A read-only cache must never interrupt reporting or corrupt the last snapshot.
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


def collect_desktop_all_tools(cache_path: Path) -> dict[str, Any]:
    now = datetime.now(CST)
    today_str = now.strftime("%Y-%m-%d")
    cutoff_7d_str = (now - timedelta(days=6)).strftime("%Y-%m-%d")
    min_mtime = time.time() - LOOKBACK_DAYS * 86400

    cache: dict[str, Any] = {"version": CACHE_VERSION, "files": {}}
    if cache_path.exists():
        try:
            loaded = json.loads(cache_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and loaded.get("version") == CACHE_VERSION and isinstance(loaded.get("files"), dict):
                cache = loaded
        except Exception:
            pass
    cached_files: dict[str, Any] = cache["files"]

    sources = [
        ("antigravity", Path.home() / ".gemini" / "antigravity" / "brain", "*/.system_generated/logs/transcript.jsonl", scan_antigravity_file),
        ("codex", Path.home() / ".codex" / "sessions", "**/*.jsonl", scan_codex_file),
        ("claude", Path.home() / ".claude" / "projects", "**/*.jsonl", scan_claude_file),
    ]

    scopes = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
    by_tool: dict[str, dict[str, dict[str, int]]] = {}
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_model_7d: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    all_human_mins: dict[str, set[int]] = defaultdict(set)
    all_ai_mins: dict[str, set[int]] = defaultdict(set)
    all_human_turns: dict[str, int] = defaultdict(int)
    cache_dirty = False

    for tool_name, base_dir, pattern, scanner in sources:
        if not base_dir.exists():
            continue
        t_scopes = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
        has_any = False

        for p in base_dir.glob(pattern):
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_size == 0 or st.st_size > MAX_FILE_BYTES:
                continue
            key = str(p)
            ent = cached_files.get(key)
            # Only re-scan if uncached or modified; skip uncached files older than LOOKBACK_DAYS
            if ent and ent.get("mtime_ns") == st.st_mtime_ns and ent.get("size") == st.st_size:
                parsed = ent["data"]
            else:
                if not ent and st.st_mtime < min_mtime:
                    continue
                try:
                    parsed = scanner(p)
                except Exception:
                    continue
                cached_files[key] = {"mtime_ns": st.st_mtime_ns, "size": st.st_size, "data": parsed}
                cache_dirty = True

            for day, b in (parsed.get("by_day") or {}).items():
                has_any = True
                add_bucket(t_scopes["all"], b)
                add_bucket(scopes["all"], b)
                if day != "unknown":
                    add_bucket(by_day[day], b)
                if day == today_str:
                    add_bucket(t_scopes["today"], b)
                    add_bucket(scopes["today"], b)
                if day != "unknown" and day >= cutoff_7d_str:
                    add_bucket(t_scopes["7d"], b)
                    add_bucket(scopes["7d"], b)

            for dm_key, b in (parsed.get("by_day_model") or {}).items():
                if "|" not in dm_key:
                    continue
                day, model = dm_key.split("|", 1)
                if day != "unknown" and day >= cutoff_7d_str:
                    add_bucket(by_model_7d[f"[{tool_name}] {model}"], b)

            for day, mins in (parsed.get("human_mins") or {}).items():
                if day != "unknown":
                    all_human_mins[day].update(mins)
            for day, mins in (parsed.get("ai_mins") or {}).items():
                if day != "unknown":
                    all_ai_mins[day].update(mins)
            for day, cnt in (parsed.get("human_turns") or {}).items():
                if day != "unknown":
                    all_human_turns[day] += int(cnt or 0)

        if has_any:
            by_tool[tool_name] = t_scopes

    if cache_dirty:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, cache_path)
        except Exception:
            pass

    activity_days = sorted(set(by_day.keys()) | set(all_human_mins.keys()) | set(all_ai_mins.keys()))[-14:]
    activity_by_day = []
    for d in activity_days:
        h_cov = merge_minute_intervals(all_human_mins.get(d, set()), max_gap=5)
        a_cov = merge_minute_intervals(all_ai_mins.get(d, set()), max_gap=3)
        ai_only = a_cov - h_cov
        activity_by_day.append({
            "date": d,
            "human_turns": int(all_human_turns.get(d, 0)),
            "human_min": len(h_cov),
            "ai_min": len(a_cov),
            "ai_only_min": len(ai_only),
            "human_slots": build_slots_96(h_cov),
            "ai_slots": build_slots_96(a_cov),
        })

    write_today_summary(cache_path, today_str, scopes["today"], activity_by_day)
    return {
        "source_kind": "multi_ai_desktop",
        "scopes": scopes,
        "by_tool": by_tool,
        "by_day": [{"date": k, **by_day[k]} for k in sorted(by_day.keys())[-14:]],
        "by_model_7d": [
            {"model": k, **v}
            for k, v in sorted(by_model_7d.items(), key=lambda kv: kv[1]["input"] + kv[1]["output"], reverse=True)[:12]
        ],
        "activity_by_day": activity_by_day,
    }


def collect_from_ledger(ledger_path: Path, cache_path: Path | None = None) -> dict[str, Any]:
    now = datetime.now(CST)
    today_str = now.strftime("%Y-%m-%d")
    cutoff_7d = now - timedelta(days=7)

    scopes = {"today": empty_bucket(), "7d": empty_bucket(), "all": empty_bucket()}
    by_day: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    by_model_7d: dict[str, dict[str, int]] = defaultdict(empty_bucket)
    all_ai_mins: dict[str, set[int]] = defaultdict(set)
    all_human_mins: dict[str, set[int]] = defaultdict(set)
    all_human_turns: dict[str, int] = defaultdict(int)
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
                rec = {
                    "calls": 1,
                    "input": int(d.get("input_tokens") or 0),
                    "output": int(d.get("output_tokens") or 0),
                    "thinking": int(d.get("thinking_tokens") or 0),
                    "cache_read": int(d.get("cache_read_tokens") or 0),
                }
                ts_str = str(r.get("timestamp") or "")
                dt = parse_iso_cst(ts_str)
                day = dt.date().isoformat() if dt else "unknown"

                add_bucket(scopes["all"], rec)
                if day != "unknown":
                    add_bucket(by_day[day], rec)
                    if dt:
                        mod = dt.hour * 60 + dt.minute
                        dur_min = max(1, min(60, int((r.get("elapsed_s") or r.get("duration_s") or 60) // 60) + 1))
                        for offset in range(dur_min):
                            if mod + offset < 1440:
                                all_ai_mins[day].add(mod + offset)
                        if r.get("sender"):
                            all_human_mins[day].add(mod)
                            all_human_turns[day] += 1
                if day == today_str:
                    add_bucket(scopes["today"], rec)
                if dt and dt >= cutoff_7d:
                    add_bucket(scopes["7d"], rec)
                    add_bucket(by_model_7d["[antigravity] agy-cli-gemini"], rec)

    activity_days = sorted(set(by_day.keys()) | set(all_ai_mins.keys()))[-14:]
    activity_by_day = []
    for d_key in activity_days:
        h_cov = merge_minute_intervals(all_human_mins.get(d_key, set()), max_gap=5)
        a_cov = merge_minute_intervals(all_ai_mins.get(d_key, set()), max_gap=3)
        activity_by_day.append({
            "date": d_key,
            "human_turns": int(all_human_turns.get(d_key, 0)),
            "human_min": len(h_cov),
            "ai_min": len(a_cov),
            "ai_only_min": len(a_cov - h_cov),
            "human_slots": build_slots_96(h_cov),
            "ai_slots": build_slots_96(a_cov),
        })

    if cache_path is not None:
        write_today_summary(cache_path, today_str, scopes["today"], activity_by_day)
    return {
        "source_kind": "agy_cli_ledger",
        "scopes": scopes,
        "by_tool": {"antigravity": scopes},
        "by_day": [{"date": k, **by_day[k]} for k in sorted(by_day.keys())[-14:]],
        "by_model_7d": [{"model": k, **v} for k, v in by_model_7d.items()],
        "activity_by_day": activity_by_day,
        "fallback_quota": last_quota,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Report local multi-AI token/quota stats (numbers only).")
    p.add_argument("--server", required=True, help="Ingest endpoint URL, e.g. https://preview.tashan.ac.cn/quota/api/ingest")
    p.add_argument("--token", required=True, help="Device ingest token (tq_...)")
    p.add_argument("--ledger", default="", help="Optional agy CLI usage_ledger.jsonl path (for headless servers)")
    p.add_argument("--cache-file", default=str(Path.home() / ".tashan-quota" / "scan_cache.json"))
    p.add_argument("--fetch-quota", action="store_true", help="Also run `agy usage` if installed")
    p.add_argument("--agy-proxy", default="", help="Optional HTTP proxy for `agy usage`")
    p.add_argument("--status", choices=["online", "focus", "away", "dnd", "invisible"], default="", help="Set presence status (online/focus/away/dnd/invisible) and exit")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    if args.status:
        pres_url = args.server.rsplit("/api/ingest", 1)[0].rstrip("/") + "/api/my/set-presence"
        req = urllib.request.Request(
            pres_url,
            data=json.dumps({"presence": args.status}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {args.token}", "User-Agent": "tashan-quota-agent/2.2"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"OK ({resp.status}) presence={args.status}: {resp.read().decode('utf-8', errors='replace')[:200]}")
        return 0

    if args.ledger:
        data = collect_from_ledger(Path(args.ledger).expanduser(), Path(args.cache_file).expanduser())
    else:
        data = collect_desktop_all_tools(Path(args.cache_file).expanduser())

    quota = fetch_agy_quota(args.agy_proxy) if args.fetch_quota else {}
    if not quota and data.get("fallback_quota"):
        quota = data["fallback_quota"]

    payload = {
        "platform": sys.platform,
        "source_kind": data["source_kind"],
        "scopes": data["scopes"],
        "by_tool": data.get("by_tool") or {},
        "by_day": data["by_day"],
        "by_model_7d": data["by_model_7d"],
        "activity_by_day": data.get("activity_by_day") or [],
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
            "User-Agent": "tashan-quota-agent/2.1",
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"OK ({resp.status}): {body}")
            return 0
    except Exception:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            print(f"OK ({resp.status}): {body}")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
