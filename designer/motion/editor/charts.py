#!/usr/bin/env python3
"""Chart helpers for the mania-style editor. Stdlib only."""

from __future__ import annotations

import json
import math
import os
from typing import Any

DRUM_LANES = ["kick", "snare", "hat", "tom", "cymbal"]
TAG_COLORS = {
    "piano": "#d4a24a",
    "drums": "#d06a3a",
    "vocals": "#c45c6a",
    "bass": "#4a9ec4",
    "synth": "#8a7a4a",
    "guitar": "#8aaa5a",
    "strings": "#7a9e6a",
    "fx": "#6a7a8a",
    "chops": "#b07050",
    "other": "#cfc6b4",
}


def note_id(chart_id: str, t: float, lane: int, index: int) -> str:
    return f"{chart_id}:n:{t:.3f}:{lane}:{index}"


def empty_chart(chart_id: str, name: str, tags: list[str], keys: int, lanes: list[str], route: str, stem: str = "") -> dict[str, Any]:
    return {
        "id": chart_id,
        "name": name,
        "tags": tags,
        "tag_text": "",
        "stem": stem,
        "route": route,
        "keys": keys,
        "lanes": lanes,
        "notes": [],
        "comment": "",
    }


def lane_for_event(event: dict[str, Any], chart: dict[str, Any]) -> int:
    typ = str(event.get("type") or "")
    lanes = chart.get("lanes") or []
    if typ in lanes:
        return lanes.index(typ)
    if typ == "crash" and "cymbal" in lanes:
        return lanes.index("cymbal")
    if typ in {"vocal_chop", "untranscribed_vocal"}:
        return 0 if typ == "vocal_chop" or len(lanes) < 2 else 1
    if typ.startswith("chart"):
        if typ == "chart_kiai" and len(lanes) > 1:
            return min(1, len(lanes) - 1)
        if typ == "chart_stream" and len(lanes) > 2:
            return min(2, len(lanes) - 1)
        return 0
    # pitch/band split when a frequency is present
    hz = event.get("hz") or event.get("freq")
    if hz and chart.get("keys"):
        keys = int(chart["keys"])
        band = int(max(0, min(keys - 1, math.log2(max(40.0, float(hz)) / 40.0))))
        return band % keys
    return abs(hash(typ)) % max(1, int(chart.get("keys") or 1))


def charts_from_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    drums = empty_chart("chart:drums", "Drums", ["drums"], 5, DRUM_LANES[:], "auto", "drums")
    chops = empty_chart("chart:chops", "Vocal chops", ["chops"], 2, ["chop", "untranscribed"], "auto", "vocals")
    chart = empty_chart("chart:osu", "Chart", ["other"], 3, ["note", "kiai", "stream"], "auto", "chart")
    fills = empty_chart("chart:fills", "Fills", ["drums"], 2, ["fill", "burst"], "auto", "drums")
    gaps = empty_chart("chart:gaps", "Gaps", ["fx"], 2, ["gap", "release"], "auto", "mix")
    buckets = {
        "drums": drums,
        "chops": chops,
        "chart": chart,
        "fills": fills,
        "gaps": gaps,
    }
    melodic: dict[str, dict[str, Any]] = {}
    for i, event in enumerate(events or []):
        typ = str(event.get("type") or "")
        if typ in {"section", "drop", "lyric", "beat", "downbeat"}:
            continue
        if typ in {"kick", "snare", "hat", "tom", "crash", "hit"}:
            target = drums
        elif typ in {"vocal_chop", "untranscribed_vocal"}:
            target = chops
        elif typ.startswith("chart"):
            target = chart
        elif typ in {"fill_hit", "burst", "fill_release"}:
            target = fills
        elif typ in {"gap", "gap_shot", "dropout"}:
            target = gaps
        else:
            stem = str(event.get("stem") or "other")
            if stem not in melodic:
                melodic[stem] = empty_chart(f"chart:{stem}", stem, ["other"], 4, ["low", "mid", "high", "air"], "auto", stem)
            target = melodic[stem]
        lane = lane_for_event(event, target)
        t = float(event.get("t") or 0.0)
        target["notes"].append(
            {
                "id": event.get("id") or note_id(target["id"], t, lane, i),
                "t": t,
                "lane": lane,
                "end": event.get("end"),
                "strength": event.get("strength"),
                "tier": event.get("tier"),
                "tag": typ,
            }
        )
    out = [c for c in list(buckets.values()) + list(melodic.values()) if c["notes"]]
    for chart_item in out:
        chart_item["notes"].sort(key=lambda n: (float(n["t"]), int(n["lane"])))
    return out


def apply_chart_ops(charts: list[dict[str, Any]], ops: list[dict[str, Any]], report: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = {str(c.get("id")): c for c in charts}
    for op in ops or []:
        chart_id = str(op.get("chart") or "")
        chart = by_id.get(chart_id)
        action = str(op.get("op") or "")
        if action == "add_chart":
            data = dict(op.get("data") or {})
            data["id"] = str(data.get("id") or op.get("id"))
            if data["id"] not in by_id:
                charts.append(data)
                by_id[data["id"]] = data
            continue
        if chart is None:
            report.append({"kind": "chart", "id": chart_id, "detail": "chart missing; skipped"})
            continue
        notes = chart.setdefault("notes", [])
        note_id_ = str(op.get("id") or "")
        if action == "add":
            data = dict(op.get("data") or {})
            data["id"] = str(data.get("id") or note_id_)
            if not any(str(n.get("id")) == data["id"] for n in notes):
                notes.append(data)
        elif action == "remove":
            chart["notes"] = [n for n in notes if str(n.get("id")) != note_id_]
        elif action == "modify":
            for note in notes:
                if str(note.get("id")) == note_id_:
                    note.update(op.get("fields") or {})
                    note["source"] = "human"
        elif action == "modify_chart":
            chart.update(op.get("fields") or {})
    for chart in charts:
        chart["notes"] = sorted(chart.get("notes") or [], key=lambda n: (float(n.get("t") or 0), int(n.get("lane") or 0)))
    return charts


def charts_to_events(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events = []
    for chart in charts or []:
        lanes = chart.get("lanes") or []
        tags = chart.get("tags") or ["other"]
        for note in chart.get("notes") or []:
            lane = int(note.get("lane") or 0)
            lane_tag = lanes[lane] if 0 <= lane < len(lanes) else f"lane{lane + 1}"
            events.append(
                {
                    "id": note.get("id"),
                    "t": float(note.get("t") or 0),
                    "end": note.get("end"),
                    "type": note.get("tag") or lane_tag,
            "tags": [t for t in [note.get("tag"), lane_tag, chart.get("tag_text")] if t],
                    "stem": chart.get("stem") or tags[0],
                    "strength": note.get("strength") if note.get("strength") is not None else 0.7,
                    "tier": note.get("tier") if note.get("tier") is not None else 2,
                    "chart_id": chart.get("id"),
                    "chart_tags": tags,
                    "lane": lane,
                    "lane_tag": lane_tag,
                    "source": note.get("source") or chart.get("route") or "auto",
                }
            )
    events.sort(key=lambda e: (e["t"], str(e.get("id") or "")))
    return events


def column_x(lane: int, keys: int) -> int:
    keys = max(1, keys)
    return int(math.floor((lane + 0.5) * 512 / keys))


def write_osu(chart: dict[str, Any], bpm: float, audio_name: str, title: str) -> str:
    keys = int(chart.get("keys") or 4)
    beat = 60000.0 / max(1.0, float(bpm or 120))
    lines = [
        "osu file format v14",
        "",
        "[General]",
        f"AudioFilename: {audio_name or 'master.wav'}",
        "Mode: 3",
        "",
        "[Metadata]",
        f"Title:{title or 'chart'}",
        "Artist:unknown",
        "Creator:chart-editor",
        f"Version:{chart.get('name') or 'mania'}",
        "",
        "[Difficulty]",
        f"CircleSize:{keys}",
        "OverallDifficulty:5",
        "HPDrainRate:5",
        "ApproachRate:5",
        "",
        "[TimingPoints]",
        f"0,{beat:.3f},4,1,0,100,1,0",
        "",
        "[HitObjects]",
    ]
    for note in chart.get("notes") or []:
        x = column_x(int(note.get("lane") or 0), keys)
        t = int(round(float(note.get("t") or 0) * 1000))
        end = note.get("end")
        if end is not None and float(end) > float(note.get("t") or 0):
            lines.append(f"{x},192,{t},128,0,{int(round(float(end) * 1000))}:0:0:0:0:")
        else:
            lines.append(f"{x},192,{t},1,0,0:0:0:0:")
    return "\n".join(lines) + "\n"


def parse_osu(text: str) -> dict[str, Any] | None:
    mode = 0
    keys = 4
    notes = []
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        if section == "[General]" and line.startswith("Mode:"):
            mode = int(line.split(":", 1)[1].strip() or 0)
        elif section == "[Difficulty]" and line.startswith("CircleSize:"):
            keys = max(1, int(float(line.split(":", 1)[1].strip() or 4)))
        elif section == "[HitObjects]" and line:
            parts = line.split(",")
            if len(parts) < 5:
                continue
            x = int(float(parts[0]))
            t = int(float(parts[2])) / 1000.0
            typ = int(float(parts[3]))
            lane = max(0, min(keys - 1, int(math.floor(x * keys / 512.0))))
            end = None
            if typ & 128 and len(parts) >= 6:
                end = int(float(parts[5].split(":")[0])) / 1000.0
            elif mode == 0 and typ & 2:
                lane = min(keys - 1, lane)
            notes.append({"t": t, "lane": lane, "end": end, "tag": "osu"})
    if not notes:
        return None
    chart = empty_chart("chart:imported", "Imported osu", ["other"], keys if mode == 3 else 4, [f"lane{i+1}" for i in range(keys if mode == 3 else 4)], "auto")
    if mode != 3:
        chart["keys"] = 4
        chart["lanes"] = ["left", "mid-left", "mid-right", "right"]
    for i, note in enumerate(notes):
        if mode != 3:
            note["lane"] = note["lane"] % 4
        note["id"] = note_id(chart["id"], note["t"], note["lane"], i)
        chart["notes"].append(note)
    return chart


def load_charts(project: str, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    path = os.path.join(project, "charts.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return list(data.get("charts") or [])
    charts = charts_from_events(events)
    for name in sorted(os.listdir(project)):
        if name.endswith(".osu"):
            with open(os.path.join(project, name), encoding="utf-8", errors="replace") as f:
                imported = parse_osu(f.read())
            if imported:
                charts.append(imported)
                break
    return charts
