#!/usr/bin/env python3
"""Write a short synthetic project for the chart editor tests."""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_OUT = os.path.join(HERE, "fixture")


def write_wav(path: str, duration: float = 8.0, sr: int = 22050, bpm: float = 120.0, kind: str = "master") -> None:
    n = int(duration * sr)
    beat = 60.0 / bpm
    frames = bytearray()
    rng = 1
    for i in range(n):
        t = i / sr
        rng = (1103515245 * rng + 12345) & 0x7FFFFFFF
        noise = ((rng / 0x7FFFFFFF) * 2.0 - 1.0)
        phase = t % beat
        eighth = t % (beat / 2.0)
        kick = 0.0
        snare = 0.0
        hat = 0.0
        if phase < 0.05:
            env = math.exp(-phase * 48.0)
            kick = 0.95 * env * math.sin(2 * math.pi * 70.0 * t)
        snare_phase = (t + beat / 2.0) % beat
        if snare_phase < 0.04:
            snare = 0.5 * math.exp(-snare_phase * 60.0) * noise
        if eighth < 0.01:
            hat = 0.2 * (1.0 - eighth / 0.01) * noise
        tone = 0.0
        if kind != "drums":
            tone = 0.16 * math.sin(2 * math.pi * 220 * t) * (0.55 + 0.45 * math.sin(2 * math.pi * 0.25 * t))
        if kind == "vocals":
            tone = 0.2 * math.sin(2 * math.pi * 440 * t) if 2.1 <= t <= 3.8 else 0.0
            kick = snare = hat = 0.0
        if kind == "drums":
            tone = 0.0
        sample = max(-1.0, min(1.0, tone + kick + snare + hat))
        frames += struct.pack("<h", int(sample * 30000))
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(frames)


def write_json(path: str, data: object) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def build(out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    stems = os.path.join(out_dir, "stems")
    os.makedirs(stems, exist_ok=True)
    write_wav(os.path.join(out_dir, "master.wav"), duration=40.0, kind="master")
    write_wav(os.path.join(stems, "drums.wav"), duration=40.0, kind="drums")
    write_wav(os.path.join(stems, "vocals.wav"), duration=40.0, kind="vocals")
    beats = [round(i * 0.5, 3) for i in range(80)]
    downs = [round(i * 2.0, 3) for i in range(20)]
    amap = {
        "schema_version": 2,
        "source": "editor-fixture",
        "bpm": 120,
        "duration": 40.0,
        "beats": beats,
        "downbeats": downs,
        "sections": [
            {"start": 0.0, "end": 2.0, "label": "intro", "energy": 0.25, "energy_level": "calm"},
            {"start": 2.0, "end": 6.0, "label": "verse", "energy": 0.55, "energy_level": "mid"},
            {"start": 6.0, "end": 8.0, "label": "drop", "energy": 0.9, "energy_level": "peak"},
        ],
        "drum_hits": [
            {"t": 0.0, "cls": "kick", "strength": 0.9},
            {"t": 0.5, "cls": "hat", "strength": 0.4},
            {"t": 1.0, "cls": "snare", "strength": 0.8},
            {"t": 2.0, "cls": "kick", "strength": 0.95},
            {"t": 6.0, "cls": "kick", "strength": 1.0},
        ],
        "fills": [
            {
                "start": 5.5,
                "end": 5.95,
                "hits": [5.5, 5.75],
                "kind": "burst",
                "release_s": 6.0,
                "release_kind": "drop",
            }
        ],
        "gaps": [{"start_s": 1.8, "end_s": 1.95, "next_hit_s": 2.0}],
        "untranscribed_vocals": [{"t": 3.25}],
        "lyrics": [
            {
                "start": 2.1,
                "end": 3.8,
                "text": "Hold the line",
                "words": [
                    {"start": 2.1, "end": 2.6, "text": "Hold"},
                    {"start": 2.6, "end": 3.1, "text": "the"},
                    {"start": 3.1, "end": 3.8, "text": "line"},
                ],
            }
        ],
        "events": [
            {"t": 2.0, "type": "section", "stem": "mix", "strength": 0.9, "tier": 4},
            {"t": 6.0, "type": "drop", "stem": "mix", "strength": 1.0, "tier": 4},
            {"t": 0.0, "type": "kick", "stem": "drums", "strength": 0.9, "tier": 2},
            {"t": 1.0, "type": "snare", "stem": "drums", "strength": 0.8, "tier": 2},
            {"t": 0.5, "type": "hat", "stem": "drums", "strength": 0.4, "tier": 1},
            {"t": 5.5, "type": "fill_hit", "stem": "drums", "strength": 0.85, "tier": 3, "group_id": "fill-0"},
            {"t": 6.0, "type": "fill_release", "stem": "drums", "strength": 0.95, "tier": 4, "group_id": "fill-0"},
            {"t": 1.8, "type": "gap", "stem": "mix", "strength": 0.4, "tier": 0},
            {"t": 3.25, "type": "untranscribed_vocal", "stem": "vocals", "strength": 0.8, "tier": 4},
            {"t": 2.1, "type": "lyric", "stem": "vocals", "strength": 0.55, "tier": 2, "lyric": "Hold"},
            {"t": 4.0, "type": "chart_note", "stem": "chart", "strength": 0.6, "tier": 2},
        ],
    }
    board = {
        "schema_version": 1,
        "shots": [
            {
                "id": "shot-01",
                "start": 0.0,
                "end": 2.0,
                "trigger_event_ids": [],
                "intent": "Open on the intro pulse",
                "lyric": "",
                "layout": "wide hold",
                "camera": {"move": "slow drift", "easing": "linear", "framing": "wide"},
                "effects": [],
                "transition": {"in": "fade", "out": "cut"},
                "assets": [],
                "text": "",
            },
            {
                "id": "shot-02",
                "start": 2.0,
                "end": 6.0,
                "trigger_event_ids": ["ev:section:2.000:0"],
                "intent": "Stage the first sung line",
                "lyric": "Hold the line",
                "layout": "left split",
                "camera": {"move": "push", "easing": "ease-out", "framing": "medium"},
                "effects": ["signal"],
                "transition": {"in": "cut", "out": "cut"},
                "assets": [],
                "text": "Hold the line",
            },
            {
                "id": "shot-03",
                "start": 6.0,
                "end": 8.0,
                "trigger_event_ids": ["ev:drop:6.000:1"],
                "intent": "Land the drop",
                "lyric": "",
                "layout": "full bleed",
                "camera": {"move": "hit", "easing": "ease-out", "framing": "close"},
                "effects": ["impact"],
                "transition": {"in": "cut", "out": "fade"},
                "assets": [],
                "text": "",
            },
        ],
    }
    shots = board["shots"]
    t = 8.0
    n = 4
    while n <= 50:
        short = n in {8, 19, 33}
        gap = n == 12
        overlap = n == 21
        if gap:
            t += 0.4
        start = t - (0.15 if overlap else 0.0)
        dur = 0.22 if short else 0.55
        end = min(40.0, start + dur)
        shots.append(
            {
                "id": f"shot-{n:02d}",
                "start": round(start, 3),
                "end": round(end, 3),
                "trigger_event_ids": [] if n % 7 == 0 else ["ev:kick:0.000:2"],
                "intent": "Short hit" if short else f"Continue the ride {n}",
                "lyric": "Hold the line" if n % 5 == 0 else "",
                "layout": "wide hold" if n % 2 == 0 else "left split",
                "camera": {"move": "drift" if n % 2 == 0 else "push", "easing": "linear", "framing": "medium"},
                "effects": ["grain"] if n % 4 == 0 else [],
                "transition": {"in": "cut", "out": "cut"},
                "assets": [],
                "text": "",
                "builder_note": "tighten this cut" if n == 15 else "",
            }
        )
        t = end
        n += 1
        if t >= 39.6:
            break
    board["shots"] = shots
    write_json(os.path.join(out_dir, "audio-map.json"), amap)
    write_json(os.path.join(out_dir, "storyboard.json"), board)
    write_json(
        os.path.join(out_dir, "cues.json"),
        {"cues": [{"id": "section-0001", "kind": "section", "seconds": 2.0, "label": "verse"}]},
    )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Write a synthetic editor fixture project.")
    p.add_argument("--out", default=DEFAULT_OUT, help="output project folder")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    build(args.out)
    print(f"fixture: {args.out}")


if __name__ == "__main__":
    main()
