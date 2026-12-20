"""手书（Shoushu）— 独立纯手写文字与思考社区后端模块。

特性：
- 零外部依赖（纯 Python 标准库），数据独立存储在 `<data_dir>/shoushu/`
- 支持三种可见性：public（公开，未登录可读）、team（仅指定团队成员可读）、private（仅本人可读）
- 支持纯文字 + 图片上传 + 链接 + 评论（同样走手写溯源与 AI 履职检查）
- 透明溯源标注（不粗暴拦截）：区分 handwritten（纯手写）、pasted（粘贴/引用）、ai_polished（AI 润色/疑似 AI 腔）
"""

from __future__ import annotations

import base64
import json
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

CST = timezone(timedelta(hours=8))
_SHOUSU_LOCK = threading.Lock()

# 中文典型 AI 腔特征词与结构套路（用于本地极速履职检查）
_AI_PHRASES = [
    "总而言之", "综上所述", "值得注意的是", "不仅如此", "不可否认的是",
    "毋庸置疑", "换句话说", "从某种意义上说", "一方面", "另一方面",
    "归根结底", "赋能", "抓手", "闭环", "底层逻辑", "全链路",
    "深度剖析", "多维度", "范式转移", "具有重要意义", "值得我们深思",
    "这不仅意味着", "更是对", "在当今这个", "随着人工智能的飞速发展",
    "首先，我们需要", "其次，我们应该", "最后，让我们", "核心在于",
]

_AI_ENUM_RE = re.compile(r"(?:^|\n)\s*(?:[1-9]\.|[一二三四五六]、|首先|其次|再次|最后|第一|第二|第三)")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？!?；;\n])")


def now_iso() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def _ensure_dir(data_dir: Path) -> Path:
    root = data_dir / "shoushu"
    root.mkdir(parents=True, exist_ok=True)
    (root / "uploads").mkdir(parents=True, exist_ok=True)
    return root


def _read_posts(data_dir: Path) -> list[dict[str, Any]]:
    f = _ensure_dir(data_dir) / "posts.json"
    if not f.is_file():
        return []
    try:
        obj = json.loads(f.read_text(encoding="utf-8"))
        return obj if isinstance(obj, list) else (obj.get("posts") or [])
    except Exception:
        return []


def _write_posts(data_dir: Path, posts: list[dict[str, Any]]) -> None:
    f = _ensure_dir(data_dir) / "posts.json"
    tmp = f.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"posts": posts}, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(f)


def _score_sentence_ai(sentence: str) -> tuple[float, list[str]]:
    s = sentence.strip()
    if len(s) < 12:
        return 0.0, []
    hits = [p for p in _AI_PHRASES if p in s]
    score = 0.0
    reasons: list[str] = []
    if hits:
        score += min(0.75, 0.36 * len(hits))
        reasons.append("含常见 AI 套话：" + "、".join(hits[:3]))
    # 过度工整的「不仅……而且……」「既……又……」「不是……而是……」连用
    if ("不仅" in s and ("而且" in s or "更是" in s)) or ("不是" in s and "而是" in s):
        score += 0.28
        reasons.append("句式偏 AI 教科书对称")
    if re.search(r"：.{2,12}；.{2,12}；", s):
        score += 0.25
        reasons.append("工整分号排比")
    return min(1.0, score), reasons


def audit_handwritten_content(
    text: str,
    segments: list[dict[str, Any]] | None = None,
    telemetry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """AI 履职检查：
    - 保留作者已标注的 pasted / ai_polished 片段；
    - 对 handwritten 片段按句做轻量化 AI 腔审查，自动标出疑似 AI 润色句；
    - 输出规范化的 segments 与透明比例统计（handwritten_pct / pasted_pct / ai_pct）。
    """
    raw_text = str(text or "").strip()
    tele = telemetry if isinstance(telemetry, dict) else {}
    raw_segs = segments if isinstance(segments, list) and segments else [{"text": raw_text, "kind": "handwritten"}]

    normalized: list[dict[str, Any]] = []
    ai_flags: list[dict[str, Any]] = []

    for seg in raw_segs:
        stext = str(seg.get("text") or "")
        if not stext:
            continue
        kind = str(seg.get("kind") or "handwritten").strip().lower()
        if kind not in {"handwritten", "pasted", "ai_polished"}:
            kind = "handwritten"

        if kind != "handwritten":
            normalized.append({"text": stext, "kind": kind, "note": str(seg.get("note") or "")[:60]})
            continue

        # 按句扫描 handwritten 段落，仅将高置信度 AI 腔句子温柔标为 ai_polished
        parts = [p for p in _SENTENCE_SPLIT_RE.split(stext) if p]
        buf = ""
        for part in parts:
            sc, reasons = _score_sentence_ai(part)
            if sc >= 0.52:
                if buf:
                    normalized.append({"text": buf, "kind": "handwritten"})
                    buf = ""
                note = "；".join(reasons[:2]) or "疑似 AI 润色表达"
                normalized.append({"text": part, "kind": "ai_polished", "note": note})
                ai_flags.append({"excerpt": part.strip()[:48], "reason": note, "score": round(sc, 2)})
            else:
                buf += part
        if buf:
            normalized.append({"text": buf, "kind": "handwritten"})

    # 合并相邻同 kind 片段，保持简洁
    merged: list[dict[str, Any]] = []
    for item in normalized:
        if merged and merged[-1]["kind"] == item["kind"] and not item.get("note") and not merged[-1].get("note"):
            merged[-1]["text"] += item["text"]
        else:
            merged.append(item)

    total_chars = sum(len(x["text"].strip()) for x in merged) or 1
    hw_chars = sum(len(x["text"].strip()) for x in merged if x["kind"] == "handwritten")
    ps_chars = sum(len(x["text"].strip()) for x in merged if x["kind"] == "pasted")
    ai_chars = sum(len(x["text"].strip()) for x in merged if x["kind"] == "ai_polished")

    # 结合输入遥测：若全篇 >85% 来自单次粘贴且作者未标注，则给出温和提示
    pasted_chars_tele = int(tele.get("pasted_chars") or 0)
    typed_chars_tele = int(tele.get("typed_chars") or 0)
    if pasted_chars_tele > 40 and ps_chars == 0 and pasted_chars_tele > typed_chars_tele * 3:
        ai_flags.append({
            "excerpt": "检测到较多粘贴内容",
            "reason": "若为引用他人文字或历史草稿，已为您保留发布权，建议如实标注出处",
            "score": 0.45,
        })

    hw_pct = round(hw_chars * 100 / total_chars)
    ps_pct = round(ps_chars * 100 / total_chars)
    ai_pct = max(0, 100 - hw_pct - ps_pct) if ai_chars > 0 else 0
    if ai_chars == 0:
        hw_pct = 100 - ps_pct

    summary_parts = [f"手写 {hw_pct}%"]
    if ps_pct > 0:
        summary_parts.append(f"引用/粘贴 {ps_pct}%")
    if ai_pct > 0:
        summary_parts.append(f"AI 润色 {ai_pct}%")

    return {
        "ok": True,
        "segments": merged,
        "stats": {
            "handwritten_pct": hw_pct,
            "pasted_pct": ps_pct,
            "ai_pct": ai_pct,
            "total_chars": total_chars,
            "summary": " · ".join(summary_parts),
        },
        "flags": ai_flags,
    }


def save_uploaded_image(data_dir: Path, data_url: str) -> tuple[str | None, str]:
    """接收 data:image/...;base64,... 上传，限制 5MB 以内，返回 (filename, error)。"""
    m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,([A-Za-z0-9+/=\s]+)$", str(data_url or "").strip())
    if not m:
        return None, "仅支持 PNG / JPG / WebP / GIF 图片"
    ext = "jpg" if m.group(1) in ("jpeg", "jpg") else m.group(1)
    try:
        raw = base64.b64decode(m.group(2), validate=True)
    except Exception:
        return None, "图片数据格式无效"
    if len(raw) > 5 * 1024 * 1024:
        return None, "单张图片不能超过 5 MB"
    fname = f"img_{datetime.now(CST).strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(4)}.{ext}"
    out = _ensure_dir(data_dir) / "uploads" / fname
    out.write_bytes(raw)
    return fname, ""


def list_visible_posts(
    data_dir: Path,
    viewer_account_id: str,
    viewer_team_ids: set[str],
    visibility_filter: str = "all",
) -> list[dict[str, Any]]:
    with _SHOUSU_LOCK:
        posts = _read_posts(data_dir)

    out: list[dict[str, Any]] = []
    for p in posts:
        vis = str(p.get("visibility") or "public")
        author_id = str(p.get("author_id") or "")
        team_id = str(p.get("team_id") or "")
        is_owner = bool(viewer_account_id and author_id == viewer_account_id)

        allowed = False
        if vis == "public":
            allowed = True
        elif vis == "private":
            allowed = is_owner
        elif vis == "team":
            allowed = is_owner or bool(team_id and team_id in viewer_team_ids)

        if not allowed:
            continue
        if visibility_filter in ("public", "team", "private") and vis != visibility_filter:
            continue
        if visibility_filter == "mine" and not is_owner:
            continue
        out.append(p)

    out.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
    return out


def create_post(
    data_dir: Path,
    author_id: str,
    author_name: str,
    title: str,
    text: str,
    segments: list[dict[str, Any]] | None,
    images: list[str],
    links: list[dict[str, str]],
    visibility: str,
    team_id: str,
    team_name: str,
    telemetry: dict[str, Any] | None,
) -> tuple[dict[str, Any] | None, str]:
    clean_text = str(text or "").strip()
    if not clean_text and not images:
        return None, "写下一点文字或附一张图再发布吧"
    if len(clean_text) > 20000:
        return None, "单篇手书请控制在 20000 字以内"
    vis = visibility if visibility in ("public", "team", "private") else "public"
    if vis == "team" and not team_id:
        return None, "选择「仅团队可见」时请指定一个所属团队"

    audit = audit_handwritten_content(clean_text, segments=segments, telemetry=telemetry)
    safe_imgs = [im for im in (images or []) if isinstance(im, str) and re.fullmatch(r"img_[a-z0-9_]+\.(png|jpg|webp|gif)", im)][:6]
    safe_links = []
    for lk in (links or [])[:6]:
        if not isinstance(lk, dict):
            continue
        url = str(lk.get("url") or "").strip()[:500]
        if url.startswith(("https://", "http://")):
            safe_links.append({"url": url, "label": str(lk.get("label") or url).strip()[:80]})

    post = {
        "id": "ss_" + datetime.now(CST).strftime("%Y%m%d%H%M%S") + "_" + secrets.token_hex(3),
        "title": str(title or "").strip()[:80],
        "author_id": author_id,
        "author_name": author_name[:40],
        "visibility": vis,
        "team_id": team_id if vis == "team" else "",
        "team_name": team_name[:40] if vis == "team" else "",
        "text": clean_text,
        "segments": audit["segments"],
        "stats": audit["stats"],
        "images": safe_imgs,
        "links": safe_links,
        "comments": [],
        "created_at": now_iso(),
    }
    with _SHOUSU_LOCK:
        posts = _read_posts(data_dir)
        posts.append(post)
        _write_posts(data_dir, posts)
    return post, ""


def add_comment(
    data_dir: Path,
    post_id: str,
    author_id: str,
    author_name: str,
    text: str,
    segments: list[dict[str, Any]] | None,
    telemetry: dict[str, Any] | None,
    viewer_team_ids: set[str],
) -> tuple[dict[str, Any] | None, str]:
    clean_text = str(text or "").strip()
    if not clean_text:
        return None, "写下回信内容后再发送吧"
    if len(clean_text) > 4000:
        return None, "单条回信请控制在 4000 字以内"

    audit = audit_handwritten_content(clean_text, segments=segments, telemetry=telemetry)
    comment = {
        "id": "cm_" + datetime.now(CST).strftime("%Y%m%d%H%M%S") + "_" + secrets.token_hex(3),
        "author_id": author_id,
        "author_name": author_name[:40],
        "text": clean_text,
        "segments": audit["segments"],
        "stats": audit["stats"],
        "created_at": now_iso(),
    }
    with _SHOUSU_LOCK:
        posts = _read_posts(data_dir)
        target = next((p for p in posts if p.get("id") == post_id), None)
        if not target:
            return None, "手书不存在或已被删除"
        vis = str(target.get("visibility") or "public")
        is_owner = target.get("author_id") == author_id
        if vis == "private" and not is_owner:
            return None, "无权评论私密手书"
        if vis == "team" and not is_owner and str(target.get("team_id") or "") not in viewer_team_ids:
            return None, "仅该团队成员可回信"
        target.setdefault("comments", []).append(comment)
        _write_posts(data_dir, posts)
    return comment, ""


def delete_post(data_dir: Path, post_id: str, actor_account_id: str, is_admin: bool = False) -> tuple[bool, str]:
    with _SHOUSU_LOCK:
        posts = _read_posts(data_dir)
        idx = next((i for i, p in enumerate(posts) if p.get("id") == post_id), -1)
        if idx < 0:
            return False, "手书不存在"
        if posts[idx].get("author_id") != actor_account_id and not is_admin:
            return False, "仅作者本人可删除"
        posts.pop(idx)
        _write_posts(data_dir, posts)
    return True, ""
