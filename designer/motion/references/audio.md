# Audio beat and flow analysis

Load from `../guide.md`. Run `../scripts/analyze_audio.py`. Do not paste `audio-map.json` into chat. Read the printed summary and the verification PNGs.

```bash
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --out audio-map.json --plots ./audio-plots --stems --stems-dir ./stems --title "Song" --artist "Artist"
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --tier 1 --overrides overrides.json
python3 "<skill-root>/motion/scripts/qa_sync.py" --video cut.mp4 --audio-map audio-map.json --text-manifest text-manifest.json --out qa_report.json
```

## Light local default

1. FFmpeg decode to mono WAV.
2. Beats/downbeats: **Beat This!** (`beat-this`, MIT) `File2Beats(checkpoint_path="final0", device="cpu", dbn=False)`. First step: attempt install of CPU torch (`pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu`) and `beat-this`. Fall back to librosa only after a logged install or run failure; record `analysis.beat_this_error` and set `analysis.downbeat_confidence` to `low`. Fallback without an attempted install is a failure. `--tier 1` forces librosa. `--tier 2` requires Beat This!.
3. librosa **1.0.1** on Python 3.12, **1.1.0** on Python >= 3.13, for onsets, RMS, HPSS, and energy.
4. Drum classes: **ADTOF-pytorch** on the drums stem (fallback: mix). First step: attempt `pip install git+https://github.com/xavriley/ADTOF-pytorch.git`. Fall back to band-split only after a logged install or run failure; record `analysis.adtof_error`. Original ADTOF is **CC BY-NC-SA 4.0**. The PyTorch port has **no license file**. Treat ADTOF as **non-commercial**. For commercial work, use band-split librosa onsets (`analysis.drum_hits_source=band-split`).
5. Fills: kick+snare+tom+crash density or pattern vs the section’s own rolling groove, not absolute loudness. A loud groove is not a fill. A fill or burst must rise above that local groove and return to it. Cap a fill at ~2 bars / ~4 s. Do not chain across downbeats of steady groove. Drop a non-burst fill that covers >~25% of its section. If fills cover >~30% of the song, `analysis.fill_cover_warn` is set: stop and re-check the event map. True bursts (`kind: burst`, <~1.2 s) stay short. Extend a burst only while hits stay elevated vs the pre-fill groove and within 1 beat. When those hits rest for more than 1 beat, the burst ends. `release_s` is the first downbeat at or after the last hit, with ~80 ms tolerance. If the next section is quieter, `release_kind=settle`.
6. Sections: union of energy-curve bounds, stem entry/exit, and optional imported cloud bounds, all snapped to downbeats. Label from stems and energy (`intro`, `verse`, `buildup`, `drop`, `breakdown`, `outro`). Do not trust cloud structure labels.
7. Stems: reuse cache, else the backend chain in [stems-backends.md](stems-backends.md). Default local separator is demucs `htdemucs`. Heavy separators stay off the default path.
8. osu! charts (optional, preferred when a matching set exists): search ranked/most-played beatmapsets for the song title and artist, including original-script and romanized queries. Download the `.osz` locally, parse `.osu` timing points, kiai, and hit objects for std / taiko / catch / mania, then merge modes. Prefer mania or taiko for percussion detail and std for vocal/melody phrasing. Align the chart audio to the local track by onset-envelope cross-correlation; recover offset and, if needed, a small linear stretch or a cut. Shift chart times onto the local timeline. Cross-check chart hits against ADTOF / Beat This! / onset times within ±30 ms. Reject the chart when alignment confidence is low. Charts are local timing data only. Do not commit or redistribute `.osz` files.

Never copy chart coordinates or slider paths. Chart notes drive accents, not cuts: hitsound strength sets accent weight, and a new combo marks a phrase change. A slider head starts travel, a reversal redirects it, and its tail ends the gesture; mania holds use their start and end. Rising chart density or slider velocity supports a build; a long slider or chart gap may indicate a false drop, but confirm by listening because the audio may continue. Kiai suggests a peak, not an automatic drop. If present, read `.osb` storyboard zooms and pans only as camera cues: tight crops before a reveal, wider framing at release. Use claps for small quick responses and finishes for larger accents with longer recovery. Chart streams are accent runs. Chart cues never override fill `release_s`, detected drops, or lyric onsets. Never add freezes unless the audio has a gap.

Verified endpoints (2026-12-30):
- Search + download: `GET https://osu.direct/api/v2/search?q=` and `GET https://osu.direct/api/d/{setId}?noVideo=1`. Docs: https://osu.direct/api/docs and https://osu.direct/api/docs/json. Rate limit 120 req / 60 s, burst 25 / 5 s. Download budget about 200 / hour.
- Single `.osu` file: `GET https://osu.ppy.sh/osu/{mapId}` and `GET https://osu.direct/api/osu/{mapId}`.
- Official API v2 search `GET https://osu.ppy.sh/api/v2/beatmapsets/search` needs OAuth. Set `OSU_CLIENT_ID` and `OSU_CLIENT_SECRET` for client-credentials (`POST https://osu.ppy.sh/oauth/token`). Official download `GET https://osu.ppy.sh/api/v2/beatmapsets/{id}/download` is lazer-scoped and returned 403 without that scope. Docs: https://osu.ppy.sh/docs/
- `https://catboy.best` returned 403 banned from this network. `https://api.nerinyan.moe` search returned 530 and tested downloads returned 404. Those mirrors are unused until they respond.

Avoid madmom, aubio, and original `allin1`. Do not install all-in-one, MelBand RoFormer, or basic-pitch as the local default.

## Heavy tools: cloud, not a local default

| Need | Cloud option | Local light fallback |
| --- | --- | --- |
| Structure / downbeats | Replicate all-in-one | energy sections + stem entry/exit |
| Clean vocal stem | MVSEP MelBand RoFormer (`MVSEP_API_TOKEN`) | demucs `htdemucs` + 10% vocal gate |
| Note-level trills | Replicate basic-pitch | other-stem onset runs |

Call details, auth, cost, and live-status notes: [stems-backends.md](stems-backends.md). Optional helper: `../scripts/cloud_heavy.py`. Never print tokens.

## `audio-map.json` schema v2

Builder input is sorted `events[]`: `{t, type, stem, strength, tier, group_id?, release_s?}`. Keep raw lists for debug: `beats`, `downbeats`, `bars`, `drum_hits[{t,cls,strength}]`, `fills[{start,end,hits,kind,release_s,release_kind}]`, `gaps`, `drops`, `buildups`, `trills`, `untranscribed_vocals`, `sections[{start,end,label,energy,energy_level,source}]`, `energy_curve` (10 Hz `rms` + `combined`), `drop_downbeats`, `audio_gaps`. `energy_level` is `calm`, `mid`, or `peak`. `analysis` records `beat_source`, `downbeat_confidence`, `drum_hits_source`, `light_install_attempted`, `beat_this_error`, `adtof_error`, `fill_cover_frac`, and `fill_cover_warn`. Schema v1 maps still export cues; new analysis writes version 2.

When stems ran, also `stems_meta`, `stems_energy`, per-stem onsets/density/RMS, pitch contours, `micro_dropouts`, `register_shifts`. Extra stems in the folder (`fx`, `hits`, `synth`, `inst`, melody MIDI) are analyzed too. Without stems, HPSS is the weaker split.

Vocal chops: vocal-stem onset outside every TTML syllable ±60 ms, and peak RMS in the next 120 ms ≥ 10% of vocal-stem p95. After `align_lyrics.py --merge-into`, events refresh.

Gaps: sharp RMS drop ≥ ~120 ms. Tag `followed_by_fill` when a fill starts within one bar after `next_hit_s`.

## Response tiers

| Audio event | Tier |
| --- | --- |
| Section boundary, drop downbeat, gap shot, vocal chop | T4 hard cut |
| True burst hit (`kind: burst`) | T3 composition change, escalating. Sliding a panel or recoloring inside one held composition does not count. A text-block jump or camera/world change does. Background-only pattern or color swaps fail. |
| Capped fill hit on calm/verse or steady groove | T2 motion accent: subject nudge, scale pulse, or camera impulse. Not a cut. |
| Capped fill hit on mid/peak | T3 only up to the energy cap; extra hits stay T2. |
| Fill `release_s` | T4 payoff, or T3 settle into a quieter section. World/scene change on `release_s` ±1 frame. |
| Chart note / new combo | T2 accent from hitsound strength; new combo = phrase change, not a cut. |
| Build-up | rising T2/T3 density; no release before the drop |
| Lyric syllable | T2 text motion |
| Kick in a drop, crash, trill/arp | T2 accent |
| Hat groove | T1 continuous motion |
| Gap / silence | T0 hold, only allowed freeze |

When events fall within 2 frames, keep one response: drop > section > gap shot > fill release > fill hit > vocal chop > lyric > groove. At most one T4 per 2 frames. Hits closer than 3 frames merge. Outside true bursts, keep shots at least ~1 beat and merge closer hits into one response. Full-screen flashes stay under 3 per second. Do not invent T4 cuts on groove hits missing from `events[]`.

T3 composition changes per bar follow section energy: calm ~1 per 2 bars, mid ~1 per bar, peak up to ~1 per beat. Only genuine short bursts get a change on every hit. Calm verse + steady groove: fill-like hits stay T2 accents.

Tension: ramp at least 3 of cut rate, camera speed, density, scale, contrast across a build. Each true burst hit changes composition. Release on `release_s`, not the lyric-line end. A gap holds only for the gap, then the shot impacts. After a drop, keep motion and reduce density. No T4 in the last ~1 beat before a drop unless `events[]` marks an explicit anticipation. `early_drop_t4` is a miss the builder must fix. Layout budget stays in [lyrics.md](lyrics.md).

## QA

Run `qa_sync.py` on the preview or encode. It writes `qa_report.json` and exits 1 on a miss. Builders may not set thresholds. Metrics are local-median-relative MAD, layout, histogram, and a coarse edge/structure map on 160×90 gray at 30 fps. T3/T4 need a composition change; a sliding bar fails. T3/T4 also need a text-block or subject move from the text manifest: bbox center ≥ 12% of frame width/height, or scale ≥ 25%, or rotation ≥ 10°. Check every active text and subject and score the largest/primary one. A camera framing label is not a hit unless that measured bbox or scale changes. Required T4/T3 events must hit. True bursts and capped fills need ≥80% of hits to register (T3 for bursts, T2 accents for capped fills) and no two consecutive misses. Drop T4 lands within ±1 frame and not in the prior ~1 beat / 1 s. Fill release needs a world/scene change on `release_s` ±1 frame. Build-up needs a 3-step ramp in cut rate, motion, brightness, or contrast. Lyric-tied events need readable type at ±2 frames. Identical frames > 0.25 s outside gaps are `freeze`; slow drift below the motion floor is `low_motion`. Fail when composition changes per bar far exceed the energy cap, when a shot is shorter than ~1 beat outside a true burst, or when changes run <~0.25 s apart outside bursts. Keep the measured text/subject bbox checks. Fix every miss, including `early_drop_t4`.

Human check still covers half/double-time, downbeat phase, drift, section bounds vs `energy_curve.combined`, and low-confidence librosa downbeats. Fix with `--overrides`, or open the editor in [../editor/README.md](../editor/README.md) and merge with `../editor/apply_edits.py`. Never overwrite `audio-map.json` with editor output; consume `audio-map.merged.json` or let `qa_sync.py` apply the layer.

Reference edges from the 178 s test song used while tuning this map: sections ≈13.2, 40.4, 66.0, 79.0 (soft), 91.6, 117.2, 144.4; fills ≈33.99–36.70, 46.20–48.40, 59.80–61.20, 130.19–130.80, 136.59–138.00; gap 33.40–33.60 then shot then burst.
