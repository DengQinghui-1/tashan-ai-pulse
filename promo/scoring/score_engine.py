#!/usr/bin/env python3
"""
Tashan Studio Film-Scoring Engine (MIDI + FluidSynth Stems + Convolution Hall + EBU R128 Mastering).

Reusable pipeline for composing, rendering, mixing, mastering, and auditing
original multi-stem film scores synchronized to exact video cue sheets.

Requires:
  - Python 3.9+ with numpy
  - fluidsynth (Homebrew: `brew install fluid-synth`)
  - ffmpeg (Homebrew: `brew install ffmpeg`)
  - High-resolution GM/Orchestral SoundFont (e.g. MuseScore_General.sf2)
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import struct
import subprocess
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

SAMPLE_RATE = 48000
PPQ = 480
TICKS_PER_SEC = 960.0  # At 120.0 BPM, 480 PPQ => 960 ticks per exact wall-clock second


# ---------------------------------------------------------------------------
# 1. Pure-Python Expressive Standard MIDI File (SMF) Builder
# ---------------------------------------------------------------------------

def _vlq(value: int) -> bytes:
    """Encode a non-negative integer as a MIDI Variable-Length Quantity."""
    value = max(0, int(value))
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(out))


def note_to_midi(name: str) -> int:
    """Convert pitch name like 'F#4', 'Bb3', 'D5' to MIDI note number (C4 = 60)."""
    m = re.match(r"^([A-Ga-g])([#b]?)(-?\d+)$", name.strip())
    if not m:
        raise ValueError(f"Invalid note name: {name!r}")
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m.group(1).upper()]
    acc = {"": 0, "#": 1, "b": -1}[m.group(2)]
    octave = int(m.group(3))
    return (octave + 1) * 12 + base + acc


def _sec_to_tick(t_sec: float) -> int:
    return max(0, int(round(t_sec * TICKS_PER_SEC)))


class MidiStemBuilder:
    """Builds a single expressive instrument stem as a Standard MIDI File."""

    def __init__(self, name: str, seed: int = 42):
        self.name = name
        self.rng = random.Random(seed)
        # Events stored as (tick, priority, raw_bytes)
        # Priority ensures bank/program/cc precede note-on, and note-off precedes note-on at same tick.
        self._events: List[Tuple[int, int, bytes]] = []

    def set_program(
        self,
        program: int,
        channel: int = 0,
        bank_msb: int = 0,
        bank_lsb: int = 0,
        pan: int = 64,
        volume: int = 115,
        expression: int = 100,
        reverb_send: int = 0,
        chorus_send: int = 0,
        t_sec: float = 0.0,
    ) -> None:
        tick = _sec_to_tick(t_sec)
        ch = channel & 0x0F
        self._events.append((tick, 0, bytes([0xB0 | ch, 0, bank_msb & 0x7F])))
        self._events.append((tick, 1, bytes([0xB0 | ch, 32, bank_lsb & 0x7F])))
        self._events.append((tick, 2, bytes([0xC0 | ch, program & 0x7F])))
        self._events.append((tick, 3, bytes([0xB0 | ch, 7, max(0, min(127, volume))])))
        self._events.append((tick, 4, bytes([0xB0 | ch, 10, max(0, min(127, pan))])))
        self._events.append((tick, 5, bytes([0xB0 | ch, 11, max(0, min(127, expression))])))
        self._events.append((tick, 6, bytes([0xB0 | ch, 91, max(0, min(127, reverb_send))])))
        self._events.append((tick, 7, bytes([0xB0 | ch, 93, max(0, min(127, chorus_send))])))

    def add_cc(self, t_sec: float, cc_num: int, value: int, channel: int = 0) -> None:
        tick = _sec_to_tick(t_sec)
        ch = channel & 0x0F
        val = max(0, min(127, int(round(value))))
        self._events.append((tick, 10, bytes([0xB0 | ch, cc_num & 0x7F, val])))

    def add_cc_curve(
        self,
        t_start: float,
        t_end: float,
        cc_num: int,
        keyframes: Sequence[Tuple[float, float]],
        channel: int = 0,
        step_ms: float = 25.0,
    ) -> None:
        """
        Smooth raised-cosine interpolation of MIDI CC (e.g. CC11 Expression or CC1 Vibrato).
        keyframes: list of (normalized_pos_0_to_1, cc_value_0_to_127).
        """
        if t_end <= t_start or len(keyframes) < 2:
            return
        kf = sorted(keyframes, key=lambda x: x[0])
        dur = t_end - t_start
        step = step_ms / 1000.0
        n_steps = max(2, int(math.ceil(dur / step)))
        last_val = -1
        for i in range(n_steps + 1):
            u = i / n_steps
            # Locate surrounding keyframes
            val = kf[-1][1]
            for j in range(len(kf) - 1):
                u0, v0 = kf[j]
                u1, v1 = kf[j + 1]
                if u0 <= u <= u1:
                    span = max(1e-9, u1 - u0)
                    alpha = (u - u0) / span
                    # Cosine ease-in-out for organic musical phrasing
                    smooth = 0.5 - 0.5 * math.cos(math.pi * alpha)
                    val = v0 + (v1 - v0) * smooth
                    break
            ival = max(0, min(127, int(round(val))))
            if ival != last_val or i in (0, n_steps):
                self.add_cc(t_start + u * dur, cc_num, ival, channel=channel)
                last_val = ival

    def add_pedal(
        self,
        t_sec: float,
        dur_sec: float,
        channel: int = 0,
        lift_before_ms: float = 35.0,
        press_after_ms: float = 20.0,
    ) -> None:
        """Authentic piano CC64 sustain pedaling: brief lift on harmonic change, re-press after attack."""
        t_lift = max(0.0, t_sec - lift_before_ms / 1000.0)
        t_press = t_sec + press_after_ms / 1000.0
        t_end_lift = max(t_press + 0.02, t_sec + dur_sec - lift_before_ms / 1000.0)
        self.add_cc(t_lift, 64, 0, channel=channel)
        self.add_cc(t_press, 64, 127, channel=channel)
        self.add_cc(t_end_lift, 64, 0, channel=channel)

    def add_note(
        self,
        t_sec: float,
        dur_sec: float,
        pitch: int | str,
        vel: int,
        channel: int = 0,
        humanize_ms: float = 7.0,
        vel_jitter: int = 3,
    ) -> None:
        midi_pitch = note_to_midi(pitch) if isinstance(pitch, str) else int(pitch)
        midi_pitch = max(12, min(115, midi_pitch))
        jitter_t = self.rng.gauss(0.0, humanize_ms / 1000.0) if humanize_ms > 0 else 0.0
        t_on = max(0.0, t_sec + jitter_t)
        t_off = max(t_on + 0.025, t_on + dur_sec)
        v = vel + (self.rng.randint(-vel_jitter, vel_jitter) if vel_jitter > 0 else 0)
        v = max(12, min(125, int(round(v))))
        ch = channel & 0x0F
        self._events.append((_sec_to_tick(t_on), 20, bytes([0x90 | ch, midi_pitch, v])))
        self._events.append((_sec_to_tick(t_off), 15, bytes([0x80 | ch, midi_pitch, 0])))

    def add_chord(
        self,
        t_sec: float,
        dur_sec: float,
        pitches: Sequence[int | str],
        vel: int,
        channel: int = 0,
        roll_ms: float = 16.0,
        humanize_ms: float = 5.0,
        top_voice_boost: int = 5,
    ) -> None:
        """Rolled expressive chord with subtle top-voice voicing prominence."""
        midi_pitches = sorted(note_to_midi(p) if isinstance(p, str) else int(p) for p in pitches)
        n = len(midi_pitches)
        for idx, p in enumerate(midi_pitches):
            offset = (idx * roll_ms) / 1000.0
            v = vel + (top_voice_boost if idx == n - 1 and n > 1 else 0)
            self.add_note(
                t_sec + offset,
                max(0.05, dur_sec - offset * 0.5),
                p,
                v,
                channel=channel,
                humanize_ms=humanize_ms,
                vel_jitter=2,
            )

    def write_midi(self, out_path: Path, total_duration_sec: float = 51.60) -> Path:
        """Write a clean Type 0 Standard MIDI File at 120 BPM (960 ticks/sec)."""
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Tempo meta event: 500,000 us/quarter = 120.0 BPM
        track_events: List[Tuple[int, int, bytes]] = [
            (0, -10, bytes([0xFF, 0x51, 0x03, 0x07, 0xA1, 0x20])),
            (0, -9, bytes([0xFF, 0x03]) + _vlq(len(self.name.encode("utf-8"))) + self.name.encode("utf-8")),
        ]
        track_events.extend(self._events)
        end_tick = _sec_to_tick(total_duration_sec + 1.0)
        track_events.sort(key=lambda e: (e[0], e[1]))

        payload = bytearray()
        prev_tick = 0
        for tick, _prio, raw in track_events:
            delta = max(0, tick - prev_tick)
            payload.extend(_vlq(delta))
            payload.extend(raw)
            prev_tick = tick

        # End-of-track meta event padded cleanly past total_duration_sec
        final_delta = max(0, end_tick - prev_tick)
        payload.extend(_vlq(final_delta))
        payload.extend(bytes([0xFF, 0x2F, 0x00]))

        header = struct.pack(">4sIHHH", b"MThd", 6, 0, 1, PPQ)
        track_chunk = struct.pack(">4sI", b"MTrk", len(payload)) + bytes(payload)
        out_path.write_bytes(header + track_chunk)
        return out_path


# ---------------------------------------------------------------------------
# 2. Studio Concert-Hall Impulse Response & Organic Transition Swell Synthesis
# ---------------------------------------------------------------------------

def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray, sr: int = SAMPLE_RATE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    l = np.clip(left, -0.999, 0.999)
    r = np.clip(right, -0.999, 0.999)
    interleaved = np.empty((l.size * 2,), dtype=np.int16)
    interleaved[0::2] = (l * 32767.0).astype(np.int16)
    interleaved[1::2] = (r * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(interleaved.tobytes())
    return path


def _onepole_lowpass(x: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Fast vectorized-friendly smooth lowpass via FFT for deterministic studio filtering."""
    n = x.size
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    h = 1.0 / np.sqrt(1.0 + (freqs / max(10.0, cutoff_hz)) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * h, n=n)


def generate_concert_hall_ir(out_path: Path, rt60: float = 2.45, duration: float = 2.8, sr: int = SAMPLE_RATE) -> Path:
    """
    Synthesize a lush, warm wooden scoring-stage stereo impulse response (48 kHz).
    Combines realistic early reflections + frequency-damped late diffuse tail (never metallic).
    """
    rng = np.random.default_rng(202604)
    n = int(round(duration * sr))
    t = np.arange(n, dtype=np.float64) / sr

    ir_l = np.zeros(n, dtype=np.float64)
    ir_r = np.zeros(n, dtype=np.float64)

    # Early reflections (warm wooden scoring stage, 12ms - 68ms)
    early_taps = [
        (0.013, 0.32, 0.14),
        (0.019, 0.16, 0.29),
        (0.027, 0.24, 0.21),
        (0.035, 0.15, 0.22),
        (0.044, 0.19, 0.13),
        (0.053, 0.12, 0.18),
        (0.064, 0.14, 0.11),
    ]
    for delay_s, gl, gr in early_taps:
        idx = int(delay_s * sr)
        if idx < n:
            ir_l[idx] += gl
            ir_r[idx] += gr

    # Smooth onset envelope for diffuse late tail (starts blooming at 18ms)
    onset = 1.0 - np.exp(-np.maximum(0.0, t - 0.016) / 0.032)
    onset[t < 0.016] = 0.0

    # Three-band decay (warm lows decay slowest, highs absorb faster like wood & air)
    decay_low = np.exp(-6.907755 * t / (rt60 * 1.10))
    decay_mid = np.exp(-6.907755 * t / (rt60 * 0.88))
    decay_hi = np.exp(-6.907755 * t / (rt60 * 0.48))

    for ch_arr in (ir_l, ir_r):
        noise = rng.standard_normal(n)
        low = _onepole_lowpass(noise, 550.0, sr)
        mid = _onepole_lowpass(noise, 2600.0, sr) - low
        hi = _onepole_lowpass(noise, 6800.0, sr) - _onepole_lowpass(noise, 2600.0, sr)
        tail = onset * (0.55 * low * decay_low + 0.42 * mid * decay_mid + 0.18 * hi * decay_hi)
        ch_arr += tail

    # Smooth fade-out on final 150ms of IR so zero truncation click
    fade_n = int(0.15 * sr)
    ir_l[-fade_n:] *= np.linspace(1.0, 0.0, fade_n) ** 2
    ir_r[-fade_n:] *= np.linspace(1.0, 0.0, fade_n) ** 2

    # Normalize IR energy cleanly for ffmpeg afir
    rms = math.sqrt(float(np.mean(ir_l ** 2 + ir_r ** 2)) * 0.5)
    scale = 0.085 / max(1e-9, rms)
    return _write_stereo_wav(out_path, ir_l * scale, ir_r * scale, sr=sr)


def generate_transition_fx(
    out_path: Path,
    total_duration: float = 51.60,
    hit_time: float = 26.20,
    peak_time: float = 41.00,
    root_hz: float = 73.416,  # D2 = 73.416 Hz, F2 = 87.307 Hz
    sr: int = SAMPLE_RATE,
) -> Path:
    """
    Synthesize organic, studio-grade cinematic airy swells & warm sub-bloom:
      - Primary breath swell rising smoothly 23.0s -> 26.20s into a soft warm root sub-bloom
      - Delicate harmonic air lift 38.8s -> 41.00s into the Team Warmth climax
    """
    rng = np.random.default_rng(7711)
    n = int(round(total_duration * sr))
    t = np.arange(n, dtype=np.float64) / sr
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    def add_airy_swell(t_start: float, t_peak: float, t_tail: float, amp: float, sub_amp: float, sub_hz: float) -> None:
        i0 = max(0, int(t_start * sr))
        i1 = min(n, int(t_tail * sr))
        if i1 <= i0:
            return
        seg_t = t[i0:i1]
        m = seg_t.size

        # Rising exponential breath envelope -> smooth tail release
        env = np.zeros(m, dtype=np.float64)
        rise_mask = seg_t <= t_peak
        u_rise = np.clip((seg_t[rise_mask] - t_start) / max(1e-6, t_peak - t_start), 0.0, 1.0)
        env[rise_mask] = (u_rise ** 2.6) * (0.5 - 0.5 * np.cos(np.pi * u_rise))
        u_fall = np.clip((seg_t[~rise_mask] - t_peak) / max(1e-6, t_tail - t_peak), 0.0, 1.0)
        env[~rise_mask] = np.exp(-4.2 * u_fall) * (1.0 - u_fall)

        # Warm stereo silk air (band-limited pink-like noise)
        nl = _onepole_lowpass(rng.standard_normal(m), 1800.0, sr) - _onepole_lowpass(rng.standard_normal(m), 260.0, sr)
        nr = _onepole_lowpass(rng.standard_normal(m), 1800.0, sr) - _onepole_lowpass(rng.standard_normal(m), 260.0, sr)
        nl /= max(1e-6, np.std(nl))
        nr /= max(1e-6, np.std(nr))

        # Harmonic warm shimmer (tonic + fifth + octave gentle sine air)
        shimmer = (
            0.45 * np.sin(2.0 * np.pi * (sub_hz * 4.0) * seg_t)
            + 0.30 * np.sin(2.0 * np.pi * (sub_hz * 6.0) * seg_t + 0.7)
            + 0.20 * np.sin(2.0 * np.pi * (sub_hz * 8.0) * seg_t + 1.4)
        )
        left[i0:i1] += amp * env * (0.68 * nl + 0.32 * shimmer)
        right[i0:i1] += amp * env * (0.68 * nr + 0.32 * shimmer)

        # Soft warm sub-bloom right on the Hit Point (never boomy or EDM-like)
        if sub_amp > 0:
            sub_env = np.zeros(m, dtype=np.float64)
            post = seg_t >= (t_peak - 0.03)
            dt_post = np.maximum(0.0, seg_t[post] - (t_peak - 0.03))
            sub_env[post] = (1.0 - np.exp(-dt_post / 0.045)) * np.exp(-dt_post / 1.45)
            sub_wave = (
                0.78 * np.sin(2.0 * np.pi * sub_hz * seg_t)
                + 0.22 * np.sin(2.0 * np.pi * (sub_hz * 2.0) * seg_t)
            )
            left[i0:i1] += sub_amp * sub_env * sub_wave
            right[i0:i1] += sub_amp * sub_env * sub_wave

    # Primary Hit Point swell at 26.20s
    add_airy_swell(hit_time - 3.20, hit_time, hit_time + 2.40, amp=0.055, sub_amp=0.14, sub_hz=root_hz)
    # Subtle warm bloom lift into Act 2.3 emotional peak at 41.00s
    add_airy_swell(peak_time - 2.20, peak_time, peak_time + 2.00, amp=0.032, sub_amp=0.09, sub_hz=root_hz)

    return _write_stereo_wav(out_path, left, right, sr=sr)


# ---------------------------------------------------------------------------
# 3. FluidSynth Stem Rendering & Studio Convolution Mixing / Mastering
# ---------------------------------------------------------------------------

@dataclass
class StemMixSpec:
    name: str
    wav_path: Path
    gain_db: float = 0.0
    eq_filter: str = "highpass=f=40"
    reverb_send: float = 0.28  # 0.0 (dry) to 0.70 (deep concert hall)


def render_midi_to_wav(
    midi_path: Path,
    wav_path: Path,
    soundfont_path: Path,
    gain: float = 0.65,
    sr: int = SAMPLE_RATE,
) -> Path:
    """Render a MIDI stem to 48 kHz stereo WAV via FluidSynth with internal reverb/chorus disabled."""
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "fluidsynth",
        "-ni",
        "-F", str(wav_path),
        "-r", str(sr),
        "-g", f"{gain:.3f}",
        "-R", "0",
        "-C", "0",
        str(soundfont_path),
        str(midi_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"fluidsynth failed on {midi_path}:\n{res.stderr}\n{res.stdout}")
    return wav_path


def _run_ffmpeg(args: List[str]) -> subprocess.CompletedProcess:
    cmd = ["ffmpeg", "-y", "-hide_banner", *args]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\nCMD: {' '.join(cmd)}\nSTDERR:\n{res.stderr}")
    return res


def mix_and_master_stems(
    stems: Sequence[StemMixSpec],
    hall_ir_path: Path,
    premaster_wav: Path,
    master_wav: Path,
    total_duration: float = 51.60,
    target_lufs: float = -14.0,
    target_tp: float = -1.0,
) -> Dict[str, float]:
    """
    Studio mixing + convolution hall reverb + gentle bus compression + 2-pass linear EBU R128 mastering.
    """
    premaster_wav.parent.mkdir(parents=True, exist_ok=True)
    master_wav.parent.mkdir(parents=True, exist_ok=True)

    inputs: List[str] = []
    for s in stems:
        inputs.extend(["-i", str(s.wav_path)])
    ir_idx = len(stems)
    inputs.extend(["-i", str(hall_ir_path)])

    fc_parts: List[str] = []
    dry_labels: List[str] = []
    wet_labels: List[str] = []

    for i, s in enumerate(stems):
        g_lin = 10.0 ** (s.gain_db / 20.0)
        chain = f"[{i}:a]atrim=0:{total_duration:.3f},asetpts=PTS-STARTPTS,aresample={SAMPLE_RATE}"
        if s.eq_filter:
            chain += f",{s.eq_filter}"
        chain += f",volume={g_lin:.5f}"
        if s.reverb_send > 0.001:
            chain += f",asplit=2[d{i}][w{i}raw]"
            fc_parts.append(chain)
            dry_labels.append(f"[d{i}]")
            fc_parts.append(f"[w{i}raw]volume={s.reverb_send:.4f}[w{i}]")
            wet_labels.append(f"[w{i}]")
        else:
            chain += f"[d{i}]"
            fc_parts.append(chain)
            dry_labels.append(f"[d{i}]")

    # Sum dry stems (normalize=0 preserves exact relative musical balances!)
    fc_parts.append(f"{''.join(dry_labels)}amix=inputs={len(dry_labels)}:duration=longest:normalize=0[drybus]")

    if wet_labels:
        fc_parts.append(f"{''.join(wet_labels)}amix=inputs={len(wet_labels)}:duration=longest:normalize=0[wetsend]")
        # Real stereo convolution reverb via afir, plus warm hall return EQ
        fc_parts.append(
            f"[wetsend][{ir_idx}:a]afir=dry=0:wet=10:gtype=gn,"
            f"highpass=f=130,lowpass=f=6200,volume=0.58[hallret]"
        )
        fc_parts.append("[drybus][hallret]amix=inputs=2:duration=first:normalize=0[mixsum]")
    else:
        fc_parts.append("[drybus]anull[mixsum]")

    # Gentle studio master glue compression + subtle tonal polish + clean Outro silence fade
    fade_start = max(0.0, total_duration - 0.45)
    fc_parts.append(
        f"[mixsum]atrim=0:{total_duration:.3f},asetpts=PTS-STARTPTS,"
        f"highpass=f=30,"
        f"equalizer=f=130:t=q:w=0.8:g=0.8,"
        f"equalizer=f=6800:t=q:w=1.0:g=-0.8,"
        f"acompressor=threshold=-9dB:ratio=1.6:attack=30:release=200:makeup=1,"
        f"afade=t=in:st=0:d=0.04,"
        f"afade=t=out:st={fade_start:.3f}:d=0.45:curve=qsin[pre]"
    )

    _run_ffmpeg([
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[pre]",
        "-c:a", "pcm_s24le",
        "-ar", str(SAMPLE_RATE),
        str(premaster_wav),
    ])

    # Pass 1: EBU R128 loudness measurement
    res1 = _run_ffmpeg([
        "-i", str(premaster_wav),
        "-af", f"loudnorm=I={target_lufs}:TP={target_tp}:LRA=12:print_format=json",
        "-f", "null", "-",
    ])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res1.stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Could not parse loudnorm pass-1 JSON:\n{res1.stderr}")
    stats = json.loads(m.group(0))

    # Pass 2: Linear mastering (preserves exact composed dynamic arc!) + safety ceiling (level=disabled)
    ln_filter = (
        f"loudnorm=I={target_lufs}:TP={target_tp}:LRA=12:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true:print_format=json"
    )
    _run_ffmpeg([
        "-i", str(premaster_wav),
        "-af", f"{ln_filter},alimiter=limit=0.88:attack=2:release=60:level=disabled",
        "-c:a", "pcm_s24le",
        "-ar", str(SAMPLE_RATE),
        str(master_wav),
    ])

    # Final verification measurement on mastered WAV
    return measure_loudness(master_wav)


def mux_audio_to_video(video_path: Path, master_wav: Path, out_mp4: Path) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    _run_ffmpeg([
        "-i", str(video_path),
        "-i", str(master_wav),
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "256k",
        "-ar", str(SAMPLE_RATE),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-shortest",
        "-movflags", "+faststart",
        str(out_mp4),
    ])
    return out_mp4


# ---------------------------------------------------------------------------
# 4. Quantitative Acoustic Audit
# ---------------------------------------------------------------------------

def measure_loudness(audio_path: Path) -> Dict[str, float]:
    res = _run_ffmpeg([
        "-i", str(audio_path),
        "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
        "-f", "null", "-",
    ])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not m:
        raise RuntimeError(f"Could not parse loudness metrics for {audio_path}")
    d = json.loads(m.group(0))
    return {
        "integrated_lufs": float(d["input_i"]),
        "true_peak_dbtp": float(d["input_tp"]),
        "lra_lu": float(d["input_lra"]),
    }


def audit_audio(audio_path: Path, sections: Optional[List[Tuple[str, float, float]]] = None) -> Dict[str, object]:
    """
    Quantitative acoustic audit:
      - Integrated LUFS & True Peak dBTP
      - Per-section RMS dBFS across video narrative arcs
      - Dynamic arc validation (Act 1 restraint < Act 2.1 < Act 2.3 peak > Outro clean decay)
    """
    if sections is None:
        sections = [
            ("0.0-10.0s (Intro + Act 1.1)", 0.0, 10.0),
            ("10.0-25.0s (Act 1.2-1.3 Build)", 10.0, 25.0),
            ("26.0-41.0s (Act 2.1-2.2 Momentum)", 26.0, 41.0),
            ("41.0-47.5s (Act 2.3 Peak)", 41.0, 47.5),
            ("48.0-51.6s (Act 3 Outro Decay)", 48.0, 51.6),
        ]

    loud = measure_loudness(audio_path)

    # Decode to 32-bit float stereo PCM via ffmpeg pipe for exact sample-level RMS
    proc = subprocess.run(
        [
            "ffmpeg", "-v", "error", "-i", str(audio_path),
            "-f", "f32le", "-ac", "2", "-ar", str(SAMPLE_RATE), "-",
        ],
        capture_output=True,
        check=True,
    )
    samples = np.frombuffer(proc.stdout, dtype=np.float32).reshape(-1, 2)

    sec_metrics: Dict[str, float] = {}
    for label, t0, t1 in sections:
        i0 = max(0, int(round(t0 * SAMPLE_RATE)))
        i1 = min(samples.shape[0], int(round(t1 * SAMPLE_RATE)))
        seg = samples[i0:i1]
        rms = math.sqrt(float(np.mean(seg ** 2))) if seg.size else 0.0
        rms_db = 20.0 * math.log10(max(1e-9, rms))
        sec_metrics[label] = round(rms_db, 2)

    tail_end = samples[int(round(51.35 * SAMPLE_RATE)):]
    tail_rms = math.sqrt(float(np.mean(tail_end ** 2))) if tail_end.size else 0.0
    tail_db = round(20.0 * math.log10(max(1e-9, tail_rms)), 2)

    vals = list(sec_metrics.values())
    arc_ok = (
        vals[0] < vals[1] < vals[2] < vals[3]
        and vals[4] < vals[3] - 5.0
        and loud["true_peak_dbtp"] <= -0.95
        and -15.0 <= loud["integrated_lufs"] <= -13.0
    )

    return {
        "file": str(audio_path),
        "integrated_lufs": loud["integrated_lufs"],
        "true_peak_dbtp": loud["true_peak_dbtp"],
        "lra_lu": loud["lra_lu"],
        "section_rms_dbfs": sec_metrics,
        "final_250ms_rms_dbfs": tail_db,
        "checks_passed": arc_ok,
    }
