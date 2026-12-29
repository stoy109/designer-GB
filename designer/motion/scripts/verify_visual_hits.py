#!/usr/bin/env python3
"""Score music-video frames against event times with a scene-cut hit threshold."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any


HIT_FLOOR = 12.0
HIT_BASELINE_MULT = 3.0
BASELINE_WINDOW_S = 1.0


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Verify scene-cut visual hits at drum-burst, gap, chop, and release times."
    )
    p.add_argument("--video", default="", help="rendered MP4 or other ffmpeg-readable video")
    p.add_argument("--frames-dir", default="", help="directory of numbered PNG/JPEG frames")
    p.add_argument("--audio-map", default="", help="audio-map.json with drum_bursts / event_table")
    p.add_argument("--events", default="", help="optional JSON list of event times in seconds")
    p.add_argument("--fps", type=float, default=30.0, help="timeline fps")
    p.add_argument("--self-test", action="store_true", help="run synthetic hit/miss checks")
    return p.parse_args()


def mean_abs_diff(a: bytes, b: bytes) -> float:
    n = min(len(a), len(b))
    if n <= 0:
        return 0.0
    total = 0
    for i in range(n):
        total += abs(a[i] - b[i])
    return total / float(n)


def median(xs: list[float]) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    m = len(s) // 2
    if len(s) % 2:
        return s[m]
    return 0.5 * (s[m - 1] + s[m])


def hit_threshold(baseline: float) -> float:
    return max(HIT_FLOOR, HIT_BASELINE_MULT * float(baseline))


def frame_diffs(frames: list[bytes]) -> list[float]:
    diffs = [0.0]
    for i in range(1, len(frames)):
        diffs.append(mean_abs_diff(frames[i - 1], frames[i]))
    return diffs


def local_baseline(diffs: list[float], idx: int, fps: float) -> float:
    radius = max(1, int(round(BASELINE_WINDOW_S * fps)))
    lo = max(1, idx - radius)
    hi = min(len(diffs), idx + radius + 1)
    vals = [diffs[i] for i in range(lo, hi) if abs(i - idx) > 1]
    return median(vals)


def is_visual_hit(diffs: list[float], idx: int, fps: float) -> tuple[bool, float, float]:
    if idx <= 0 or idx >= len(diffs):
        return False, 0.0, HIT_FLOOR
    diff = diffs[idx]
    baseline = local_baseline(diffs, idx, fps)
    thresh = hit_threshold(baseline)
    return diff >= thresh, diff, thresh


def event_times_from_map(amap: dict[str, Any]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for burst in amap.get("drum_bursts") or []:
        for hit in burst.get("hits") or []:
            events.append({"t": float(hit), "kind": "drum-burst"})
        release = burst.get("release_s")
        if release is not None:
            events.append({"t": float(release), "kind": "burst-release"})
    for row in amap.get("event_table") or []:
        kind = str(row.get("type") or "")
        if kind in {"drum-burst", "gap", "hit", "untranscribed-vocal", "vocal-chop/sample"}:
            events.append({"t": float(row["t"]), "kind": kind})
        if kind == "gap" and row.get("next_hit_s") is not None:
            events.append({"t": float(row["next_hit_s"]), "kind": "gap-hit"})
    uniq: dict[tuple[float, str], dict[str, Any]] = {}
    for item in events:
        key = (round(float(item["t"]), 3), str(item["kind"]))
        uniq[key] = {"t": round(float(item["t"]), 3), "kind": item["kind"]}
    return sorted(uniq.values(), key=lambda item: (item["t"], item["kind"]))


def load_gray_frames_from_dir(path: str, width: int = 160, height: int = 90) -> list[bytes]:
    names = sorted(
        name
        for name in os.listdir(path)
        if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
    )
    if not names:
        die(f"no frames in {path}")
    frames: list[bytes] = []
    for name in names:
        frames.append(decode_gray(os.path.join(path, name), width, height))
    return frames


def decode_gray(src: str, width: int, height: int) -> bytes:
    ffmpeg = "ffmpeg"
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        src,
        "-vf",
        f"scale={width}:{height},format=gray",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        die(f"ffmpeg failed to decode {src}: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout


def load_gray_frames_from_video(path: str, fps: float, width: int = 160, height: int = 90) -> list[bytes]:
    ffmpeg = "ffmpeg"
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        path,
        "-vf",
        f"fps={fps},scale={width}:{height},format=gray",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or not proc.stdout:
        die(f"ffmpeg failed to decode {path}: {proc.stderr.decode('utf-8', 'replace').strip()}")
    frame_size = width * height
    raw = proc.stdout
    if len(raw) < frame_size:
        die(f"no frames decoded from {path}")
    return [raw[i : i + frame_size] for i in range(0, len(raw) - frame_size + 1, frame_size)]


def score_events(frames: list[bytes], events: list[dict[str, Any]], fps: float) -> dict[str, Any]:
    diffs = frame_diffs(frames)
    hits: list[dict[str, Any]] = []
    misses: list[dict[str, Any]] = []
    for event in events:
        t = float(event["t"])
        idx = int(round(t * fps))
        ok = False
        best = {"diff": 0.0, "threshold": HIT_FLOOR, "frame": idx}
        for cand in (idx - 1, idx, idx + 1):
            hit, diff, thresh = is_visual_hit(diffs, cand, fps)
            if diff >= best["diff"]:
                best = {"diff": round(diff, 3), "threshold": round(thresh, 3), "frame": cand}
            if hit:
                ok = True
        row = {
            "t": round(t, 3),
            "kind": event.get("kind") or "hit",
            "frame": best["frame"],
            "diff": best["diff"],
            "threshold": best["threshold"],
        }
        if ok:
            hits.append(row)
        else:
            misses.append(row)
    return {
        "hits": hits,
        "misses": misses,
        "hit_count": len(hits),
        "miss_count": len(misses),
        "event_count": len(events),
    }


def solid_frame(value: int, size: int = 160 * 90) -> bytes:
    return bytes([max(0, min(255, int(value)))] * size)


def run_self_test() -> None:
    fps = 30.0
    frames = [solid_frame(40 + (i % 3)) for i in range(90)]
    # scene cut at 1.000s
    for i in range(30, 90):
        frames[i] = solid_frame(180 + (i % 3))
    # pulse/recolor at 2.000s: mean abs diff ~3, below the hit floor
    frames[60] = solid_frame(183)
    events = [
        {"t": 1.0, "kind": "drum-burst"},
        {"t": 2.0, "kind": "drum-burst"},
        {"t": 1.5, "kind": "burst-release"},
    ]
    report = score_events(frames, events, fps)
    hit_times = {row["t"] for row in report["hits"]}
    miss_times = {row["t"] for row in report["misses"]}
    if 1.0 not in hit_times:
        die(f"self-test expected a scene-cut hit at 1.0s, got {report}")
    if 2.0 not in miss_times:
        die(f"self-test expected a pulse/recolor miss at 2.0s, got {report}")
    if 1.5 not in miss_times:
        die(f"self-test expected a held-scene miss at 1.5s, got {report}")
    weak = [3.0] * 20
    if hit_threshold(median(weak[1:])) < HIT_FLOOR:
        die("self-test threshold fell below the floor")
    print("self-test: ok")


def main() -> None:
    args = parse_args()
    if args.self_test:
        run_self_test()
        return
    events: list[dict[str, Any]] = []
    if args.audio_map:
        with open(args.audio_map, encoding="utf-8") as f:
            events.extend(event_times_from_map(json.load(f)))
    if args.events:
        with open(args.events, encoding="utf-8") as f:
            raw = json.load(f)
        items = raw if isinstance(raw, list) else raw.get("events") or []
        for item in items:
            if isinstance(item, dict):
                events.append({"t": float(item["t"]), "kind": str(item.get("kind") or "hit")})
            else:
                events.append({"t": float(item), "kind": "hit"})
    if not events:
        die("provide --audio-map or --events")
    if args.frames_dir:
        frames = load_gray_frames_from_dir(args.frames_dir)
    elif args.video:
        frames = load_gray_frames_from_video(args.video, args.fps)
    else:
        die("provide --video or --frames-dir")
    report = score_events(frames, events, args.fps)
    print(
        f"visual_hits: {report['hit_count']}/{report['event_count']} "
        f"misses={report['miss_count']}"
    )
    for row in report["misses"]:
        print(
            f"miss t={row['t']} kind={row['kind']} frame={row['frame']} "
            f"diff={row['diff']} threshold={row['threshold']}"
        )
    if report["misses"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
