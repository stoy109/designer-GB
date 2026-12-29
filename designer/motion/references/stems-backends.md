# Stem backends and heavy cloud analysis

Load only when stems or a heavy model are needed. Default kinetic analysis stays on the light local path in [audio.md](audio.md).

## Local / cached stems

`--stems` adds no extra packages. `--stems-dir` saves or reuses `drums.wav`, `bass.wav`, `vocals.wav`, `other.wav`. Valid cache skips separation. Also analyze extra files in that folder: `fx`, `hits`, `synth` / `inst`, melody MIDI.

`--stems-backend auto` tries, in order: `modal`, `mvsep`, `hf`, `onnx`, `demucs`. First success wins. If every backend skips, analysis continues with `stems_meta.backend=none`. A named backend tries only that backend.

1. **modal** — `MODAL_STEMS_URL`. Optional `MODAL_STEMS_TOKEN` as `Authorization: Bearer`.
2. **mvsep** — `MVSEP_API_TOKEN`. Default job is Demucs4 HT (`sep_type=20`).
3. **hf** — `HF_STEMS_SPACE` plus optional `HF_TOKEN`. Timeout `HF_STEMS_TIMEOUT` default 90 s.
4. **onnx** — local HTDemucs ONNX (`demucs-onnx`) on CPU.
5. **demucs** — local `demucs` or `uvx demucs`, model `htdemucs`.

Never print token values.

### Modal HTTP contract

`POST $MODAL_STEMS_URL` multipart field `audio`. HTTP 200 as zip of the four WAVs, JSON base64 stems, or JSON `stems_urls`.

The user owns the Modal account:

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

This environment has no `MODAL_STEMS_URL`, so the deployed endpoint was not called here.

## Cloud: all-in-one structure

Verified live pages on 2026-12-29. Predictions need `REPLICATE_API_TOKEN`; this run had no token, so no paid job was submitted. API without a token returns HTTP 401.

- [cwalo/all-in-one-music-structure-analysis](https://replicate.com/cwalo/all-in-one-music-structure-analysis) — ~$0.095/run, L40S, ~98 s. Version `6deeba047db17da69e9826c0285cd137cd2a81af05eb44ff496b7acd69b3a383`. Input `music_input` URL. Output file URIs with beats, downbeats, segments.
- [sakemin/all-in-one-music-structure-analyzer](https://replicate.com/sakemin/all-in-one-music-structure-analyzer) — ~$0.048/run, A100, ~43 s. Version `001b4137be6ac67bdc28cb5cffacf128b874f530258d033de23121e785cb7290`.

```bash
python3 "<skill-root>/motion/scripts/cloud_heavy.py" allin1 "https://example.com/track.wav" --out allin1-cloud.json
python3 "<skill-root>/motion/scripts/analyze_audio.py" track.wav --sections allin1-sections.json --stems --stems-dir ./stems
```

Use returned **boundaries**, snapped to downbeats. Ignore functional labels.

Hugging Face Space [taejunkim/all-in-one](https://huggingface.co/spaces/taejunkim/all-in-one) exists but was in `RUNTIME_ERROR` (`unable to schedule`) on 2026-12-29. Do not rely on it until it runs.

Local fallback: energy-curve sections plus stem entry/exit, snapped to Beat This! or librosa downbeats.

## Cloud: MelBand RoFormer vocals

[MVSEP MelBand Roformer](https://www.mvsep.com/algorithms/49) is live. Algorithm list `GET https://mvsep.com/api/app/algorithms` returns render_id **48**. Create without a token returns HTTP 401 `empty token`. Auth: env `MVSEP_API_TOKEN`. Free registered tier: limited API, 10 min files, WAV. Premium credits from $3; standard models 1 credit/minute. Plans: https://www.mvsep.com/en/plans

```bash
# token stays in the environment; do not echo it
python3 "<skill-root>/motion/scripts/cloud_heavy.py" roformer track.wav --out ./roformer-vocals
```

Returns vocals + instrumental, not a 4-stem kit. Keep demucs drums/bass/other. Use the RoFormer vocal stem only when bleed still floods `untranscribed_vocals` after the 10% gate.

Also live: Replicate [cottom/bs-roformer](https://replicate.com/cottom/bs-roformer) (~$0.020/run, L40S, ~21 s) for BS-RoFormer vocals or 4/6 stems, auth `REPLICATE_API_TOKEN`. Hugging Face Space [teamup-tech/Mel-Band-RoFormer](https://huggingface.co/spaces/teamup-tech/Mel-Band-RoFormer) was RUNNING; Gradio endpoint `/process`. Space [r3gm/Audio_separator](https://huggingface.co/spaces/r3gm/Audio_separator) was RUNNING with `/sound_separate`. [JacobLinCool/vocal-separation](https://huggingface.co/spaces/JacobLinCool/vocal-separation) was in runtime error.

Local fallback: demucs `htdemucs` vocals plus the level gate. Do not install audio-separator + CUDA torch as the default (~6 GB).

## Cloud: basic-pitch / trills

Local `basic-pitch` pulls TensorFlow (~2.1 GB) and is a poor Python 3.12 default. Hugging Face [spotify/basic-pitch](https://huggingface.co/spotify/basic-pitch) is **not deployed** on Inference Providers.

Live Replicate wrapper: [rhelsing/basic-pitch](https://replicate.com/rhelsing/basic-pitch) — input `audio_file` URL, output MIDI, ~$0.0025/run, CPU, ~25 s. Version `a7cf33cf63fca9c71f2235332af5a9fdfb7d23c459a0dc429daa203ff8e80c78`. Needs `REPLICATE_API_TOKEN`. No token in this run, so the prediction itself was not executed.

```bash
python3 "<skill-root>/motion/scripts/cloud_heavy.py" basic-pitch "https://example.com/other.wav" --out basic-pitch-cloud.json
```

Local fallback: group other-stem onsets within 30 ms, then keep runs of ≥5 onsets with IOI ≤ 0.13 s (`trills[]`).

## Licenses

Beat This!: MIT. ADTOF original: CC BY-NC-SA 4.0. ADTOF-pytorch: no license file; treat as non-commercial and fall back to band-split for commercial work. demucs: MIT. librosa: ISC.
