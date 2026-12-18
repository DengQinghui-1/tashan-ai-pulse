#!/usr/bin/env python3
"""
Music-First Original Chamber Film Score for「他山灵窗」(Tashan LingChuang)
==========================================================================
Grounded in the 5 conservatory composition & audio-vision pillars documented in
`COMPOSITION_THEORY_AND_DESIGN.md`:

  1. Jan LaRue (SHMRG): Dimensional compensation — slow 1-chord/bar harmonic
     rhythm whenever surface rhythm moves; generous silence & breath.
  2. Schoenberg & Caplin (Tight-Knit Syntax): Clear 4-bar classical groupings
     around a memorable 3-note leitmotif (`A4 -> B4 -> F#5` in D Major).
  3. Lerdahl & Jackendoff (GTTM): Strict metrical grid (zero irregular float
     divisions!) + explicit phrase-boundary breathing rests + true Ritenuto &
     Half-Cadence Caesura at the structural threshold.
  4. Samuel Adler (3-Plane Register Stratification):
       - Foreground melody: C5 - A5 (Grand Piano RH / CelestaBeat-1 harmonic C6)
       - Middleground harmony/counterpoint: C3 - A4 (1-note/beat 3/4 waltz LH;
         Piano <-> Tenor Cello contrapuntal dialogue in 4/4; Divisi Strings)
       - Background bass: D2 - A2 (enters ONLY at the 4/4 Full-Window horizon)
     With authentic CC64 pedal lift-and-repress on every barline.
  5. Michel Chion (Audio-Vision): Music leads; exports `beat_map.json` so
     Playwright schedules every title entrance, pet bounce, 6-skin click,
     window expansion, and dashboard toggle right on musical downbeats.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from score_engine import (
    MidiStemBuilder,
    StemMixSpec,
    audit_audio,
    generate_concert_hall_ir,
    generate_transition_fx,
    mix_and_master_stems,
    render_midi_to_wav,
)

BASE_DIR = Path(__file__).resolve().parent
SOUNDFONT_PATH = BASE_DIR / "soundfonts" / "MuseScore_General.sf2"
MIDI_DIR = BASE_DIR / "midi"
STEMS_DIR = BASE_DIR / "stems"
BEAT_MAP_PATH = BASE_DIR / "beat_map.json"

# ===========================================================================
# 1. Musical Metrical Grid Architecture (Music First!)
# ===========================================================================
# Part I: 3/4 Intimate Chamber Waltz (Quarter = 150 BPM -> 1 beat = 0.40s, 1 bar = 1.20s)
P1_BEAT = 0.400
P1_BAR = 3 * P1_BEAT  # 1.200s exact

# Bars 1..21 run in strict 3/4 time (21 * 1.200s = 25.200s):
#   Bars 1-4   (0.000 -  4.800s): Solo Piano Unaccompanied Intro (Intro Card)
#   Bars 5-8   (4.800 -  9.600s): 4-bar Antecedent Period (01 · 桌面灵窗 + 2 Pet Clicks)
#   Bars 9-12  (9.600 - 14.400s): 4-bar Setup Phrase (02 · 专属定制 + Right-Click + Settings)
#   Bars 13-18 (14.400 - 21.600s): 6-bar Gemstone Variation (6 Skins, 1 per Bar Downbeat!)
#   Bars 19-21 (21.600 - 25.200s): Close Settings + 03 · 轻量微窗 + Open Mini-Window
#   Bar  22    (25.200 - 27.200s): Ritenuto Half-Cadence on A9sus4->Aadd9 + 0.45s Caesura breath!

# Part II: 4/4 Broad Neo-Classical & Contrapuntal Chamber Score
# (Quarter = 80 BPM -> 1 beat = 0.750s, 1 half-bar = 1.500s, 1 bar = 3.000s)
P2_START = 27.200
P2_BEAT = 0.750
P2_BAR = 4 * P2_BEAT  # 3.000s exact

# Bars 23..31 in 4/4 time starting at 27.200s:
#   Bar 23 (27.200 - 30.200s): GRAND HIT POINT — Full「他山灵窗」Opens (Personal Habits)
#   Bar 24 (30.200 - 33.200s): Scope toggles (`今天` @ Beat 1, `近7天` @ Beat 3)
#   Bar 25 (33.200 - 36.200s): Human <-> AI Counterpoint I (Caption 2 @ Beat 1, `12-16` @ Beat 3)
#   Bar 26 (36.200 - 39.200s): Human <-> AI Counterpoint II (`12-17` @ Beat 1, `12-18` @ Beat 3)
#   Bar 27 (39.200 - 42.200s): Horizon Opens — Divisi Strings enter (`团队` view @ Beat 1)
#   Bar 28 (42.200 - 45.200s): Emotional Peak — Expand inline 24h rhythm @ Beat 1
#   Bar 29 (45.200 - 48.200s): Cadential Prep (`按使用量` @ Beat 1, `按近期活跃` @ Beat 3)
#   Bar 30 (48.200 - 51.200s): Coda Tonic Arrival (Outro Card @ Beat 1; solo motif return)
#   Bar 31 (51.200 - 54.800s): Rolled Dadd9 final resonance decaying naturally to silence

TOTAL_DURATION = 54.800


def bar_p1(bar_num: int, beat: float = 1.0) -> float:
    """Exact timestamp (sec) for 1-indexed Bar (1..21) and 1-indexed Beat (1..3) in Part I (3/4)."""
    assert 1 <= bar_num <= 22
    return round((bar_num - 1) * P1_BAR + (beat - 1.0) * P1_BEAT, 4)


def bar_p2(bar_num: int, beat: float = 1.0) -> float:
    """Exact timestamp (sec) for Bar (23..31) and 1-indexed Beat (1..4) in Part II (4/4)."""
    assert bar_num >= 23
    return round(P2_START + (bar_num - 23) * P2_BAR + (beat - 1.0) * P2_BEAT, 4)


def build_beat_map() -> Dict[str, object]:
    """Export authoritative beat-locked cue sheet for Playwright video choreography."""
    cues = {
        # Part I (3/4, 150 BPM, 1.200s/bar)
        "intro_start": 0.000,
        "act1_1_enter": bar_p1(5, 1.0),          # 4.800s: Intro fades, 01 · 桌面灵窗 + Pet enter
        "pet_click_1": bar_p1(6, 1.0),           # 6.000s: First pet joyful bounce
        "pet_click_2": bar_p1(8, 1.0),           # 8.400s: Second pet joyful bounce
        "act1_2_copy": bar_p1(9, 1.0),           # 9.600s: 02 · 专属定制 copy
        "pet_right_click": bar_p1(10, 1.0),      # 10.800s: Right-click context menu
        "pet_open_settings": bar_p1(11, 1.0),    # 12.000s: Open Pet Settings panel
        "skin_clicks": [
            bar_p1(13, 1.0),                     # 14.400s: Skin 1 (翡翠 · 理工)
            bar_p1(14, 1.0),                     # 15.600s: Skin 2 (琥珀 · 生命)
            bar_p1(15, 1.0),                     # 16.800s: Skin 3 (玛瑙 · 人文)
            bar_p1(16, 1.0),                     # 18.000s: Skin 4 (灿金 · 数理)
            bar_p1(17, 1.0),                     # 19.200s: Skin 5 (青金 · 信息)
            bar_p1(18, 1.0),                     # 20.400s: Skin 6 (紫水晶 · 艺术)
        ],
        "pet_close_settings": bar_p1(19, 1.0),   # 21.600s: Click 完成 to close Settings
        "act1_3_copy": bar_p1(20, 1.0),          # 22.800s: 03 · 轻量微窗 copy
        "pet_open_mini": bar_p1(21, 1.0),        # 24.000s: Click 迷你灵窗 capsule

        # Part II (4/4, 80 BPM, 3.000s/bar, starting right after Ritenuto + Caesura)
        "open_full_window": bar_p2(23, 1.0),     # 27.200s: Click 打开完整灵窗 ↗ + Top Copy 1
        "dash_scope_today": bar_p2(24, 1.0),     # 30.200s: Click 今天
        "dash_scope_7d": bar_p2(24, 3.0),        # 31.700s: Click 近7天
        "act2_2_copy": bar_p2(25, 1.0),          # 33.200s: Top Copy 2 (分清你在忙，还是 AI 在替你忙)
        "dash_day_1": bar_p2(25, 3.0),           # 34.700s: Click 12-16
        "dash_day_2": bar_p2(26, 1.0),           # 36.200s: Click 12-17
        "dash_day_3": bar_p2(26, 3.0),           # 37.700s: Click 12-18
        "act2_3_team_enter": bar_p2(27, 1.0),    # 39.200s: Top Copy 3 + Click 团队 (Strings enter!)
        "dash_expand_member": bar_p2(28, 1.0),   # 42.200s: Expand 林知遥 24h bar (Emotional peak)
        "dash_sort_usage": bar_p2(29, 1.0),      # 45.200s: Click 按使用量
        "dash_sort_active": bar_p2(29, 3.0),     # 46.700s: Click 按近期活跃
        "outro_enter": bar_p2(30, 1.0),          # 48.200s: Minimalist Outro Card fades in on Tonic D
        "total_duration": TOTAL_DURATION,        # 54.800s: Clean concert-hall silence
    }
    return {
        "title": "《灵窗 · LingChuang》— Chamber Score in D Major",
        "key": "D Major",
        "leitmotif": ["A4", "B4", "F#5"],
        "part_1": {"bars": "1-22", "meter": "3/4", "bpm_quarter": 150, "bar_sec": P1_BAR},
        "part_2": {"bars": "23-31", "meter": "4/4", "bpm_quarter": 80, "bar_sec": P2_BAR, "start_sec": P2_START},
        "total_duration": TOTAL_DURATION,
        "cues": cues,
    }


# ===========================================================================
# 2. Helper Phrasing Primitives (Strict Register & Pedal Hygiene)
# ===========================================================================

def _waltz_lh_bar(
    piano: MidiStemBuilder,
    bar_num: int,
    pitches_123: Tuple[str, str, str],
    vel_root: int = 46,
) -> None:
    """
    Transparent classical 3/4 accompaniment:
      - Clean CC64 sustain pedal reset at Bar Beat 1
      - 1 single soft note per beat (Root -> 5th -> 10th/Octave) in C3-D4 middleground
      - Beat 1 slightly warmer, Beats 2-3 feather-light so foreground melody sings effortlessly.
    """
    t0 = bar_p1(bar_num, 1.0)
    piano.add_pedal(t0, P1_BAR, channel=0, lift_before_ms=32.0, press_after_ms=18.0)
    p1, p2, p3 = pitches_123
    piano.add_note(t0, P1_BEAT * 2.5, p1, vel_root, channel=0, humanize_ms=5.0, vel_jitter=2)
    piano.add_note(t0 + P1_BEAT, P1_BEAT * 1.6, p2, vel_root - 6, channel=0, humanize_ms=6.0, vel_jitter=2)
    piano.add_note(t0 + 2 * P1_BEAT, P1_BEAT * 1.1, p3, vel_root - 8, channel=0, humanize_ms=6.0, vel_jitter=2)


def _ostinato_44_bar(
    piano: MidiStemBuilder,
    bar_num: int,
    bass_note: str,
    eighths_7: Sequence[str],
    vel_bass: int = 54,
    vel_inner: int = 46,
) -> None:
    """
    Clean post-minimalist 4/4 accompaniment (Ólafur Arnalds / Max Richter clarity):
      - Clean pedal reset on Beat 1
      - Warm Beat-1 foundation note + 7 gentle eighth-note pulses in C3-A4 middleground
      - Zero dense block chords; leaves C5-A5 wide open for melody and A3-F#4 open for Cello!
    """
    t0 = bar_p2(bar_num, 1.0)
    eighth = P2_BEAT * 0.5  # 0.375s
    piano.add_pedal(t0, P2_BAR, channel=0, lift_before_ms=38.0, press_after_ms=20.0)
    piano.add_note(t0, P2_BAR * 0.92, bass_note, vel_bass, channel=0, humanize_ms=4.0, vel_jitter=2)
    for idx, pitch in enumerate(eighths_7, start=1):
        accent = 3 if idx == 4 else (-2 if idx % 2 == 1 else 0)
        piano.add_note(
            t0 + idx * eighth,
            eighth * 1.45,
            pitch,
            vel_inner + accent,
            channel=0,
            humanize_ms=5.5,
            vel_jitter=2,
        )


def _bowed_phrase(
    builder: MidiStemBuilder,
    notes: Sequence[Tuple[float, float, str, int]],
    cc11_lo: int = 50,
    cc11_hi: int = 104,
    vibrato: int = 36,
) -> None:
    """Expressive solo cello bowing with organic CC11 dynamic arc per note."""
    if not notes:
        return
    builder.add_cc(max(0.0, notes[0][0] - 0.04), 1, vibrato, channel=0)
    for t0, dur, pitch, vel in notes:
        builder.add_note(t0, dur + 0.05, pitch, vel, channel=0, humanize_ms=7.0, vel_jitter=2)
        if dur >= 0.45:
            builder.add_cc_curve(
                t0,
                t0 + dur,
                11,
                [
                    (0.0, cc11_lo),
                    (0.36, cc11_hi),
                    (0.78, int(cc11_hi * 0.91)),
                    (1.0, int(cc11_lo * 0.86)),
                ],
                channel=0,
                step_ms=25.0,
            )


def _divisi_string_bar(
    strings: MidiStemBuilder,
    t0: float,
    dur: float,
    pitches: Sequence[str],
    vel: int,
    cc11_curve: Sequence[Tuple[float, float]],
) -> None:
    """Wide-spaced Samuel Adler open string voicing (never muddy in low-mids)."""
    for idx, p in enumerate(pitches):
        v = vel + (4 if idx == len(pitches) - 1 else 0)
        strings.add_note(t0 + idx * 0.014, dur + 0.08, p, v, channel=0, humanize_ms=6.0, vel_jitter=2)
    strings.add_cc_curve(t0, t0 + dur, 11, cc11_curve, channel=0, step_ms=30.0)


# ===========================================================================
# 3. Compose《灵窗 · LingChuang》Master Score
# ===========================================================================

def compose_lingchuang_master() -> Dict[str, object]:
    print("\n=== Composing《灵窗 · LingChuang》(Music-First 3/4 -> 4/4 Chamber Score in D Major) ===")
    beat_map = build_beat_map()
    BEAT_MAP_PATH.write_text(json.dumps(beat_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  [Beat Map] Exported 23 beat-locked visual cues -> {BEAT_MAP_PATH}")

    piano = MidiStemBuilder("lingchuang_piano", seed=20261219)
    cello = MidiStemBuilder("lingchuang_cello", seed=20261220)
    strings = MidiStemBuilder("lingchuang_strings", seed=20261221)
    celesta = MidiStemBuilder("lingchuang_celesta", seed=20261222)

    # Studio Chamber Seating (Pan: 0=L .. 64=C .. 127=R)
    piano.set_program(0, channel=0, pan=62, volume=118, expression=110)     # Concert Grand Piano (Center)
    cello.set_program(42, channel=0, pan=76, volume=115, expression=82)     # Solo Cello (Center-Right)
    strings.set_program(49, channel=0, pan=64, volume=108, expression=64)   # Slow Divisi Strings (Wide Stereo)
    celesta.set_program(8, channel=0, pan=48, volume=96, expression=92)     # High Celesta Harmonics (Center-Left)

    # -----------------------------------------------------------------------
    # PART I: 3/4 Chamber Waltz (Bars 1-22, 0.000s - 27.200s)
    # -----------------------------------------------------------------------

    # [Bars 1-4 | 0.000 - 4.800s] SOLO UNACCOMPANIED PIANO OPENING (Intro Card)
    # Textbook transparency: ONLY 6 single crystalline notes across 4.8s!
    # Zero bass, zero arpeggios, zero competing instruments.
    piano.add_pedal(bar_p1(1, 2.0), P1_BAR * 1.65, channel=0)
    piano.add_note(bar_p1(1, 2.0), P1_BEAT * 1.05, "A4", 58, humanize_ms=4.0)   # 0.40s: gentle anacrusis
    piano.add_note(bar_p1(1, 3.0), P1_BEAT * 1.05, "B4", 63, humanize_ms=4.0)   # 0.80s: rising step
    piano.add_note(bar_p1(2, 1.0), P1_BAR * 1.15, "F#5", 70, humanize_ms=3.0)   # 1.20s: luminous 5th leap rings whole Bar 2!

    piano.add_pedal(bar_p1(3, 2.0), P1_BAR * 1.55, channel=0)
    piano.add_note(bar_p1(3, 2.0), P1_BEAT * 1.05, "E5", 60, humanize_ms=4.0)   # 2.80s: gentle answer
    piano.add_note(bar_p1(3, 3.0), P1_BEAT * 1.05, "D5", 57, humanize_ms=4.0)   # 3.20s: stepwise descent
    piano.add_note(bar_p1(4, 1.0), P1_BEAT * 2.15, "A4", 54, humanize_ms=4.0)   # 3.60s: settles + Beat 3 breath rest (4.40-4.80s)!

    # [Bars 5-8 | 4.800 - 9.600s] 4-BAR ANTECEDENT PERIOD (01 · 桌面灵窗 + 2 Pet Clicks)
    # 1 chord per bar: Dmaj7 -> Bm7 -> Gmaj7 -> Asus4/A
    _waltz_lh_bar(piano, 5, ("D3", "A3", "F#4"), vel_root=45)
    _waltz_lh_bar(piano, 6, ("B2", "F#3", "D4"), vel_root=46)
    _waltz_lh_bar(piano, 7, ("G2", "D3", "B3"), vel_root=46)
    _waltz_lh_bar(piano, 8, ("A2", "E3", "C#4"), vel_root=45)

    # Clear singing RH melody in C5-F#5 with breathing rest at Bar 8 Beat 3
    piano.add_note(bar_p1(5, 1.0), P1_BEAT * 1.95, "F#5", 68)                   # 4.80s: 01 · 桌面灵窗 enters
    piano.add_note(bar_p1(5, 3.0), P1_BEAT * 0.95, "E5", 62)
    piano.add_note(bar_p1(6, 1.0), P1_BEAT * 2.65, "D5", 70)                    # 6.00s: Pet Click 1!
    celesta.add_note(bar_p1(6, 1.0), P1_BEAT * 2.2, "D6", 42, humanize_ms=2.0)  # delicate 2-octave harmonic wink on bounce

    piano.add_note(bar_p1(7, 1.0), P1_BEAT * 1.0, "B4", 62)
    piano.add_note(bar_p1(7, 2.0), P1_BEAT * 1.0, "C#5", 64)
    piano.add_note(bar_p1(7, 3.0), P1_BEAT * 1.0, "D5", 67)
    piano.add_note(bar_p1(8, 1.0), P1_BEAT * 1.95, "E5", 68)                    # 8.40s: Pet Click 2! (Beat 3 = breath rest!)
    celesta.add_note(bar_p1(8, 1.0), P1_BEAT * 2.2, "E6", 42, humanize_ms=2.0)

    # [Bars 9-12 | 9.600 - 14.400s] 4-BAR CONSEQUENT SETUP (02 · 专属定制 + Context Menu + Settings)
    _waltz_lh_bar(piano, 9, ("D3", "A3", "F#4"), vel_root=46)
    _waltz_lh_bar(piano, 10, ("F#2", "C#3", "A3"), vel_root=46)
    _waltz_lh_bar(piano, 11, ("G2", "D3", "B3"), vel_root=47)
    _waltz_lh_bar(piano, 12, ("A2", "E3", "C#4"), vel_root=47)

    piano.add_note(bar_p1(9, 1.0), P1_BEAT * 1.0, "A4", 62)                     # 9.60s: 02 · 专属定制 enters
    piano.add_note(bar_p1(9, 2.0), P1_BEAT * 1.0, "B4", 65)
    piano.add_note(bar_p1(9, 3.0), P1_BEAT * 1.0, "D5", 67)
    piano.add_note(bar_p1(10, 1.0), P1_BEAT * 1.95, "C#5", 66)                  # 10.80s: Right-click menu
    piano.add_note(bar_p1(10, 3.0), P1_BEAT * 0.95, "A4", 60)
    piano.add_note(bar_p1(11, 1.0), P1_BEAT * 1.95, "B4", 66)                   # 12.00s: Click 设置
    piano.add_note(bar_p1(11, 3.0), P1_BEAT * 0.95, "D5", 64)
    piano.add_note(bar_p1(12, 1.0), P1_BEAT * 2.0, "E5", 65)                    # Beat 3 = clean breath before 6 skins!

    # [Bars 13-18 | 14.400 - 21.600s] 6-BAR GEMSTONE VARIATION (1 Skin per Bar Downbeat!)
    # Unbroken 3/4 waltz pulse; luminous circle-of-fifths / modal color shift per bar;
    # Single crystalline Celesta harmonic on Beat 1 in C6-A6 (2 octaves above LH -> zero masking).
    skin_bars = [
        # (bar_num, lh_123, rh_notes[(beat, dur_beats, pitch, vel)], celesta_pitch)
        (13, ("D3", "A3", "F#4"), [(1.0, 2.0, "F#5", 70), (3.0, 0.95, "G5", 65)], "F#6"),    # 14.40s: 翡翠 · 理工
        (14, ("B2", "F#3", "D4"), [(1.0, 2.0, "A5", 72), (3.0, 0.95, "F#5", 66)], "A6"),     # 15.60s: 琥珀 · 生命
        (15, ("F#2", "C#3", "A3"), [(1.0, 2.0, "E5", 69), (3.0, 0.95, "C#5", 63)], "E6"),    # 16.80s: 玛瑙 · 人文
        (16, ("G2", "D3", "B3"), [(1.0, 2.0, "D5", 70), (3.0, 0.95, "E5", 66)], "D6"),       # 18.00s: 灿金 · 数理
        (17, ("D3", "A3", "F#4"), [(1.0, 2.0, "F#5", 71), (3.0, 0.95, "D5", 65)], "F#6"),    # 19.20s: 青金 · 信息
        (18, ("E2", "B2", "G3"), [(1.0, 1.95, "G5", 72), (3.0, 0.90, "F#5", 66)], "G6"),     # 20.40s: 紫水晶 · 艺术
    ]
    for b_num, lh_notes, rh_list, cel_p in skin_bars:
        _waltz_lh_bar(piano, b_num, lh_notes, vel_root=48)
        for beat_pos, d_beats, r_pitch, r_vel in rh_list:
            piano.add_note(bar_p1(b_num, beat_pos), d_beats * P1_BEAT, r_pitch, r_vel)
        celesta.add_note(bar_p1(b_num, 1.0), P1_BEAT * 2.1, cel_p, 44, humanize_ms=2.0)

    # [Bars 19-22 | 21.600 - 27.200s] CLOSE SETTINGS, MINI-WINDOW & RITENUTO HALF-CADENCE CAESURA
    # Bar 19 (21.600s): Close Settings (`完成`)
    _waltz_lh_bar(piano, 19, ("A2", "E3", "C#4"), vel_root=47)
    piano.add_note(bar_p1(19, 1.0), P1_BEAT * 2.1, "E5", 67)

    # Bar 20 (22.800s): 03 · 轻量微窗 enters over expectant dominant pedal A2
    _waltz_lh_bar(piano, 20, ("A2", "F#3", "D4"), vel_root=47)
    piano.add_note(bar_p1(20, 1.0), P1_BEAT * 1.0, "D5", 64)
    piano.add_note(bar_p1(20, 2.0), P1_BEAT * 1.0, "E5", 66)
    piano.add_note(bar_p1(20, 3.0), P1_BEAT * 1.0, "F#5", 68)

    # Bar 21 (24.000 - 25.200s): Expand Mini-Window (`#capPanel`)
    _waltz_lh_bar(piano, 21, ("A2", "E3", "B3"), vel_root=48)
    piano.add_note(bar_p1(21, 1.0), P1_BEAT * 1.9, "E5", 68)
    piano.add_note(bar_p1(21, 3.0), P1_BEAT * 1.05, "D5", 64)

    # Bar 22 (25.200 - 27.200s): True Musical RITENUTO + Half-Cadence on Aadd9 + 0.45s CAESURA breath!
    # Stretches Beats 1..2..3 progressively (0.46s -> 0.54s -> 0.95s) and lifts pedal cleanly at 26.82s
    # so there is a poised chamber breath right before the 27.200s 4/4 downbeat!
    piano.add_pedal(25.200, 1.62, channel=0, lift_before_ms=30.0, press_after_ms=18.0)
    piano.add_note(25.200, 1.55, "A2", 52, humanize_ms=3.0)
    piano.add_note(25.660, 1.10, "E3", 48, humanize_ms=4.0)
    piano.add_chord(26.200, 0.62, ["B3", "C#4", "E4", "A4"], vel=54, roll_ms=26.0, humanize_ms=3.0)
    # 26.82s - 27.20s: Poised Concert-Hall Caesura Breath as cursor reaches「打开完整灵窗 ↗」!

    # -----------------------------------------------------------------------
    # PART II: 4/4 Broad Neo-Classical & Contrapuntal Chamber Score
    # (Bars 23-31, 27.200s - 54.800s, Quarter = 80 BPM, 1 Bar = 3.000s)
    # -----------------------------------------------------------------------

    # [Bars 23-24 | 27.200 - 33.200s] FULL「他山灵窗」OPENS — PERSONAL HABITS & STYLE
    # Grand Hit Point at 27.200s: Deep Solo Cello enters on D2; Piano restates Leitmotif in 4/4 augmentation!
    _ostinato_44_bar(piano, 23, "D2", ["A3", "D4", "F#4", "D4", "A3", "D4", "F#4"], vel_bass=58, vel_inner=46)
    _ostinato_44_bar(piano, 24, "B2", ["F#3", "B3", "D4", "B3", "F#3", "B3", "D4"], vel_bass=56, vel_inner=46)

    # Augmented Leitmotif in Foreground Piano RH (C5-A5): A4 -> B4 -> F#5 -> E5 -> D5
    piano.add_note(bar_p2(23, 1.0), P2_BEAT * 1.9, "A4", 72, humanize_ms=3.0)    # 27.20s: Window opens!
    piano.add_note(bar_p2(23, 3.0), P2_BEAT * 0.95, "B4", 70)
    piano.add_note(bar_p2(23, 4.0), P2_BEAT * 1.0, "D5", 73)
    piano.add_note(bar_p2(24, 1.0), P2_BEAT * 1.95, "F#5", 76)                   # 30.20s: Click 今天
    piano.add_note(bar_p2(24, 3.0), P2_BEAT * 1.85, "D5", 71)                    # 31.70s: Click 近7天

    # Warm Solo Cello bass foundation (Bars 23-24)
    _bowed_phrase(
        cello,
        [
            (bar_p2(23, 1.0), P2_BAR * 0.96, "D2", 74),
            (bar_p2(24, 1.0), P2_BEAT * 1.95, "B2", 72),
            (bar_p2(24, 3.0), P2_BEAT * 1.95, "F#2", 70),
        ],
        cc11_lo=52,
        cc11_hi=96,
    )

    # [Bars 25-26 | 33.200 - 39.200s] HUMAN <-> AI DUAL-TRACK COUNTERPOINT
    # ("分清你在忙，还是 AI 在替你忙")
    # Crisp High Piano (Human thinking/input on Beats 1-2) <-> Expressive Tenor Solo Cello
    # (AI continuing autonomously on Beats 3-4)! Pure two-voice contrapuntal dialogue.
    _ostinato_44_bar(piano, 25, "G2", ["D3", "G3", "B3", "G3", "D3", "G3", "B3"], vel_bass=55, vel_inner=44)
    _ostinato_44_bar(piano, 26, "A2", ["E3", "A3", "C#4", "A3", "E3", "A3", "C#4"], vel_bass=56, vel_inner=45)

    # Human Voice (High Piano, C5-G5, Beats 1-2 of each bar):
    piano.add_note(bar_p2(25, 1.0), P2_BEAT * 0.95, "G5", 74)                    # 33.20s: Caption 2 enters
    piano.add_note(bar_p2(25, 2.0), P2_BEAT * 1.15, "F#5", 72)                   # rests on Beats 3-4 for Cello!
    piano.add_note(bar_p2(26, 1.0), P2_BEAT * 0.95, "E5", 74)                    # 36.20s: Click 12-17
    piano.add_note(bar_p2(26, 2.0), P2_BEAT * 1.15, "D5", 71)                    # rests on Beats 3-4 for Cello!

    # AI Agent Voice (Tenor Solo Cello, A3-F#4, answering on Beats 3-4 of each bar!):
    _bowed_phrase(
        cello,
        [
            (bar_p2(25, 1.0), P2_BEAT * 1.85, "G2", 66),                         # quiet root anchor
            (bar_p2(25, 3.0), P2_BEAT * 0.98, "B3", 78),                         # 34.70s: Click 12-16 -> Cello answers!
            (bar_p2(25, 4.0), P2_BEAT * 0.98, "D4", 82),
            (bar_p2(26, 1.0), P2_BEAT * 1.85, "A2", 68),
            (bar_p2(26, 3.0), P2_BEAT * 0.98, "C#4", 80),                        # 37.70s: Click 12-18 -> Cello answers & lifts!
            (bar_p2(26, 4.0), P2_BEAT * 0.98, "E4", 84),
        ],
        cc11_lo=56,
        cc11_hi=106,
    )

    # [Bars 27-29 | 39.200 - 48.200s] HUMAN-AGENT COMMUNITY HORIZON (`团队` View & Emotional Peak)
    # ("断开是私人伴侣，连入亦可见同伴与数字员工同行")
    # Divisi Slow Strings bloom in wide open voicings (Gmaj7 -> D/F# -> Em7 -> A7sus4/A)
    _ostinato_44_bar(piano, 27, "G2", ["D3", "A3", "B3", "D4", "B3", "A3", "D3"], vel_bass=60, vel_inner=49)
    _ostinato_44_bar(piano, 28, "F#2", ["D3", "A3", "D4", "F#4", "D4", "A3", "D3"], vel_bass=62, vel_inner=50)
    _ostinato_44_bar(piano, 29, "E2", ["B2", "G3", "B3", "A2", "E3", "A3", "C#4"], vel_bass=59, vel_inner=48)

    # Soaring noble Piano RH theme at apex (A5), doubling gracefully in octaves only on Bar 28 peak
    piano.add_note(bar_p2(27, 1.0), P2_BEAT * 1.95, "F#5", 79)                   # 39.20s: Switch to 团队!
    piano.add_note(bar_p2(27, 3.0), P2_BEAT * 0.95, "G5", 78)
    piano.add_note(bar_p2(27, 4.0), P2_BEAT * 0.95, "A5", 82)

    piano.add_chord(bar_p2(28, 1.0), P2_BEAT * 1.95, ["A4", "A5"], vel=82, roll_ms=14.0)  # 42.20s: Expand 林知遥 24h!
    piano.add_note(bar_p2(28, 3.0), P2_BEAT * 0.95, "F#5", 78)
    piano.add_note(bar_p2(28, 4.0), P2_BEAT * 0.95, "D5", 75)
    celesta.add_note(bar_p2(28, 1.0), P2_BEAT * 2.5, "A6", 48, humanize_ms=2.0)

    piano.add_note(bar_p2(29, 1.0), P2_BEAT * 1.95, "G5", 76)                    # 45.20s: Click 按使用量
    piano.add_note(bar_p2(29, 3.0), P2_BEAT * 1.05, "E5", 73)                    # 46.70s: Click 按近期活跃
    piano.add_note(bar_p2(29, 4.0), P2_BEAT * 0.95, "C#5", 68)                   # gentle leading-tone cadence -> D!

    # Solo Cello soaring counter-melody in Bars 27-29
    _bowed_phrase(
        cello,
        [
            (bar_p2(27, 1.0), P2_BEAT * 2.9, "B3", 82),
            (bar_p2(27, 4.0), P2_BEAT * 1.0, "C#4", 84),
            (bar_p2(28, 1.0), P2_BEAT * 2.9, "D4", 88),
            (bar_p2(28, 4.0), P2_BEAT * 1.0, "A3", 80),
            (bar_p2(29, 1.0), P2_BEAT * 1.95, "B3", 80),
            (bar_p2(29, 3.0), P2_BEAT * 1.95, "A3", 76),
        ],
        cc11_lo=64,
        cc11_hi=114,
    )

    # Divisi Slow Strings (Wide Open Voicing — zero low-mid clutter)
    _divisi_string_bar(
        strings, bar_p2(27, 1.0), P2_BAR,
        ["G2", "D3", "B3", "F#4", "B4"], vel=68,
        cc11_curve=[(0.0, 42), (0.55, 92), (1.0, 98)],
    )
    _divisi_string_bar(
        strings, bar_p2(28, 1.0), P2_BAR,
        ["F#2", "D3", "A3", "F#4", "D5"], vel=72,
        cc11_curve=[(0.0, 96), (0.45, 114), (1.0, 96)],
    )
    _divisi_string_bar(
        strings, bar_p2(29, 1.0), P2_BEAT * 2.0,
        ["E2", "B2", "G3", "E4", "B4"], vel=68,
        cc11_curve=[(0.0, 94), (1.0, 84)],
    )
    _divisi_string_bar(
        strings, bar_p2(29, 3.0), P2_BEAT * 2.0,
        ["A2", "E3", "A3", "E4", "A4"], vel=66,
        cc11_curve=[(0.0, 84), (0.7, 74), (1.0, 52)],
    )

    # [Bars 30-31 | 48.200 - 54.800s] CIRCULAR CODA — LONE PIANO WHISPERING LEITMOTIF TO SILENCE
    # Strings & Cello resolve softly onto Tonic D at Bar 30 Beat 1 (48.200s) and fade away by 50.4s,
    # leaving the lone Grand Piano to whisper A4 -> B4 -> F#5 over a warm rolled Dadd9.
    _divisi_string_bar(
        strings, bar_p2(30, 1.0), 2.30,
        ["D2", "A2", "F#3", "D4", "A4"], vel=54,
        cc11_curve=[(0.0, 54), (0.5, 34), (1.0, 10)],
    )
    _bowed_phrase(
        cello,
        [(bar_p2(30, 1.0), 2.20, "D2", 58)],
        cc11_lo=20,
        cc11_hi=56,
    )

    # Bar 30 (48.200s): Outro Card appears on warm Tonic D2-A2-F#3 cushion
    piano.add_pedal(bar_p2(30, 1.0), 2.95, channel=0, lift_before_ms=35.0, press_after_ms=18.0)
    piano.add_chord(bar_p2(30, 1.0), 2.80, ["D2", "A2", "F#3"], vel=52, roll_ms=28.0)

    # Circular return of the opening 3-note unaccompanied motif (`A4 -> B4 -> F#5`) with gentle rubato:
    piano.add_note(48.950, 0.72, "A4", 56, humanize_ms=3.0)
    piano.add_note(49.720, 0.78, "B4", 58, humanize_ms=3.0)

    # Bar 31 (50.550 - 54.800s): Luminous rolled Dadd9 (`D2-A2-E3-F#3-A4-F#5`) ringing into natural hall silence
    piano.add_pedal(50.550, 3.65, channel=0, lift_before_ms=30.0, press_after_ms=18.0)
    piano.add_chord(
        50.550,
        3.55,
        ["D2", "A2", "E3", "F#3", "A4", "F#5"],
        vel=56,
        roll_ms=36.0,
        humanize_ms=3.0,
        top_voice_boost=7,
    )

    # -----------------------------------------------------------------------
    # 4. Write MIDI Stems & Render 48kHz Studio WAVs via FluidSynth
    # -----------------------------------------------------------------------
    midi_files = {
        "piano": piano.write_midi(MIDI_DIR / "lingchuang_piano.mid", TOTAL_DURATION),
        "cello": cello.write_midi(MIDI_DIR / "lingchuang_cello.mid", TOTAL_DURATION),
        "strings": strings.write_midi(MIDI_DIR / "lingchuang_strings.mid", TOTAL_DURATION),
        "celesta": celesta.write_midi(MIDI_DIR / "lingchuang_celesta.mid", TOTAL_DURATION),
    }

    wav_files: Dict[str, Path] = {}
    gains = {"piano": 0.72, "cello": 0.66, "strings": 0.56, "celesta": 0.54}
    for name, mpath in midi_files.items():
        wpath = STEMS_DIR / f"lingchuang_{name}.wav"
        print(f"  [FluidSynth 48kHz] Rendering {name} -> {wpath.name}")
        render_midi_to_wav(mpath, wpath, SOUNDFONT_PATH, gain=gains[name])
        wav_files[name] = wpath

    # Subtle organic air breath ONLY at the 27.200s Full-Window transition & 39.200s Horizon swell (very restrained!)
    fx_wav = STEMS_DIR / "lingchuang_air_fx.wav"
    generate_transition_fx(
        fx_wav,
        total_duration=TOTAL_DURATION,
        hit_time=P2_START,           # 27.200s: Full Window Opens
        peak_time=bar_p2(27, 1.0),   # 39.200s: Team Horizon Opens
        root_hz=73.416,              # D2
    )

    hall_ir = STEMS_DIR / "wooden_chamber_hall_ir.wav"
    generate_concert_hall_ir(hall_ir, rt60=2.30, duration=2.7)

    # Samuel Adler Frequency & Spatial Stratification Mix:
    #   - Piano: warm, intimate front-of-stage clarity (reverb_send=0.25)
    #   - Solo Cello: rich wooden body @ 240Hz, smooth rosin air rolloff (reverb_send=0.33)
    #   - Divisi Strings: high-passed @ 160Hz so zero masking of Piano/Cello bass, lush hall depth (0.46)
    #   - Celesta: high-passed @ 500Hz crystalline overtone air (0.42)
    #   - Air FX: tucked gently at -7.5 dB so purely felt, never artificial
    mix_specs = [
        StemMixSpec(
            "piano", wav_files["piano"], gain_db=0.8,
            eq_filter="highpass=f=38,equalizer=f=260:t=q:w=1.2:g=-1.4,equalizer=f=3400:t=q:w=1.0:g=1.1",
            reverb_send=0.25,
        ),
        StemMixSpec(
            "cello", wav_files["cello"], gain_db=-0.6,
            eq_filter="highpass=f=58,equalizer=f=230:t=q:w=1.0:g=1.4,lowpass=f=5600",
            reverb_send=0.33,
        ),
        StemMixSpec(
            "strings", wav_files["strings"], gain_db=-2.2,
            eq_filter="highpass=f=160,equalizer=f=420:t=q:w=1.1:g=-1.5,lowpass=f=6600",
            reverb_send=0.46,
        ),
        StemMixSpec(
            "celesta", wav_files["celesta"], gain_db=-3.8,
            eq_filter="highpass=f=520,lowpass=f=9000",
            reverb_send=0.42,
        ),
        StemMixSpec(
            "air_fx", fx_wav, gain_db=-7.5,
            eq_filter="highpass=f=35,lowpass=f=4200",
            reverb_send=0.35,
        ),
    ]

    premaster = STEMS_DIR / "lingchuang_premaster.wav"
    master_wav = STEMS_DIR / "lingchuang_master.wav"
    print("  [Studio Mix & 2-Pass Linear EBU R128 Master] Mixing stems + wooden hall convolution...")
    mix_and_master_stems(
        mix_specs,
        hall_ir,
        premaster,
        master_wav,
        total_duration=TOTAL_DURATION,
        target_lufs=-14.0,
        target_tp=-1.0,
    )

    # Quantitative Acoustic Audit tailored to the exact 5 structural chapters of《灵窗》
    audit_sections = [
        ("Bars 1-4 (0.0-4.8s Unaccompanied Solo Piano Intro)", 0.0, 4.8),
        ("Bars 5-22 (4.8-27.2s 3/4 Chamber Waltz Pet Showcase)", 4.8, 27.2),
        ("Bars 23-26 (27.2-39.2s 4/4 Personal & Piano-Cello Counterpoint)", 27.2, 39.2),
        ("Bars 27-29 (39.2-48.2s Divisi Strings Horizon Peak)", 39.2, 48.2),
        ("Bars 30-31 (48.2-54.8s Circular Solo Piano Coda Decay)", 48.2, 54.8),
    ]
    report = audit_audio(master_wav, sections=audit_sections)

    # Also check final 250ms silence specifically at 54.55..54.80s
    import subprocess
    import math
    import numpy as np
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(master_wav), "-f", "f32le", "-ac", "2", "-ar", "48000", "-"],
        capture_output=True, check=True,
    )
    pcm = np.frombuffer(proc.stdout, dtype=np.float32).reshape(-1, 2)
    tail_seg = pcm[int(round((TOTAL_DURATION - 0.25) * 48000)):]
    tail_rms = math.sqrt(float(np.mean(tail_seg ** 2))) if tail_seg.size else 0.0
    report["final_250ms_rms_dbfs"] = round(20.0 * math.log10(max(1e-9, tail_rms)), 2)

    report_path = BASE_DIR / "lingchuang_master_audit.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("  [Acoustic Audit]", json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    compose_lingchuang_master()
