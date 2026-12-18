# Tashan Studio Film-Scoring Toolkit

A reusable, studio-grade MIDI composition, FluidSynth multi-stem rendering, convolution concert-hall mixing, EBU R128 mastering, and quantitative acoustic auditing pipeline for Tashan product films.

---

## Directory Structure

```text
promo/scoring/
├── CUE_SHEET.md              # Video spotting sheet, hit points, and orchestration map
├── README.md                 # This documentation
├── score_engine.py           # Reusable SMF writer, IR generator, FluidSynth + ffmpeg mastering & audit engine
├── compose_tashan_scores.py  # Original score compositions (Score A & Score B) for the 51.60s promo
├── midi/                     # Generated multi-stem Standard MIDI Files (.mid)
├── soundfonts/               # High-res SoundFonts (gitignored, e.g. MuseScore_General.sf2)
├── stems/                    # Intermediate 48 kHz WAV stems & concert-hall IR (gitignored)
└── out/                      # Final mastered 1080p audition MP4s
    ├── tashan_promo_cinematic_neoclassical.mp4
    └── tashan_promo_chamber_symphonic.mp4
```

---

## Prerequisites & Setup

1. **Homebrew tools**:
   ```bash
   brew install fluid-synth ffmpeg
   ```
2. **High-resolution SoundFont** (`MuseScore_General.sf2`, ~215 MB, open-source MIT license):
   ```bash
   mkdir -p promo/scoring/soundfonts
   curl -L --fail -o promo/scoring/soundfonts/MuseScore_General.sf2 \
     https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General.sf2
   ```
3. **Python 3** with `numpy` (`/usr/bin/python3` on macOS ships with `numpy` or use your venv).

---

## Rendering & Auditing

Render both scores, master to `-14.0 LUFS / -1.0 dBTP`, mux onto the 1080p promo video, and run the quantitative acoustic audit:

```bash
/usr/bin/python3 promo/scoring/compose_tashan_scores.py --score all
```

Render a single score:
```bash
/usr/bin/python3 promo/scoring/compose_tashan_scores.py --score a   # Modern Cinematic Neo-Classical
/usr/bin/python3 promo/scoring/compose_tashan_scores.py --score b   # Chamber Symphonic Storytelling
```

---

## Reusing for Future Tashan Films

1. Create a new `CUE_SHEET.md` with exact picture-lock timestamps and hit points.
2. Import `MidiStemBuilder`, `StemMixSpec`, `generate_concert_hall_ir`, `generate_transition_fx`, `render_midi_to_wav`, `mix_and_master_stems`, `mux_audio_to_video`, and `audit_audio` from `score_engine.py`.
3. Compose stems directly in **wall-clock seconds** (`1.000s = 960 MIDI ticks` at 120 BPM / 480 PPQ) with:
   - `add_pedal()` for authentic CC64 piano pedaling;
   - `add_cc_curve()` for smooth raised-cosine CC11 expression swells on strings, cello, and horns;
   - `add_chord()` with natural hand-roll timing and velocity voicing.
4. Keep FluidSynth internal reverb/chorus off (`-R 0 -C 0`) and let `mix_and_master_stems()` sculpt the acoustic space with per-stem EQ, stereo convolution hall reverb (`afir`), gentle bus compression, and 2-pass linear EBU R128 mastering.
