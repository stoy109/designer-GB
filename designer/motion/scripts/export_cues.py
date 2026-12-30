#!/usr/bin/env python3
"""Export audio-map cues to CSV, Remotion, Lottie, Kdenlive, CSS, or SRT."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from typing import Any


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_fps(value: str) -> float:
    s = str(value).strip()
    if "/" in s:
        a, b = s.split("/", 1)
        return float(a) / float(b)
    return float(s)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Convert audio-map.json into editor cue formats.")
    p.add_argument("audio_map", help="path to audio-map.json")
    p.add_argument(
        "--format",
        default="csv",
        choices=("csv", "remotion", "lottie", "kdenlive", "css", "srt", "all"),
        help="export format",
    )
    p.add_argument("--out", default="", help="output path (directory when --format all)")
    p.add_argument("--fps", default="30", help="timeline fps, including fractions like 30000/1001")
    p.add_argument("--offset", type=float, default=0.0, help="timeline offset in seconds")
    p.add_argument("--trim-start", type=float, default=0.0, help="source trim start in seconds")
    p.add_argument("--playback-rate", type=float, default=1.0, help="playback rate")
    p.add_argument("--include-beats", action="store_true", help="include every beat (default: sections + downbeats)")
    p.add_argument("--include-onsets", action="store_true", help="include onsets")
    p.add_argument("--include-lyrics", action="store_true", default=True, help="include lyric line/word cues")
    p.add_argument("--no-lyrics", action="store_true", help="omit lyric cues")
    return p.parse_args()


def timeline_time(source_time: float, offset: float, trim_start: float, rate: float) -> float:
    if rate == 0:
        die("playback-rate cannot be 0")
    return offset + (source_time - trim_start) / rate


def to_frame(timeline: float, fps: float) -> int:
    return int(math.floor(timeline * fps + 0.5))


def load_map(path: str) -> dict[str, Any]:
    if not os.path.isfile(path):
        die(f"audio-map not found: {path}")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        die("audio-map.json must be an object")
    editor_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "editor")
    if editor_dir not in sys.path:
        sys.path.insert(0, editor_dir)
    try:
        import apply_edits  # noqa: E402

        data = apply_edits.load_map_for_pipeline(path)
    except Exception:
        pass
    return data


def collect_cues(amap: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    fps = parse_fps(args.fps)
    cues: list[dict[str, Any]] = []

    def add(source_t: float, label: str, kind: str, end: float | None = None) -> None:
        tl = timeline_time(float(source_t), args.offset, args.trim_start, args.playback_rate)
        item = {
            "id": f"{kind}-{len(cues)+1:04d}",
            "kind": kind,
            "label": label,
            "seconds": round(tl, 3),
            "frame": to_frame(tl, fps),
            "frame_30": to_frame(tl, 30.0),
            "frame_60": to_frame(tl, 60.0),
        }
        if end is not None:
            tl_end = timeline_time(float(end), args.offset, args.trim_start, args.playback_rate)
            item["end_seconds"] = round(tl_end, 3)
            item["end_frame"] = to_frame(tl_end, fps)
        cues.append(item)

    for sec in amap.get("sections") or []:
        add(sec.get("start") or 0, str(sec.get("label") or "section"), "section", sec.get("end"))
    for t in amap.get("downbeats") or []:
        add(t, "downbeat", "downbeat")
    if args.include_beats:
        downset = {round(float(t), 3) for t in (amap.get("downbeats") or [])}
        for t in amap.get("beats") or []:
            if round(float(t), 3) not in downset:
                add(t, "beat", "beat")
    if args.include_onsets:
        for t in amap.get("onsets") or []:
            add(t, "onset", "onset")
    if not args.no_lyrics:
        for i, line in enumerate(amap.get("lyrics") or []):
            if line.get("start") is None:
                continue
            add(line["start"], (line.get("text") or f"line {i+1}").strip(), "lyric-line", line.get("end"))
            for j, word in enumerate(line.get("words") or []):
                if word.get("start") is None:
                    continue
                add(word["start"], (word.get("text") or f"w{j+1}").strip(), "lyric-word", word.get("end"))

    cues.sort(key=lambda c: (c["seconds"], c["kind"], c["id"]))
    # re-id after sort, keep stable labels
    for i, c in enumerate(cues, 1):
        c["id"] = f"{c['kind']}-{i:04d}"
    return cues


def write_csv(path: str, cues: list[dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cue_id", "label", "seconds", "frame_30", "frame_60", "kind"])
        for c in cues:
            w.writerow([c["id"], c["label"], f"{c['seconds']:.3f}", c["frame_30"], c["frame_60"], c["kind"]])


def write_remotion(path: str, cues: list[dict[str, Any]], fps: float, amap: dict[str, Any], args: argparse.Namespace) -> None:
    lyrics = []
    for line in amap.get("lyrics") or []:
        if line.get("start") is None:
            continue
        start = timeline_time(float(line["start"]), args.offset, args.trim_start, args.playback_rate)
        end = timeline_time(float(line.get("end") or line["start"]), args.offset, args.trim_start, args.playback_rate)
        words = []
        for word in line.get("words") or []:
            if word.get("start") is None:
                continue
            ws = timeline_time(float(word["start"]), args.offset, args.trim_start, args.playback_rate)
            we = timeline_time(float(word.get("end") or word["start"]), args.offset, args.trim_start, args.playback_rate)
            words.append(
                {
                    "text": word.get("text"),
                    "startFrame": to_frame(ws, fps),
                    "endFrame": to_frame(we, fps),
                }
            )
        lyrics.append(
            {
                "text": line.get("text"),
                "startFrame": to_frame(start, fps),
                "endFrame": to_frame(end, fps),
                "words": words,
            }
        )
    payload = {
        "fps": fps,
        "markers": [{"frame": c["frame"], "label": c["label"], "kind": c["kind"], "seconds": c["seconds"]} for c in cues],
        "lyrics": lyrics,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)


def write_lottie(path: str, cues: list[dict[str, Any]], fps: float) -> None:
    markers = [{"tm": c["frame"], "cm": c["label"], "dr": 0} for c in cues]
    last = max((c["frame"] for c in cues), default=0)
    payload = {"fr": fps, "ip": 0, "op": last + 1, "markers": markers}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)


def write_kdenlive(path: str, cues: list[dict[str, Any]], fps: float) -> None:
    guides = []
    markers = []
    seen_frames: set[int] = set()
    for c in cues:
        frame = c["frame"]
        if c["kind"] == "section":
            guides.append({"frame": frame, "seconds": c["seconds"], "label": c["label"]})
        elif c["kind"] in ("downbeat", "beat", "lyric-line"):
            if frame in seen_frames:
                continue
            seen_frames.add(frame)
            markers.append({"frame": frame, "seconds": c["seconds"], "label": c["label"], "kind": c["kind"]})
    payload = {
        "fps": fps,
        "guides": guides,
        "markers": markers,
        "note": "Preserve existing user markers. Deduplicate same-frame markers before applying.",
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)


def write_css(path: str, cues: list[dict[str, Any]]) -> None:
    lines = [":root {"]
    for c in cues:
        key = "".join(ch if ch.isalnum() else "-" for ch in c["id"])
        lines.append(f"  --cue-{key}: {c['seconds']}s;")
    lines.append("}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def srt_stamp(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def write_srt(path: str, amap: dict[str, Any], args: argparse.Namespace) -> None:
    blocks = []
    n = 1
    for line in amap.get("lyrics") or []:
        if line.get("start") is None:
            continue
        start = timeline_time(float(line["start"]), args.offset, args.trim_start, args.playback_rate)
        end_src = line.get("end")
        end = timeline_time(float(end_src if end_src is not None else line["start"] + 2), args.offset, args.trim_start, args.playback_rate)
        text = (line.get("text") or "").strip()
        if not text:
            continue
        blocks.append(f"{n}\n{srt_stamp(start)} --> {srt_stamp(end)}\n{text}\n")
        n += 1
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(blocks))


DEFAULT_NAMES = {
    "csv": "cues.csv",
    "remotion": "remotion.json",
    "lottie": "lottie-markers.json",
    "kdenlive": "kdenlive-guides.json",
    "css": "css-vars.css",
    "srt": "lyrics.srt",
}


def export_one(fmt: str, path: str, cues: list[dict[str, Any]], amap: dict[str, Any], args: argparse.Namespace) -> None:
    fps = parse_fps(args.fps)
    if fmt == "csv":
        write_csv(path, cues)
    elif fmt == "remotion":
        write_remotion(path, cues, fps, amap, args)
    elif fmt == "lottie":
        write_lottie(path, cues, fps)
    elif fmt == "kdenlive":
        write_kdenlive(path, cues, fps)
    elif fmt == "css":
        write_css(path, cues)
    elif fmt == "srt":
        write_srt(path, amap, args)
    else:
        die(f"unknown format: {fmt}")
    print(f"wrote: {path}")


def main() -> None:
    args = parse_args()
    amap = load_map(args.audio_map)
    cues = collect_cues(amap, args)
    print(f"cues: {len(cues)} fps={parse_fps(args.fps):.6g}")
    if args.format == "all":
        out_dir = args.out or "."
        os.makedirs(out_dir, exist_ok=True)
        for fmt, name in DEFAULT_NAMES.items():
            export_one(fmt, os.path.join(out_dir, name), cues, amap, args)
        return
    out = args.out or DEFAULT_NAMES[args.format]
    export_one(args.format, out, cues, amap, args)


if __name__ == "__main__":
    main()
