# Audio beat and flow analysis

Load from `../guide.md`. Run `../scripts/analyze_audio.py`. Do not paste `audio-map.json` into chat. Read the printed summary and the verification PNGs.

```bash
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --out audio-map.json --plots ./audio-plots --stems --stems-dir ./stems
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --tier 1 --overrides overrides.json
python3 "<skill-root>/motion/scripts/qa_sync.py" --video cut.mp4 --audio-map audio-map.json --out qa_report.json
```

## Light local default

1. FFmpeg decode to mono WAV.
2. Beats/downbeats: **Beat This!** (`beat-this`, MIT) `File2Beats(checkpoint_path="final0", device="cpu", dbn=False)`. Install CPU torch first: `pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu`, then `pip install beat-this`. If Beat This! is missing, fall back to librosa and set `analysis.downbeat_confidence` to `low`. `--tier 1` forces librosa. `--tier 2` requires Beat This!.
3. librosa **1.0.1** on Python 3.12, **1.1.0** on Python >= 3.13, for onsets, RMS, HPSS, and energy.
4. Drum classes: **ADTOF-pytorch** on the drums stem (fallback: mix). `pip install git+https://github.com/xavriley/ADTOF-pytorch.git`. Original ADTOF is **CC BY-NC-SA 4.0**. The PyTorch port has **no license file**. Treat ADTOF as **non-commercial**. For commercial work, or when ADTOF is not installed, use band-split librosa onsets (`analysis.drum_hits_source=band-split`).
5. Fills: kick+snare+tom+crash density in a ±0.6-beat window vs the quieter side of the surrounding 8 beats. A loud groove is not a fill. `release_s` is the first downbeat at or after the last hit, with ~80 ms tolerance. If the next section is quieter, `release_kind=settle`.
6. Sections: union of energy-curve bounds, stem entry/exit, and optional imported cloud bounds, all snapped to downbeats. Label from stems and energy (`intro`, `verse`, `buildup`, `drop`, `breakdown`, `outro`). Do not trust cloud structure labels.
7. Stems: reuse cache, else the backend chain in [stems-backends.md](stems-backends.md). Default local separator is demucs `htdemucs`. Heavy separators stay off the default path.

Avoid madmom, aubio, and original `allin1`. Do not install all-in-one, MelBand RoFormer, or basic-pitch as the local default.

## Heavy tools: cloud, not a local default

| Need | Cloud option | Local light fallback |
| --- | --- | --- |
| Structure / downbeats | Replicate all-in-one | energy sections + stem entry/exit |
| Clean vocal stem | MVSEP MelBand RoFormer (`MVSEP_API_TOKEN`) | demucs `htdemucs` + 10% vocal gate |
| Note-level trills | Replicate basic-pitch | other-stem onset runs |

Call details, auth, cost, and live-status notes: [stems-backends.md](stems-backends.md). Optional helper: `../scripts/cloud_heavy.py`. Never print tokens.

## `audio-map.json` schema v2

Builder input is sorted `events[]`: `{t, type, stem, strength, tier, group_id?, release_s?}`. Keep raw lists for debug: `beats`, `downbeats`, `bars`, `drum_hits[{t,cls,strength}]`, `fills[{start,end,hits,kind,release_s,release_kind}]`, `gaps`, `drops`, `buildups`, `trills`, `untranscribed_vocals`, `sections[{start,end,label,energy,source}]`, `energy_curve` (10 Hz `rms` + `combined`), `drop_downbeats`, `audio_gaps`. `analysis` records `beat_source`, `downbeat_confidence`, and `drum_hits_source`. Schema v1 maps still export cues; new analysis writes version 2.

When stems ran, also `stems_meta`, `stems_energy`, per-stem onsets/density/RMS, pitch contours, `micro_dropouts`, `register_shifts`. Extra stems in the folder (`fx`, `hits`, `synth`, `inst`, melody MIDI) are analyzed too. Without stems, HPSS is the weaker split.

Vocal chops: vocal-stem onset outside every TTML syllable ±60 ms, and peak RMS in the next 120 ms ≥ 10% of vocal-stem p95. After `align_lyrics.py --merge-into`, events refresh.

Gaps: sharp RMS drop ≥ ~120 ms. Tag `followed_by_fill` when a fill starts within one bar after `next_hit_s`.

## Response tiers

| Audio event | Tier |
| --- | --- |
| Section boundary, drop downbeat, gap shot, vocal chop | T4 hard cut |
| Fill/burst hit | T3 composition change, escalating |
| Fill `release_s` | T4 payoff, or T3 settle into a quieter section |
| Build-up | rising T2/T3 density; no release before the drop |
| Lyric syllable | T2 text motion |
| Kick in a drop, crash, trill/arp | T2 accent |
| Hat groove | T1 continuous motion |
| Gap / silence | T0 hold, only allowed freeze |

When events fall within 2 frames, keep one response: drop > section > gap shot > fill release > fill hit > vocal chop > lyric > groove. At most one T4 per 2 frames. Hits closer than 3 frames merge. Full-screen flashes stay under 3 per second. Do not invent T4 cuts on groove hits missing from `events[]`.

Tension: ramp at least 3 of cut rate, camera speed, density, scale, contrast across a build. Each fill hit changes composition. Release on `release_s`, not the lyric-line end. A gap holds only for the gap, then the shot impacts. After a drop, keep motion and reduce density. Layout budget stays in [lyrics.md](lyrics.md).

## QA

Run `qa_sync.py` on the preview or encode. It writes `qa_report.json` and exits 1 on a miss. Builders may not set thresholds. Metrics are local-median-relative MAD, layout, and histogram on 160×90 gray at 30 fps. Required T4/T3 events must hit; fills need ≥80% of hits at T3 and no two consecutive misses; drop T4 lands within ±1 frame and not in the prior 1 s; no freeze > 0.25 s outside gaps.

Human check still covers half/double-time, downbeat phase, drift, section bounds vs `energy_curve.combined`, and low-confidence librosa downbeats. Fix with `--overrides`.

Reference edges from the 178 s test song used while tuning this map: sections ≈13.2, 40.4, 66.0, 79.0 (soft), 91.6, 117.2, 144.4; fills ≈33.99–36.70, 46.20–48.40, 59.80–61.20, 130.19–130.80, 136.59–138.00; gap 33.40–33.60 then shot then burst.
