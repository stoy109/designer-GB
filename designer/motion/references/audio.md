# Audio beat and flow analysis

Load from `../guide.md`. Run `../scripts/analyze_audio.py`. Do not paste the full `audio-map.json` into chat. Read the printed summary and the verification PNGs.

```bash
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --out audio-map.json --plots ./audio-plots
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --tier 2 --click click.wav --overrides overrides.json
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --stems --stems-dir ./stems --out audio-map.json --plots ./audio-plots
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
- Optional `--stems` for `drums` / `bass` / `vocals` / `other`. Off by default. See **Stem separation** below.

### Avoid

- `madmom`: old PyPI 0.16.1 broken on Python 3.10+, non-commercial weights.
- `aubio`: old PyPI source build issues.
- Original `allin1`: stops at Python 3.11 + NATTEN/madmom.

## Stem separation

`--stems` is optional and adds no extra Python packages. Without stems, the map still writes the weaker HPSS split. `--stems-backend` is `auto` (default), `modal`, `mvsep`, `hf`, `onnx`, or `demucs`. `--stems-dir` saves or reuses `drums.wav`, `bass.wav`, `vocals.wav`, and `other.wav`. Valid cached WAVs in that directory are reused and skip separation. Also analyze every extra stem file in that folder: `fx`, `hits`, `synth` / `inst`, and melody MIDI if present.

In `auto` mode the script tries backends in this order and stops at the first success:

1. **`modal`** — POST the audio file to the user's serverless GPU endpoint when `MODAL_STEMS_URL` is set. Optional `MODAL_STEMS_TOKEN` is sent as `Authorization: Bearer …`.
2. **`mvsep`** — MVSEP REST API when `MVSEP_API_TOKEN` is set. Creates a Demucs4 HT job (`sep_type=20`, fast `htdemucs`), polls until `done`, downloads the four stems.
3. **`hf`** — Hugging Face Space through `gradio_client` when that package is installed and `HF_STEMS_SPACE` is set. Optional `HF_TOKEN`. Default timeout 90s (`HF_STEMS_TIMEOUT`) so a sleeping or queued Space fails fast.
4. **`onnx`** — local HTDemucs ONNX on CPU when `demucs-onnx` (CLI or `demucs_onnx` module) is installed. No PyTorch required.
5. **`demucs`** — local `demucs` CLI, or `uvx demucs` when `demucs` is not on `PATH` and `uvx` is available. Guarded by an availability check and a timeout.

If every backend is unset, missing, or errors, analysis continues, exit code stays 0, and the map records `stems_meta: {"backend": "none", "skipped_reasons": {…}}`. Stdout prints one stems line naming the backend or the skip summary.

A specific `--stems-backend` tries only that backend. Failure still falls back to normal analysis.

### Modal HTTP contract

`POST $MODAL_STEMS_URL` with multipart field `audio` (the input file). Return HTTP 200 as one of:

- `application/zip` containing `drums.wav`, `bass.wav`, `vocals.wav`, `other.wav`
- JSON `{"stems": {"drums": "<base64 wav>", "bass": "…", "vocals": "…", "other": "…"}}`
- JSON `{"stems_urls": {"drums": "https://…", "bass": "…", "vocals": "…", "other": "…"}}`

Minimal deploy sketch (the user owns the Modal account and URL):

```python
import io, os, subprocess, tempfile, zipfile
import modal
from fastapi import File, UploadFile
from fastapi.responses import Response

app = modal.App("designer-stems")
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install("demucs", "torch", "torchaudio", "fastapi", "python-multipart")
)

@app.function(image=image, gpu="T4", timeout=600)
@modal.fastapi_endpoint(method="POST")
def separate(audio: UploadFile = File(...)):
    work = tempfile.mkdtemp()
    src = os.path.join(work, audio.filename or "input.wav")
    with open(src, "wb") as f:
        f.write(audio.file.read())
    subprocess.check_call(["demucs", "-n", "htdemucs", "-o", work, src])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for root, _, files in os.walk(work):
            for name in files:
                if name in {"drums.wav", "bass.wav", "vocals.wav", "other.wav"}:
                    zf.write(os.path.join(root, name), name)
    return Response(buf.getvalue(), media_type="application/zip")
```

```bash
pip install modal
modal token new
modal deploy modal_stems.py
export MODAL_STEMS_URL="https://<workspace>--designer-stems-separate.modal.run"
```

## `audio-map.json` schema

`schema_version` (currently `1`), `source` (`path`, `duration_s`, `sample_rate`, `channels`), `analysis` (`tier`, `engine`, `created_utc`, `drop_time`), `bpm` (nullable), `time_signature`, `beats`, `downbeats`, `onsets`, `energy_curve` (`hz`, `t0`, `rms` at 10 Hz; RMS is raw; also `combined` 0..1 from drums+bass RMS, onset density, and spectral flux, plus `drums_bass_rms`, `onset_density`, and `flux` on the same grid), `sections` (`start`, `end`, `label`, `energy`; labels include `intro`, `buildup`, `drop`, `peak`, `breakdown`, `outro`, and may still use `verse` / `chorus` / `bridge`), `audio_gaps` (`start_s`, `end_s`, `duration_s`) for near-silent stops from mix RMS, or from the sum of all stem RMS when stems ran, `drop_downbeats` (`t`, `kind`, `source`) for the first strong kick plus bass energy jump after a build-up, `drum_bursts` (`start_s`, `end_s`, `duration_s`, `hits`, `count`, `stem`, `release_s`) for dense drum-stem onset clusters and short fills, `gaps` (`start_s`, `end_s`, `duration_s`, optional `next_hit_s`) for sharp RMS dropouts of at least ~120 ms inside a section, `untranscribed_vocals` (`t`, `stem`) for vocal-stem onsets not covered by a lyric syllable span, `event_table` rows (`t`, `stem`, `type`, `density`) seeded with `drum-burst`, `hit` after a burst release, `gap`, `hit` after a gap, and `untranscribed-vocal`, `cue_points` (`t`, `kind`, `label`), `lyrics_meta`, `lyrics`.

When `--stems` succeeds, also: `stems_meta` (`backend`, `stems_dir`, `stems` map of absolute paths), `stems_energy` (`hz`, `t0`, plus a 10 Hz RMS list per available stem on the same grid as `energy_curve`), `energy_curve.all_stems_rms` (sum of those stem RMS curves), `stem_onsets` (seconds per stem), `stem_onset_density` (`window_s` 2.0, `hop_s` 1.0, plus a count list per stem), `drum_onsets`, `vocal_onsets`, and `bass_onsets`. When `other.wav` exists, also `other_onsets` (seconds, from the other stem: synths, strings, leads, arpeggios) and `other_centroid` (10 Hz normalized spectral centroid, 0..1, same grid as `energy_curve`). Extra stems (`fx`, `hits`, `synth`, `inst`) and melody MIDI add the same RMS / onset / density fields. Pitch contours use fast `librosa.yin` on the same 10 Hz grid: `other_pitch`, `vocal_pitch`, and `bass_pitch`, each `{hz, midi, norm}`. `midi` is a float rounded to 1 decimal, or `null` when the frame is unvoiced or below the RMS energy gate. `norm` is `0.0..1.0` across that stem's voiced MIDI range, or `0.0` when unvoiced. Bounds: other `65–2200` Hz, vocals `80–1100` Hz, bass `30–250` Hz. Also `micro_dropouts` (`start_s`, `end_s`, `duration_s`, `lead_stem`, `drums_drop_ratio`) for 0.4–4.0 s drum collapses inside active percussion while `other` or `vocals` stays up, and `register_shifts` (`t`, `direction` `up`|`down`, `delta_semitones`, `centroid_delta`, `bass_ratio`) for sustained register jumps. When `--stems` is omitted or no backend succeeds, `stems_meta.backend` is `none` when `--stems` was set, the stem curves, pitch contours, `micro_dropouts`, and `register_shifts` are omitted, and `hpss` records a weaker percussive vs harmonic split (`perc_onsets`, `harm_onsets`). Drum-burst detection then falls back to `hpss.perc_onsets`. `untranscribed_vocals` stays empty until lyrics are merged and a vocal stem exists. After `align_lyrics.py --merge-into`, the script refreshes `untranscribed_vocals` and `event_table`.

Write compact JSON. Print a concise summary only.

## Verification (mandatory)

Open the Matplotlib Agg PNGs: overview, plus 8s detail windows at start / mid / end / drop. Optional click-track WAV. Overview adds the combined energy curve, with `audio_gaps` and `gaps` shaded. When `stems_energy` is present, overview also adds a readable multi-stem RMS subplot under the waveform, beats, downbeats, and sections.

Human or agent check:

- Half-time / double-time. Do **not** clamp BPM; rhythm-game tracks can exceed 180 BPM.
- Downbeat phase.
- Drift across the track.
- Section boundaries, including build-up rise, drop or peak, and breakdown against `energy_curve.combined`.
- `audio_gaps` vs real silences. A drop downbeat is not a gap unless all-stem RMS actually stops.
- `gaps` vs short mid-section dropouts (>= ~120 ms). Confirm mix RMS, and stem-sum RMS when stems ran, actually fall. The next transient after each gap is `next_hit_s`.
- `drum_bursts` vs drum-stem fills, rolls, and short bursts. Each burst lists every hit time and `release_s`, the first downbeat or strong transient after the last hit. A steady groove is not a burst. A short fill still counts in a loud section when >= 4 drum-stem onsets land on consecutive 8th or 16th subdivisions and the hits sit clearly above the surrounding bar's onset or snare/tom-band median.
- `untranscribed_vocals` vs vocal-stem onsets that sit outside every lyric syllable span (±60 ms). TTML is the sung-line map, not the full vocal map.
- `drop_downbeats` vs the first strong kick and bass jump after a build-up. Do not accept a lyric-section boundary or a guessed bar line as the drop hit.
- When stems ran: onsets vs each stem curve, including fx / hits / synth / inst / MIDI if those files exist, pitch contours vs silence, `micro_dropouts`, `register_shifts`, and whether vocal / bass energy matches the sections.

Fix with `--overrides` (JSON: `bpm`, `beats`, `downbeats`, `sections`, `time_signature`, `drop_time`). Re-run plots after overrides.

## Musical event map (mandatory before chapters)

Automatic `sections` labels are coarse. They can mark a drum dropout as a drop. After verification, inspect every stem: `stems_energy`, `stem_onsets`, `stem_onset_density`, pitch contours, `micro_dropouts`, and `register_shifts` together with the plots. Analyze every stem file in the folder, official or separated (vocals, drums, bass, fx, hits, synth/inst, other, melody MIDI). Compute onsets, onset density, and RMS for each. Do not stop at vocals and drums. If a supplied map omits a stem file that exists, analyze the missing stems before designing. If there are no stems, use the HPSS split and note that it is weaker.

Write a verified musical event map and an event table before designing chapters. Event table columns: time, stem, type, density. Types: `vocal-line`, `vocal-chop/sample`, `untranscribed-vocal`, `instrument-trill`, `hit`, `drum-burst`, `gap`, `dropout`. Include synth trills/arps, risers, hits, sampled or chopped vocals in fx/instrument stems, stutters, and a stem going silent. Copy every `drum_bursts` hit, every `release_s`, every `gaps` start and `next_hit_s`, and every `untranscribed_vocals` time from `audio-map.json` into the table; the script seeds those rows in `event_table`. Run onset detection on the drum stem for fills, rolls, and short bursts: a dense cluster is >= 4 onsets within ~0.6 s, an onset rate well above the section median, or >= 4 consecutive 8th/16th drum-stem hits whose onset strength or snare/tom-band energy sits clearly above the surrounding bar median, even when the section is already loud. List each hit time. Burst release is `release_s`: the first downbeat or strong transient after the last hit, never a lyric-line end. Detect gaps from a sharp RMS drop of the full mix, and of the stem sum when stems ran, lasting >= ~120 ms inside a section. Detect vocal chops from vocal-stem onsets and energy, not from TTML alone: any vocal onset not covered by a TTML syllable span (±60 ms) is an `untranscribed-vocal` event. The map also covers real drops, drum dropouts / solo pockets, register plunges or leaps, synth or orchestral entries, quiet buildups, and mood or genre shifts. Use `energy_curve.combined` to confirm build-ups rise and drops or peaks sit in the top of the curve. Chapter design follows that map and table. Do not storyboard from section labels alone. Visual intensity follows the combined curve.
