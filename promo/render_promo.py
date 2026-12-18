#!/usr/bin/env python3
"""Render v2 minimalist 16:9 (1920x1080) promo video: Steady framing, Pet-first -> Dashboard, Plan A copy."""
from __future__ import annotations

import math
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright
import demo_server

ROOT = Path(__file__).resolve().parent.parent
PROMO_DIR = ROOT / "promo"
OUT_MP4 = PROMO_DIR / "tashan_ai_cowork_promo_16x9.mp4"
PORT = 18899


def synthesize_ambient_wav(wav_path: Path, duration_s: float = 48.0, sr: int = 44100) -> None:
    """Warm minimalist ambient chord pad (Cmaj9 -> Fmaj7 -> Am9 -> G6add9)."""
    chords = [
        [261.63, 329.63, 392.00, 493.88, 587.33],
        [174.61, 261.63, 329.63, 349.23, 440.00],
        [220.00, 261.63, 329.63, 392.00, 493.88],
        [196.00, 246.94, 293.66, 329.63, 440.00],
    ]
    n_samples = int(duration_s * sr)
    chord_dur = 5.5
    frames = bytearray()
    two_pi = 2.0 * math.pi

    for i in range(n_samples):
        t = i / sr
        c_pos = (t / chord_dur) % len(chords)
        c_idx = int(c_pos)
        c_next = (c_idx + 1) % len(chords)
        frac = c_pos - c_idx
        xf = max(0.0, min(1.0, (frac - 0.74) / 0.26))
        xf = xf * xf * (3.0 - 2.0 * xf)

        val = 0.0
        for f in chords[c_idx]:
            val += (1.0 - xf) * (0.75 * math.sin(two_pi * f * t) + 0.16 * math.sin(two_pi * f * 2.0 * t))
        for f in chords[c_next]:
            val += xf * (0.75 * math.sin(two_pi * f * t) + 0.16 * math.sin(two_pi * f * 2.0 * t))

        lfo = 0.86 + 0.14 * math.sin(two_pi * 0.20 * t)
        env = 1.0
        if t < 2.0:
            env = t / 2.0
        elif t > duration_s - 3.0:
            env = max(0.0, (duration_s - t) / 3.0)

        sample = int(max(-32767, min(32767, val * lfo * env * 1300.0)))
        frames += struct.pack("<hh", sample, sample)

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))


def get_el_center_in_studio(page, iframe_selector: str, el_selector: str) -> tuple[float, float] | None:
    """Compute exact rendered screen (x, y) center of an element inside a scaled/positioned iframe."""
    return page.evaluate(
        """([iframeSel, elSel]) => {
            const ifr = document.querySelector(iframeSel);
            if (!ifr) return null;
            const doc = ifr.contentDocument;
            if (!doc) return null;
            const el = doc.querySelector(elSel);
            if (!el) return null;
            const ir = ifr.getBoundingClientRect();
            const scaleX = ir.width / (ifr.offsetWidth || 1);
            const scaleY = ir.height / (ifr.offsetHeight || 1);
            const r = el.getBoundingClientRect();
            return [
                ir.left + (r.left + r.width / 2) * scaleX,
                ir.top + (r.top + r.height / 2) * scaleY
            ];
        }""",
        [iframe_selector, el_selector],
    )


def move_and_click(page, iframe_sel: str, el_sel: str, move_ms: int = 600, pause_after: float = 0.65, right_click: bool = False):
    pos = get_el_center_in_studio(page, iframe_sel, el_sel)
    if not pos:
        print(f"WARN: element not found: {iframe_sel} -> {el_sel}")
        return
    x, y = pos
    page.evaluate("([x, y, ms]) => window.Stage.moveCursor(x, y, ms)", [x, y, move_ms])
    time.sleep(move_ms / 1000.0 + 0.08)
    page.evaluate("([x, y]) => window.Stage.clickEffect(x, y)", [x, y])
    page.evaluate(
        """([iframeSel, elSel, isRight]) => {
            const ifr = document.querySelector(iframeSel);
            const el = ifr && ifr.contentDocument && ifr.contentDocument.querySelector(elSel);
            if (!el) return;
            if (isRight) {
                const r = el.getBoundingClientRect();
                el.dispatchEvent(new MouseEvent("contextmenu", {
                    bubbles: true, cancelable: true, button: 2,
                    clientX: r.left + r.width / 2, clientY: r.top + r.height / 2
                }));
            } else {
                el.click();
            }
        }""",
        [iframe_sel, el_sel, right_click],
    )
    time.sleep(pause_after)


def record_promo() -> Path:
    srv = demo_server.start_server(PORT)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    tmp_dir = Path(tempfile.mkdtemp(prefix="tashan_promo_v2_"))
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                args=[
                    "--disable-web-security",
                    "--autoplay-policy=no-user-gesture-required",
                    "--window-size=1920,1200",
                    "--force-device-scale-factor=1",
                ],
            )
            context = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                record_video_dir=str(tmp_dir),
                record_video_size={"width": 1920, "height": 1080},
                device_scale_factor=1,
            )
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{PORT}/promo/stage.html", wait_until="load")
            time.sleep(1.4)

            # Populate pet data
            page.evaluate("""() => {
                const pf = document.getElementById("petFrame");
                if (pf && pf.contentWindow && pf.contentWindow.onPetData) {
                    fetch("/api/pet-summary").then(r => r.json()).then(d => pf.contentWindow.onPetData(d));
                }
            }""")
            time.sleep(0.35)

            # ================= INTRO (0 - 2.8s) =================
            time.sleep(2.3)

            # ================= ACT 1: PET-FIRST (STEADY LEFT-COPY / RIGHT-PET) =================
            # 幕 1：桌面上的「他山之石」
            page.evaluate("""() => {
                Stage.showIntro(false);
                Stage.setPetMode("showcase");
                Stage.setHeroCopy(
                    "01 · 桌面灵窗",
                    "给你的智能体开一扇<span class='hl'>桌面小窗</span>",
                    "会呼吸、会回应的「他山之石」，让黑盒里的 AI 变成身边伙伴"
                );
            }""")
            time.sleep(1.5)

            # Click pet twice -> joyful bounce & bubbles
            move_and_click(page, "#petFrame", "#petWrap", move_ms=650, pause_after=1.25)
            move_and_click(page, "#petFrame", "#petWrap", move_ms=300, pause_after=1.25)

            # 幕 2：六种学科，六种色彩
            page.evaluate("""() => {
                Stage.setHeroCopy(
                    "02 · 专属定制",
                    "六种学科，<span class='hl'>六种色彩</span>",
                    "右键随时换肤、起名，定制属于你的探索伙伴"
                );
            }""")
            time.sleep(0.9)

            # Right-click pet -> Context Menu -> Settings -> Cycle all 6 gemstone skins!
            move_and_click(page, "#petFrame", "#petWrap", move_ms=420, pause_after=0.95, right_click=True)
            move_and_click(page, "#petFrame", "#ctxSettings", move_ms=480, pause_after=0.75)

            for idx in range(1, 7):
                move_and_click(page, "#petFrame", f"#skinRow button:nth-child({idx + 1})", move_ms=340, pause_after=0.58)

            # Return to Jade / Auto & close Settings
            move_and_click(page, "#petFrame", "#btnDoneSet", move_ms=450, pause_after=0.5)

            # 幕 3：抬眼即见，不打扰专注 -> 展开迷你看板 -> 点「打开完整灵窗 ↗」顺滑转场!
            page.evaluate("""() => {
                Stage.setHeroCopy(
                    "03 · 轻量微窗",
                    "抬眼即见，<span class='hl'>不打扰专注</span>",
                    "轻点展开今日人机动态，一键推开完整灵窗"
                );
            }""")
            time.sleep(0.8)
            move_and_click(page, "#petFrame", "#capPanel", move_ms=480, pause_after=1.8)

            # Click "打开完整看板 ↗" -> THE ONE SINGLE SMOOTH TRANSITION into Steady Full Dashboard!
            move_and_click(page, "#petFrame", "#btnOpenWeb", move_ms=560, pause_after=0.15)
            page.evaluate("""() => {
                const pf = document.getElementById("petFrame");
                if (pf && pf.contentDocument) {
                    const cap = pf.contentDocument.getElementById("capPanel");
                    if (cap) cap.click();
                }
                Stage.hideHeroCopy();
                Stage.setPetMode("docked");
                Stage.showBrowser(true);
            }""")
            time.sleep(1.1)

            # ================= ACT 2: FULL WEB DASHBOARD (100% FIXED STEADY FRAME) =================
            # 幕 4：先看个人 AI 使用习惯与风格（单人即刚需）
            page.evaluate("""() => {
                Stage.setTopCopy(
                    "透过与 AI 的互动，照见自己的<span class='hl'>探索习惯与风格</span>",
                    "独自做科研或写代码时，自动记录你的主力工具、偏爱模型与每日投入"
                );
            }""")
            time.sleep(1.5)
            # Switch between 今天 and 近7天 in steady frame to show usage habits & tool/model mix
            move_and_click(page, "#dashFrame", '#scopeSeg button[data-scope="today"]', move_ms=650, pause_after=1.45)
            move_and_click(page, "#dashFrame", '#scopeSeg button[data-scope="7d"]', move_ms=420, pause_after=1.35)

            # 幕 5：进一步拆解人机节奏（分清你在忙，还是 AI 在替你忙）
            page.evaluate("""() => {
                Stage.setTopCopy(
                    "分清你在忙，还是 <span class='hl'>AI 在替你忙</span>",
                    "记录你的每一次输入，也看见 AI 默默接力的每小时"
                );
            }""")
            time.sleep(0.9)

            # Smoothly click day pills in the steady frame (NO zooming!)
            move_and_click(page, "#dashFrame", '#activityDayPills button[data-act-day="2026-12-16"]', move_ms=680, pause_after=1.35)
            move_and_click(page, "#dashFrame", '#activityDayPills button[data-act-day="2026-12-17"]', move_ms=420, pause_after=1.1)
            move_and_click(page, "#dashFrame", '#activityDayPills button[data-act-day="2026-12-18"]', move_ms=420, pause_after=1.2)

            # 幕 6：断开即私人伴侣，连入即人机混合世界
            page.evaluate("""() => {
                Stage.setTopCopy(
                    "断开是私人伴侣，连入亦可见<span class='hl'>同伴与数字员工同行</span>",
                    "人与 AI 皆为一等公民 · 各自独立探索，也能在同一片空间隔空同频"
                );
            }""")
            time.sleep(0.75)
            move_and_click(page, "#dashFrame", '#viewSeg button[data-view="team"]', move_ms=660, pause_after=1.6)
            # Expand 林知遥's inline 24h bar on team view
            move_and_click(page, "#dashFrame", '[data-toggle-act="act-linzhiyao"]', move_ms=650, pause_after=1.7)
            # Toggle sort between 使用量 and 近期活跃
            move_and_click(page, "#dashFrame", '#sortSeg button[data-sort="usage"]', move_ms=520, pause_after=1.25)
            move_and_click(page, "#dashFrame", '#sortSeg button[data-sort="active"]', move_ms=380, pause_after=1.15)

            # ================= ACT 3: MINIMALIST OUTRO =================
            page.evaluate("""() => {
                Stage.hideCursor();
                Stage.hideTopCopy();
                Stage.showOutro(true);
            }""")
            time.sleep(3.5)

            video_path = Path(page.video.path())
            context.close()
            browser.close()

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
            capture_output=True, text=True, check=True,
        )
        dur = float(probe.stdout.strip())
        print(f"Recorded v2 WebM duration: {dur:.2f}s")

        wav_path = tmp_dir / "ambient.wav"
        synthesize_ambient_wav(wav_path, duration_s=dur + 0.3)

        subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", str(video_path),
                "-i", str(wav_path),
                "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                "-vf", "crop=1920:990:0:0,pad=1920:1080:0:45:color=white",
                "-pix_fmt", "yuv420p",
                "-r", "60",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                "-movflags", "+faststart",
                str(OUT_MP4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        print(f"Rendered v2 MP4: {OUT_MP4} ({OUT_MP4.stat().st_size / 1024 / 1024:.2f} MB)")

        kf_dir = PROMO_DIR / "keyframes"
        kf_dir.mkdir(exist_ok=True)
        for idx, ts in enumerate([1.2, 13.5, 29.0, 36.5, 45.0, max(1.0, dur - 1.5)], 1):
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(OUT_MP4), "-frames:v", "1", str(kf_dir / f"v3_kf_{idx}.png")],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        return OUT_MP4
    finally:
        srv.shutdown()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    record_promo()
