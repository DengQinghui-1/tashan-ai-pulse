#!/usr/bin/env python3
"""
Music-First Beat-Locked 16:9 (1920x1080, 60fps) Promo Renderer for「他山灵窗」.
==============================================================================
Reads exact musical measure downbeats from `promo/scoring/beat_map.json` and
muxes the 48kHz studio-mastered chamber score `promo/scoring/stems/lingchuang_master.wav`
(-13.78 LUFS, -1.11 dBTP).

Visual styling, steady framing, and「他山灵窗」copy are preserved intact; only
event timestamps are micro-locked to the musical barlines:
  - Cursor glide begins `move_ms` BEFORE the target downbeat (anacrusis)
  - Click ripple & UI state transition land DEAD ON the musical downbeat (`t0 + beat_sec`)
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright
import demo_server

ROOT = Path(__file__).resolve().parent.parent
PROMO_DIR = ROOT / "promo"
SCORING_DIR = PROMO_DIR / "scoring"
BEAT_MAP_PATH = SCORING_DIR / "beat_map.json"
MASTER_WAV_PATH = SCORING_DIR / "selected_bgm_xiaoyu.wav"
OUT_MP4 = PROMO_DIR / "tashan_ai_cowork_promo_16x9.mp4"
SCORING_OUT_MP4 = SCORING_DIR / "out" / "tashan_lingchuang_master_16x9.mp4"
PORT = 18899


def wait_until(t0: float, target_sec: float) -> None:
    """Sleep with sub-5ms precision until monotonic clock reaches `t0 + target_sec`."""
    while True:
        rem = (t0 + target_sec) - time.monotonic()
        if rem <= 0.0:
            return
        if rem > 0.025:
            time.sleep(rem - 0.012)
        else:
            time.sleep(max(0.001, rem * 0.5))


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


def click_at_beat(
    page,
    t0: float,
    beat_sec: float,
    iframe_sel: str,
    el_sel: str,
    move_ms: int = 460,
    right_click: bool = False,
) -> None:
    """
    Begin silky cursor glide during the musical anacrusis (`beat_sec - move_ms/1000`),
    and fire the click ripple + DOM interaction dead-center on `beat_sec`.
    """
    lead_sec = move_ms / 1000.0
    wait_until(t0, max(0.0, beat_sec - lead_sec))
    pos = get_el_center_in_studio(page, iframe_sel, el_sel)
    if not pos:
        print(f"WARN: element not found before beat {beat_sec:.3f}s: {iframe_sel} -> {el_sel}")
        wait_until(t0, beat_sec)
        return
    x, y = pos
    page.evaluate("([x, y, ms]) => window.Stage.moveCursor(x, y, ms)", [x, y, move_ms])

    wait_until(t0, beat_sec)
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


def record_promo() -> Path:
    if not BEAT_MAP_PATH.exists() or not MASTER_WAV_PATH.exists():
        raise FileNotFoundError(
            "Missing beat_map.json or lingchuang_master.wav — run `promo/scoring/compose_lingchuang_master.py` first."
        )

    beat_map = json.loads(BEAT_MAP_PATH.read_text(encoding="utf-8"))
    cues = beat_map["cues"]
    total_dur = float(beat_map["total_duration"])

    srv = demo_server.start_server(PORT)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()

    tmp_dir = Path(tempfile.mkdtemp(prefix="tashan_lingchuang_sync_"))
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
            pet_manifest = (ROOT / "pet" / "manifest.json").read_text(encoding="utf-8")
            context.add_init_script(f"window.tashanManifest = {pet_manifest};")
            page = context.new_page()
            page.goto(f"http://127.0.0.1:{PORT}/promo/stage.html", wait_until="load")
            # Anchor monotonic musical timeline `t = 0.000s` right when stage & Intro Card are painted!
            t0 = time.monotonic()

            # Populate pet live summary immediately during Bar 1 pre-anacrusis
            page.evaluate("""() => {
                const pf = document.getElementById("petFrame");
                if (pf && pf.contentWindow && pf.contentWindow.onPetData) {
                    fetch("/api/pet-summary").then(r => r.json()).then(d => pf.contentWindow.onPetData(d));
                }
            }""")

            # ================= BARS 1-4 (0.000 - 4.800s): SOLO PIANO INTRO =================
            # Unaccompanied solo piano plays A4 - B4 - F#5 ... E5 - D5 - A4 over Intro Card

            # ================= PART I (3/4, 150 BPM, 1.200s/bar): PET SHOWCASE =================
            # Bar 5 Beat 1 (4.800s): 01 · 桌面灵窗 + Pet enter on Waltz Period Downbeat!
            wait_until(t0, cues["act1_1_enter"])
            page.evaluate("""() => {
                Stage.showIntro(false);
                Stage.setPetMode("showcase");
                Stage.setHeroCopy(
                    "01 · 桌面灵窗",
                    "给你的智能体开一扇<span class='hl'>桌面小窗</span>",
                    "会呼吸、会回应的「他山之石」，让黑盒里的 AI 变成身边伙伴"
                );
            }""")

            # Bar 6 Beat 1 (6.000s) & Bar 8 Beat 1 (8.400s): Two joyful bounces on measure downbeats
            click_at_beat(page, t0, cues["pet_click_1"], "#petFrame", "#petWrap", move_ms=560)
            click_at_beat(page, t0, cues["pet_click_2"], "#petFrame", "#petWrap", move_ms=340)

            # Bar 9 Beat 1 (9.600s): 02 · 专属定制
            wait_until(t0, cues["act1_2_copy"])
            page.evaluate("""() => {
                Stage.setHeroCopy(
                    "02 · 专属定制",
                    "多种学科，<span class='hl'>多种色彩</span>",
                    "右键随时换肤、起名（如小玉、小石头），定制你的探索伙伴"
                );
            }""")

            # Bar 10 Beat 1 (10.800s): Right-click -> Bar 11 Beat 1 (12.000s): Open Settings
            click_at_beat(page, t0, cues["pet_right_click"], "#petFrame", "#petWrap", move_ms=420, right_click=True)
            click_at_beat(page, t0, cues["pet_open_settings"], "#petFrame", "#ctxSettings", move_ms=440)

            # Bars 13-18 (14.400s .. 20.400s): Cycle all 6 gemstone skins — 1 skin per Bar Downbeat!
            for idx, skin_beat in enumerate(cues["skin_clicks"], start=1):
                click_at_beat(
                    page,
                    t0,
                    float(skin_beat),
                    "#petFrame",
                    f"#skinRow button:nth-child({idx + 1})",
                    move_ms=360,
                )

            # Bar 19 Beat 1 (21.600s): Click 完成 to close Settings
            click_at_beat(page, t0, cues["pet_close_settings"], "#petFrame", "#btnDoneSet", move_ms=440)

            # Bar 20 Beat 1 (22.800s): 03 · 轻量微窗
            wait_until(t0, cues["act1_3_copy"])
            page.evaluate("""() => {
                Stage.setHeroCopy(
                    "03 · 轻量微窗",
                    "抬眼即见，<span class='hl'>不打扰专注</span>",
                    "轻点查看今日 AI 使用轨迹，一键展开完整记录"
                );
            }""")

            # Bar 21 Beat 1 (24.000s): Expand Mini-Window (followed by Bar 22 Ritenuto + Caesura!)
            click_at_beat(page, t0, cues["pet_open_mini"], "#petFrame", "#capPanel", move_ms=460)

            # ================= PART II (4/4, 80 BPM, 3.000s/bar): FULL WEB WINDOW =================
            # Bar 23 Beat 1 (27.200s): GRAND HIT POINT — Click「打开完整看板/灵窗 ↗」on Cello D2 entry!
            click_at_beat(page, t0, cues["open_full_window"], "#petFrame", "#btnOpenWeb", move_ms=560)
            page.evaluate("""() => {
                const pf = document.getElementById("petFrame");
                if (pf && pf.contentDocument) {
                    const cap = pf.contentDocument.getElementById("capPanel");
                    if (cap) cap.click();
                }
                Stage.hideHeroCopy();
                Stage.setPetMode("docked");
                Stage.showBrowser(true);
                Stage.setTopCopy(
                    "看清自己的 <span class='hl'>AI 使用习惯与节奏</span>",
                    "自动记录主力工具、偏爱模型与每日投入，不打分，不内卷"
                );
            }""")

            # Bar 24 Beat 1 (30.200s) & Beat 3 (31.700s): Switch between 今天 and 近7天
            click_at_beat(page, t0, cues["dash_scope_today"], "#dashFrame", '#scopeSeg button[data-scope="today"]', move_ms=620)
            click_at_beat(page, t0, cues["dash_scope_7d"], "#dashFrame", '#scopeSeg button[data-scope="7d"]', move_ms=420)

            # Bar 25 Beat 1 (33.200s): Human <-> AI Dual-Track Counterpoint Caption
            wait_until(t0, cues["act2_2_copy"])
            page.evaluate("""() => {
                Stage.setTopCopy(
                    "分开统计你与 <span class='hl'>AI 各自的工作时间</span>",
                    "看见彼此的协作节律，也记得给自己留出空白、思考与休息"
                );
            }""")

            # Bar 25 Beat 3 (34.700s), Bar 26 Beat 1 (36.200s), Bar 26 Beat 3 (37.700s): Day pills
            click_at_beat(page, t0, cues["dash_day_1"], "#dashFrame", '#activityDayPills button[data-act-day="2026-12-16"]', move_ms=620)
            click_at_beat(page, t0, cues["dash_day_2"], "#dashFrame", '#activityDayPills button[data-act-day="2026-12-17"]', move_ms=420)
            click_at_beat(page, t0, cues["dash_day_3"], "#dashFrame", '#activityDayPills button[data-act-day="2026-12-18"]', move_ms=420)

            # Bar 27 Beat 1 (39.200s): Divisi Strings Horizon Opens — Switch to 团队 + Top Copy 3!
            click_at_beat(page, t0, cues["act2_3_team_enter"], "#dashFrame", '#viewSeg button[data-view="team"]', move_ms=620)
            page.evaluate("""() => {
                Stage.setTopCopy(
                    "断开是私人伴侣，连入亦可见<span class='hl'>同伴与数字员工同行</span>",
                    "人与 AI 皆为「一等公民」 · 各自独立探索，也能在同一片空间隔空同频"
                );
            }""")

            # Bar 28 Beat 1 (42.200s): Emotional Peak — Expand 林知遥's inline 24h rhythm bar
            click_at_beat(page, t0, cues["dash_expand_member"], "#dashFrame", '[data-toggle-act="act-linzhiyao"]', move_ms=600)

            # Bar 29 Beat 1 (45.200s) & Beat 3 (46.700s): Toggle sort modes
            click_at_beat(page, t0, cues["dash_sort_usage"], "#dashFrame", '#sortSeg button[data-sort="usage"]', move_ms=520)
            click_at_beat(page, t0, cues["dash_sort_active"], "#dashFrame", '#sortSeg button[data-sort="active"]', move_ms=380)

            # ================= BARS 30-31 (48.200 - 54.800s): CIRCULAR SOLO PIANO CODA =================
            wait_until(t0, cues["outro_enter"])
            page.evaluate("""() => {
                Stage.hideCursor();
                Stage.hideTopCopy();
                Stage.showOutro(true);
            }""")

            # Hold past final concert-hall silence decay (54.800s + 0.30s safety tail)
            wait_until(t0, total_dur + 0.30)
            t_close = time.monotonic()

            video_path = Path(page.video.path())
            context.close()
            browser.close()

        wall_elapsed = t_close - t0
        probe = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(video_path),
            ],
            capture_output=True, text=True, check=True,
        )
        dur_webm = float(probe.stdout.strip())
        # Trim exact pre-t0 load frames so video t=0.000s equals musical t0 to sub-frame precision!
        pre_roll = max(0.0, min(1.5, dur_webm - wall_elapsed))
        print(
            f"Recorded WebM: {dur_webm:.3f}s | Monotonic post-t0: {wall_elapsed:.3f}s | "
            f"Trimmed load pre-roll: {pre_roll:.3f}s -> Target Master: {total_dur:.3f}s"
        )

        subprocess.run(
            [
                "ffmpeg", "-y",
                "-ss", f"{pre_roll:.3f}",
                "-i", str(video_path),
                "-i", str(MASTER_WAV_PATH),
                "-t", f"{total_dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                "-vf", "crop=1920:990:0:0,pad=1920:1080:0:45:color=white",
                "-pix_fmt", "yuv420p",
                "-r", "60",
                "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-movflags", "+faststart",
                str(OUT_MP4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        SCORING_OUT_MP4.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(OUT_MP4, SCORING_OUT_MP4)
        print(f"Rendered Beat-Locked Master MP4: {OUT_MP4} ({OUT_MP4.stat().st_size / 1024 / 1024:.2f} MB)")

        kf_dir = PROMO_DIR / "keyframes"
        kf_dir.mkdir(exist_ok=True)
        audit_times = [
            ("sync_kf1_intro", 2.00),
            ("sync_kf2_pet_waltz", 6.35),
            ("sync_kf3_skin6_amethyst", 20.65),
            ("sync_kf4_full_window_hit", 28.10),
            ("sync_kf5_team_horizon", 42.80),
            ("sync_kf6_outro_coda", 50.50),
        ]
        for stem_name, ts in audit_times:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", str(OUT_MP4),
                    "-frames:v", "1", str(kf_dir / f"{stem_name}.png"),
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        return OUT_MP4
    finally:
        srv.shutdown()
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    record_promo()
