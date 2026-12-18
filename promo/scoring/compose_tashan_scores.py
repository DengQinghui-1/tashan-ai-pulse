#!/usr/bin/env python3
"""
Compose, render, mix, master, and acoustically audit the two original 51.60s film scores
for `/Users/boyuan/tashan-quota-monitor/promo/tashan_ai_cowork_promo_16x9.mp4`:

  - Score A: Modern Cinematic Neo-Classical (`tashan_promo_cinematic_neoclassical.mp4`)
  - Score B: Chamber Symphonic Storytelling (`tashan_promo_chamber_symphonic.mp4`)

Usage:
  /usr/bin/python3 compose_tashan_scores.py --score all
  /usr/bin/python3 compose_tashan_scores.py --score a
  /usr/bin/python3 compose_tashan_scores.py --score b
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from score_engine import (
    MidiStemBuilder,
    StemMixSpec,
    audit_audio,
    generate_concert_hall_ir,
    generate_transition_fx,
    mix_and_master_stems,
    mux_audio_to_video,
    note_to_midi,
    render_midi_to_wav,
)

BASE_DIR = Path(__file__).resolve().parent
VIDEO_PATH = BASE_DIR.parent / "tashan_ai_cowork_promo_16x9.mp4"
SOUNDFONT_PATH = BASE_DIR / "soundfonts" / "MuseScore_General.sf2"
MIDI_DIR = BASE_DIR / "midi"
STEMS_DIR = BASE_DIR / "stems"
OUT_DIR = BASE_DIR / "out"
TOTAL_DURATION = 51.60


def _arpeggiate(
    builder: MidiStemBuilder,
    t_start: float,
    dur_total: float,
    pattern: Sequence[str],
    n_notes: int,
    vel_base: int,
    vel_end: int | None = None,
    channel: int = 0,
    overlap: float = 1.6,
    humanize_ms: float = 6.0,
) -> None:
    """Flowing, musical arpeggio with subtle phrase-shaped velocity curve."""
    if n_notes <= 0 or not pattern:
        return
    step = dur_total / n_notes
    v_end = vel_base if vel_end is None else vel_end
    for i in range(n_notes):
        u = i / max(1, n_notes - 1)
        p = pattern[i % len(pattern)]
        # Natural metric accent on downbeat + gentle phrase swell
        accent = 5 if (i % 4 == 0) else (-2 if (i % 2 == 1) else 1)
        v = int(round(vel_base + (v_end - vel_base) * u + accent))
        builder.add_note(
            t_start + i * step,
            step * overlap,
            p,
            v,
            channel=channel,
            humanize_ms=humanize_ms,
            vel_jitter=2,
        )


def _bowed_line(
    builder: MidiStemBuilder,
    notes: Sequence[Tuple[float, float, str, int]],
    channel: int = 0,
    cc11_lo: int = 48,
    cc11_hi: int = 104,
    vibrato: int = 38,
) -> None:
    """
    Play an expressive legato bowed line (cello / horn / solo strings) with
    per-note CC11 swell envelopes so every sustained pitch breathes organically.
    """
    builder.add_cc(max(0.0, notes[0][0] - 0.05), 1, vibrato, channel=channel)
    for t0, dur, pitch, vel in notes:
        # Slight legato overlap for seamless bowing
        builder.add_note(t0, dur + 0.06, pitch, vel, channel=channel, humanize_ms=8.0, vel_jitter=2)
        if dur >= 0.45:
            builder.add_cc_curve(
                t0,
                t0 + dur,
                11,
                [(0.0, cc11_lo), (0.38, cc11_hi), (0.78, int(cc11_hi * 0.90)), (1.0, int(cc11_lo * 0.88))],
                channel=channel,
                step_ms=25.0,
            )


def _string_pad_chord(
    builder: MidiStemBuilder,
    t0: float,
    dur: float,
    pitches: Sequence[str],
    vel: int,
    cc11_curve: Sequence[Tuple[float, float]],
    channel: int = 0,
) -> None:
    """Lush divisi string chord with smooth CC11 dynamic arc."""
    for idx, p in enumerate(pitches):
        v = vel + (4 if idx == len(pitches) - 1 else 0)
        builder.add_note(t0 + idx * 0.012, dur + 0.08, p, v, channel=channel, humanize_ms=6.0, vel_jitter=2)
    builder.add_cc_curve(t0, t0 + dur, 11, cc11_curve, channel=channel, step_ms=30.0)


# ===========================================================================
# SCORE A: Modern Cinematic Neo-Classical (D Major)
# Aesthetic: Max Richter / Ólafur Arnalds / Apple Launch Film
# Leitmotif: F#4 -> A4 -> B4 -> D5
# ===========================================================================

def compose_score_a() -> Dict[str, object]:
    print("\n=== Composing Score A: Modern Cinematic Neo-Classical (D Major) ===")
    piano = MidiStemBuilder("score_a_piano", seed=101)
    cello = MidiStemBuilder("score_a_cello", seed=102)
    strings = MidiStemBuilder("score_a_strings", seed=103)
    celesta_harp = MidiStemBuilder("score_a_celesta_harp", seed=104)

    # Instrument setup (reverb_send=0 inside FluidSynth; studio convolution hall handles space)
    piano.set_program(0, channel=0, pan=62, volume=116, expression=110)
    cello.set_program(42, channel=0, pan=74, volume=114, expression=80)
    strings.set_program(49, channel=0, pan=64, volume=110, expression=65)  # Slow Strings
    celesta_harp.set_program(46, channel=0, pan=46, volume=106, expression=100)  # Harp
    celesta_harp.set_program(8, channel=1, pan=82, volume=100, expression=95)    # Celesta

    # --- INTRO (0.00 - 3.20s): Spacious breath & 4-note Leitmotif (F#4-A4-B4-D5) ---
    piano.add_pedal(0.08, 3.08)
    piano.add_chord(0.10, 2.95, ["D2", "A2", "D3"], vel=60, roll_ms=24.0)
    # Signature 4-note Leitmotif with gentle human rubato
    for t_n, dur_n, p_n, v_n in [
        (0.58, 0.85, "F#4", 64),
        (1.24, 0.80, "A4", 68),
        (1.88, 0.80, "B4", 72),
        (2.44, 1.05, "D5", 66),
    ]:
        piano.add_note(t_n, dur_n, p_n, v_n, humanize_ms=6.0)
    celesta_harp.add_note(2.47, 1.10, "D6", 46, channel=1, humanize_ms=4.0)

    # --- ACT 1.1 PET SHOWCASE (3.20 - 10.50s): Intimate, tactile, warm lightness ---
    act11_chords = [
        (3.20, 1.825, ["D2", "A2", "E3", "F#3"], ["D3", "A3", "E4", "F#4", "A4", "F#4"], [("F#4", 0.0, 68), ("A4", 0.62, 72), ("B4", 1.20, 70)]),
        (5.025, 1.825, ["B1", "F#2", "D3", "A3"], ["B2", "F#3", "C#4", "D4", "F#4", "D4"], [("A4", 0.0, 70), ("F#4", 0.64, 66), ("E4", 1.24, 64)]),
        (6.85, 1.825, ["G1", "D2", "B2", "F#3"], ["G2", "D3", "A3", "B3", "D4", "B3"], [("D4", 0.0, 66), ("F#4", 0.58, 70), ("A4", 1.18, 74)]),
        (8.675, 1.825, ["A1", "E2", "B2", "C#3"], ["A2", "E3", "A3", "B3", "C#4", "B3"], [("E4", 0.0, 68), ("F#4", 0.62, 70), ("E4", 1.22, 64)]),
    ]
    for t0, dur, bass_ch, arp, mel in act11_chords:
        piano.add_pedal(t0, dur)
        piano.add_chord(t0, dur * 0.92, bass_ch[:2], vel=62, roll_ms=18.0)
        _arpeggiate(piano, t0 + 0.14, dur - 0.18, arp, n_notes=6, vel_base=58, vel_end=64, overlap=1.7)
        for p_m, off_m, v_m in mel:
            piano.add_note(t0 + off_m, 0.68, p_m, v_m, humanize_ms=6.0)
        # Tactile pet-bounce sparkle on harp (gentle off-beat pluck)
        celesta_harp.add_note(t0 + 0.92, 0.95, arp[-2], 52, channel=0)
        celesta_harp.add_note(t0 + 1.38, 0.75, arp[-1], 48, channel=0)

    # --- ACT 1.2 SIX GEMSTONE SKINS (10.50 - 20.50s): Exact 1.667s Harmonic Prism ---
    gem_dur = 10.0 / 6.0  # 1.6667s each
    gemstones = [
        # (bass, arp_pattern, melody_top, harp_prism, cello_note)
        (["D2", "A2"], ["D3", "F#3", "A3", "C#4", "E4", "A3"], [("F#4", 0.0, 62), ("A4", 0.56, 65), ("C#5", 1.12, 68)], ["D4", "F#4", "A4", "C#5", "E5"], None),
        (["B1", "F#2"], ["B2", "D3", "F#3", "A3", "C#4", "F#3"], [("D5", 0.0, 68), ("B4", 0.56, 64), ("A4", 1.12, 62)], ["B3", "D4", "F#4", "A4", "C#5"], (12.17, 1.62, "F#3", 58)),
        (["G1", "D2"], ["G2", "B2", "D3", "F#3", "C#4", "B3"], [("B4", 0.0, 66), ("C#5", 0.56, 70), ("D5", 1.12, 72)], ["G3", "B3", "D4", "F#4", "C#5"], (13.83, 1.62, "G3", 62)),
        (["A1", "E2"], ["A2", "C#3", "E3", "F#3", "B3", "E3"], [("E5", 0.0, 72), ("C#5", 0.56, 68), ("B4", 1.12, 66)], ["A3", "C#4", "E4", "F#4", "B4"], (15.50, 1.62, "A3", 66)),
        (["F#1", "C#2"], ["F#2", "A2", "C#3", "E3", "G#3", "C#3"], [("A4", 0.0, 68), ("C#5", 0.56, 72), ("E5", 1.12, 74)], ["F#3", "A3", "C#4", "E4", "G#4"], (17.17, 1.62, "C#4", 70)),
        (["E1", "B1"], ["E2", "G2", "B2", "D3", "F#3", "B2"], [("D5", 0.0, 70), ("B4", 0.56, 68), ("A4", 1.12, 66)], ["E3", "G3", "B3", "D4", "F#4"], (18.83, 1.62, "B3", 72)),
    ]
    for idx, (bass, arp, mel, h_prism, c_info) in enumerate(gemstones):
        t0 = 10.50 + idx * gem_dur
        piano.add_pedal(t0, gem_dur)
        piano.add_chord(t0, gem_dur * 0.94, bass, vel=56 + idx * 2, roll_ms=14.0)
        _arpeggiate(piano, t0 + 0.08, gem_dur - 0.12, arp, n_notes=8, vel_base=52 + idx * 2, vel_end=58 + idx * 2, overlap=1.6)
        for p_m, off_m, v_m in mel:
            piano.add_note(t0 + off_m, 0.62, p_m, v_m, humanize_ms=5.0)
        # Shimmering harp prism sweep on each gemstone color transition
        _arpeggiate(celesta_harp, t0 + 0.02, 0.52, h_prism, n_notes=len(h_prism), vel_base=46 + idx * 2, vel_end=56 + idx * 2, channel=0, overlap=2.2)
        if idx in (2, 4):
            celesta_harp.add_note(t0 + 0.60, 0.95, h_prism[-1].replace("4", "5").replace("5", "6") if "5" in h_prism[-1] else "C#6", 44, channel=1)
        if c_info is not None:
            _bowed_line(cello, [c_info], cc11_lo=42 + idx * 4, cc11_hi=78 + idx * 4, vibrato=36)

    # Whisper-soft slow strings enter midway through Act 1.2 (Gem 4 -> 6)
    _string_pad_chord(strings, 15.50, 5.00, ["A2", "E3", "C#4", "F#4"], vel=50, cc11_curve=[(0.0, 22), (0.6, 52), (1.0, 62)])

    # --- ACT 1.3 MINI-PANEL (20.50 - 26.20s): Rising anticipation into 26.20s Hit Point ---
    # 20.50 - 23.35s: Gmaj9/A
    piano.add_pedal(20.50, 2.85)
    piano.add_chord(20.50, 2.75, ["A1", "G2", "D3"], vel=64, roll_ms=14.0)
    _arpeggiate(piano, 20.55, 2.75, ["G3", "B3", "D4", "F#4", "A4", "F#4", "D4", "B3"], n_notes=12, vel_base=58, vel_end=68, overlap=1.5)
    _string_pad_chord(strings, 20.50, 2.85, ["A2", "G3", "B3", "F#4"], vel=62, cc11_curve=[(0.0, 56), (0.65, 76), (1.0, 82)])
    _bowed_line(cello, [(20.50, 1.45, "B3", 74), (21.95, 1.40, "C#4", 78)], cc11_lo=64, cc11_hi=88)

    # 23.35 - 26.20s: A9sus4 -> A7add13 crescendo into 26.20s bloom!
    piano.add_pedal(23.35, 2.80)
    piano.add_chord(23.35, 2.70, ["A1", "E2", "A2"], vel=70, roll_ms=12.0)
    _arpeggiate(piano, 23.40, 2.76, ["A3", "D4", "E4", "A4", "B4", "C#5", "E5", "A4"], n_notes=16, vel_base=66, vel_end=88, overlap=1.4)
    _string_pad_chord(strings, 23.35, 2.85, ["A2", "E3", "B3", "E4", "A4"], vel=74, cc11_curve=[(0.0, 78), (0.75, 102), (1.0, 112)])
    _bowed_line(cello, [(23.35, 1.45, "D4", 82), (24.80, 1.38, "E4", 90)], cc11_lo=76, cc11_hi=106)
    # Harp rising anticipation wave right into 26.20s
    _arpeggiate(celesta_harp, 24.75, 1.42, ["A3", "B3", "C#4", "E4", "F#4", "A4", "B4", "C#5", "E5"], n_notes=9, vel_base=54, vel_end=82, channel=0, overlap=2.0)

    # --- PRIMARY HIT POINT (26.20s) -> ACT 2.1 PERSONAL USAGE HABITS (26.20 - 34.50s) ---
    # 4 bars of 2.075s each: Dmaj9 -> A/C# -> Bm9 -> Gmaj9
    act21_dur = (34.50 - 26.20) / 4.0  # 2.075s
    act21_prog = [
        (["D2", "A2", "D3"], ["D3", "F#3", "A3", "E4", "F#4", "A4", "E4", "A3"], ["D3", "A3", "F#4", "D5"], [(0.0, 1.05, "F#4", 94), (1.05, 1.02, "A4", 98)]),
        (["C#2", "A2", "E3"], ["C#3", "E3", "A3", "B3", "E4", "A4", "E4", "A3"], ["C#3", "A3", "E4", "C#5"], [(0.0, 1.05, "B4", 100), (1.05, 1.02, "A4", 94)]),
        (["B1", "F#2", "B2"], ["B2", "D3", "F#3", "A3", "C#4", "F#4", "C#4", "A3"], ["B2", "F#3", "D4", "B4"], [(0.0, 1.05, "F#4", 96), (1.05, 1.02, "E4", 92)]),
        (["G1", "D2", "G2"], ["G2", "B2", "D3", "F#3", "A3", "D4", "A3", "F#3"], ["G2", "D3", "B3", "A4"], [(0.0, 1.05, "D4", 94), (1.05, 1.02, "F#4", 98)]),
    ]
    for idx, (bass, arp, str_v, cello_ph) in enumerate(act21_prog):
        t0 = 26.20 + idx * act21_dur
        piano.add_pedal(t0, act21_dur)
        piano.add_chord(t0, act21_dur * 0.94, bass, vel=82 if idx == 0 else 74, roll_ms=10.0)
        _arpeggiate(piano, t0 + 0.04, act21_dur - 0.08, arp, n_notes=10, vel_base=66, vel_end=74, overlap=1.45)
        _string_pad_chord(
            strings, t0, act21_dur, str_v, vel=76,
            cc11_curve=[(0.0, 86 if idx == 0 else 78), (0.45, 94), (1.0, 82)],
        )
        _bowed_line(
            cello,
            [(t0 + off, d, p, v - 8) for off, d, p, v in cello_ph],
            cc11_lo=74, cc11_hi=98, vibrato=46,
        )
        # Harp architectural downbeat bloom
        _arpeggiate(celesta_harp, t0, 0.36, [arp[2], arp[3], arp[4], arp[5]], n_notes=4, vel_base=62, vel_end=70, channel=0, overlap=2.2)

    # --- ACT 2.2 HUMAN VS AI DUAL-TRACK (34.50 - 41.00s): Two Interlocking Contrapuntal Voices ---
    act22_dur = (41.00 - 34.50) / 4.0  # 1.625s each
    act22_prog = [
        # (bass, str_v, human_cello, ai_upper_piano_harp)
        (["E2", "B2", "G3"], ["E3", "B3", "G4", "D5"], [(0.0, 0.82, "G3", 86), (0.82, 0.80, "B3", 90)], ["F#5", "E5", "D5", "B4", "E5", "F#5", "A5", "F#5"]),
        (["F#2", "C#3", "A3"], ["F#3", "C#4", "A4", "E5"], [(0.0, 0.82, "A3", 88), (0.82, 0.80, "C#4", 92)], ["A5", "F#5", "E5", "C#5", "F#5", "A5", "B5", "A5"]),
        (["G2", "D3", "B3"], ["G3", "D4", "B4", "F#5"], [(0.0, 0.82, "B3", 92), (0.82, 0.80, "D4", 96)], ["B5", "A5", "F#5", "D5", "A5", "B5", "D6", "B5"]),
        (["A2", "E3", "A3"], ["A3", "E4", "B4", "E5"], [(0.0, 0.82, "E4", 96), (0.82, 0.80, "F#4", 102)], ["C#6", "B5", "A5", "E5", "A5", "B5", "C#6", "E6"]),
    ]
    for idx, (bass, str_v, hum_ph, ai_pat) in enumerate(act22_prog):
        t0 = 34.50 + idx * act22_dur
        piano.add_pedal(t0, act22_dur)
        piano.add_chord(t0, act22_dur * 0.90, bass, vel=76 + idx * 3, roll_ms=10.0)
        # Human voice: warm solo cello + resonant piano mid-voice
        _bowed_line(cello, [(t0 + off, d, p, v) for off, d, p, v in hum_ph], cc11_lo=78 + idx * 4, cc11_hi=102 + idx * 3, vibrato=50)
        for off, d, p, v in hum_ph:
            piano.add_note(t0 + off, d * 0.9, p, v - 14, humanize_ms=5.0)
        # AI voice: luminous interlocking upper piano & harp/celesta counter-melody
        _arpeggiate(piano, t0 + 0.10, act22_dur - 0.14, ai_pat, n_notes=8, vel_base=66 + idx * 3, vel_end=76 + idx * 3, overlap=1.35)
        _arpeggiate(celesta_harp, t0 + 0.10, act22_dur - 0.14, ai_pat, n_notes=8, vel_base=58 + idx * 3, vel_end=68 + idx * 3, channel=0, overlap=1.7)
        if idx >= 2:
            celesta_harp.add_note(t0 + 0.82, 0.70, ai_pat[4], 54, channel=1)
        _string_pad_chord(strings, t0, act22_dur, str_v, vel=80 + idx * 3, cc11_curve=[(0.0, 82 + idx * 4), (0.6, 94 + idx * 4), (1.0, 90 + idx * 4)])

    # --- ACT 2.3 TEAM WARMTH (41.00 - 47.60s): EMOTIONAL PEAK (Fullest Warm Bloom) ---
    act23_dur = (47.60 - 41.00) / 4.0  # 1.65s each
    act23_prog = [
        # (piano_bass_mid, piano_arp, strings_6voice, cello_peak, harp_sweep)
        (["G1", "G2", "D3", "B3", "G4"], ["G3", "B3", "D4", "F#4", "A4", "B4", "D5", "F#5"], ["G2", "D3", "B3", "D4", "F#4", "F#5"], [(0.0, 0.85, "B3", 120), (0.85, 0.80, "D4", 124)], ["G3", "B3", "D4", "F#4", "A4", "D5", "F#5"]),
        (["F#1", "F#2", "D3", "A3", "F#4"], ["F#3", "A3", "D4", "E4", "F#4", "A4", "D5", "A5"], ["F#2", "D3", "A3", "D4", "F#4", "A5"], [(0.0, 0.85, "F#4", 124), (0.85, 0.80, "E4", 122)], ["F#3", "A3", "D4", "F#4", "A4", "D5", "F#5"]),
        (["E1", "E2", "B2", "G3", "E4"], ["E3", "G3", "B3", "D4", "F#4", "G4", "B4", "B5"], ["E2", "B2", "G3", "B3", "D4", "B5"], [(0.0, 0.85, "D4", 124), (0.85, 0.80, "B3", 120)], ["E3", "G3", "B3", "D4", "F#4", "B4", "E5"]),
        (["A1", "A2", "E3", "A3", "E4"], ["A3", "D4", "E4", "A4", "B4", "C#5", "E5", "A5"], ["A2", "E3", "A3", "C#4", "E4", "A5"], [(0.0, 0.85, "E4", 122), (0.85, 0.80, "C#4", 116)], ["A3", "D4", "E4", "A4", "C#5", "E5", "A5"]),
    ]
    for idx, (p_ch, p_arp, s_v, c_ph, h_sw) in enumerate(act23_prog):
        t0 = 41.00 + idx * act23_dur
        piano.add_pedal(t0, act23_dur)
        piano.add_chord(t0, act23_dur * 0.96, p_ch, vel=116 if idx < 3 else 110, roll_ms=10.0, top_voice_boost=6)
        _arpeggiate(piano, t0 + 0.04, act23_dur - 0.06, p_arp, n_notes=12, vel_base=104, vel_end=112 if idx < 3 else 102, overlap=1.7)
        _string_pad_chord(
            strings, t0, act23_dur, s_v, vel=118 if idx < 3 else 112,
            cc11_curve=[(0.0, 120), (0.45, 127), (1.0, 120 if idx < 3 else 98)],
        )
        _bowed_line(cello, [(t0 + off, d, p, v) for off, d, p, v in c_ph], cc11_lo=114, cc11_hi=127 if idx < 3 else 118, vibrato=60)
        _arpeggiate(celesta_harp, t0, 0.45, h_sw, n_notes=len(h_sw), vel_base=96, vel_end=108, channel=0, overlap=2.4)

    # --- ACT 3 OUTRO (47.60 - 51.60s): Authentic Cadence + Delicate Leitmotif Echo + Hall Decay ---
    piano.add_pedal(47.60, 2.75)
    piano.add_chord(47.60, 2.55, ["D2", "A2", "D3", "E3", "F#3", "A3"], vel=64, roll_ms=22.0)
    # Strings resolve warmly and bow off cleanly by 50.1s
    _string_pad_chord(strings, 47.60, 2.35, ["D3", "A3", "F#4", "D5"], vel=62, cc11_curve=[(0.0, 74), (0.45, 42), (1.0, 10)])
    _bowed_line(cello, [(47.60, 1.95, "D3", 62)], cc11_lo=56, cc11_hi=62, vibrato=32)

    # Delicate high-register 4-note Leitmotif echo (F#5 - A5 - B5 - D6)
    for t_e, dur_e, p_e, v_e in [
        (48.20, 0.72, "F#5", 48),
        (48.62, 0.72, "A5", 45),
        (49.04, 0.72, "B5", 42),
        (49.48, 1.05, "D6", 38),
    ]:
        piano.add_note(t_e, dur_e, p_e, v_e, humanize_ms=5.0)
        celesta_harp.add_note(t_e + 0.015, dur_e * 1.1, p_e, max(24, v_e - 8), channel=1, humanize_ms=4.0)

    # Write MIDI & render stems via FluidSynth
    stem_builders = [
        ("piano", piano, 0.72, 0.5, "highpass=f=45,equalizer=f=210:t=q:w=0.9:g=2.5,equalizer=f=900:t=q:w=1.2:g=-2.0,lowpass=f=3600:p=1,treble=g=-4.5:f=2400", 0.24),
        ("cello", cello, 0.78, -0.5, "highpass=f=65,equalizer=f=280:t=q:w=1.0:g=2.5,equalizer=f=1400:t=q:w=1.1:g=1.4,treble=g=-3.5:f=4600", 0.34),
        ("strings", strings, 0.72, -1.2, "highpass=f=70,equalizer=f=260:t=q:w=0.9:g=1.5,equalizer=f=2800:t=q:w=1.2:g=-2.0,treble=g=-4.0:f=5400", 0.44),
        ("celesta_harp", celesta_harp, 0.70, -2.5, "highpass=f=110,equalizer=f=3200:t=q:w=1.0:g=1.2,treble=g=-2.5:f=7400", 0.38),
    ]

    mix_specs: List[StemMixSpec] = []
    for sname, bld, fs_gain, mix_db, eq_f, rev_s in stem_builders:
        mid_path = MIDI_DIR / f"score_a_{sname}.mid"
        wav_path = STEMS_DIR / f"score_a_{sname}.wav"
        bld.write_midi(mid_path, total_duration_sec=TOTAL_DURATION)
        render_midi_to_wav(mid_path, wav_path, SOUNDFONT_PATH, gain=fs_gain)
        mix_specs.append(StemMixSpec(sname, wav_path, gain_db=mix_db, eq_filter=eq_f, reverb_send=rev_s))

    # Organic airy cinematic swell FX (D2 = 73.416 Hz)
    fx_wav = STEMS_DIR / "score_a_fx.wav"
    generate_transition_fx(fx_wav, total_duration=TOTAL_DURATION, hit_time=26.20, peak_time=41.00, root_hz=73.416)
    mix_specs.append(StemMixSpec("fx", fx_wav, gain_db=-2.0, eq_filter="highpass=f=38,lowpass=f=4200", reverb_send=0.30))

    hall_ir = STEMS_DIR / "concert_hall_ir.wav"
    if not hall_ir.exists():
        generate_concert_hall_ir(hall_ir, rt60=2.45)

    premaster = STEMS_DIR / "score_a_premaster.wav"
    master_wav = STEMS_DIR / "score_a_master.wav"
    out_mp4 = OUT_DIR / "tashan_promo_cinematic_neoclassical.mp4"

    mix_and_master_stems(mix_specs, hall_ir, premaster, master_wav, total_duration=TOTAL_DURATION)
    mux_audio_to_video(VIDEO_PATH, master_wav, out_mp4)
    return audit_audio(master_wav)


# ===========================================================================
# SCORE B: Chamber Symphonic Storytelling (F Major)
# Aesthetic: Debussy/Ravel Color + Joe Hisaishi / Thomas Newman Warmth
# Leitmotif: A4 -> C5 -> D5 -> G5
# ===========================================================================

def compose_score_b() -> Dict[str, object]:
    print("\n=== Composing Score B: Chamber Symphonic Storytelling (F Major) ===")
    piano = MidiStemBuilder("score_b_piano", seed=201)
    harp = MidiStemBuilder("score_b_harp", seed=202)
    strings = MidiStemBuilder("score_b_strings", seed=203)
    cello_horn = MidiStemBuilder("score_b_cello_horn", seed=204)

    piano.set_program(0, channel=0, pan=58, volume=114, expression=108)
    harp.set_program(46, channel=0, pan=42, volume=112, expression=106)
    strings.set_program(48, channel=0, pan=64, volume=112, expression=70)      # Singing String Ensemble 1
    cello_horn.set_program(42, channel=0, pan=76, volume=114, expression=82)   # Solo Cello
    cello_horn.set_program(60, channel=1, pan=50, volume=112, expression=78)   # Warm French Horn

    # --- INTRO (0.00 - 3.20s): Impressionist harp ripple & 4-note Leitmotif (A4-C5-D5-G5) ---
    _arpeggiate(harp, 0.06, 0.56, ["F3", "C4", "G4", "A4", "C5"], n_notes=5, vel_base=54, vel_end=66, channel=0, overlap=2.4)
    piano.add_pedal(0.18, 2.95)
    piano.add_chord(0.20, 2.85, ["F2", "C3", "G3"], vel=62, roll_ms=22.0)
    for t_n, dur_n, p_n, v_n in [
        (0.62, 0.78, "A4", 66),
        (1.22, 0.78, "C5", 70),
        (1.82, 0.78, "D5", 74),
        (2.40, 0.95, "G5", 68),
    ]:
        piano.add_note(t_n, dur_n, p_n, v_n, humanize_ms=6.0)
    harp.add_note(2.44, 1.05, "F5", 54, channel=0)

    # --- ACT 1.1 PET SHOWCASE (3.20 - 10.50s): Playful Hisaishi/Newman chamber waltz lightness ---
    act11_prog = [
        (3.20, 1.825, ["F2", "C3", "A3"], ["F3", "A3", "C4", "G4", "A4", "C5"], [("A4", 0.0, 68), ("C5", 0.58, 72), ("D5", 1.16, 70)]),
        (5.025, 1.825, ["D2", "A2", "F3"], ["D3", "F3", "A3", "E4", "F4", "A4"], [("C5", 0.0, 70), ("A4", 0.58, 66), ("G4", 1.16, 64)]),
        (6.85, 1.825, ["Bb1", "F2", "D3"], ["Bb2", "D3", "F3", "A3", "C4", "F4"], [("F4", 0.0, 66), ("A4", 0.58, 70), ("C5", 1.16, 74)]),
        (8.675, 1.825, ["C2", "G2", "D3"], ["C3", "G3", "A3", "D4", "E4", "G4"], [("G4", 0.0, 68), ("A4", 0.58, 70), ("G4", 1.16, 64)]),
    ]
    for t0, dur, bass, h_arp, mel in act11_prog:
        piano.add_pedal(t0, dur)
        piano.add_chord(t0, dur * 0.90, bass, vel=62, roll_ms=16.0)
        _arpeggiate(harp, t0 + 0.08, dur - 0.14, h_arp, n_notes=6, vel_base=58, vel_end=66, channel=0, overlap=2.1)
        for p_m, off_m, v_m in mel:
            piano.add_note(t0 + off_m, 0.54, p_m, v_m, humanize_ms=6.0)
        # Light tactile bounce note on piano upper octave
        piano.add_note(t0 + 0.88, 0.30, mel[1][0].replace("4", "5").replace("5", "6") if "5" in mel[1][0] else "C6", 54)

    # --- ACT 1.2 SIX GEMSTONE SKINS (10.50 - 20.50s): Debussy/Ravel Harmonic Prism ---
    gem_dur = 10.0 / 6.0  # 1.6667s each
    gemstones = [
        (["F2", "C3"], ["F3", "A3", "C4", "E4", "G4", "C5"], [("A4", 0.0, 64), ("C5", 0.56, 68), ("E5", 1.12, 70)], None),
        (["D2", "A2"], ["D3", "F3", "A3", "C4", "E4", "A4"], [("F5", 0.0, 70), ("D5", 0.56, 66), ("C5", 1.12, 64)], (12.17, 1.62, "A3", 60)),
        (["Bb1", "F2"], ["Bb2", "D3", "F3", "A3", "E4", "A4"], [("D5", 0.0, 68), ("E5", 0.56, 72), ("F5", 1.12, 74)], (13.83, 1.62, "Bb3", 64)),
        (["C2", "G2"], ["C3", "E3", "G3", "A3", "D4", "G4"], [("G5", 0.0, 74), ("E5", 0.56, 70), ("D5", 1.12, 68)], (15.50, 1.62, "C4", 68)),
        (["A1", "E2"], ["A2", "C3", "E3", "G3", "B3", "E4"], [("C5", 0.0, 70), ("E5", 0.56, 74), ("G5", 1.12, 76)], (17.17, 1.62, "E4", 72)),
        (["G1", "D2"], ["G2", "Bb2", "D3", "F3", "C4", "F4"], [("F5", 0.0, 72), ("D5", 0.56, 70), ("C5", 1.12, 68)], (18.83, 1.62, "D4", 74)),
    ]
    for idx, (bass, h_arp, mel, c_info) in enumerate(gemstones):
        t0 = 10.50 + idx * gem_dur
        piano.add_pedal(t0, gem_dur)
        piano.add_chord(t0, gem_dur * 0.92, bass, vel=56 + idx * 2, roll_ms=14.0)
        _arpeggiate(piano, t0 + 0.10, gem_dur - 0.14, h_arp, n_notes=6, vel_base=52 + idx * 2, vel_end=58 + idx * 2, overlap=1.6)
        _arpeggiate(harp, t0, gem_dur - 0.06, h_arp, n_notes=8, vel_base=50 + idx * 2, vel_end=62 + idx * 2, channel=0, overlap=2.2)
        for p_m, off_m, v_m in mel:
            piano.add_note(t0 + off_m, 0.58, p_m, v_m, humanize_ms=5.0)
        if c_info is not None:
            _bowed_line(cello_horn, [c_info], channel=0, cc11_lo=44 + idx * 4, cc11_hi=80 + idx * 4, vibrato=38)

    # Whisper-soft string halo enters on Gem 4 -> 6
    _string_pad_chord(strings, 15.50, 5.00, ["C3", "G3", "E4", "A4"], vel=50, cc11_curve=[(0.0, 24), (0.6, 54), (1.0, 64)])

    # --- ACT 1.3 MINI-PANEL (20.50 - 26.20s): Impressionist swell + French Horn anticipation ---
    piano.add_pedal(20.50, 2.85)
    piano.add_chord(20.50, 2.75, ["C2", "Bb2", "F3"], vel=64, roll_ms=14.0)
    _arpeggiate(harp, 20.52, 2.78, ["Bb3", "D4", "F4", "A4", "C5", "A4", "F4", "D4"], n_notes=12, vel_base=58, vel_end=70, channel=0, overlap=2.1)
    _string_pad_chord(strings, 20.50, 2.85, ["C3", "Bb3", "D4", "A4"], vel=64, cc11_curve=[(0.0, 58), (0.65, 78), (1.0, 84)])
    _bowed_line(cello_horn, [(20.50, 1.45, "D4", 74), (21.95, 1.40, "E4", 78)], channel=0, cc11_lo=64, cc11_hi=90)

    piano.add_pedal(23.35, 2.80)
    piano.add_chord(23.35, 2.70, ["C2", "G2", "C3"], vel=72, roll_ms=12.0)
    _arpeggiate(piano, 23.40, 2.76, ["C4", "F4", "G4", "C5", "D5", "E5", "G5", "C5"], n_notes=16, vel_base=66, vel_end=88, overlap=1.4)
    _arpeggiate(harp, 23.45, 2.72, ["C3", "G3", "Bb3", "C4", "D4", "E4", "G4", "A4", "C5", "D5", "E5", "G5"], n_notes=12, vel_base=58, vel_end=86, channel=0, overlap=2.2)
    _string_pad_chord(strings, 23.35, 2.85, ["C3", "G3", "D4", "G4", "C5"], vel=76, cc11_curve=[(0.0, 80), (0.72, 104), (1.0, 114)])
    # Warm French Horn enters softly with anticipation call into 26.20s!
    _bowed_line(cello_horn, [(23.50, 1.35, "C4", 72), (24.85, 1.32, "G4", 86)], channel=1, cc11_lo=52, cc11_hi=100, vibrato=24)

    # --- PRIMARY HIT POINT (26.20s) -> ACT 2.1 PERSONAL USAGE HABITS (26.20 - 34.50s) ---
    # Sweeping singing string orchestra + noble French Horn counter-line!
    act21_dur = (34.50 - 26.20) / 4.0  # 2.075s
    act21_prog = [
        (["F2", "C3", "F3"], ["F3", "A3", "C4", "G4", "A4", "C5", "G4", "C4"], ["F3", "C4", "A4", "F5"], [(0.0, 1.05, "A4", 92), (1.05, 1.02, "C5", 96)], [(0.0, 2.04, "F4", 86)]),
        (["E2", "C3", "G3"], ["E3", "G3", "C4", "D4", "G4", "C5", "G4", "C4"], ["E3", "C4", "G4", "E5"], [(0.0, 1.05, "D5", 98), (1.05, 1.02, "C5", 94)], [(0.0, 2.04, "E4", 84)]),
        (["D2", "A2", "D3"], ["D3", "F3", "A3", "C4", "E4", "A4", "E4", "C4"], ["D3", "A3", "F4", "D5"], [(0.0, 1.05, "A4", 96), (1.05, 1.02, "G4", 92)], [(0.0, 2.04, "D4", 86)]),
        (["Bb1", "F2", "Bb2"], ["Bb2", "D3", "F3", "A3", "C4", "F4", "C4", "A3"], ["Bb2", "F3", "D4", "C5"], [(0.0, 1.05, "F4", 94), (1.05, 1.02, "A4", 98)], [(0.0, 2.04, "F4", 90)]),
    ]
    for idx, (bass, arp, str_v, str_mel, horn_ph) in enumerate(act21_prog):
        t0 = 26.20 + idx * act21_dur
        piano.add_pedal(t0, act21_dur)
        piano.add_chord(t0, act21_dur * 0.94, bass, vel=80 if idx == 0 else 72, roll_ms=10.0)
        _arpeggiate(piano, t0 + 0.05, act21_dur - 0.08, arp, n_notes=8, vel_base=64, vel_end=72, overlap=1.45)
        _arpeggiate(harp, t0, act21_dur - 0.06, arp, n_notes=8, vel_base=60, vel_end=68, channel=0, overlap=2.1)
        _string_pad_chord(strings, t0, act21_dur, str_v, vel=78, cc11_curve=[(0.0, 86 if idx == 0 else 78), (0.45, 96), (1.0, 84)])
        # Singing cello carries warm inner tenor doubling
        _bowed_line(cello_horn, [(t0 + off, d, p, v - 10) for off, d, p, v in str_mel], channel=0, cc11_lo=72, cc11_hi=94, vibrato=44)
        # Golden French Horn counter-line
        _bowed_line(cello_horn, [(t0 + off, d, p, v - 8) for off, d, p, v in horn_ph], channel=1, cc11_lo=66, cc11_hi=90, vibrato=22)

    # --- ACT 2.2 HUMAN VS AI DUAL-TRACK (34.50 - 41.00s): Contrapuntal Chamber Dialogue ---
    act22_dur = (41.00 - 34.50) / 4.0  # 1.625s each
    act22_prog = [
        (["G2", "D3", "Bb3"], ["G3", "D4", "Bb4", "F5"], [(0.0, 0.82, "Bb3", 86), (0.82, 0.80, "D4", 90)], ["A5", "G5", "F5", "D5", "G5", "A5", "C6", "A5"], (0.0, 1.58, "D4", 80)),
        (["A2", "E3", "C4"], ["A3", "E4", "C5", "G5"], [(0.0, 0.82, "C4", 88), (0.82, 0.80, "E4", 92)], ["C6", "A5", "G5", "E5", "A5", "C6", "D6", "C6"], (0.0, 1.58, "E4", 82)),
        (["Bb2", "F3", "D4"], ["Bb3", "F4", "D5", "A5"], [(0.0, 0.82, "D4", 92), (0.82, 0.80, "F4", 96)], ["D6", "C6", "A5", "F5", "C6", "D6", "F6", "D6"], (0.0, 1.58, "F4", 86)),
        (["C3", "G3", "C4"], ["C4", "G4", "D5", "G5"], [(0.0, 0.82, "G4", 96), (0.82, 0.80, "A4", 102)], ["E6", "D6", "C6", "G5", "C6", "D6", "E6", "G6"], (0.0, 1.58, "G4", 90)),
    ]
    for idx, (bass, str_v, hum_ph, ai_pat, horn_n) in enumerate(act22_prog):
        t0 = 34.50 + idx * act22_dur
        piano.add_pedal(t0, act22_dur)
        piano.add_chord(t0, act22_dur * 0.90, bass, vel=74 + idx * 3, roll_ms=10.0)
        # Human voice: Cello + warm French Horn dialogue
        _bowed_line(cello_horn, [(t0 + off, d, p, v) for off, d, p, v in hum_ph], channel=0, cc11_lo=78 + idx * 4, cc11_hi=102 + idx * 3, vibrato=48)
        _bowed_line(cello_horn, [(t0 + horn_n[0], horn_n[1], horn_n[2], horn_n[3])], channel=1, cc11_lo=68 + idx * 4, cc11_hi=94 + idx * 3, vibrato=24)
        # AI voice: Sparkling Harp + luminous upper Piano counter-melody
        _arpeggiate(harp, t0 + 0.08, act22_dur - 0.12, ai_pat, n_notes=8, vel_base=62 + idx * 3, vel_end=74 + idx * 3, channel=0, overlap=1.8)
        _arpeggiate(piano, t0 + 0.10, act22_dur - 0.14, ai_pat, n_notes=8, vel_base=62 + idx * 3, vel_end=72 + idx * 3, overlap=1.35)
        _string_pad_chord(strings, t0, act22_dur, str_v, vel=80 + idx * 3, cc11_curve=[(0.0, 82 + idx * 4), (0.6, 96 + idx * 4), (1.0, 92 + idx * 4)])

    # --- ACT 2.3 TEAM WARMTH (41.00 - 47.60s): EMOTIONAL SYMPHONIC PEAK ---
    act23_dur = (47.60 - 41.00) / 4.0  # 1.65s each
    act23_prog = [
        (["Bb1", "Bb2", "F3", "D4", "Bb4"], ["Bb3", "D4", "F4", "A4", "C5", "F5", "A5"], ["Bb2", "F3", "D4", "F4", "A4", "A5"], [(0.0, 0.85, "D4", 120), (0.85, 0.80, "F4", 124)], [(0.0, 0.85, "F4", 118), (0.85, 0.80, "A4", 122)]),
        (["A1", "A2", "F3", "C4", "A4"], ["A3", "C4", "F4", "G4", "A4", "C5", "C6"], ["A2", "F3", "C4", "F4", "A4", "C6"], [(0.0, 0.85, "A4", 124), (0.85, 0.80, "G4", 120)], [(0.0, 0.85, "C5", 124), (0.85, 0.80, "A4", 120)]),
        (["G1", "G2", "D3", "Bb3", "G4"], ["G3", "Bb3", "D4", "F4", "A4", "D5", "D6"], ["G2", "D3", "Bb3", "D4", "F4", "D6"], [(0.0, 0.85, "F4", 122), (0.85, 0.80, "D4", 118)], [(0.0, 0.85, "Bb4", 122), (0.85, 0.80, "A4", 118)]),
        (["C2", "C3", "G3", "C4", "G4"], ["C4", "F4", "G4", "C5", "D5", "G5", "C6"], ["C3", "G3", "C4", "E4", "G4", "C6"], [(0.0, 0.85, "G4", 120), (0.85, 0.80, "E4", 114)], [(0.0, 0.85, "G4", 118), (0.85, 0.80, "G4", 112)]),
    ]
    for idx, (p_ch, h_sw, s_v, c_ph, horn_ph) in enumerate(act23_prog):
        t0 = 41.00 + idx * act23_dur
        piano.add_pedal(t0, act23_dur)
        piano.add_chord(t0, act23_dur * 0.96, p_ch, vel=114 if idx < 3 else 108, roll_ms=10.0, top_voice_boost=6)
        _arpeggiate(piano, t0 + 0.04, act23_dur - 0.06, h_sw, n_notes=10, vel_base=100, vel_end=110 if idx < 3 else 98, overlap=1.7)
        _arpeggiate(harp, t0, 0.48, h_sw, n_notes=len(h_sw), vel_base=98, vel_end=112, channel=0, overlap=2.4)
        _string_pad_chord(
            strings, t0, act23_dur, s_v, vel=120 if idx < 3 else 112,
            cc11_curve=[(0.0, 120), (0.45, 127), (1.0, 120 if idx < 3 else 98)],
        )
        _bowed_line(cello_horn, [(t0 + off, d, p, v) for off, d, p, v in c_ph], channel=0, cc11_lo=112, cc11_hi=127 if idx < 3 else 118, vibrato=56)
        _bowed_line(cello_horn, [(t0 + off, d, p, v) for off, d, p, v in horn_ph], channel=1, cc11_lo=110, cc11_hi=126 if idx < 3 else 114, vibrato=28)

    # --- ACT 3 OUTRO (47.60 - 51.60s): Poetic Fadd9 Resolution + Harp/Piano Leitmotif Echo ---
    piano.add_pedal(47.60, 2.75)
    piano.add_chord(47.60, 2.55, ["F2", "C3", "F3", "G3", "A3", "C4"], vel=64, roll_ms=22.0)
    _string_pad_chord(strings, 47.60, 2.30, ["F3", "C4", "A4", "F5"], vel=62, cc11_curve=[(0.0, 74), (0.45, 40), (1.0, 10)])
    _bowed_line(cello_horn, [(47.60, 1.90, "F3", 60)], channel=0, cc11_lo=54, cc11_hi=60, vibrato=30)
    _bowed_line(cello_horn, [(47.60, 1.80, "F4", 56)], channel=1, cc11_lo=48, cc11_hi=56, vibrato=20)

    # Delicate high-register 4-note Leitmotif echo (A5 - C6 - D6 - G6)
    for t_e, dur_e, p_e, v_e in [
        (48.20, 0.72, "A5", 48),
        (48.62, 0.72, "C6", 45),
        (49.04, 0.72, "D6", 42),
        (49.48, 1.05, "G6", 38),
    ]:
        piano.add_note(t_e, dur_e, p_e, v_e, humanize_ms=5.0)
        harp.add_note(t_e + 0.015, dur_e * 1.2, p_e, max(24, v_e - 6), channel=0, humanize_ms=4.0)

    stem_builders = [
        ("piano", piano, 0.70, -0.5, "highpass=f=48,equalizer=f=220:t=q:w=0.9:g=1.5,equalizer=f=1000:t=q:w=1.2:g=-1.5,treble=g=-2.2:f=4400", 0.28),
        ("harp", harp, 0.74, -1.2, "highpass=f=105,equalizer=f=3000:t=q:w=1.0:g=1.2,treble=g=-2.2:f=7200", 0.38),
        ("strings", strings, 0.72, -1.0, "highpass=f=68,equalizer=f=260:t=q:w=0.9:g=1.5,equalizer=f=2800:t=q:w=1.2:g=-2.2,treble=g=-4.0:f=5200", 0.44),
        ("cello_horn", cello_horn, 0.74, -0.5, "highpass=f=65,equalizer=f=320:t=q:w=1.0:g=2.0,equalizer=f=1400:t=q:w=1.1:g=1.0,treble=g=-4.2:f=3600", 0.40),
    ]

    mix_specs: List[StemMixSpec] = []
    for sname, bld, fs_gain, mix_db, eq_f, rev_s in stem_builders:
        mid_path = MIDI_DIR / f"score_b_{sname}.mid"
        wav_path = STEMS_DIR / f"score_b_{sname}.wav"
        bld.write_midi(mid_path, total_duration_sec=TOTAL_DURATION)
        render_midi_to_wav(mid_path, wav_path, SOUNDFONT_PATH, gain=fs_gain)
        mix_specs.append(StemMixSpec(sname, wav_path, gain_db=mix_db, eq_filter=eq_f, reverb_send=rev_s))

    # Subtle orchestral breath & F2 (87.307 Hz) warm bloom FX
    fx_wav = STEMS_DIR / "score_b_fx.wav"
    generate_transition_fx(fx_wav, total_duration=TOTAL_DURATION, hit_time=26.20, peak_time=41.00, root_hz=87.307)
    mix_specs.append(StemMixSpec("fx", fx_wav, gain_db=-2.8, eq_filter="highpass=f=42,lowpass=f=4000", reverb_send=0.34))

    hall_ir = STEMS_DIR / "concert_hall_ir.wav"
    if not hall_ir.exists():
        generate_concert_hall_ir(hall_ir, rt60=2.45)

    premaster = STEMS_DIR / "score_b_premaster.wav"
    master_wav = STEMS_DIR / "score_b_master.wav"
    out_mp4 = OUT_DIR / "tashan_promo_chamber_symphonic.mp4"

    mix_and_master_stems(mix_specs, hall_ir, premaster, master_wav, total_duration=TOTAL_DURATION)
    mux_audio_to_video(VIDEO_PATH, master_wav, out_mp4)
    return audit_audio(master_wav)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compose & master Tashan AI Cowork promo film scores.")
    parser.add_argument("--score", choices=["a", "b", "all"], default="all")
    args = parser.parse_args()

    if not VIDEO_PATH.exists():
        print(f"ERROR: Promo video not found: {VIDEO_PATH}", file=sys.stderr)
        return 1
    if not SOUNDFONT_PATH.exists():
        print(f"ERROR: SoundFont not found: {SOUNDFONT_PATH}", file=sys.stderr)
        return 1

    results: Dict[str, object] = {}
    if args.score in ("a", "all"):
        results["score_a_neoclassical"] = compose_score_a()
    if args.score in ("b", "all"):
        results["score_b_chamber_symphonic"] = compose_score_b()

    print("\n================ QUANTITATIVE ACOUSTIC AUDIT ================")
    print(json.dumps(results, indent=2, ensure_ascii=False))
    all_ok = all(r["checks_passed"] for r in results.values())
    print(f"\nALL AUDIT CHECKS PASSED: {all_ok}")
    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
