# Audio beat and flow analysis

Load from `../guide.md`. Run `../scripts/analyze_audio.py`. Do not paste the full `audio-map.json` into chat. Read the printed summary and the verification PNGs.

```bash
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --out audio-map.json --plots ./audio-plots
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --tier 2 --click click.wav --overrides overrides.json
```

## Two-tier architecture (Linux / CPU)

### Tier 1 — lightweight CPU, no model download

1. FFmpeg canonical WAV decode (mono, analysis sample rate).
2. `librosa` **1.0.1** on Python 3.12, **1.1.0** on Python >= 3.13. Call with keyword args.
3. HPSS. Percussive + full-mix onset strength. `beat_track(trim=False)`.
4. Heuristic downbeat phase from onset/low-frequency energy.
5. Multi-scale Foote checkerboard novelty on bar-aggregated RMS / centroid / flux / chroma / MFCC.

### Tier 2 — neural precision, CPU-viable

- `beat-this` (`pip install beat-this`): `File2Beats(checkpoint_path="final0", device="cpu", dbn=False)`. Use `small0` for quick previews. MIT.
- Optional `all-in-one-infer` (`github.com/openmirlab/all-in-one-infer`, `harmonix-fold0`) in a **separate env** for semantic labels (`intro`, `verse`, `chorus`, `bridge`, `outro`). Derive `buildup` / `drop` from the energy curve. Import with `--sections`.
- Optional `demucs` (`adefossez/demucs`) or `audio-separator` for vocal/drum stems.

### Avoid

- `madmom`: old PyPI 0.16.1 broken on Python 3.10+, non-commercial weights.
- `aubio`: old PyPI source build issues.
- Original `allin1`: stops at Python 3.11 + NATTEN/madmom.

## `audio-map.json` schema

`schema_version` (currently `1`), `source` (`path`, `duration_s`, `sample_rate`, `channels`), `analysis` (`tier`, `engine`, `created_utc`, `drop_time`), `bpm` (nullable), `time_signature`, `beats`, `downbeats`, `onsets`, `energy_curve` (`hz`, `t0`, `rms` at 10 Hz; RMS is raw), `sections` (`start`, `end`, `label`, `energy`), `cue_points` (`t`, `kind`, `label`), `lyrics_meta`, `lyrics`.

Write compact JSON. Print a concise summary only.

## Verification (mandatory)

Open the Matplotlib Agg PNGs: overview, plus 8s detail windows at start / mid / end / drop. Optional click-track WAV.

Human or agent check:

- Half-time / double-time. Do **not** clamp BPM; rhythm-game tracks can exceed 180 BPM.
- Downbeat phase.
- Drift across the track.
- Section boundaries.

Fix with `--overrides` (JSON: `bpm`, `beats`, `downbeats`, `sections`, `time_signature`, `drop_time`). Re-run plots after overrides.
