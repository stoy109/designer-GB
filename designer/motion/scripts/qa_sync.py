#!/usr/bin/env python3
"""Strict audio-to-visual QA. Thresholds are fixed; builders may not override them."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

W, H = 160, 90
FPS_DEFAULT = 30.0
FREEZE_S = 0.25
STATIC_MAD = 1.2
IDENTICAL_MAD = 0.18
LYRIC_MIN_H = 8
LYRIC_MIN_W = 10
LYRIC_MIN_CONTRAST = 42.0
GHOST_OPACITY = 0.35
MOVE_FRAC = 0.12
SCALE_FRAC = 0.25
ROTATE_DEG = 10.0
OCR_SAMPLE_LIMIT = 12
STROBE_S = 0.25
MIN_SHOT_BEATS = 1.0
BURST_MAX_S = 1.2
TELEPORT_FRAC = 0.30
CUT_DENSITY_SLACK = 1.35


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Score a render against audio-map events[] with fixed local-median thresholds.")
    p.add_argument("--video", default="", help="rendered MP4")
    p.add_argument("--audio-map", default="", help="audio-map.json")
    p.add_argument("--out", default="qa_report.json", help="qa_report.json path")
    p.add_argument("--fps", type=float, default=FPS_DEFAULT, help="decode fps")
    p.add_argument("--text-manifest", default="", help="renderer text-manifest.json")
    p.add_argument("--allow-text", action="append", default=[], help="extra allowed on-screen string")
    p.add_argument("--skip-ocr", action="store_true", help="skip tesseract OCR spot-check")
    p.add_argument("--self-test", action="store_true", help="run synthetic hit/miss checks")
    return p.parse_args()


def median(xs: list[float]) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    m = len(s) // 2
    if len(s) % 2:
        return float(s[m])
    return 0.5 * (float(s[m - 1]) + float(s[m]))


def decode_gray(path: str, fps: float) -> Any:
    import numpy as np

    cmd = [
        "ffmpeg", "-v", "error", "-i", path,
        "-vf", f"fps={fps},scale={W}:{H},format=gray",
        "-f", "rawvideo", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        die(f"ffmpeg decode failed for {path}")
    n = len(proc.stdout) // (W * H)
    if n < 2:
        die("video too short for QA")
    return np.frombuffer(proc.stdout, dtype=np.uint8)[: n * W * H].reshape(n, H, W).astype(np.float32)


def _edge_map(frame: Any) -> Any:
    import numpy as np

    gx = np.zeros_like(frame)
    gy = np.zeros_like(frame)
    gx[:, 1:] = np.abs(frame[:, 1:] - frame[:, :-1])
    gy[1:, :] = np.abs(frame[1:, :] - frame[:-1, :])
    return np.maximum(gx, gy)


def _region_mass(edge: Any) -> Any:
    import numpy as np

    # 3x3 occupancy of edge energy: composition, not a sliding sub-bar.
    ys = np.array_split(edge, 3, axis=0)
    cells = []
    for row in ys:
        xs = np.array_split(row, 3, axis=1)
        for cell in xs:
            cells.append(float(cell.mean()) if cell.size else 0.0)
    mass = np.asarray(cells, dtype=np.float32)
    total = float(mass.sum()) + 1e-6
    return mass / total


def features(frames: Any) -> tuple[Any, Any, Any, Any]:
    import numpy as np

    n = len(frames)
    mad = np.zeros(n, dtype=np.float32)
    mad[1:] = np.abs(frames[1:] - frames[:-1]).mean(axis=(1, 2))
    blocks = frames.reshape(n, 9, 10, 10, 16).mean(axis=(2, 4))
    mean = blocks.mean(axis=(1, 2), keepdims=True)
    std = blocks.std(axis=(1, 2), keepdims=True) + 1e-6
    normed = (blocks - mean) / std
    layout = np.zeros(n, dtype=np.float32)
    layout[1:] = np.abs(normed[1:] - normed[:-1]).mean(axis=(1, 2))
    hist = np.zeros(n, dtype=np.float32)
    structure = np.zeros(n, dtype=np.float32)
    prev = None
    prev_edge = None
    prev_mass = None
    prev_c = None
    for i in range(n):
        h, _ = np.histogram(frames[i], bins=16, range=(0, 255))
        h = h.astype(np.float32)
        h /= max(float(h.sum()), 1.0)
        edge = _edge_map(frames[i])
        mass = _region_mass(edge)
        yy, xx = np.mgrid[0:H, 0:W]
        weight = edge + 1e-6
        cy = float((yy * weight).sum() / weight.sum())
        cx = float((xx * weight).sum() / weight.sum())
        if prev is not None:
            hist[i] = 0.5 * float(np.abs(h - prev).sum())
            edge_delta = float(np.abs(edge - prev_edge).mean()) / 255.0
            mass_delta = float(np.abs(mass - prev_mass).sum())
            shift = math_hypot(cx - prev_c[0], cy - prev_c[1]) / max(W, H)
            structure[i] = 0.45 * mass_delta + 0.35 * edge_delta + 0.20 * shift
        prev = h
        prev_edge = edge
        prev_mass = mass
        prev_c = (cx, cy)
    return mad, layout, hist, structure


def math_hypot(a: float, b: float) -> float:
    return (a * a + b * b) ** 0.5


def local_median(series: Any, idx: int, fps: float) -> float:
    radius = max(1, int(round(1.0 * fps)))
    lo = max(1, idx - radius)
    hi = min(len(series), idx + radius + 1)
    vals = [float(series[i]) for i in range(lo, hi) if abs(i - idx) > 1]
    return median(vals)


def window_max(series: Any, idx: int) -> float:
    lo = max(1, idx - 1)
    hi = min(len(series), idx + 2)
    if lo >= hi:
        return 0.0
    return float(max(series[i] for i in range(lo, hi)))


def composition_changed(structure: float, structure_med: float, hist: float = 0.0) -> bool:
    # Background/world cuts change the histogram even when the frame is flat.
    # Sliding a small sub-region does not.
    return hist >= 0.35 or structure >= max(0.10, 2.4 * structure_med)


def hit_t4(
    mad: float,
    layout: float,
    hist: float,
    mad_med: float,
    lay_med: float,
    structure: float = 1.0,
    structure_med: float = 0.0,
) -> bool:
    motion = (
        layout >= max(0.45, 3.0 * lay_med)
        or hist >= 0.6
        or mad >= max(30.0, 4.0 * mad_med)
    )
    return motion and composition_changed(structure, structure_med, hist)


def hit_t3(
    mad: float,
    layout: float,
    mad_med: float,
    lay_med: float,
    structure: float = 1.0,
    structure_med: float = 0.0,
    hist: float = 0.0,
) -> bool:
    motion = layout >= max(0.25, 2.5 * lay_med) or mad >= max(12.0, 3.0 * mad_med)
    return motion and composition_changed(structure, structure_med, hist)


def hit_t2(mad: float, mad_med: float) -> bool:
    return mad >= max(6.0, 2.0 * mad_med)


def measure_at(
    mad: Any,
    layout: Any,
    hist: Any,
    t: float,
    fps: float,
    structure: Any | None = None,
) -> dict[str, float]:
    idx = int(round(float(t) * fps))
    idx = min(max(idx, 1), len(mad) - 1)
    out = {
        "frame": idx,
        "mad": window_max(mad, idx),
        "layout": window_max(layout, idx),
        "hist": window_max(hist, idx),
        "mad_med": local_median(mad, idx, fps),
        "layout_med": local_median(layout, idx, fps),
        "structure": 0.0,
        "structure_med": 0.0,
    }
    if structure is not None:
        out["structure"] = window_max(structure, idx)
        out["structure_med"] = local_median(structure, idx, fps)
    return out


def event_hits(tier: int, m: dict[str, float]) -> bool:
    if tier >= 4:
        return hit_t4(
            m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]
        )
    if tier == 3:
        return hit_t3(
            m["mad"], m["layout"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"], m["hist"]
        )
    if tier == 2:
        return hit_t2(m["mad"], m["mad_med"])
    return True


def lyric_readable(frame: Any) -> bool:
    import numpy as np

    edge = _edge_map(frame)
    mask = edge >= max(18.0, float(np.median(edge)) + 12.0)
    if int(mask.sum()) < LYRIC_MIN_H * 2:
        return False
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    if len(rows) == 0 or len(cols) == 0:
        return False
    h = int(rows[-1] - rows[0] + 1)
    w = int(cols[-1] - cols[0] + 1)
    if h < LYRIC_MIN_H or w < LYRIC_MIN_W:
        return False
    patch = frame[rows[0] : rows[-1] + 1, cols[0] : cols[-1] + 1]
    contrast = float(patch.max() - patch.min())
    return contrast >= LYRIC_MIN_CONTRAST


def syllable_times(amap: dict[str, Any]) -> list[tuple[float, str]]:
    out: list[tuple[float, str]] = []
    for line in amap.get("lyrics") or []:
        words = line.get("words") or []
        timed = [w for w in words if isinstance(w, dict) and w.get("start") is not None]
        if not timed and line.get("start") is not None:
            timed = [{"start": line.get("start"), "text": line.get("text") or ""}]
        for word in timed:
            out.append((float(word["start"]), str(word.get("text") or line.get("text") or "")))
    for event in amap.get("events") or []:
        if event.get("lyric") or str(event.get("type") or "") == "lyric":
            out.append((float(event["t"]), str(event.get("lyric") or "")))
    # unique by rounded time
    seen = set()
    uniq = []
    for t, text in sorted(out, key=lambda x: x[0]):
        key = round(t, 3)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((t, text))
    return uniq


def beat_len(amap: dict[str, Any], t: float) -> float:
    beats = [float(x) for x in (amap.get("beats") or [])]
    if len(beats) < 2:
        return 0.5
    k = 0
    for i, b in enumerate(beats):
        if b <= t:
            k = i
        else:
            break
    k = min(max(k, 0), len(beats) - 2)
    return max(1e-3, beats[k + 1] - beats[k])


def ramp_ok(values: list[float]) -> bool:
    if len(values) < 4:
        return False
    steps = 0
    for a, b in zip(values, values[1:]):
        if b > a * 1.04 or b - a >= 0.02:
            steps += 1
    return steps >= 3 and values[-1] > values[0]


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def allowed_strings(amap: dict[str, Any], extra: list[str] | None = None) -> set[str]:
    allowed: set[str] = set()
    for line in amap.get("lyrics") or []:
        for key in ("text", "translation", "roman", "romanization"):
            val = str(line.get(key) or "").strip()
            if val:
                allowed.add(_norm_text(val))
        for word in line.get("words") or []:
            if isinstance(word, dict):
                val = str(word.get("text") or "").strip()
                if val:
                    allowed.add(_norm_text(val))
    meta = amap.get("lyrics_meta") or {}
    for key in ("title", "artist", "credit", "end_card"):
        val = str(meta.get(key) or "").strip()
        if val:
            allowed.add(_norm_text(val))
    for item in extra or []:
        if str(item).strip():
            allowed.add(_norm_text(str(item)))
    for item in amap.get("allowed_text") or []:
        if str(item).strip():
            allowed.add(_norm_text(str(item)))
    return allowed


def text_allowed(text: str, allowed: set[str]) -> bool:
    needle = _norm_text(text)
    if not needle:
        return True
    if needle in allowed:
        return True
    for item in allowed:
        if needle in item or item in needle:
            return True
    tokens = [tok for tok in re.split(r"\s+", needle) if tok]
    if tokens and all(any(tok in item or item in tok for item in allowed) for tok in tokens):
        return True
    return False


def load_manifest(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        die("text manifest must be a JSON object")
    return data


def find_manifest(video: str, explicit: str) -> str:
    if explicit:
        return explicit
    folder = os.path.dirname(os.path.abspath(video))
    for name in ("text-manifest.json", "text_manifest.json"):
        cand = os.path.join(folder, name)
        if os.path.isfile(cand):
            return cand
    return ""


def _bbox(item: dict[str, Any]) -> tuple[float, float, float, float]:
    raw = item.get("bbox") or [0, 0, 0, 0]
    if isinstance(raw, dict):
        return (
            float(raw.get("x") or 0),
            float(raw.get("y") or 0),
            float(raw.get("w") or raw.get("width") or 0),
            float(raw.get("h") or raw.get("height") or 0),
        )
    vals = [float(x) for x in list(raw)[:4]]
    while len(vals) < 4:
        vals.append(0.0)
    return vals[0], vals[1], vals[2], vals[3]


def _center(box: tuple[float, float, float, float]) -> tuple[float, float]:
    return box[0] + box[2] / 2.0, box[1] + box[3] / 2.0


def _covers(item: dict[str, Any], frame: int) -> bool:
    start = int(item.get("start_frame", item.get("frame", 0)) or 0)
    end = int(item.get("end_frame", start) or start)
    return start <= frame <= end


def manifest_at(manifest: dict[str, Any], frame: int, key: str) -> list[dict[str, Any]]:
    return [item for item in (manifest.get(key) or []) if isinstance(item, dict) and _covers(item, frame)]


def significant_move(
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
    frame_w: float,
    frame_h: float,
) -> bool:
    if before is None or after is None:
        return before is not after
    b0 = _bbox(before)
    b1 = _bbox(after)
    c0 = _center(b0)
    c1 = _center(b1)
    dx = abs(c1[0] - c0[0]) / max(frame_w, 1.0)
    dy = abs(c1[1] - c0[1]) / max(frame_h, 1.0)
    if dx >= MOVE_FRAC or dy >= MOVE_FRAC:
        return True
    area0 = max(b0[2] * b0[3], 1e-6)
    area1 = max(b1[2] * b1[3], 1e-6)
    scale = (area1 / area0) ** 0.5
    if abs(scale - 1.0) >= SCALE_FRAC:
        return True
    a0 = float(before.get("angle") or before.get("rotation") or 0.0)
    a1 = float(after.get("angle") or after.get("rotation") or 0.0)
    if abs(a1 - a0) >= ROTATE_DEG:
        return True
    return False


def _bbox_area(item: dict[str, Any]) -> float:
    box = _bbox(item)
    return max(0.0, box[2]) * max(0.0, box[3])


def primary_active(items: list[dict[str, Any]]) -> dict[str, Any] | None:
    if not items:
        return None
    marked = [item for item in items if item.get("primary") or str(item.get("role") or "") in {"lyric", "hero", "subject"}]
    pool = marked or items
    return max(pool, key=_bbox_area)


def framing_verified(
    before_items: list[dict[str, Any]],
    after_items: list[dict[str, Any]],
    frame_w: float,
    frame_h: float,
) -> bool:
    # A camera/framing label is not evidence. Require a measured bbox/scale change
    # on the largest/primary active text or subject.
    return significant_move(primary_active(before_items), primary_active(after_items), frame_w, frame_h)


def scene_changed(m: dict[str, float]) -> bool:
    return float(m.get("hist") or 0) >= 0.35 or float(m.get("structure") or 0) >= max(0.12, 2.6 * float(m.get("structure_med") or 0))


def check_text_manifest(
    manifest: dict[str, Any],
    amap: dict[str, Any],
    extra_allowed: list[str] | None = None,
) -> list[dict[str, Any]]:
    misses: list[dict[str, Any]] = []
    allowed = allowed_strings(amap, extra_allowed)
    strings = [item for item in (manifest.get("strings") or []) if isinstance(item, dict)]
    lyric_sizes = [
        float(item.get("size") or 0)
        for item in strings
        if str(item.get("role") or "lyric") in {"lyric", "translation", "roman", "romanization"}
        and float(item.get("opacity") or 1) >= GHOST_OPACITY
    ]
    main_size = max(lyric_sizes) if lyric_sizes else 0.0
    allow_ghost = bool(manifest.get("allow_ghost_lyrics") or amap.get("allow_ghost_lyrics"))
    for item in strings:
        text = str(item.get("text") or "")
        role = str(item.get("role") or "")
        opacity = float(item.get("opacity") if item.get("opacity") is not None else 1.0)
        size = float(item.get("size") or 0.0)
        start = int(item.get("start_frame") or 0)
        if role in {"credit", "end_card", "end-card"} and text_allowed(text, allowed | {_norm_text(text)}):
            continue
        if not text_allowed(text, allowed) and role not in {"credit", "end_card", "end-card"}:
            misses.append({"t": None, "type": "decorative_label", "text": text, "frame": start})
            continue
        if allow_ghost:
            continue
        lyricish = role in {"", "lyric", "translation", "roman", "romanization", "ghost"}
        if lyricish and opacity < GHOST_OPACITY:
            misses.append({"t": None, "type": "ghost_lyric", "text": text, "frame": start, "opacity": opacity})
        elif lyricish and main_size > 0 and size > main_size + 1e-6 and opacity < 0.85:
            misses.append({"t": None, "type": "ghost_lyric", "text": text, "frame": start, "size": size})
    return misses


def check_hit_moves(
    manifest: dict[str, Any],
    amap: dict[str, Any],
    fps: float,
) -> list[dict[str, Any]]:
    misses: list[dict[str, Any]] = []
    frame_w = float(manifest.get("frame_w") or manifest.get("width") or 1920)
    frame_h = float(manifest.get("frame_h") or manifest.get("height") or 1080)
    events = [e for e in (amap.get("events") or []) if int(e.get("tier") or 0) >= 3]
    for fill in amap.get("fills") or []:
        rel = fill.get("release_s")
        if rel is not None:
            events.append({"t": rel, "type": "fill_release", "tier": 4})
    seen = set()
    for event in events:
        t = float(event["t"])
        key = (round(t, 3), str(event.get("type")))
        if key in seen:
            continue
        seen.add(key)
        frame = int(round(t * fps))
        before_s = manifest_at(manifest, max(0, frame - 1), "strings")
        after_s = manifest_at(manifest, frame + 1, "strings") or manifest_at(manifest, frame, "strings")
        before_u = manifest_at(manifest, max(0, frame - 1), "subjects")
        after_u = manifest_at(manifest, frame + 1, "subjects") or manifest_at(manifest, frame, "subjects")
        text_moved = framing_verified(before_s, after_s, frame_w, frame_h)
        sub_moved = framing_verified(before_u, after_u, frame_w, frame_h)
        if not (text_moved or sub_moved):
            misses.append({"t": t, "type": "background_only_hit", "tier": event.get("tier"), "event": event.get("type")})
    return misses


def ocr_frame(path: str) -> str:
    tess = shutil.which("tesseract")
    if not tess:
        return ""
    proc = subprocess.run(
        [tess, path, "stdout", "-l", "jpn+eng", "--psm", "6"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        proc = subprocess.run([tess, path, "stdout", "-l", "eng", "--psm", "6"], capture_output=True, text=True)
    return proc.stdout or ""


def ocr_spot_check(
    video: str,
    amap: dict[str, Any],
    fps: float,
    extra_allowed: list[str] | None = None,
) -> tuple[list[dict[str, Any]], str]:
    if not shutil.which("tesseract"):
        return [], "tesseract missing"
    allowed = allowed_strings(amap, extra_allowed)
    times = [float(e["t"]) for e in (amap.get("events") or []) if int(e.get("tier") or 0) >= 2]
    if not times:
        times = [0.4]
    times = times[:OCR_SAMPLE_LIMIT]
    misses: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="qa-ocr-") as tmp:
        for t in times:
            frame_path = os.path.join(tmp, f"f{int(round(t * fps)):05d}.png")
            proc = subprocess.run(
                [
                    "ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", video,
                    "-frames:v", "1", frame_path,
                ],
                capture_output=True,
            )
            if proc.returncode != 0 or not os.path.isfile(frame_path):
                continue
            text = ocr_frame(frame_path)
            for raw in re.split(r"[\n\r]+", text):
                token = raw.strip()
                if len(_norm_text(token)) < 3:
                    continue
                if text_allowed(token, allowed):
                    continue
                # Ignore OCR crumbs that are mostly punctuation or digits-only BPM-like noise only if allowed.
                if re.fullmatch(r"[\W\d_]+", token):
                    misses.append({"t": round(t, 3), "type": "ocr_unknown_text", "text": token})
                    continue
                misses.append({"t": round(t, 3), "type": "ocr_unknown_text", "text": token})
    return misses, ""


def _fill_duration(fill: dict[str, Any]) -> float:
    if fill.get("duration_s") is not None:
        return float(fill.get("duration_s") or 0.0)
    start = float(fill.get("start") or fill.get("start_s") or 0.0)
    end = float(fill.get("end") or fill.get("end_s") or start)
    return max(0.0, end - start)


def is_true_burst(fill: dict[str, Any]) -> bool:
    return str(fill.get("kind") or "") == "burst" or _fill_duration(fill) <= BURST_MAX_S + 1e-6


def burst_spans(amap: dict[str, Any]) -> list[tuple[float, float]]:
    spans = []
    for fill in amap.get("fills") or amap.get("drum_bursts") or []:
        if not is_true_burst(fill):
            continue
        start = float(fill.get("start") or fill.get("start_s") or 0.0)
        end = float(fill.get("end") or fill.get("end_s") or start)
        spans.append((start, end))
    return spans


def in_spans(t: float, spans: list[tuple[float, float]]) -> bool:
    return any(a - 1e-6 <= t <= b + 1e-6 for a, b in spans)


def section_level(amap: dict[str, Any], t: float) -> str:
    sections = list(amap.get("sections") or [])
    max_e = max((float(s.get("energy") or 0.0) for s in sections), default=0.0)
    for sec in sections:
        if float(sec.get("start") or 0) - 1e-6 <= t <= float(sec.get("end") or 0) + 1e-6:
            level = str(sec.get("energy_level") or "")
            if level in {"calm", "mid", "peak"}:
                return level
            label = str(sec.get("label") or "")
            if label in {"drop", "peak", "chorus"}:
                return "peak"
            if label == "buildup":
                return "mid"
            if label in {"intro", "verse", "bridge", "breakdown", "outro"}:
                return "calm"
            energy = float(sec.get("energy") or 0.0)
            if max_e > 0 and energy >= 0.75 * max_e:
                return "peak"
            if max_e > 0 and energy <= 0.45 * max_e:
                return "calm"
            return "mid"
    return "mid"


def t3_cap_per_bar(level: str) -> float:
    if level == "calm":
        return 0.5
    if level == "peak":
        return 4.0
    return 1.0


def visual_cuts(
    mad: Any,
    layout: Any,
    hist: Any,
    structure: Any,
    fps: float,
) -> list[int]:
    cuts: list[int] = []
    for i in range(1, len(mad)):
        m = measure_at(mad, layout, hist, i / fps, fps, structure)
        if hit_t3(
            m["mad"], m["layout"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"], m["hist"]
        ) or hit_t4(
            m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]
        ):
            if not cuts or i - cuts[-1] > 2:
                cuts.append(i)
    return cuts


def check_pacing(
    cuts: list[int],
    amap: dict[str, Any],
    fps: float,
) -> list[dict[str, Any]]:
    misses: list[dict[str, Any]] = []
    bursts = burst_spans(amap)
    times = [c / fps for c in cuts]
    for a, b in zip(times, times[1:]):
        dt = b - a
        mid = 0.5 * (a + b)
        if in_spans(mid, bursts) or in_spans(a, bursts) or in_spans(b, bursts):
            continue
        if dt < STROBE_S - 1e-6:
            misses.append({"t": round(a, 3), "type": "strobe", "tier": 3, "dt": round(dt, 3)})
        min_shot = MIN_SHOT_BEATS * beat_len(amap, a)
        if dt + 1e-6 < min_shot:
            misses.append({"t": round(a, 3), "type": "short_shot", "tier": 3, "dt": round(dt, 3), "min_shot": round(min_shot, 3)})
    sections = list(amap.get("sections") or [])
    if not sections:
        duration = (times[-1] if times else 0.0) + 1.0
        sections = [{"start": 0.0, "end": duration, "label": "", "energy": 0.5, "energy_level": "mid"}]
    downs = [float(x) for x in (amap.get("downbeats") or [])]
    for sec in sections:
        start = float(sec.get("start") or 0.0)
        end = float(sec.get("end") or start)
        span = max(end - start, 1e-3)
        level = section_level(amap, 0.5 * (start + end))
        if len(downs) >= 2:
            bar = median([downs[i + 1] - downs[i] for i in range(len(downs) - 1)]) or 2.0
        else:
            bar = 4.0 * beat_len(amap, start)
        n_bars = max(span / max(bar, 1e-3), 0.25)
        n_cuts = sum(1 for t in times if start - 1e-6 <= t <= end + 1e-6 and not in_spans(t, bursts))
        cap = t3_cap_per_bar(level) * n_bars
        if n_cuts > cap * CUT_DENSITY_SLACK + 1.0:
            misses.append(
                {
                    "t": round(start, 3),
                    "type": "cut_density",
                    "tier": 3,
                    "level": level,
                    "cuts": n_cuts,
                    "cap": round(cap, 3),
                }
            )
    return misses


def check_subject_teleports(
    manifest: dict[str, Any],
    amap: dict[str, Any],
    fps: float,
) -> list[dict[str, Any]]:
    misses: list[dict[str, Any]] = []
    subjects = [item for item in (manifest.get("subjects") or []) if isinstance(item, dict)]
    if len(subjects) < 2:
        return misses
    frame_w = float(manifest.get("frame_w") or manifest.get("width") or 1920)
    hard = []
    for event in amap.get("events") or []:
        typ = str(event.get("type") or "")
        if typ in {"drop", "section", "gap_shot", "vocal_chop", "untranscribed_vocal", "chart_kiai"} or (
            typ == "fill_hit" and in_spans(float(event["t"]), burst_spans(amap))
        ):
            hard.append(float(event["t"]))
    ordered = sorted(subjects, key=lambda s: int(s.get("start_frame", s.get("frame", 0)) or 0))
    for prev, cur in zip(ordered, ordered[1:]):
        f0 = int(prev.get("end_frame", prev.get("start_frame", 0)) or 0)
        f1 = int(cur.get("start_frame", cur.get("frame", 0)) or 0)
        if f1 - f0 > 2:
            continue
        c0 = _center(_bbox(prev))
        c1 = _center(_bbox(cur))
        dx = abs(c1[0] - c0[0]) / max(frame_w, 1.0)
        t = f1 / max(fps, 1.0)
        if dx >= TELEPORT_FRAC and not any(abs(t - h) <= 2.0 / fps for h in hard):
            misses.append({"t": round(t, 3), "type": "subject_teleport", "tier": 3, "dx": round(dx, 3)})
    return misses


def qa_map(
    frames: Any,
    amap: dict[str, Any],
    fps: float,
    manifest: dict[str, Any] | None = None,
    extra_allowed: list[str] | None = None,
) -> dict[str, Any]:
    import numpy as np

    mad, layout, hist, structure = features(frames)
    misses: list[dict[str, Any]] = []
    events = list(amap.get("events") or [])
    required = [e for e in events if int(e.get("tier") or 0) >= 3]
    for event in required:
        m = measure_at(mad, layout, hist, float(event["t"]), fps, structure)
        if not event_hits(int(event["tier"]), m):
            misses.append(
                {
                    "t": event["t"],
                    "type": event.get("type"),
                    "tier": event.get("tier"),
                    "mad": round(m["mad"], 3),
                    "layout": round(m["layout"], 3),
                    "hist": round(m["hist"], 3),
                    "structure": round(m["structure"], 3),
                    "mad_med": round(m["mad_med"], 3),
                    "layout_med": round(m["layout_med"], 3),
                }
            )
    for fill in amap.get("fills") or amap.get("drum_bursts") or []:
        hits = [float(t) for t in (fill.get("hits") or [])]
        burst = is_true_burst(fill)
        hit_ok = []
        for t in hits:
            m = measure_at(mad, layout, hist, t, fps, structure)
            if burst:
                hit_ok.append(
                    hit_t3(
                        m["mad"], m["layout"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"], m["hist"]
                    )
                    or hit_t4(
                        m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]
                    )
                )
            else:
                hit_ok.append(hit_t2(m["mad"], m["mad_med"]) or hit_t3(
                    m["mad"], m["layout"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"], m["hist"]
                ))
        if hits:
            ratio = sum(1 for x in hit_ok if x) / len(hit_ok)
            consec_miss = any((not hit_ok[i]) and (not hit_ok[i + 1]) for i in range(len(hit_ok) - 1))
            if ratio < 0.80 or consec_miss:
                misses.append(
                    {
                        "t": hits[0],
                        "type": "fill_coverage",
                        "tier": 3 if burst else 2,
                        "ratio": round(ratio, 3),
                        "kind": "burst" if burst else "fill",
                    }
                )
        rel = fill.get("release_s")
        if rel is not None:
            # Release must land a world/scene change on release_s within ±1 frame.
            hit = False
            m = measure_at(mad, layout, hist, float(rel), fps, structure)
            for df in (-1, 0, 1):
                mm = measure_at(mad, layout, hist, float(rel) + df / fps, fps, structure)
                if scene_changed(mm) and (
                    hit_t3(
                        mm["mad"], mm["layout"], mm["mad_med"], mm["layout_med"], mm["structure"], mm["structure_med"], mm["hist"]
                    )
                    or hit_t4(
                        mm["mad"], mm["layout"], mm["hist"], mm["mad_med"], mm["layout_med"], mm["structure"], mm["structure_med"]
                    )
                ):
                    hit = True
                    m = mm
                    break
            if not hit:
                misses.append({"t": rel, "type": "fill_release", "tier": 4, "mad": round(m["mad"], 3), "layout": round(m["layout"], 3), "hist": round(m["hist"], 3)})
    anticipation = [
        float(e["t"])
        for e in events
        if e.get("anticipation") or str(e.get("type") or "") == "anticipation"
    ]
    for drop in amap.get("drop_downbeats") or []:
        t = float(drop["t"] if isinstance(drop, dict) else drop)
        m = measure_at(mad, layout, hist, t, fps, structure)
        if not hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]):
            misses.append({"t": t, "type": "drop", "tier": 4, "mad": round(m["mad"], 3), "layout": round(m["layout"], 3)})
        window = max(1.0, beat_len(amap, t))
        pre = int(round((t - window) * fps))
        drop_f = int(round(t * fps))
        for f in range(max(1, pre), max(1, drop_f - 1)):
            mm = measure_at(mad, layout, hist, f / fps, fps, structure)
            if hit_t4(mm["mad"], mm["layout"], mm["hist"], mm["mad_med"], mm["layout_med"], mm["structure"], mm["structure_med"]):
                tt = f / fps
                if any(abs(tt - a) <= 2.0 / fps for a in anticipation):
                    continue
                misses.append({"t": round(tt, 3), "type": "early_drop_t4", "tier": 4})
                break
    gap_spans = []
    for gap in list(amap.get("gaps") or []) + list(amap.get("audio_gaps") or []):
        gap_spans.append((float(gap["start_s"]), float(gap["end_s"])))
        if gap.get("next_hit_s") is not None:
            m = measure_at(mad, layout, hist, float(gap["next_hit_s"]), fps, structure)
            if not hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]):
                misses.append({"t": gap["next_hit_s"], "type": "gap_shot", "tier": 4})
        i0 = max(1, int(round(float(gap["start_s"]) * fps)))
        i1 = min(len(mad), int(round(float(gap["end_s"]) * fps)))
        if i1 > i0 and float(max(mad[i] for i in range(i0, i1))) > 8.0:
            misses.append({"t": gap["start_s"], "type": "gap_motion", "tier": 0})
    freeze_run = 0
    low_run = 0
    freeze_limit = max(1, int(round(FREEZE_S * fps)))
    warnings: list[dict[str, Any]] = []
    for i in range(1, len(mad)):
        t = i / fps
        in_gap = any(a - 1e-6 <= t <= b + 1e-6 for a, b in gap_spans)
        mad_i = float(mad[i])
        if (not in_gap) and mad_i < IDENTICAL_MAD:
            freeze_run += 1
            low_run = 0
            if freeze_run > freeze_limit:
                misses.append({"t": round(t, 3), "type": "freeze", "tier": 0})
                freeze_run = 0
        elif (not in_gap) and mad_i < STATIC_MAD:
            low_run += 1
            freeze_run = 0
            if low_run > freeze_limit:
                misses.append({"t": round(t, 3), "type": "low_motion", "tier": 0})
                warnings.append({"t": round(t, 3), "type": "low_motion", "mad": round(mad_i, 3)})
                low_run = 0
        else:
            freeze_run = 0
            low_run = 0
    visual_cut_frames = visual_cuts(mad, layout, hist, structure, fps)
    misses.extend(check_pacing(visual_cut_frames, amap, fps))
    for buildup in amap.get("buildups") or []:
        start = float(buildup["start"])
        end = float(buildup["end"])
        n_win = 4
        cuts: list[float] = []
        motion: list[float] = []
        bright: list[float] = []
        contrast: list[float] = []
        for w in range(n_win):
            a = start + (end - start) * w / n_win
            b = start + (end - start) * (w + 1) / n_win
            i0 = max(1, int(round(a * fps)))
            i1 = min(len(mad), max(i0 + 1, int(round(b * fps))))
            sl_l = [float(layout[i]) for i in range(i0, i1)]
            sl_m = [float(mad[i]) for i in range(i0, i1)]
            sl_f = frames[i0:i1]
            cuts.append(sum(1 for v in sl_l if v >= 0.18) / max(len(sl_l), 1))
            motion.append(sum(sl_m) / max(len(sl_m), 1))
            if len(sl_f):
                bright.append(float(np.mean(sl_f)))
                contrast.append(float(np.std(sl_f)))
            else:
                bright.append(0.0)
                contrast.append(0.0)
        if not (ramp_ok(cuts) or ramp_ok(motion) or ramp_ok(bright) or ramp_ok(contrast)):
            misses.append({"t": start, "type": "buildup_ramp", "tier": 2})
    visual_t4 = []
    for i in range(1, len(mad)):
        mm = measure_at(mad, layout, hist, i / fps, fps, structure)
        if hit_t4(mm["mad"], mm["layout"], mm["hist"], mm["mad_med"], mm["layout_med"], mm["structure"], mm["structure_med"]):
            visual_t4.append(i)
    for event in events:
        if int(event.get("tier") or 0) < 4:
            continue
        f = int(round(float(event["t"]) * fps))
        if not visual_t4:
            continue
        nearest = min(visual_t4, key=lambda x: abs(x - f))
        delta = nearest - f
        if delta <= -2 and delta >= -8:
            misses.append({"t": event["t"], "type": "early_t4", "tier": 4, "delta_frames": delta})
        elif abs(delta) > 1 and not any(abs(v - f) <= 1 for v in visual_t4):
            misses.append({"t": event["t"], "type": "late_or_missing_t4", "tier": 4, "delta_frames": delta})
    syllables = syllable_times(amap)
    tied: list[tuple[float, str]] = []
    for event in events:
        et = float(event["t"])
        lyric = str(event.get("lyric") or "")
        if str(event.get("type") or "") == "lyric" or lyric:
            tied.append((et, lyric))
            continue
        for st, text in syllables:
            if abs(st - et) <= 2.0 / fps:
                tied.append((et, text))
                break
    if not tied:
        tied = syllables
    for t, _text in tied:
        f = int(round(t * fps))
        ok = False
        for df in range(-2, 3):
            idx = f + df
            if 0 <= idx < len(frames) and lyric_readable(frames[idx]):
                ok = True
                break
        if not ok:
            misses.append({"t": round(t, 3), "type": "lyric_unreadable", "tier": 2})
    lyrics_present = bool(amap.get("lyrics") or syllables)
    if lyrics_present and manifest is None:
        misses.append({"t": 0.0, "type": "text_manifest_missing", "tier": 0})
    if manifest is not None:
        misses.extend(check_text_manifest(manifest, amap, extra_allowed))
        misses.extend(check_hit_moves(manifest, amap, fps))
        misses.extend(check_subject_teleports(manifest, amap, fps))
    return {
        "ok": not misses,
        "misses": misses,
        "warnings": warnings,
        "n_events": len(events),
        "n_required": len(required),
        "n_cuts": len(visual_cut_frames),
        "median_mad": round(median([float(x) for x in mad[1:]]), 3),
        "median_layout": round(median([float(x) for x in layout[1:]]), 3),
        "median_structure": round(median([float(x) for x in structure[1:]]), 3),
        "manifest": bool(manifest),
    }


def self_test() -> None:
    import numpy as np

    n = 60
    frames = np.full((n, H, W), 40, dtype=np.float32)
    frames[10] = 42
    frames[30:] = 200
    mad, layout, hist, structure = features(frames)
    m_cut = measure_at(mad, layout, hist, 30 / 30.0, 30.0, structure)
    m_pulse = measure_at(mad, layout, hist, 10 / 30.0, 30.0, structure)
    if not hit_t4(
        m_cut["mad"], m_cut["layout"], m_cut["hist"], m_cut["mad_med"], m_cut["layout_med"], m_cut["structure"], m_cut["structure_med"]
    ):
        die("self-test: hard cut was not a T4 hit")
    if hit_t4(
        m_pulse["mad"],
        m_pulse["layout"],
        m_pulse["hist"],
        m_pulse["mad_med"],
        m_pulse["layout_med"],
        m_pulse["structure"],
        m_pulse["structure_med"],
    ):
        die("self-test: pulse counted as T4")
    if hit_t3(
        m_pulse["mad"],
        m_pulse["layout"],
        m_pulse["mad_med"],
        m_pulse["layout_med"],
        m_pulse["structure"],
        m_pulse["structure_med"],
        m_pulse["hist"],
    ) and m_pulse["layout"] < 0.25:
        die("self-test: pulse counted as T3 without layout change")
    slide = np.full((n, H, W), 25, dtype=np.float32)
    slide[:, 15:75, 20:90] = 80
    slide[10:, 15:75, 20:90] = 160
    mad_s, layout_s, hist_s, structure_s = features(slide)
    m_slide = measure_at(mad_s, layout_s, hist_s, 10 / 30.0, 30.0, structure_s)
    if hit_t3(
        m_slide["mad"],
        m_slide["layout"],
        m_slide["mad_med"],
        m_slide["layout_med"],
        m_slide["structure"],
        m_slide["structure_med"],
        m_slide["hist"],
    ) or hit_t4(
        m_slide["mad"],
        m_slide["layout"],
        m_slide["hist"],
        m_slide["mad_med"],
        m_slide["layout_med"],
        m_slide["structure"],
        m_slide["structure_med"],
    ):
        die("self-test: panel slide counted as T3/T4")
    print("self-test: ok")


def main() -> None:
    args = parse_args()
    if args.self_test:
        self_test()
        return
    if not args.video or not os.path.isfile(args.video):
        die("--video is required")
    if not args.audio_map or not os.path.isfile(args.audio_map):
        die("--audio-map is required")
    with open(args.audio_map, encoding="utf-8") as f:
        amap = json.load(f)
    editor_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "editor")
    if editor_dir not in sys.path:
        sys.path.insert(0, editor_dir)
    try:
        import apply_edits  # noqa: E402

        amap = apply_edits.load_map_for_pipeline(args.audio_map)
    except Exception as exc:
        print(f"qa_sync: editor merge skipped ({exc})", file=sys.stderr)
    frames = decode_gray(args.video, args.fps)
    manifest_path = find_manifest(args.video, args.text_manifest)
    manifest = load_manifest(manifest_path) if manifest_path and os.path.isfile(manifest_path) else None
    extra = list(args.allow_text or [])
    report = qa_map(frames, amap, args.fps, manifest=manifest, extra_allowed=extra)
    if not args.skip_ocr:
        ocr_misses, ocr_skip = ocr_spot_check(args.video, amap, args.fps, extra)
        if ocr_skip:
            report["ocr"] = ocr_skip
        else:
            report["ocr"] = "ok" if not ocr_misses else "miss"
            report["misses"].extend(ocr_misses)
            report["ok"] = not report["misses"]
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, separators=(",", ":"), ensure_ascii=True)
    print(f"qa: {'ok' if report['ok'] else 'miss'} misses={len(report['misses'])} wrote={args.out}")
    if not report["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
