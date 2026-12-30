#!/usr/bin/env python3
"""Analyze beats, downbeats, and section flow into compact audio-map.json."""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timezone
from typing import Any

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)
import stems as stems_mod  # noqa: E402
import kinetic  # noqa: E402
import osu_charts  # noqa: E402

SCHEMA_VERSION = 2
ENERGY_HZ = 10
GAP_HZ = 50
GAP_MIN_DUR = 0.12
BURST_WINDOW_S = 0.6
BURST_MIN_HITS = 4
VOCAL_COVER_PAD_S = 0.06
HOP = 512
ANALYSIS_SR = 22050


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


PYTORCH_CPU_INDEX = "https://download.pytorch.org/whl/cpu"
ADTOF_GIT = "git+https://github.com/xavriley/ADTOF-pytorch.git"
LIGHT_INSTALL_TIMEOUT_S = 600


def need(module: str, pip_name: str | None = None) -> Any:
    try:
        return __import__(module)
    except ImportError:
        hint = pip_name or module
        die(
            f"optional dependency '{module}' is not installed. "
            f"Install with: pip install {hint}"
        )


def light_tool_available(name: str) -> bool:
    try:
        if name == "beat_this":
            __import__("torch")
            __import__("beat_this")
            return True
        if name == "adtof":
            __import__("adtof_pytorch")
            return True
    except Exception:
        return False
    return False


def _pip_install(args: list[str]) -> tuple[bool, str]:
    cmd = [sys.executable, "-m", "pip", "install", *args]
    print("light-tools: " + " ".join(cmd), file=sys.stderr)
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=LIGHT_INSTALL_TIMEOUT_S,
        )
    except Exception as e:  # noqa: BLE001 — install must never crash analysis
        return False, str(e)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "pip failed").strip().splitlines()
        return False, err[-1] if err else "pip failed"
    return True, ""


def ensure_light_tools(want_beat_this: bool = True, want_adtof: bool = True) -> dict[str, Any]:
    status: dict[str, Any] = {
        "install_attempted": False,
        "beat_this": False,
        "adtof": False,
        "beat_this_error": "",
        "adtof_error": "",
        "skipped": False,
    }
    if os.environ.get("DESIGNER_SKIP_LIGHT_INSTALL") == "1":
        status["skipped"] = True
        status["beat_this"] = light_tool_available("beat_this") if want_beat_this else False
        status["adtof"] = light_tool_available("adtof") if want_adtof else False
        if want_beat_this and not status["beat_this"]:
            status["beat_this_error"] = "install skipped"
        if want_adtof and not status["adtof"]:
            status["adtof_error"] = "install skipped"
        return status

    if want_beat_this:
        if light_tool_available("beat_this"):
            status["beat_this"] = True
        else:
            status["install_attempted"] = True
            ok_torch, err_torch = _pip_install(
                ["torch", "torchaudio", "--index-url", PYTORCH_CPU_INDEX]
            )
            ok_bt, err_bt = _pip_install(["beat-this"])
            if not ok_torch and not err_bt:
                err_bt = err_torch
            if ok_bt and light_tool_available("beat_this"):
                status["beat_this"] = True
            else:
                status["beat_this_error"] = err_bt or err_torch or "Beat This! import failed after install"
                print(f"light-tools: Beat This! fallback ({status['beat_this_error']})", file=sys.stderr)

    if want_adtof:
        if light_tool_available("adtof"):
            status["adtof"] = True
        else:
            status["install_attempted"] = True
            if not light_tool_available("beat_this"):
                _pip_install(["torch", "torchaudio", "--index-url", PYTORCH_CPU_INDEX])
            ok_ad, err_ad = _pip_install([ADTOF_GIT])
            if ok_ad and light_tool_available("adtof"):
                status["adtof"] = True
            else:
                status["adtof_error"] = err_ad or "ADTOF import failed after install"
                print(f"light-tools: ADTOF fallback ({status['adtof_error']})", file=sys.stderr)
    return status


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Default Beat This! beats with install-then-librosa fallback; --tier 1 forces librosa."
    )
    p.add_argument("audio", help="input audio file")
    p.add_argument("--out", default="audio-map.json", help="output audio-map.json path")
    p.add_argument(
        "--tier",
        type=int,
        choices=(0, 1, 2),
        default=0,
        help="0=attempt Beat This! install then librosa fallback (default), 1=librosa, 2=require Beat This!",
    )
    p.add_argument("--checkpoint", default="final0", help="beat-this checkpoint (final0 or small0)")
    p.add_argument("--plots", default="", help="directory for overview/detail PNGs")
    p.add_argument("--click", default="", help="optional click-track WAV path")
    p.add_argument("--overrides", default="", help="JSON overrides for bpm/beats/downbeats/sections")
    p.add_argument("--sections", default="", help="optional JSON list of labeled sections to import")
    p.add_argument("--time-signature", default="4/4", help="meter used for downbeat heuristic")
    p.add_argument("--sr", type=int, default=ANALYSIS_SR, help="analysis sample rate")
    p.add_argument("--stems", action="store_true", help="optional 4-stem separation (drums/bass/vocals/other)")
    p.add_argument(
        "--stems-backend",
        default="auto",
        choices=("auto", "modal", "mvsep", "hf", "onnx", "demucs"),
        help="stem backend; auto tries modal, mvsep, hf, onnx, demucs",
    )
    p.add_argument("--stems-dir", default="", help="directory to save or reuse stem WAVs")
    p.add_argument("--title", default="", help="song title for optional osu! chart lookup")
    p.add_argument("--artist", default="", help="artist name for optional osu! chart lookup")
    p.add_argument("--title-unicode", default="", help="original-script title for chart lookup")
    p.add_argument("--artist-unicode", default="", help="original-script artist for chart lookup")
    p.add_argument("--osz", default="", help="local .osz chart archive; skip chart search")
    p.add_argument("--osu-cache", default="", help="directory for downloaded .osz timing files")
    p.add_argument("--skip-osu", action="store_true", help="skip osu! chart lookup")
    return p.parse_args()


def ffmpeg_decode(src: str, dst: str, sr: int) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        die("ffmpeg is required to decode audio to canonical WAV")
    cmd = [
        ffmpeg, "-y", "-i", src,
        "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16",
        dst,
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        err = (proc.stderr or "").strip().splitlines()
        tail = err[-1] if err else "unknown ffmpeg error"
        die(f"ffmpeg decode failed: {tail}")


def load_wav_mono(path: str) -> tuple[Any, int]:
    np = need("numpy")
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(n)
    if sw != 2:
        die("canonical WAV must be 16-bit PCM")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, sr


def round_list(xs: list[float], nd: int = 3) -> list[float]:
    return [round(float(x), nd) for x in xs]


def median(xs: list[float]) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    m = len(s) // 2
    if len(s) % 2:
        return s[m]
    return 0.5 * (s[m - 1] + s[m])


def bpm_from_beats(beats: list[float]) -> float | None:
    if len(beats) < 2:
        return None
    ibi = [b - a for a, b in zip(beats, beats[1:]) if b > a]
    med = median(ibi)
    if not med or med <= 0:
        return None
    return round(60.0 / med, 2)


def meter_beats(sig: str) -> int:
    try:
        num = int(str(sig).split("/")[0])
        return max(1, num)
    except (TypeError, ValueError):
        return 4


def nearest_index(times: list[float], t: float) -> int:
    best_i, best_d = 0, float("inf")
    for i, x in enumerate(times):
        d = abs(x - t)
        if d < best_d:
            best_i, best_d = i, d
    return best_i


def heuristic_downbeats(
    beats: list[float],
    onset_times: list[float],
    onset_env: list[float],
    meter: int,
) -> list[float]:
    if not beats:
        return []
    scores = [0.0] * meter
    for i, bt in enumerate(beats):
        idx = nearest_index(onset_times, bt) if onset_times else 0
        strength = onset_env[idx] if onset_env and idx < len(onset_env) else 1.0
        scores[i % meter] += strength
    phase = max(range(meter), key=lambda p: scores[p])
    return [beats[i] for i in range(phase, len(beats), meter)]


def foote_novelty(features: Any, kernel: int) -> Any:
    np = need("numpy")
    n = features.shape[0]
    if n < 4:
        return np.zeros(n)
    # cosine self-similarity
    norms = np.linalg.norm(features, axis=1, keepdims=True) + 1e-9
    unit = features / norms
    ssm = unit @ unit.T
    k = max(2, min(kernel, n // 2))
    checker = np.ones((2 * k, 2 * k))
    checker[:k, k:] = -1
    checker[k:, :k] = -1
    # gaussian taper
    ax = np.linspace(-1, 1, 2 * k)
    g = np.exp(-0.5 * (ax[:, None] ** 2 + ax[None, :] ** 2) / 0.4)
    checker *= g
    novelty = np.zeros(n)
    for i in range(k, n - k):
        patch = ssm[i - k : i + k, i - k : i + k]
        if patch.shape == checker.shape:
            novelty[i] = float(np.sum(patch * checker))
    novelty = np.maximum(novelty, 0)
    if novelty.max() > 0:
        novelty /= novelty.max()
    return novelty


def peak_pick(novelty: Any, min_sep: int, thresh: float = 0.28) -> list[int]:
    peaks: list[int] = []
    n = len(novelty)
    for i in range(1, n - 1):
        if novelty[i] >= thresh and novelty[i] >= novelty[i - 1] and novelty[i] >= novelty[i + 1]:
            if not peaks or i - peaks[-1] >= min_sep:
                peaks.append(i)
            elif novelty[i] > novelty[peaks[-1]]:
                peaks[-1] = i
    return peaks


def label_sections(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not sections:
        return sections
    energies = [float(s.get("energy") or 0) for s in sections]
    max_e = max(energies) if energies else 0
    n = len(sections)
    peak_labels = {"drop", "peak", "chorus"}
    for i, sec in enumerate(sections):
        if sec.get("label"):
            continue
        e = energies[i]
        prev = energies[i - 1] if i else e
        nxt = energies[i + 1] if i + 1 < n else e
        rising = e > prev * 1.06 or (i and e - prev >= 0.06)
        if i == 0:
            sec["label"] = "intro"
        elif i == n - 1:
            sec["label"] = "outro"
        elif max_e > 0 and e >= 0.75 * max_e:
            jumped = e > prev * 1.12 or (i and sections[i - 1].get("label") == "buildup")
            sec["label"] = "drop" if jumped else "peak"
        elif rising and i + 1 < n and nxt >= max(e, 0.70 * max_e):
            sec["label"] = "buildup"
        elif max_e > 0 and e <= 0.50 * max_e and i and sections[i - 1].get("label") in peak_labels:
            sec["label"] = "breakdown"
        elif max_e > 0 and e <= 0.45 * max_e:
            sec["label"] = "bridge"
        else:
            sec["label"] = "verse"
    return kinetic.annotate_section_energy_levels(sections)


def pad_curve(vals: list[float], n: int) -> list[float]:
    out = [float(x) for x in vals]
    if n <= 0:
        return []
    if not out:
        return [0.0] * n
    if len(out) < n:
        out.extend([out[-1]] * (n - len(out)))
    return out[:n]


def norm01(xs: list[float]) -> list[float]:
    if not xs:
        return []
    lo = min(xs)
    hi = max(xs)
    span = hi - lo
    if span < 1e-12:
        return [0.0] * len(xs)
    return [round((x - lo) / span, 4) for x in xs]


def resample_curve(xs: list[float], n: int) -> list[float]:
    if n <= 0:
        return []
    if not xs:
        return [0.0] * n
    if len(xs) == n:
        return [float(x) for x in xs]
    if len(xs) == 1:
        return [float(xs[0])] * n
    out: list[float] = []
    last = len(xs) - 1
    for i in range(n):
        src = i * last / max(n - 1, 1)
        j = int(src)
        frac = src - j
        a = float(xs[j])
        b = float(xs[min(j + 1, last)])
        out.append(a * (1.0 - frac) + b * frac)
    return out


def onset_density_hz(onsets: list[float], n: int, hz: float = ENERGY_HZ, window_s: float = 1.0) -> list[float]:
    counts: list[float] = []
    for i in range(n):
        t = i / float(hz)
        counts.append(float(sum(1 for onset in onsets if t - window_s <= float(onset) < t + 1e-9)))
    return counts


def section_curve_mean(curve: list[float], hz: float, t0: float, start: float, end: float) -> float:
    if not curve or hz <= 0:
        return 0.0
    i0 = max(0, int((start - t0) * hz))
    i1 = max(i0 + 1, int(math.ceil((end - t0) * hz)))
    sl = curve[i0:min(len(curve), i1)]
    return mean(sl) if sl else 0.0


def rms_series(y: Any, sr: int, hz: float) -> list[float]:
    librosa = need("librosa")
    hop = max(1, int(round(sr / float(hz))))
    rms = librosa.feature.rms(y=y, hop_length=hop, frame_length=max(2, hop * 2))[0]
    return [float(x) for x in rms.tolist()]


def load_mono_at_sr(path: str, sr: int) -> Any:
    with tempfile.TemporaryDirectory(prefix="motion-event-") as tmp:
        wav_path = os.path.join(tmp, "stem.wav")
        ffmpeg_decode(path, wav_path, sr)
        y, _file_sr = load_wav_mono(wav_path)
    return y


def section_for_time(sections: list[dict[str, Any]], t: float) -> dict[str, Any] | None:
    for sec in sections or []:
        start = float(sec.get("start") or 0.0)
        end = float(sec.get("end") or start)
        if start - 1e-6 <= t <= end + 1e-6:
            return sec
    return None


def onset_rate(onsets: list[float], start: float, end: float) -> float:
    dur = max(end - start, 1e-6)
    return sum(1 for t in onsets if start <= float(t) < end) / dur


def detect_drum_bursts(
    onsets: list[float],
    sections: list[dict[str, Any]] | None = None,
    window_s: float = BURST_WINDOW_S,
    min_hits: int = BURST_MIN_HITS,
) -> list[dict[str, Any]]:
    times = sorted(float(t) for t in onsets)
    if len(times) < min_hits:
        return []
    bursts: list[dict[str, Any]] = []
    i = 0
    n = len(times)
    while i < n:
        t0 = times[i]
        window = [t for t in times[i:] if t <= t0 + window_s]
        if len(window) < min_hits:
            i += 1
            continue
        iois = [b - a for a, b in zip(window, window[1:]) if b > a]
        med_ioi = median(iois) or 1.0
        sec = section_for_time(sections or [], t0)
        if sec:
            sec_rate = onset_rate(times, float(sec["start"]), float(sec["end"]))
        else:
            sec_rate = onset_rate(times, times[0], times[-1] + 1e-3)
        local_rate = len(window) / float(window_s)
        tight = med_ioi <= 0.12
        above = sec_rate > 0.0 and local_rate >= 1.75 * sec_rate
        if not (tight or above):
            i += 1
            continue
        hits = list(window)
        last = hits[-1]
        k = i + len(window)
        while k < n and times[k] - last <= 0.15:
            hits.append(times[k])
            last = times[k]
            k += 1
        hits = sorted({round(t, 3) for t in hits})
        if len(hits) >= min_hits:
            start_s = hits[0]
            end_s = hits[-1]
            if bursts and start_s <= float(bursts[-1]["end_s"]) + 0.08:
                prev = bursts[-1]
                merged = sorted({float(t) for t in (prev.get("hits") or [])} | set(hits))
                prev["hits"] = [round(t, 3) for t in merged]
                prev["count"] = len(merged)
                prev["end_s"] = round(merged[-1], 3)
                prev["duration_s"] = round(float(prev["end_s"]) - float(prev["start_s"]), 3)
            else:
                bursts.append(
                    {
                        "start_s": round(start_s, 3),
                        "end_s": round(end_s, 3),
                        "duration_s": round(end_s - start_s, 3),
                        "hits": hits,
                        "count": len(hits),
                        "stem": "drums",
                    }
                )
        i = max(i + 1, k if k > i else i + 1)
    return bursts


def midpoint_in_section(sections: list[dict[str, Any]], start: float, end: float) -> bool:
    if not sections:
        return True
    mid = 0.5 * (start + end)
    return section_for_time(sections, mid) is not None


def first_onset_after(times: list[float], t: float, slack: float = 0.02) -> float | None:
    later = [float(x) for x in times if float(x) >= t - slack]
    return round(min(later), 3) if later else None


def detect_sharp_gaps(
    rms: list[float],
    hz: float,
    t0: float = 0.0,
    sections: list[dict[str, Any]] | None = None,
    min_dur: float = GAP_MIN_DUR,
    next_candidates: list[float] | None = None,
) -> list[dict[str, Any]]:
    if not rms or hz <= 0:
        return []
    peak = max(rms) if rms else 0.0
    if peak <= 0.008:
        return []
    look = max(1, int(round(0.20 * hz)))
    quiet_gate = max(0.012, 0.10 * peak)
    gaps: list[dict[str, Any]] = []
    i = 0
    n = len(rms)
    while i < n:
        prev = rms[max(0, i - look) : i]
        prev_med = median(prev) if prev else 0.0
        playing = (prev_med or 0.0) >= max(0.02, 0.18 * peak)
        dropped = playing and rms[i] <= 0.35 * float(prev_med or 0.0) and rms[i] <= quiet_gate
        if not dropped:
            i += 1
            continue
        j = i
        hold_gate = max(quiet_gate, 0.35 * float(prev_med or 0.0))
        while j < n and rms[j] <= hold_gate:
            j += 1
        dur = (j - i) / hz
        start = t0 + i / hz
        end = t0 + j / hz
        if dur >= min_dur and midpoint_in_section(sections or [], start, end):
            item: dict[str, Any] = {
                "start_s": round(start, 3),
                "end_s": round(end, 3),
                "duration_s": round(dur, 3),
            }
            nxt = first_onset_after(next_candidates or [], end)
            if nxt is not None:
                item["next_hit_s"] = nxt
            gaps.append(item)
        i = max(i + 1, j)
    return gaps


def overlap_gap(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return float(a["start_s"]) < float(b["end_s"]) and float(b["start_s"]) < float(a["end_s"])


def intersect_gaps(
    mix_gaps: list[dict[str, Any]],
    stem_gaps: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not stem_gaps:
        return mix_gaps
    kept: list[dict[str, Any]] = []
    for gap in mix_gaps:
        match = next((other for other in stem_gaps if overlap_gap(gap, other)), None)
        if match is None:
            continue
        start = max(float(gap["start_s"]), float(match["start_s"]))
        end = min(float(gap["end_s"]), float(match["end_s"]))
        if end - start < GAP_MIN_DUR:
            start = float(gap["start_s"])
            end = float(gap["end_s"])
        item = {
            "start_s": round(start, 3),
            "end_s": round(end, 3),
            "duration_s": round(end - start, 3),
        }
        if gap.get("next_hit_s") is not None:
            item["next_hit_s"] = gap["next_hit_s"]
        kept.append(item)
    return kept


def lyric_cover_spans(lyrics: list[dict[str, Any]], pad: float = VOCAL_COVER_PAD_S) -> list[tuple[float, float]]:
    spans: list[tuple[float, float]] = []
    for line in lyrics or []:
        words = line.get("words") or []
        timed_words = [w for w in words if isinstance(w, dict) and w.get("start") is not None]
        if timed_words:
            for word in timed_words:
                start = float(word["start"]) - pad
                end = float(word.get("end") if word.get("end") is not None else word["start"]) + pad
                spans.append((start, end))
            continue
        if line.get("start") is None:
            continue
        start = float(line["start"]) - pad
        end = float(line.get("end") if line.get("end") is not None else line["start"]) + pad
        spans.append((start, end))
    return spans


def onset_covered(t: float, spans: list[tuple[float, float]]) -> bool:
    return any(start <= t <= end for start, end in spans)


def detect_untranscribed_vocals(
    vocal_onsets: list[float],
    lyrics: list[dict[str, Any]],
    pad: float = VOCAL_COVER_PAD_S,
    rms: list[float] | None = None,
    hz: float = ENERGY_HZ,
) -> list[dict[str, Any]]:
    if not lyrics:
        return []
    gated = kinetic.gate_vocal_onsets(vocal_onsets, list(rms or []), hz) if rms else [
        {"t": round(float(t), 3), "stem": "vocals"} for t in vocal_onsets
    ]
    spans = lyric_cover_spans(lyrics, pad=pad)
    events: list[dict[str, Any]] = []
    for item in gated:
        tt = float(item["t"])
        if onset_covered(tt, spans):
            continue
        events.append(item)
    return events


def build_event_table(amap: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for burst in amap.get("drum_bursts") or []:
        hits = [float(t) for t in (burst.get("hits") or [])]
        density = int(burst.get("count") or len(hits))
        for hit in hits:
            rows.append(
                {
                    "t": round(hit, 3),
                    "stem": str(burst.get("stem") or "drums"),
                    "type": "drum-burst",
                    "density": density,
                    "burst_start_s": burst.get("start_s"),
                    "burst_end_s": burst.get("end_s"),
                }
            )
    for gap in amap.get("gaps") or []:
        rows.append(
            {
                "t": round(float(gap["start_s"]), 3),
                "stem": "mix",
                "type": "gap",
                "density": 0,
                "end_s": gap.get("end_s"),
                "duration_s": gap.get("duration_s"),
                "next_hit_s": gap.get("next_hit_s"),
            }
        )
        if gap.get("next_hit_s") is not None:
            rows.append(
                {
                    "t": round(float(gap["next_hit_s"]), 3),
                    "stem": "mix",
                    "type": "hit",
                    "density": 1,
                    "after_gap": True,
                }
            )
    for item in amap.get("untranscribed_vocals") or []:
        rows.append(
            {
                "t": round(float(item["t"] if isinstance(item, dict) else item), 3),
                "stem": "vocals",
                "type": "untranscribed-vocal",
                "density": 1,
            }
        )
    rows.sort(key=lambda row: (float(row["t"]), str(row["type"])))
    return rows


def stem_rms_sum(amap: dict[str, Any], sr: int, hz: float) -> list[float]:
    meta = amap.get("stems_meta") if isinstance(amap.get("stems_meta"), dict) else {}
    paths = meta.get("stems") if isinstance(meta.get("stems"), dict) else {}
    curves: list[list[float]] = []
    for name, path in paths.items():
        if name == "melody" or not path or not os.path.isfile(str(path)):
            continue
        try:
            y = load_mono_at_sr(str(path), sr)
        except SystemExit:
            continue
        curves.append(rms_series(y, sr, hz))
    if not curves:
        return []
    n = max(len(curve) for curve in curves)
    padded = [pad_curve(curve, n) for curve in curves]
    return [sum(curve[i] for curve in padded) for i in range(n)]


def drum_onset_source(amap: dict[str, Any]) -> list[float]:
    drums = [float(t) for t in (amap.get("drum_onsets") or [])]
    if drums:
        return drums
    hpss = amap.get("hpss") if isinstance(amap.get("hpss"), dict) else None
    perc = [float(t) for t in ((hpss or {}).get("perc_onsets") or [])]
    if perc:
        return perc
    return [float(t) for t in (amap.get("onsets") or [])]


def refresh_kinetic_events(amap: dict[str, Any]) -> None:
    lyrics = amap.get("lyrics") if isinstance(amap.get("lyrics"), list) else []
    vocals = [float(t) for t in (amap.get("vocal_onsets") or [])]
    energy = amap.get("stems_energy") if isinstance(amap.get("stems_energy"), dict) else {}
    rms = [float(x) for x in (energy.get("vocals") or [])]
    hz = float(energy.get("hz") or ENERGY_HZ)
    amap["untranscribed_vocals"] = detect_untranscribed_vocals(vocals, lyrics, rms=rms or None, hz=hz) if lyrics else []
    amap["events"] = kinetic.build_events(amap)
    osu_charts.merge_osu_events(amap)
    amap["event_table"] = build_event_table(amap)


def write_mono_wav(path: str, y: Any, sr: int) -> None:
    np = need("numpy")
    pcm = np.clip(np.asarray(y, dtype=np.float32), -1, 1)
    pcm_i16 = (pcm * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16.tobytes())


def classify_drums(amap: dict[str, Any], y: Any, sr: int) -> None:
    meta = amap.get("stems_meta") if isinstance(amap.get("stems_meta"), dict) else {}
    paths = meta.get("stems") if isinstance(meta.get("stems"), dict) else {}
    drum_path = paths.get("drums") if paths else None
    source = "band-split"
    hits: list[dict[str, Any]] | None = None
    wav_for_adtof = drum_path if drum_path and os.path.isfile(str(drum_path)) else None
    analysis = amap.setdefault("analysis", {})
    tmp_mix = None
    try:
        if not wav_for_adtof:
            tmp_mix = tempfile.NamedTemporaryFile(prefix="adtof-mix-", suffix=".wav", delete=False)
            tmp_mix.close()
            write_mono_wav(tmp_mix.name, y, sr)
            wav_for_adtof = tmp_mix.name
        hits = kinetic.transcribe_adtof(str(wav_for_adtof))
        if hits:
            source = "adtof"
            analysis["adtof_license"] = "non-commercial"
            analysis["adtof_error"] = ""
        elif not analysis.get("adtof_error"):
            analysis["adtof_error"] = "ADTOF run failed"
    finally:
        if tmp_mix is not None:
            try:
                os.unlink(tmp_mix.name)
            except OSError:
                pass
    if not hits:
        onsets = drum_onset_source(amap)
        audio = y
        drum_file = paths.get("drums") if paths else None
        if drum_file and os.path.isfile(str(drum_file)):
            try:
                audio = load_mono_at_sr(str(drum_file), sr)
            except SystemExit:
                audio = y
        hits = kinetic.classify_band_onsets(audio, sr, onsets)
        source = "band-split"
        analysis["drum_class_fallback"] = True
        if not analysis.get("adtof_error"):
            analysis["adtof_error"] = "ADTOF unavailable; used band-split"
    amap["drum_hits"] = hits
    analysis["drum_hits_source"] = source
    analysis["adtof_license"] = "non-commercial"


def attach_kinetic_events(amap: dict[str, Any], y: Any, sr: int) -> None:
    sections = list(amap.get("sections") or [])
    drum_onsets = drum_onset_source(amap)
    classify_drums(amap, y, sr)
    fills = kinetic.detect_fills(
        list(amap.get("drum_hits") or []),
        [float(t) for t in (amap.get("beats") or [])],
        [float(t) for t in (amap.get("downbeats") or [])],
        sections,
    )
    amap["fills"] = fills
    amap["drum_bursts"] = fills
    duration = float((amap.get("source") or {}).get("duration_s") or 0.0)
    cover = kinetic.fill_coverage_report(fills, duration)
    analysis = amap.setdefault("analysis", {})
    analysis["fill_cover_s"] = cover["fill_cover_s"]
    analysis["fill_cover_frac"] = cover["fill_cover_frac"]
    analysis["fill_cover_warn"] = cover["fill_cover_warn"]
    if cover["fill_cover_warn"]:
        analysis["fill_cover_warning"] = (
            "fills cover more than 30% of the song; re-check groove vs fill labels before rendering"
        )
    mix_rms = rms_series(y, sr, GAP_HZ)
    next_candidates = [float(t) for t in (amap.get("onsets") or [])]
    next_candidates.extend(drum_onsets)
    next_candidates.extend(float(t) for t in (amap.get("vocal_onsets") or []))
    mix_gaps = detect_sharp_gaps(
        mix_rms,
        GAP_HZ,
        t0=0.0,
        sections=sections,
        next_candidates=next_candidates,
    )
    stem_sum = stem_rms_sum(amap, sr, GAP_HZ)
    if stem_sum:
        stem_gaps = detect_sharp_gaps(
            stem_sum,
            GAP_HZ,
            t0=0.0,
            sections=sections,
            next_candidates=next_candidates,
        )
        amap["gaps"] = intersect_gaps(mix_gaps, stem_gaps)
    else:
        amap["gaps"] = mix_gaps
    amap["gaps"] = kinetic.tag_gap_fill_sequence(
        list(amap.get("gaps") or []),
        list(amap.get("fills") or []),
        [float(t) for t in (amap.get("beats") or [])],
    )
    other_onsets = [float(t) for t in (amap.get("other_onsets") or [])]
    amap["trills"] = kinetic.detect_trills(other_onsets) if other_onsets else []
    refresh_kinetic_events(amap)


def detect_audio_gaps(
    rms: list[float],
    hz: float = ENERGY_HZ,
    t0: float = 0.0,
    min_dur: float = 0.15,
) -> list[dict[str, Any]]:
    if not rms or hz <= 0:
        return []
    peak = max(rms) if rms else 0.0
    gate = max(0.008, 0.06 * peak)
    gaps: list[dict[str, Any]] = []
    i = 0
    n = len(rms)
    while i < n:
        if rms[i] > gate:
            i += 1
            continue
        j = i
        while j < n and rms[j] <= gate:
            j += 1
        dur = (j - i) / hz
        if dur >= min_dur:
            gaps.append(
                {
                    "start_s": round(t0 + i / hz, 3),
                    "end_s": round(t0 + j / hz, 3),
                    "duration_s": round(dur, 3),
                }
            )
        i = max(i + 1, j)
    return gaps


def all_stems_rms(energy: dict[str, Any], n: int) -> list[float]:
    names = [name for name in energy.keys() if name not in {"hz", "t0"}]
    curves = [pad_curve([float(x) for x in (energy.get(name) or [])], n) for name in names]
    if not curves:
        return [0.0] * n
    return [round(sum(curve[i] for curve in curves), 4) for i in range(n)]


def drums_bass_rms_curve(amap: dict[str, Any], n: int, fallback: list[float]) -> list[float]:
    stems = amap.get("stems_energy") if isinstance(amap.get("stems_energy"), dict) else None
    if stems and (stems.get("drums") or stems.get("bass")):
        drums = pad_curve([float(x) for x in (stems.get("drums") or [])], n)
        bass = pad_curve([float(x) for x in (stems.get("bass") or [])], n)
        return [round(math.sqrt(drums[i] * drums[i] + bass[i] * bass[i]), 4) for i in range(n)]
    hpss = amap.get("hpss") if isinstance(amap.get("hpss"), dict) else None
    perc = hpss.get("perc_rms") if hpss else None
    if isinstance(perc, list) and perc:
        return pad_curve([float(x) for x in perc], n)
    return pad_curve(fallback, n)


def flux_curve_for_audio(y: Any, sr: int, n: int) -> list[float]:
    librosa = need("librosa")
    hop_e = max(1, int(round(sr / ENERGY_HZ)))
    flux = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_e)
    return [round(float(x), 4) for x in pad_curve(flux.tolist(), n)]


def perc_rms_curve(y: Any, sr: int, n: int) -> list[float]:
    librosa = need("librosa")
    _harm, y_perc = librosa.effects.hpss(y)
    hop_e = max(1, int(round(sr / ENERGY_HZ)))
    rms_e = librosa.feature.rms(y=y_perc, hop_length=hop_e, frame_length=hop_e * 2)[0]
    return [round(float(x), 4) for x in pad_curve(rms_e.tolist(), n)]


def first_drop_time(sections: list[dict[str, Any]]) -> float | None:
    for label in ("drop", "peak", "chorus"):
        for sec in sections:
            if sec.get("label") == label:
                return float(sec["start"])
    return None


def window_mean_curve(curve: list[float], hz: float, t0: float, start: float, end: float) -> float:
    return section_curve_mean(curve, hz, t0, start, end)


def nearest_time(times: list[float], t: float, max_dt: float) -> float | None:
    best = None
    best_d = max_dt
    for x in times:
        d = abs(float(x) - t)
        if d <= best_d:
            best = float(x)
            best_d = d
    return best


def detect_drop_downbeats(amap: dict[str, Any]) -> list[dict[str, Any]]:
    curve = amap.get("energy_curve") if isinstance(amap.get("energy_curve"), dict) else {}
    hz = float(curve.get("hz") or ENERGY_HZ)
    t0 = float(curve.get("t0") or 0.0)
    drums_bass = [float(x) for x in (curve.get("drums_bass_rms") or curve.get("rms") or [])]
    combined = [float(x) for x in (curve.get("combined") or [])]
    if not drums_bass or hz <= 0:
        return []
    stems = amap.get("stems_energy") if isinstance(amap.get("stems_energy"), dict) else None
    bass = [float(x) for x in ((stems or {}).get("bass") or [])]
    drum_onsets = [float(t) for t in (amap.get("drum_onsets") or [])]
    if not drum_onsets:
        hpss = amap.get("hpss") if isinstance(amap.get("hpss"), dict) else None
        drum_onsets = [float(t) for t in ((hpss or {}).get("perc_onsets") or amap.get("onsets") or [])]
    bass_onsets = [float(t) for t in (amap.get("bass_onsets") or [])]
    peak = max(drums_bass) if drums_bass else 0.0
    if peak <= 0.01:
        return []
    sections = list(amap.get("sections") or [])
    windows: list[tuple[float, float]] = []
    for i, sec in enumerate(sections):
        label = str(sec.get("label") or "")
        prev = str(sections[i - 1].get("label") or "") if i else ""
        if label in {"drop", "peak", "chorus"} or prev == "buildup":
            start = float(sec["start"]) - (1.0 if prev == "buildup" else 0.35)
            end = min(float(sec["end"]), float(sec["start"]) + 2.5)
            windows.append((max(0.0, start), end))
    if not windows:
        duration = float((amap.get("source") or {}).get("duration_s") or (len(drums_bass) / hz))
        windows.append((0.0, duration))
    hits: list[dict[str, Any]] = []
    for start, end in windows:
        candidates = [t for t in drum_onsets if start <= t <= end]
        chosen = None
        for t in candidates:
            before = window_mean_curve(drums_bass, hz, t0, t - 0.8, t - 0.05)
            after = window_mean_curve(drums_bass, hz, t0, t, t + 0.35)
            kick_ok = after >= max(0.04, 0.45 * peak) and after >= before * 1.22
            bass_jump = True
            if bass:
                bass_before = window_mean_curve(bass, hz, t0, t - 0.8, t - 0.05)
                bass_after = window_mean_curve(bass, hz, t0, t, t + 0.35)
                bass_jump = bass_after >= max(bass_before * 1.18, bass_before + 0.02)
            rise_ok = True
            if combined:
                rise_ok = window_mean_curve(combined, hz, t0, t - 2.0, t - 0.1) <= (
                    window_mean_curve(combined, hz, t0, t, t + 0.6) + 0.02
                )
            bass_near = (not bass_onsets) or nearest_time(bass_onsets, t, 0.12) is not None
            if kick_ok and bass_jump and rise_ok and bass_near:
                chosen = t
                break
        if chosen is None:
            continue
        if any(abs(chosen - float(item["t"])) < 1.0 for item in hits):
            continue
        hits.append(
            {
                "t": round(chosen, 3),
                "kind": "drop_downbeat",
                "source": "stems" if stems else "mix",
            }
        )
    return hits


def finalize_energy(
    amap: dict[str, Any],
    y: Any,
    sr: int,
    lock_sections: bool = False,
) -> None:
    curve = amap.setdefault("energy_curve", {"hz": ENERGY_HZ, "t0": 0.0, "rms": []})
    rms = [float(x) for x in (curve.get("rms") or [])]
    n = len(rms)
    hz = float(curve.get("hz") or ENERGY_HZ)
    t0 = float(curve.get("t0") or 0.0)
    if n <= 0:
        amap["audio_gaps"] = []
        amap["drum_bursts"] = []
        amap["fills"] = []
        amap["gaps"] = []
        amap["untranscribed_vocals"] = []
        amap["event_table"] = []
        amap["events"] = []
        return
    hpss = amap.get("hpss") if isinstance(amap.get("hpss"), dict) else None
    if hpss is not None and not hpss.get("perc_rms"):
        hpss["perc_rms"] = perc_rms_curve(y, sr, n)
    drums_bass = drums_bass_rms_curve(amap, n, rms)
    flux = flux_curve_for_audio(y, sr, n)
    onsets: list[float] = []
    stems_onsets = amap.get("stem_onsets") if isinstance(amap.get("stem_onsets"), dict) else None
    if stems_onsets:
        for name in ("drums", "bass"):
            onsets.extend(float(t) for t in (stems_onsets.get(name) or []))
    if not onsets:
        onsets = [float(t) for t in (amap.get("onsets") or [])]
        if hpss:
            onsets.extend(float(t) for t in (hpss.get("perc_onsets") or []))
    density = onset_density_hz(onsets, n, hz=hz)
    combined = [
        round(0.50 * a + 0.25 * b + 0.25 * c, 4)
        for a, b, c in zip(norm01(drums_bass), norm01(density), norm01(flux))
    ]
    curve["drums_bass_rms"] = [round(float(x), 4) for x in drums_bass]
    curve["onset_density"] = [round(float(x), 4) for x in density]
    curve["flux"] = flux
    curve["combined"] = combined
    stems = amap.get("stems_energy") if isinstance(amap.get("stems_energy"), dict) else None
    if stems:
        gap_rms = all_stems_rms(stems, n)
        curve["all_stems_rms"] = gap_rms
    else:
        gap_rms = rms
    amap["audio_gaps"] = detect_audio_gaps(gap_rms, hz=hz, t0=t0)
    sections = list(amap.get("sections") or [])
    if sections and not lock_sections:
        for sec in sections:
            sec["energy"] = round(
                section_curve_mean(combined, hz, t0, float(sec["start"]), float(sec["end"])),
                4,
            )
            sec["label"] = ""
        amap["sections"] = label_sections(sections)
    drop_hits = detect_drop_downbeats(amap)
    amap["drop_downbeats"] = drop_hits
    drop_time = float(drop_hits[0]["t"]) if drop_hits else first_drop_time(amap.get("sections") or [])
    amap.setdefault("analysis", {})["drop_time"] = drop_time
    duration = float((amap.get("source") or {}).get("duration_s") or 0.0)
    if sections and not lock_sections:
        energy_bounds = [float(sec["start"]) for sec in sections[1:]]
        extra = kinetic.stem_state_bounds(
            amap.get("stems_energy") if isinstance(amap.get("stems_energy"), dict) else None,
            [float(t) for t in (amap.get("downbeats") or [])],
            duration,
        )
        imported = []
        if amap.get("analysis", {}).get("imported_section_bounds"):
            imported = [float(x) for x in amap["analysis"]["imported_section_bounds"]]
        bounds = kinetic.union_section_bounds(
            duration,
            [float(t) for t in (amap.get("downbeats") or [])],
            energy_bounds,
            extra + imported,
        )
        rebuilt = []
        for a, b in zip(bounds, bounds[1:]):
            rebuilt.append(
                {
                    "start": round(a, 3),
                    "end": round(b, 3),
                    "label": "",
                    "energy": round(section_curve_mean(combined, hz, t0, a, b), 4),
                    "source": "union",
                }
            )
        amap["sections"] = label_sections(rebuilt)
        sections = list(amap.get("sections") or [])
    amap["buildups"] = kinetic.detect_buildups(
        combined,
        hz,
        [float(t) for t in (amap.get("downbeats") or [])],
        drop_hits,
    )
    amap["drops"] = [
        {
            "t": float(item["t"] if isinstance(item, dict) else item),
            "build_start": (amap["buildups"][0]["start"] if amap.get("buildups") else None),
        }
        for item in drop_hits
    ]
    attach_kinetic_events(amap, y, sr)


def apply_overrides(amap: dict[str, Any], path: str) -> None:
    with open(path, encoding="utf-8") as f:
        ov = json.load(f)
    for key in ("bpm", "time_signature", "beats", "downbeats", "onsets", "sections", "cue_points"):
        if key in ov:
            amap[key] = ov[key]
    if "drop_time" in ov:
        amap.setdefault("analysis", {})["drop_time"] = ov["drop_time"]
    amap.setdefault("analysis", {})["overrides"] = os.path.basename(path)


def import_sections(amap: dict[str, Any], path: str) -> None:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    sections = data["sections"] if isinstance(data, dict) and "sections" in data else data
    if not isinstance(sections, list):
        die("--sections must be a JSON list or an object with a sections list")
    amap["sections"] = sections


def rebuild_cues(amap: dict[str, Any]) -> None:
    cues = []
    for sec in amap.get("sections") or []:
        cues.append({"t": round(float(sec["start"]), 3), "kind": "section", "label": sec.get("label") or "section"})
    for t in amap.get("downbeats") or []:
        cues.append({"t": round(float(t), 3), "kind": "downbeat", "label": "downbeat"})
    for item in amap.get("drop_downbeats") or []:
        cues.append({"t": round(float(item["t"]), 3), "kind": "drop_downbeat", "label": "drop_downbeat"})
    cues.sort(key=lambda c: (c["t"], 0 if c["kind"] == "section" else 1))
    amap["cue_points"] = cues


def write_click(path: str, duration: float, beats: list[float], downbeats: list[float], sr: int = 22050) -> None:
    np = need("numpy")
    n = max(1, int(duration * sr) + 1)
    audio = np.zeros(n, dtype=np.float32)
    downset = {round(t, 3) for t in downbeats}

    def blip(t: float, freq: float, amp: float) -> None:
        start = int(t * sr)
        length = int(0.03 * sr)
        if start >= n:
            return
        tt = np.arange(length) / sr
        env = np.exp(-tt * 40)
        tone = (amp * env * np.sin(2 * math.pi * freq * tt)).astype(np.float32)
        end = min(n, start + length)
        audio[start:end] += tone[: end - start]

    for t in beats:
        if round(t, 3) in downset:
            blip(t, 1500, 0.7)
        else:
            blip(t, 1000, 0.4)
    pcm = np.clip(audio, -1, 1)
    pcm_i16 = (pcm * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16.tobytes())


def plot_maps(
    plots_dir: str,
    y: Any,
    sr: int,
    amap: dict[str, Any],
    drop_time: float | None,
) -> list[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("warning: matplotlib not installed; skipped verification PNGs", file=sys.stderr)
        return []
    np = need("numpy")
    os.makedirs(plots_dir, exist_ok=True)
    duration = len(y) / sr
    times = np.arange(len(y)) / sr
    written: list[str] = []

    def draw(ax: Any, t0: float, t1: float, title: str) -> None:
        mask = (times >= t0) & (times <= t1)
        ax.plot(times[mask], y[mask], color="#334155", linewidth=0.4)
        for t in amap.get("beats") or []:
            if t0 <= t <= t1:
                ax.axvline(t, color="#94a3b8", linewidth=0.4, alpha=0.7)
        for t in amap.get("downbeats") or []:
            if t0 <= t <= t1:
                ax.axvline(t, color="#b45309", linewidth=0.9)
        for item in amap.get("drop_downbeats") or []:
            t = float(item["t"] if isinstance(item, dict) else item)
            if t0 <= t <= t1:
                ax.axvline(t, color="#be123c", linewidth=1.2)
        for sec in amap.get("sections") or []:
            s, e = float(sec["start"]), float(sec["end"])
            if e < t0 or s > t1:
                continue
            ax.axvspan(max(s, t0), min(e, t1), color="#0f766e", alpha=0.08)
            ax.text(max(s, t0) + 0.05, 0.85, str(sec.get("label") or ""), fontsize=7, color="#0f766e")
        ax.set_xlim(t0, t1)
        ax.set_ylim(-1.05, 1.05)
        ax.set_title(title, fontsize=9)
        ax.set_xlabel("s")

    stems_energy = amap.get("stems_energy") if isinstance(amap.get("stems_energy"), dict) else None
    energy_curve = amap.get("energy_curve") if isinstance(amap.get("energy_curve"), dict) else {}
    combined = energy_curve.get("combined") if isinstance(energy_curve.get("combined"), list) else None
    extra_rows = int(bool(combined)) + int(bool(stems_energy))
    if extra_rows:
        ratios = [2.0] + ([1.0] if combined else []) + ([1.15] if stems_energy else [])
        fig, axes = plt.subplots(
            1 + extra_rows,
            1,
            figsize=(12, 3.2 + 1.5 * extra_rows),
            dpi=110,
            sharex=True,
            gridspec_kw={"height_ratios": ratios},
        )
        ax = axes[0]
        draw(ax, 0, duration, "overview")
        row = 1
        if combined:
            ax_e = axes[row]
            row += 1
            hz = float(energy_curve.get("hz") or ENERGY_HZ)
            t0 = float(energy_curve.get("t0") or 0.0)
            ts = [t0 + i / hz for i in range(len(combined))]
            ax_e.plot(ts, combined, color="#0f766e", linewidth=1.0, label="combined")
            drums_bass = energy_curve.get("drums_bass_rms") or []
            if drums_bass:
                ax_e.plot(ts[: len(drums_bass)], drums_bass, color="#1d4ed8", linewidth=0.7, alpha=0.8, label="drums+bass")
            for gap in amap.get("audio_gaps") or []:
                ax_e.axvspan(float(gap["start_s"]), float(gap["end_s"]), color="#94a3b8", alpha=0.25)
            for gap in amap.get("gaps") or []:
                ax_e.axvspan(float(gap["start_s"]), float(gap["end_s"]), color="#64748b", alpha=0.18)
            ax_e.set_xlim(0, duration)
            ax_e.set_ylim(-0.05, 1.05)
            ax_e.set_ylabel("energy")
            ax_e.legend(loc="upper right", fontsize=7, frameon=False)
            ax_e.set_title("combined energy", fontsize=9)
        if stems_energy:
            ax_stems = axes[row]
            hz = float(stems_energy.get("hz") or ENERGY_HZ)
            t0 = float(stems_energy.get("t0") or 0.0)
            colors = {
                "drums": "#b45309",
                "bass": "#1d4ed8",
                "vocals": "#be185d",
                "other": "#0f766e",
                "fx": "#7c3aed",
                "hits": "#be123c",
                "synth": "#0369a1",
                "inst": "#3f6212",
            }
            stem_names = [name for name in stems_energy.keys() if name not in {"hz", "t0"}]
            for name in stem_names:
                curve = stems_energy.get(name) or []
                if not curve:
                    continue
                ts = [t0 + i / hz for i in range(len(curve))]
                ax_stems.plot(ts, curve, color=colors.get(name, "#334155"), linewidth=0.9, label=name)
            ax_stems.set_xlim(0, duration)
            ax_stems.set_ylabel("rms")
            ax_stems.set_xlabel("s")
            ax_stems.legend(loc="upper right", fontsize=7, ncol=min(4, max(1, len(stem_names))), frameon=False)
            ax_stems.set_title("stems", fontsize=9)
        else:
            axes[-1].set_xlabel("s")
    else:
        fig, ax = plt.subplots(figsize=(12, 3.2), dpi=110)
        draw(ax, 0, duration, "overview")
    overview = os.path.join(plots_dir, "overview.png")
    fig.tight_layout()
    fig.savefig(overview)
    plt.close(fig)
    written.append(overview)

    windows = {
        "start": 0.0,
        "mid": max(0.0, duration / 2 - 4),
        "end": max(0.0, duration - 8),
    }
    if drop_time is None:
        for sec in amap.get("sections") or []:
            if sec.get("label") in ("drop", "peak", "chorus"):
                drop_time = float(sec["start"])
                break
    if drop_time is not None:
        windows["drop"] = max(0.0, min(duration - 8, drop_time - 1))
    for name, t0 in windows.items():
        fig, ax = plt.subplots(figsize=(10, 2.8), dpi=110)
        draw(ax, t0, min(duration, t0 + 8), f"{name} 8s")
        path = os.path.join(plots_dir, f"detail-{name}.png")
        fig.tight_layout()
        fig.savefig(path)
        plt.close(fig)
        written.append(path)
    return written


def analyze_tier1(y: Any, sr: int, time_signature: str) -> dict[str, Any]:
    librosa = need("librosa")
    np = need("numpy")
    y_harm, y_perc = librosa.effects.hpss(y)
    onset_perc = librosa.onset.onset_strength(y=y_perc, sr=sr, hop_length=HOP)
    onset_full = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    onset_env = 0.5 * onset_perc + 0.5 * onset_full
    tempo, beat_frames = librosa.beat.beat_track(
        y=y,
        sr=sr,
        onset_envelope=onset_env,
        hop_length=HOP,
        trim=False,
    )
    if hasattr(tempo, "__len__"):
        tempo = float(tempo[0]) if len(tempo) else None
    else:
        tempo = float(tempo) if tempo else None
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=HOP).tolist()
    onset_frames = librosa.onset.onset_detect(
        onset_envelope=onset_env, sr=sr, hop_length=HOP, units="frames"
    )
    onset_times = librosa.frames_to_time(onset_frames, sr=sr, hop_length=HOP).tolist()
    perc_frames = librosa.onset.onset_detect(y=y_perc, sr=sr, hop_length=HOP, units="frames")
    harm_frames = librosa.onset.onset_detect(y=y_harm, sr=sr, hop_length=HOP, units="frames")
    perc_onsets = librosa.frames_to_time(perc_frames, sr=sr, hop_length=HOP).tolist()
    harm_onsets = librosa.frames_to_time(harm_frames, sr=sr, hop_length=HOP).tolist()
    frame_times = librosa.frames_to_time(np.arange(len(onset_env)), sr=sr, hop_length=HOP).tolist()
    meter = meter_beats(time_signature)
    downbeats = heuristic_downbeats(beat_times, frame_times, onset_env.tolist(), meter)

    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    centroid = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=HOP)[0]
    flux = onset_full
    chroma = librosa.feature.chroma_cqt(y=y_harm, sr=sr, hop_length=HOP)
    mfcc = librosa.feature.mfcc(y=y, sr=sr, hop_length=HOP, n_mfcc=13)

    duration = len(y) / sr
    bpm = bpm_from_beats(beat_times) or (round(tempo, 2) if tempo else None)
    bar_dur = (60.0 / bpm) * meter if bpm else 2.0
    n_bars = max(1, int(math.ceil(duration / bar_dur)))
    feats = []
    energies = []
    for i in range(n_bars):
        t0, t1 = i * bar_dur, min(duration, (i + 1) * bar_dur)
        f0 = int(librosa.time_to_frames(t0, sr=sr, hop_length=HOP))
        f1 = max(f0 + 1, int(librosa.time_to_frames(t1, sr=sr, hop_length=HOP)))
        sl = slice(f0, min(f1, len(rms)))
        row = [
            float(np.mean(rms[sl])),
            float(np.mean(centroid[sl])) / 4000.0,
            float(np.mean(flux[sl])),
        ]
        row.extend(float(x) for x in np.mean(chroma[:, sl], axis=1))
        row.extend(float(x) for x in np.mean(mfcc[:, sl], axis=1))
        feats.append(row)
        energies.append(float(np.mean(rms[sl])))
    feat_arr = np.asarray(feats, dtype=np.float32)
    novelty = foote_novelty(feat_arr, kernel=4)
    novelty2 = foote_novelty(feat_arr, kernel=8)
    novelty = 0.6 * novelty + 0.4 * novelty2
    min_sep = max(2, int(round(8.0 / bar_dur)))  # ~8s
    peaks = peak_pick(novelty, min_sep=min_sep)
    bounds = [0.0] + [min(duration, p * bar_dur) for p in peaks] + [duration]
    # unique sorted
    clean = []
    for b in bounds:
        if not clean or b - clean[-1] > 0.4:
            clean.append(b)
    if clean[-1] != duration:
        clean.append(duration)
    sections = []
    for a, b in zip(clean, clean[1:]):
        i0 = min(n_bars - 1, int(a / bar_dur))
        i1 = min(n_bars, max(i0 + 1, int(math.ceil(b / bar_dur))))
        energy = float(np.mean(energies[i0:i1])) if energies else 0.0
        sections.append({"start": round(a, 3), "end": round(b, 3), "label": "", "energy": round(energy, 4)})
    sections = label_sections(sections)

    # energy curve @ 10 Hz
    hop_e = max(1, int(round(sr / ENERGY_HZ)))
    rms_e = librosa.feature.rms(y=y, hop_length=hop_e, frame_length=hop_e * 2)[0]
    energy_curve = {
        "hz": ENERGY_HZ,
        "t0": 0.0,
        "rms": [round(float(x), 4) for x in rms_e.tolist()],
    }
    drop_time = None
    for sec in sections:
        if sec["label"] in ("drop", "peak", "chorus"):
            drop_time = sec["start"]
            break
    return {
        "bpm": bpm,
        "beats": round_list(beat_times),
        "downbeats": round_list(downbeats),
        "onsets": round_list(onset_times),
        "energy_curve": energy_curve,
        "sections": sections,
        "drop_time": drop_time,
        "engine": f"librosa-{getattr(librosa, '__version__', '?')}",
        "hpss": {
            "weaker_than_stems": True,
            "perc_onsets": round_list(perc_onsets),
            "harm_onsets": round_list(harm_onsets),
            "perc_rms": [
                round(float(x), 4)
                for x in pad_curve(
                    librosa.feature.rms(
                        y=y_perc,
                        hop_length=max(1, int(round(sr / ENERGY_HZ))),
                        frame_length=max(2, int(round(sr / ENERGY_HZ)) * 2),
                    )[0].tolist(),
                    len(rms_e),
                )
            ],
        },
    }


def analyze_tier2(audio_path: str, checkpoint: str) -> tuple[list[float], list[float]]:
    try:
        from beat_this.inference import File2Beats
    except ImportError:
        die(
            "tier 2 requires beat-this. Install with: pip install beat-this "
            "(and torch). Use --checkpoint small0 for a quicker preview."
        )
    tracker = File2Beats(checkpoint_path=checkpoint, device="cpu", dbn=False)
    beats, downbeats = tracker(audio_path)
    return [float(x) for x in beats], [float(x) for x in downbeats]


def rms_curve_for_file(path: str, sr: int, target_len: int) -> list[float]:
    librosa = need("librosa")
    with tempfile.TemporaryDirectory(prefix="motion-stem-") as tmp:
        wav_path = os.path.join(tmp, "stem.wav")
        ffmpeg_decode(path, wav_path, sr)
        y, file_sr = load_wav_mono(wav_path)
    hop_e = max(1, int(round(file_sr / ENERGY_HZ)))
    rms_e = librosa.feature.rms(y=y, hop_length=hop_e, frame_length=hop_e * 2)[0]
    vals = [round(float(x), 4) for x in rms_e.tolist()]
    if len(vals) < target_len:
        vals.extend([0.0] * (target_len - len(vals)))
    return vals[:target_len]


def stem_onsets_for_file(path: str, sr: int) -> list[float]:
    librosa = need("librosa")
    with tempfile.TemporaryDirectory(prefix="motion-stem-onsets-") as tmp:
        wav_path = os.path.join(tmp, "stem.wav")
        ffmpeg_decode(path, wav_path, sr)
        y, file_sr = load_wav_mono(wav_path)
    onset_env = librosa.onset.onset_strength(y=y, sr=file_sr, hop_length=HOP)
    frames = librosa.onset.onset_detect(
        onset_envelope=onset_env, sr=file_sr, hop_length=HOP, units="frames"
    )
    times = librosa.frames_to_time(frames, sr=file_sr, hop_length=HOP).tolist()
    return round_list(times)


def onset_density_windows(
    onsets: list[float], duration: float, window_s: float = 2.0, hop_s: float = 1.0
) -> list[int]:
    counts: list[int] = []
    t = 0.0
    end = max(duration, window_s)
    while t < end:
        counts.append(sum(1 for onset in onsets if t <= float(onset) < t + window_s))
        t += hop_s
        if t >= duration and counts:
            break
    return counts or [0]


def _read_vlq(data: bytes, i: int) -> tuple[int, int]:
    value = 0
    while i < len(data):
        byte = data[i]
        i += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            break
    return value, i


def midi_note_onsets(path: str) -> list[float]:
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 14 or data[:4] != b"MThd":
        return []
    header_len = int.from_bytes(data[4:8], "big")
    ntrks = int.from_bytes(data[10:12], "big")
    division = int.from_bytes(data[12:14], "big")
    if division <= 0 or division & 0x8000:
        return []
    i = 8 + header_len
    tempo = 500000
    onsets: list[float] = []
    for _ in range(ntrks):
        if i + 8 > len(data) or data[i : i + 4] != b"MTrk":
            break
        size = int.from_bytes(data[i + 4 : i + 8], "big")
        i += 8
        end = min(len(data), i + size)
        tick = 0
        running = 0
        while i < end:
            delta, i = _read_vlq(data, i)
            tick += delta
            if i >= end:
                break
            status = data[i]
            if status < 0x80:
                status = running
            else:
                i += 1
                running = status if status < 0xF0 else 0
            if status == 0xFF:
                if i >= end:
                    break
                meta = data[i]
                i += 1
                length, i = _read_vlq(data, i)
                payload = data[i : i + length]
                i += length
                if meta == 0x51 and len(payload) == 3:
                    tempo = int.from_bytes(payload, "big") or tempo
                continue
            if status in {0xF0, 0xF7}:
                length, i = _read_vlq(data, i)
                i += length
                continue
            kind = status & 0xF0
            nbytes = 1 if kind in {0xC0, 0xD0} else 2
            payload = data[i : i + nbytes]
            i += nbytes
            if kind == 0x90 and len(payload) == 2 and payload[1] > 0:
                seconds = (tick * tempo) / (division * 1_000_000.0)
                onsets.append(round(seconds, 3))
        i = end
    onsets.sort()
    return onsets


def centroid_curve_for_file(path: str, sr: int, target_len: int) -> list[float]:
    librosa = need("librosa")
    with tempfile.TemporaryDirectory(prefix="motion-stem-cent-") as tmp:
        wav_path = os.path.join(tmp, "stem.wav")
        ffmpeg_decode(path, wav_path, sr)
        y, file_sr = load_wav_mono(wav_path)
    hop_e = max(1, int(round(file_sr / ENERGY_HZ)))
    cent = librosa.feature.spectral_centroid(
        y=y, sr=file_sr, hop_length=hop_e, n_fft=hop_e * 2
    )[0]
    nyquist = max(file_sr / 2.0, 1.0)
    vals: list[float] = []
    for x in cent.tolist():
        v = float(x) / nyquist
        if not math.isfinite(v):
            v = 0.0
        vals.append(round(min(1.0, max(0.0, v)), 4))
    if len(vals) < target_len:
        vals.extend([0.0] * (target_len - len(vals)))
    return vals[:target_len]


PITCH_BOUNDS = {
    "other": (65.0, 2200.0),
    "vocals": (80.0, 1100.0),
    "bass": (30.0, 250.0),
}


def hz_to_midi(freq: float) -> float:
    return 69.0 + 12.0 * math.log2(freq / 440.0)


def mean(xs: list[float]) -> float:
    if not xs:
        return 0.0
    return sum(xs) / float(len(xs))


def pitch_contour_for_file(
    path: str,
    sr: int,
    target_len: int,
    fmin: float,
    fmax: float,
    rms_vals: list[float],
) -> dict[str, Any]:
    librosa = need("librosa")
    with tempfile.TemporaryDirectory(prefix="motion-stem-pitch-") as tmp:
        wav_path = os.path.join(tmp, "stem.wav")
        ffmpeg_decode(path, wav_path, sr)
        y, file_sr = load_wav_mono(wav_path)
    hop_e = max(1, int(round(file_sr / ENERGY_HZ)))
    frame_length = max(2048, int(math.ceil(file_sr / max(fmin, 1.0)) * 4))
    f0 = librosa.yin(
        y=y,
        fmin=fmin,
        fmax=min(fmax, file_sr / 2.0 - 1.0),
        sr=file_sr,
        frame_length=frame_length,
        hop_length=hop_e,
    )
    peak = max((float(x) for x in rms_vals), default=0.0)
    gate = max(0.006, 0.12 * peak)
    midi: list[float | None] = []
    for i in range(target_len):
        rms = float(rms_vals[i]) if i < len(rms_vals) else 0.0
        freq = float(f0[i]) if i < len(f0) else 0.0
        voiced = (
            rms >= gate
            and math.isfinite(freq)
            and (fmin * 0.85) <= freq <= (fmax * 1.08)
        )
        midi.append(round(hz_to_midi(freq), 1) if voiced else None)
    voiced_vals = [m for m in midi if m is not None]
    norm: list[float] = []
    if not voiced_vals:
        norm = [0.0] * target_len
    else:
        lo = min(voiced_vals)
        hi = max(voiced_vals)
        span = hi - lo
        for value in midi:
            if value is None:
                norm.append(0.0)
            elif span < 1e-6:
                norm.append(1.0)
            else:
                norm.append(round(min(1.0, max(0.0, (value - lo) / span)), 4))
    return {"hz": ENERGY_HZ, "midi": midi, "norm": norm}


def detect_micro_dropouts(energy: dict[str, Any]) -> list[dict[str, Any]]:
    hz = float(energy.get("hz") or ENERGY_HZ)
    drums = [float(x) for x in (energy.get("drums") or [])]
    other = [float(x) for x in (energy.get("other") or [])]
    vocals = [float(x) for x in (energy.get("vocals") or [])]
    n = len(drums)
    if n < 8 or hz <= 0:
        return []
    peak = max(drums) if drums else 0.0
    if peak <= 0.008:
        return []
    ctx = max(4, int(round(1.0 * hz)))
    min_frames = max(4, int(round(0.4 * hz)))
    max_frames = max(min_frames, int(round(4.0 * hz)))
    other_peak = max(other) if other else 0.0
    vocal_peak = max(vocals) if vocals else 0.0
    pockets: list[dict[str, Any]] = []
    i = ctx
    while i <= n - min_frames:
        prev = drums[i - ctx : i]
        prev_med = median(prev) or 0.0
        if prev_med < max(0.012, 0.22 * peak) or drums[i] >= 0.15 * prev_med:
            i += 1
            continue
        j = i
        while j < n and drums[j] < 0.15 * prev_med:
            j += 1
        frames = j - i
        if min_frames <= frames <= max_frames:
            after = drums[j : min(n, j + ctx)]
            after_med = median(after) if after else prev_med
            recovered = after_med >= max(0.5 * prev_med, 0.18 * peak)
            other_mean = mean(other[i:j]) if other else 0.0
            vocal_mean = mean(vocals[i:j]) if vocals else 0.0
            other_active = other_mean >= max(0.01, 0.18 * other_peak)
            vocal_active = vocal_mean >= max(0.01, 0.18 * vocal_peak)
            if recovered and (other_active or vocal_active):
                lead = "other" if other_mean >= vocal_mean else "vocals"
                drop_ratio = (mean(drums[i:j]) / prev_med) if prev_med else 0.0
                pockets.append(
                    {
                        "start_s": round(i / hz, 3),
                        "end_s": round(j / hz, 3),
                        "duration_s": round(frames / hz, 3),
                        "lead_stem": lead,
                        "drums_drop_ratio": round(drop_ratio, 4),
                    }
                )
        i = max(i + 1, j)
    return pockets


def detect_register_shifts(
    other_pitch: dict[str, Any] | None,
    other_centroid: list[float] | None,
    bass_rms: list[float] | None,
) -> list[dict[str, Any]]:
    midi = list((other_pitch or {}).get("midi") or [])
    centroid = [float(x) for x in (other_centroid or [])]
    bass = [float(x) for x in (bass_rms or [])]
    n = max(len(midi), len(centroid), len(bass))
    hz = float((other_pitch or {}).get("hz") or ENERGY_HZ)
    win = max(8, int(round(1.5 * hz)))
    step = max(3, int(round(0.5 * hz)))
    if n < win * 2:
        return []
    raw: list[dict[str, Any]] = []
    for start in range(0, n - (2 * win) + 1, step):
        mid = start + win
        end = mid + win
        left_m = [float(v) for v in midi[start:mid] if v is not None]
        right_m = [float(v) for v in midi[mid:end] if v is not None]
        left_c = centroid[start:mid]
        right_c = centroid[mid:end]
        left_b = bass[start:mid]
        right_b = bass[mid:end]
        centroid_delta = (median(right_c) or 0.0) - (median(left_c) or 0.0)
        bass_before = mean(left_b)
        bass_after = mean(right_b)
        bass_ratio = bass_after / max(bass_before, 1e-6)
        t = round(mid / hz, 3)
        if len(left_m) >= 6 and len(right_m) >= 6:
            delta = (median(right_m) or 0.0) - (median(left_m) or 0.0)
            if abs(delta) >= 7.0:
                raw.append(
                    {
                        "t": t,
                        "direction": "up" if delta > 0 else "down",
                        "delta_semitones": round(abs(delta), 2),
                        "centroid_delta": round(centroid_delta, 4),
                        "bass_ratio": round(bass_ratio, 4),
                    }
                )
                continue
        if abs(centroid_delta) >= 0.08:
            raw.append(
                {
                    "t": t,
                    "direction": "up" if centroid_delta > 0 else "down",
                    "delta_semitones": round(abs(centroid_delta) * 24.0, 2),
                    "centroid_delta": round(centroid_delta, 4),
                    "bass_ratio": round(bass_ratio, 4),
                }
            )
    raw.sort(key=lambda item: (-float(item["delta_semitones"]), float(item["t"])))
    kept: list[dict[str, Any]] = []
    for item in raw:
        if any(abs(float(item["t"]) - float(prev["t"])) < 2.0 for prev in kept):
            continue
        kept.append(item)
        if len(kept) >= 12:
            break
    kept.sort(key=lambda item: float(item["t"]))
    return kept


def attach_stems(amap: dict[str, Any], args: argparse.Namespace, sr: int) -> str:
    out_dir = os.path.dirname(os.path.abspath(args.out)) or "."
    stems_dir = args.stems_dir or os.path.join(out_dir, "stems")
    paths, meta = stems_mod.separate_stems(args.audio, args.stems_backend, stems_dir)
    amap["stems_meta"] = meta
    if not paths:
        line = stems_mod.summarize_skip(meta)
        print(line)
        return line
    target_len = len((amap.get("energy_curve") or {}).get("rms") or [])
    duration = float((amap.get("source") or {}).get("duration_s") or 0.0)
    extra = stems_mod.collect_extra_stem_files(stems_dir, paths)
    all_paths = dict(paths)
    all_paths.update(extra)
    energy: dict[str, Any] = {"hz": ENERGY_HZ, "t0": 0.0}
    stem_onsets: dict[str, list[float]] = {}
    density: dict[str, Any] = {"window_s": 2.0, "hop_s": 1.0, "t0": 0.0}
    for name, path in all_paths.items():
        if name == "melody":
            continue
        if not path or not os.path.isfile(path):
            continue
        energy[name] = rms_curve_for_file(path, sr, target_len)
        stem_onsets[name] = stem_onsets_for_file(path, sr)
        density[name] = onset_density_windows(stem_onsets[name], duration)
    midi_path = extra.get("melody")
    if midi_path and os.path.isfile(midi_path):
        stem_onsets["melody"] = midi_note_onsets(midi_path)
        density["melody"] = onset_density_windows(stem_onsets["melody"], duration)
        all_paths["melody"] = os.path.abspath(midi_path)
    amap["stems_energy"] = energy
    amap["stem_onsets"] = stem_onsets
    amap["stem_onset_density"] = density
    amap["drum_onsets"] = stem_onsets.get("drums") or stem_onsets_for_file(paths["drums"], sr)
    if "vocals" in stem_onsets:
        amap["vocal_onsets"] = stem_onsets["vocals"]
    if "bass" in stem_onsets:
        amap["bass_onsets"] = stem_onsets["bass"]
    if "melody" in stem_onsets:
        amap["melody_onsets"] = stem_onsets["melody"]
    meta_stems = dict(meta.get("stems") or {})
    for name, path in all_paths.items():
        if path:
            meta_stems[name] = os.path.abspath(path)
    meta["stems"] = meta_stems
    amap["stems_meta"] = meta
    other_path = paths.get("other")
    if other_path and os.path.isfile(other_path):
        amap["other_onsets"] = stem_onsets.get("other") or stem_onsets_for_file(other_path, sr)
        amap["other_centroid"] = centroid_curve_for_file(other_path, sr, target_len)
        fmin, fmax = PITCH_BOUNDS["other"]
        amap["other_pitch"] = pitch_contour_for_file(
            other_path, sr, target_len, fmin, fmax, energy.get("other") or []
        )
    vocals_path = paths.get("vocals")
    if vocals_path and os.path.isfile(vocals_path):
        fmin, fmax = PITCH_BOUNDS["vocals"]
        amap["vocal_pitch"] = pitch_contour_for_file(
            vocals_path, sr, target_len, fmin, fmax, energy.get("vocals") or []
        )
    bass_path = paths.get("bass")
    if bass_path and os.path.isfile(bass_path):
        fmin, fmax = PITCH_BOUNDS["bass"]
        amap["bass_pitch"] = pitch_contour_for_file(
            bass_path, sr, target_len, fmin, fmax, energy.get("bass") or []
        )
    amap["micro_dropouts"] = detect_micro_dropouts(energy)
    amap["register_shifts"] = detect_register_shifts(
        amap.get("other_pitch") if isinstance(amap.get("other_pitch"), dict) else None,
        amap.get("other_centroid") if isinstance(amap.get("other_centroid"), list) else None,
        energy.get("bass") if isinstance(energy.get("bass"), list) else None,
    )
    line = f"stems: backend={meta.get('backend')} dir={meta.get('stems_dir')}"
    print(line)
    return line


def summarize(amap: dict[str, Any], plots: list[str]) -> None:
    src = amap.get("source") or {}
    print(
        "audio-map: "
        f"dur={src.get('duration_s')}s bpm={amap.get('bpm')} "
        f"beats={len(amap.get('beats') or [])} "
        f"downbeats={len(amap.get('downbeats') or [])} "
        f"onsets={len(amap.get('onsets') or [])} "
        f"sections={len(amap.get('sections') or [])} "
        f"tier={(amap.get('analysis') or {}).get('tier')}"
    )
    labels = [s.get("label") for s in (amap.get("sections") or [])]
    if labels:
        print("sections: " + ", ".join(str(x) for x in labels))
    gaps = amap.get("audio_gaps") or []
    if gaps:
        print(f"audio_gaps: {len(gaps)}")
    bursts = amap.get("fills") or amap.get("drum_bursts") or []
    if bursts:
        print(f"fills: {len(bursts)}")
    analysis = amap.get("analysis") or {}
    if analysis.get("fill_cover_warn"):
        print(
            "warning: fills cover "
            f"{analysis.get('fill_cover_frac')} of the song; "
            "a loud groove is not a fill — re-check the event map before rendering"
        )
    events = amap.get("events") or []
    if events:
        print(f"events: {len(events)}")
    osu = (amap.get("analysis") or {}).get("osu") or {}
    if osu:
        print(
            "osu: "
            f"used={osu.get('used')} rejected={osu.get('rejected')} "
            f"confidence={(osu.get('align') or {}).get('confidence')} "
            f"reason={osu.get('reason') or '-'}"
        )
    sharp = amap.get("gaps") or []
    if sharp:
        print(f"gaps: {len(sharp)}")
    missing = amap.get("untranscribed_vocals") or []
    if missing:
        print(f"untranscribed_vocals: {len(missing)}")
    table = amap.get("event_table") or []
    if table:
        print(f"event_table: {len(table)}")
    drops = amap.get("drop_downbeats") or []
    if drops:
        times = ", ".join(str(item.get("t") if isinstance(item, dict) else item) for item in drops)
        print("drop_downbeats: " + times)
    if plots:
        print("plots: " + ", ".join(plots))
    print("check: half/double-time, downbeat phase, drift, section bounds; fix with --overrides")


def main() -> None:
    args = parse_args()
    if not os.path.isfile(args.audio):
        die(f"audio file not found: {args.audio}")

    with tempfile.TemporaryDirectory(prefix="motion-audio-") as tmp:
        wav_path = os.path.join(tmp, "canonical.wav")
        ffmpeg_decode(args.audio, wav_path, args.sr)
        y, sr = load_wav_mono(wav_path)
        duration = len(y) / float(sr)
        tier1 = analyze_tier1(y, sr, args.time_signature)
        beats = tier1["beats"]
        downbeats = tier1["downbeats"]
        bpm = tier1["bpm"]
        engine = tier1["engine"]
        downbeat_confidence = "low"
        beat_source = "librosa"
        want_bt = args.tier in (0, 2)
        light = ensure_light_tools(want_beat_this=want_bt, want_adtof=True)
        beat_this_error = str(light.get("beat_this_error") or "")
        adtof_error = str(light.get("adtof_error") or "")
        if want_bt:
            try:
                t2_beats, t2_downs = analyze_tier2(wav_path, args.checkpoint)
            except SystemExit as e:
                if args.tier == 2:
                    raise
                t2_beats, t2_downs = [], []
                beat_this_error = beat_this_error or str(e) or "Beat This! unavailable"
            except Exception as e:  # noqa: BLE001 — fallback after logged run failure
                if args.tier == 2:
                    raise
                t2_beats, t2_downs = [], []
                beat_this_error = beat_this_error or f"Beat This! run failed: {e}"
                print(f"light-tools: Beat This! run failed ({e})", file=sys.stderr)
            if t2_beats:
                beats = round_list(t2_beats)
                downbeats = round_list(t2_downs) if t2_downs else downbeats
                bpm = bpm_from_beats(beats) or bpm
                engine = f"beat-this:{args.checkpoint}+{tier1['engine']}"
                downbeat_confidence = "high"
                beat_source = "beat-this"
                beat_this_error = ""
            elif not beat_this_error:
                beat_this_error = "Beat This! returned no beats"

        amap: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "source": {
                "path": os.path.abspath(args.audio),
                "duration_s": round(duration, 3),
                "sample_rate": sr,
                "channels": 1,
            },
            "analysis": {
                "tier": args.tier,
                "engine": engine,
                "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "drop_time": tier1.get("drop_time"),
                "beat_source": beat_source,
                "downbeat_confidence": downbeat_confidence,
                "light_install_attempted": bool(light.get("install_attempted")),
                "beat_this_error": beat_this_error,
                "adtof_error": adtof_error,
                "adtof_license": "non-commercial",
            },
            "bars": [],
            "bpm": bpm,
            "time_signature": args.time_signature,
            "beats": beats,
            "downbeats": downbeats,
            "onsets": tier1["onsets"],
            "hpss": tier1["hpss"],
            "energy_curve": tier1["energy_curve"],
            "sections": tier1["sections"],
            "cue_points": [],
            "lyrics_meta": None,
            "lyrics": [],
        }
        lock_sections = False
        if args.sections:
            import_sections(amap, args.sections)
            imported_bounds = [float(sec.get("start") or 0.0) for sec in (amap.get("sections") or [])]
            amap.setdefault("analysis", {})["imported_section_bounds"] = imported_bounds
            lock_sections = False
        if args.overrides:
            with open(args.overrides, encoding="utf-8") as ov_f:
                ov_preview = json.load(ov_f)
            if isinstance(ov_preview, dict) and "sections" in ov_preview:
                lock_sections = True
            apply_overrides(amap, args.overrides)
            if amap.get("beats") and not args.overrides:
                pass
            if amap.get("bpm") is None:
                amap["bpm"] = bpm_from_beats(amap.get("beats") or [])
        if args.stems:
            try:
                attach_stems(amap, args, sr)
            except Exception as e:  # noqa: BLE001 — stems must never fail the analysis
                amap["stems_meta"] = {"backend": "none", "skipped_reasons": {"analysis": str(e)}}
                amap.pop("stems_energy", None)
                amap.pop("drum_onsets", None)
                amap.pop("other_onsets", None)
                amap.pop("other_centroid", None)
                amap.pop("other_pitch", None)
                amap.pop("vocal_pitch", None)
                amap.pop("bass_pitch", None)
                amap.pop("micro_dropouts", None)
                amap.pop("register_shifts", None)
                amap.pop("stem_onsets", None)
                amap.pop("stem_onset_density", None)
                amap.pop("vocal_onsets", None)
                amap.pop("bass_onsets", None)
                amap.pop("melody_onsets", None)
                amap.pop("drop_downbeats", None)
                print(f"stems: backend=none skipped=analysis:{e}")
        if amap.get("stems_energy"):
            amap.pop("hpss", None)
        finalize_energy(amap, y, sr, lock_sections=lock_sections)
        if not args.skip_osu and (args.osz or args.title or args.artist or args.title_unicode or args.artist_unicode):
            try:
                osu_charts.attach_osu_charts(
                    amap,
                    wav_path,
                    title=args.title,
                    artist=args.artist,
                    title_unicode=args.title_unicode,
                    artist_unicode=args.artist_unicode,
                    osz_path=args.osz,
                    cache_dir=args.osu_cache,
                    skip_search=bool(args.osz),
                )
                osu_charts.merge_osu_events(amap)
            except Exception as e:  # noqa: BLE001 — chart lookup must never fail analysis
                amap.setdefault("analysis", {})["osu"] = {"used": False, "reason": str(e)}
                print(f"osu: skipped ({e})", file=sys.stderr)
        if args.overrides:
            with open(args.overrides, encoding="utf-8") as ov_f:
                ov_drop = json.load(ov_f)
            if isinstance(ov_drop, dict) and "drop_time" in ov_drop:
                amap.setdefault("analysis", {})["drop_time"] = ov_drop["drop_time"]
        downs = [float(t) for t in (amap.get("downbeats") or [])]
        amap["bars"] = [
            {"start": round(downs[i], 3), "end": round(downs[i + 1], 3)}
            for i in range(len(downs) - 1)
        ]
        rebuild_cues(amap)

        out_dir = os.path.dirname(os.path.abspath(args.out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(amap, f, separators=(",", ":"), ensure_ascii=True)

        plots: list[str] = []
        plots_dir = args.plots or os.path.join(os.path.dirname(os.path.abspath(args.out)) or ".", "audio-plots")
        drop_time = (amap.get("analysis") or {}).get("drop_time")
        plots = plot_maps(plots_dir, y, sr, amap, drop_time)
        if args.click:
            write_click(args.click, duration, amap.get("beats") or [], amap.get("downbeats") or [], sr=sr)
            print(f"click: {args.click}")
        summarize(amap, plots)
        print(f"wrote: {args.out}")


if __name__ == "__main__":
    main()
