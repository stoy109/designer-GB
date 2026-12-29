#!/usr/bin/env python3
"""Strict audio-to-visual QA. Thresholds are fixed; builders may not override them."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any

W, H = 160, 90
FPS_DEFAULT = 30.0
FREEZE_S = 0.25
STATIC_MAD = 1.2


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Score a render against audio-map events[] with fixed local-median thresholds.")
    p.add_argument("--video", default="", help="rendered MP4")
    p.add_argument("--audio-map", default="", help="audio-map.json")
    p.add_argument("--out", default="qa_report.json", help="qa_report.json path")
    p.add_argument("--fps", type=float, default=FPS_DEFAULT, help="decode fps")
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


def features(frames: Any) -> tuple[Any, Any, Any]:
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
    prev = None
    for i in range(n):
        h, _ = np.histogram(frames[i], bins=16, range=(0, 255))
        h = h.astype(np.float32)
        h /= max(float(h.sum()), 1.0)
        if prev is not None:
            hist[i] = 0.5 * float(np.abs(h - prev).sum())
        prev = h
    return mad, layout, hist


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


def hit_t4(mad: float, layout: float, hist: float, mad_med: float, lay_med: float) -> bool:
    return (
        layout >= max(0.45, 3.0 * lay_med)
        or hist >= 0.6
        or mad >= max(30.0, 4.0 * mad_med)
    )


def hit_t3(mad: float, layout: float, mad_med: float, lay_med: float) -> bool:
    return layout >= max(0.25, 2.5 * lay_med) or mad >= max(12.0, 3.0 * mad_med)


def hit_t2(mad: float, mad_med: float) -> bool:
    return mad >= max(6.0, 2.0 * mad_med)


def measure_at(mad: Any, layout: Any, hist: Any, t: float, fps: float) -> dict[str, float]:
    idx = int(round(float(t) * fps))
    idx = min(max(idx, 1), len(mad) - 1)
    return {
        "frame": idx,
        "mad": window_max(mad, idx),
        "layout": window_max(layout, idx),
        "hist": window_max(hist, idx),
        "mad_med": local_median(mad, idx, fps),
        "layout_med": local_median(layout, idx, fps),
    }


def event_hits(tier: int, m: dict[str, float]) -> bool:
    if tier >= 4:
        return hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"])
    if tier == 3:
        return hit_t3(m["mad"], m["layout"], m["mad_med"], m["layout_med"])
    if tier == 2:
        return hit_t2(m["mad"], m["mad_med"])
    return True


def qa_map(frames: Any, amap: dict[str, Any], fps: float) -> dict[str, Any]:
    mad, layout, hist = features(frames)
    misses: list[dict[str, Any]] = []
    events = list(amap.get("events") or [])
    required = [e for e in events if int(e.get("tier") or 0) >= 3]
    for event in required:
        m = measure_at(mad, layout, hist, float(event["t"]), fps)
        if not event_hits(int(event["tier"]), m):
            misses.append(
                {
                    "t": event["t"],
                    "type": event.get("type"),
                    "tier": event.get("tier"),
                    "mad": round(m["mad"], 3),
                    "layout": round(m["layout"], 3),
                    "hist": round(m["hist"], 3),
                    "mad_med": round(m["mad_med"], 3),
                    "layout_med": round(m["layout_med"], 3),
                }
            )
    for fill in amap.get("fills") or amap.get("drum_bursts") or []:
        hits = [float(t) for t in (fill.get("hits") or [])]
        hit_ok = []
        for t in hits:
            m = measure_at(mad, layout, hist, t, fps)
            hit_ok.append(hit_t3(m["mad"], m["layout"], m["mad_med"], m["layout_med"]) or hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"]))
        if hits:
            ratio = sum(1 for x in hit_ok if x) / len(hit_ok)
            consec_miss = any((not hit_ok[i]) and (not hit_ok[i + 1]) for i in range(len(hit_ok) - 1))
            if ratio < 0.80 or consec_miss:
                misses.append({"t": hits[0], "type": "fill_coverage", "tier": 3, "ratio": round(ratio, 3)})
        rel = fill.get("release_s")
        if rel is not None:
            m = measure_at(mad, layout, hist, float(rel), fps)
            if not (hit_t3(m["mad"], m["layout"], m["mad_med"], m["layout_med"]) or hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"])):
                misses.append({"t": rel, "type": "fill_release", "tier": 3, "mad": round(m["mad"], 3), "layout": round(m["layout"], 3)})
    for drop in amap.get("drop_downbeats") or []:
        t = float(drop["t"] if isinstance(drop, dict) else drop)
        m = measure_at(mad, layout, hist, t, fps)
        if not hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"]):
            misses.append({"t": t, "type": "drop", "tier": 4, "mad": round(m["mad"], 3), "layout": round(m["layout"], 3)})
        pre = int(round((t - 1.0) * fps))
        drop_f = int(round(t * fps))
        for f in range(max(1, pre), max(1, drop_f - 1)):
            mm = {
                "mad": float(mad[f]),
                "layout": float(layout[f]),
                "hist": float(hist[f]),
                "mad_med": local_median(mad, f, fps),
                "layout_med": local_median(layout, f, fps),
            }
            if hit_t4(mm["mad"], mm["layout"], mm["hist"], mm["mad_med"], mm["layout_med"]):
                misses.append({"t": round(f / fps, 3), "type": "early_drop_t4", "tier": 4})
                break
    gap_spans = []
    for gap in list(amap.get("gaps") or []) + list(amap.get("audio_gaps") or []):
        gap_spans.append((float(gap["start_s"]), float(gap["end_s"])))
        if gap.get("next_hit_s") is not None:
            m = measure_at(mad, layout, hist, float(gap["next_hit_s"]), fps)
            if not hit_t4(m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"]):
                misses.append({"t": gap["next_hit_s"], "type": "gap_shot", "tier": 4})
        i0 = max(1, int(round(float(gap["start_s"]) * fps)))
        i1 = min(len(mad), int(round(float(gap["end_s"]) * fps)))
        if i1 > i0 and float(max(mad[i] for i in range(i0, i1))) > 8.0:
            misses.append({"t": gap["start_s"], "type": "gap_motion", "tier": 0})
    # freeze outside gaps
    run = 0
    freeze_limit = max(1, int(round(FREEZE_S * fps)))
    for i in range(1, len(mad)):
        t = i / fps
        in_gap = any(a - 1e-6 <= t <= b + 1e-6 for a, b in gap_spans)
        if (not in_gap) and float(mad[i]) < STATIC_MAD:
            run += 1
            if run > freeze_limit:
                misses.append({"t": round(t, 3), "type": "freeze", "tier": 0})
                run = 0
        else:
            run = 0
    for buildup in amap.get("buildups") or []:
        start = float(buildup["start"])
        end = float(buildup["end"])
        mid = 0.5 * (start + end)
        def rate(a: float, b: float) -> float:
            i0 = max(1, int(round(a * fps)))
            i1 = min(len(mad), max(i0 + 1, int(round(b * fps))))
            sl = [float(layout[i]) for i in range(i0, i1)]
            return sum(sl) / len(sl) if sl else 0.0
        if rate(mid, end) <= rate(start, mid):
            misses.append({"t": start, "type": "buildup_ramp", "tier": 2})
    # early/late T4: nearest visual T4 within +-1 frame; flag 2-8 frames early
    visual_t4 = []
    for i in range(1, len(mad)):
        mm = {
            "mad": float(mad[i]),
            "layout": float(layout[i]),
            "hist": float(hist[i]),
            "mad_med": local_median(mad, i, fps),
            "layout_med": local_median(layout, i, fps),
        }
        if hit_t4(mm["mad"], mm["layout"], mm["hist"], mm["mad_med"], mm["layout_med"]):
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
    return {
        "ok": not misses,
        "misses": misses,
        "n_events": len(events),
        "n_required": len(required),
        "median_mad": round(median([float(x) for x in mad[1:]]), 3),
        "median_layout": round(median([float(x) for x in layout[1:]]), 3),
    }


def self_test() -> None:
    import numpy as np

    n = 60
    frames = np.full((n, H, W), 40, dtype=np.float32)
    # tiny pulse at frame 10 should not count as T4
    frames[10] = 42
    # hard cut at frame 30
    frames[30:] = 200
    mad, layout, hist = features(frames)
    m_cut = measure_at(mad, layout, hist, 30 / 30.0, 30.0)
    m_pulse = measure_at(mad, layout, hist, 10 / 30.0, 30.0)
    if not hit_t4(m_cut["mad"], m_cut["layout"], m_cut["hist"], m_cut["mad_med"], m_cut["layout_med"]):
        die("self-test: hard cut was not a T4 hit")
    if hit_t4(m_pulse["mad"], m_pulse["layout"], m_pulse["hist"], m_pulse["mad_med"], m_pulse["layout_med"]):
        die("self-test: pulse counted as T4")
    if hit_t3(m_pulse["mad"], m_pulse["layout"], m_pulse["mad_med"], m_pulse["layout_med"]) and m_pulse["layout"] < 0.25:
        die("self-test: pulse counted as T3 without layout change")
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
    frames = decode_gray(args.video, args.fps)
    report = qa_map(frames, amap, args.fps)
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
