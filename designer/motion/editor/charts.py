#!/usr/bin/env python3
"""Chart helpers for the music editor. Stdlib only."""

from __future__ import annotations

import copy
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
TYPE_LANE = {
    "crash": "cymbal",
    "hit": "kick",
    "vocal_chop": "chop",
    "untranscribed_vocal": "untranscribed",
    "chart_note": "note",
    "chart_kiai": "kiai",
    "chart_stream": "stream",
    "fill_hit": "fill",
    "burst": "burst",
    "fill_release": "burst",
    "gap": "gap",
    "gap_shot": "gap",
    "dropout": "release",
}


def note_id(chart_id: str, t: float, lane: int, index: int) -> str:
    return f"{chart_id}:n:{t:.3f}:{lane}:{index}"


def lane_tags(chart: dict[str, Any]) -> list[str]:
    tags: list[str] = []
    for lane in chart.get("lanes") or []:
        if isinstance(lane, dict):
            tags.append(str(lane.get("tag") or ""))
        else:
            tags.append(str(lane))
    return tags


def lanes_as_objects(tags: list[str]) -> list[dict[str, str]]:
    return [{"tag": tag} for tag in tags]


def empty_chart(
    chart_id: str,
    name: str,
    tags: list[str],
    keys: int,
    lanes: list[Any],
    route: str,
    stem: str = "",
) -> dict[str, Any]:
    tag_list = []
    for lane in lanes:
        tag_list.append(str(lane.get("tag") if isinstance(lane, dict) else lane))
    if not tag_list:
        tag_list = [f"lane{i + 1}" for i in range(max(1, keys))]
    return {
        "id": chart_id,
        "name": name,
        "tags": tags,
        "tag": tags[0] if tags else "other",
        "tag_text": "",
        "stem": stem,
        "route": route,
        "source": route,
        "keys": len(tag_list),
        "lanes": tag_list,
        "notes": [],
        "comment": "",
        "collapsed": False,
        "hidden": False,
        "muted": False,
        "visible": True,
        "mute": False,
    }


def normalize_chart(chart: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(chart)
    tags = lane_tags(out)
    if not tags:
        keys = max(1, int(out.get("keys") or 1))
        tags = [f"lane{i + 1}" for i in range(keys)]
    notes = list(out.get("notes") or [])
    if any(int(n.get("lane") or 0) >= len(tags) or int(n.get("lane") or 0) < 0 for n in notes):
        if "unassigned" not in tags:
            tags.append("unassigned")
        dest = tags.index("unassigned")
        for note in notes:
            lane = int(note.get("lane") or 0)
            if lane >= len(tags) or lane < 0:
                note["lane"] = dest
    out["lanes"] = tags
    out["keys"] = len(tags)
    out["notes"] = notes
    if not out.get("tag"):
        chart_tags = out.get("tags") or ["other"]
        out["tag"] = chart_tags[0] if chart_tags else "other"
    if "tags" not in out or not out["tags"]:
        out["tags"] = [out.get("tag") or "other"]
    out.setdefault("source", out.get("route") or "auto")
    out.setdefault("collapsed", False)
    hidden = bool(out.get("hidden") or out.get("visible") is False)
    out["hidden"] = hidden
    out["visible"] = not hidden
    muted = bool(out.get("muted") or out.get("mute"))
    out["muted"] = muted
    out["mute"] = muted
    return out


def lane_for_event(event: dict[str, Any], chart: dict[str, Any]) -> int:
    typ = str(event.get("type") or "")
    lanes = lane_tags(chart)
    mapped = TYPE_LANE.get(typ, typ)
    if mapped in lanes:
        return lanes.index(mapped)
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
    hz = event.get("hz") or event.get("freq")
    keys = max(1, len(lanes) or int(chart.get("keys") or 1))
    if hz:
        band = int(max(0, min(keys - 1, math.log2(max(40.0, float(hz)) / 40.0))))
        return band % keys
    return 0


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
                "flag": event.get("flag"),
                "source": event.get("source") or "auto",
            }
        )
    out = [normalize_chart(c) for c in list(buckets.values()) + list(melodic.values()) if c["notes"]]
    for chart_item in out:
        chart_item["notes"].sort(key=lambda n: (float(n["t"]), int(n["lane"])))
    return out


def chart_for_event_type(charts: list[dict[str, Any]], typ: str) -> dict[str, Any] | None:
    typ = str(typ or "")
    wanted = None
    if typ in {"kick", "snare", "hat", "tom", "crash", "hit"}:
        wanted = "chart:drums"
    elif typ in {"vocal_chop", "untranscribed_vocal"}:
        wanted = "chart:chops"
    elif typ.startswith("chart"):
        wanted = "chart:osu"
    elif typ in {"fill_hit", "burst", "fill_release"}:
        wanted = "chart:fills"
    elif typ in {"gap", "gap_shot", "dropout"}:
        wanted = "chart:gaps"
    if wanted:
        for chart in charts:
            if str(chart.get("id")) == wanted:
                return chart
    return charts[0] if charts else None


def _chart_by_id(charts: list[dict[str, Any]], chart_id: str) -> dict[str, Any] | None:
    for chart in charts:
        if str(chart.get("id")) == chart_id:
            return chart
    return None


def _note_index(charts: list[dict[str, Any]]) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    found: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for chart in charts:
        for note in chart.get("notes") or []:
            found[str(note.get("id"))] = (chart, note)
    return found


def migrate_event_ops(charts: list[dict[str, Any]], ops: list[dict[str, Any]]) -> list[dict[str, Any]]:
    charts = [normalize_chart(c) for c in charts]
    index = _note_index(charts)
    for op in ops or []:
        kind = str(op.get("kind") or op.get("target") or "event")
        if kind not in {"event", ""}:
            continue
        action = str(op.get("op") or "")
        item_id = str(op.get("id") or "")
        if action == "add":
            data = dict(op.get("data") or {})
            new_id = str(data.get("id") or item_id)
            data["id"] = new_id
            if new_id in index:
                continue
            target = chart_for_event_type(charts, str(data.get("type") or ""))
            if target is None:
                target = empty_chart("chart:drums", "Drums", ["drums"], 5, DRUM_LANES[:], "manual", "drums")
                charts.append(target)
            lane = lane_for_event(data, target)
            note = {
                "id": new_id,
                "t": float(data.get("t") or 0.0),
                "lane": lane,
                "end": data.get("end"),
                "strength": data.get("strength"),
                "tier": data.get("tier"),
                "tag": data.get("type") or data.get("tag"),
                "flag": data.get("flag"),
                "source": "human",
            }
            target.setdefault("notes", []).append(note)
            index[new_id] = (target, note)
        elif action == "remove" or (action == "flag" and str(op.get("flag") or "") == "false_positive"):
            found = index.pop(item_id, None)
            if found:
                chart, _note = found
                chart["notes"] = [n for n in chart.get("notes") or [] if str(n.get("id")) != item_id]
        elif action == "modify":
            found = index.get(item_id)
            if not found:
                continue
            _chart, note = found
            fields = dict(op.get("fields") or {})
            if "type" in fields and "tag" not in fields:
                fields["tag"] = fields["type"]
            note.update(fields)
            note["source"] = "human"
        elif action == "flag":
            found = index.get(item_id)
            if found:
                found[1]["flag"] = op.get("flag")
                found[1]["source"] = "human"
    for chart in charts:
        chart["notes"] = sorted(chart.get("notes") or [], key=lambda n: (float(n.get("t") or 0), int(n.get("lane") or 0)))
        chart["keys"] = len(lane_tags(chart))
    return charts


def apply_chart_ops(charts: list[dict[str, Any]], ops: list[dict[str, Any]], report: list[dict[str, Any]]) -> list[dict[str, Any]]:
    charts = [normalize_chart(c) for c in charts]
    by_id = {str(c.get("id")): c for c in charts}
    for op in ops or []:
        action = str(op.get("op") or "")
        if action == "add_chart":
            data = normalize_chart(dict(op.get("data") or {}))
            data["id"] = str(data.get("id") or op.get("id"))
            if data["id"] not in by_id:
                charts.append(data)
                by_id[data["id"]] = data
            continue
        if action == "remove_chart":
            chart_id = str(op.get("id") or op.get("chart") or "")
            charts[:] = [c for c in charts if str(c.get("id")) != chart_id]
            by_id.pop(chart_id, None)
            continue
        chart_id = str(op.get("chart") or "")
        chart = by_id.get(chart_id)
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
            fields = dict(op.get("fields") or {})
            if "lanes" in fields:
                fields["lanes"] = lane_tags({"lanes": fields["lanes"]})
            chart.update(fields)
            normalized = normalize_chart(chart)
            chart.clear()
            chart.update(normalized)
        elif action == "add_lane":
            tags = lane_tags(chart)
            tags.append(str(op.get("tag") or f"lane{len(tags) + 1}"))
            chart["lanes"] = tags
            chart["keys"] = len(tags)
        elif action == "remove_lane":
            tags = lane_tags(chart)
            lane = int(op.get("lane") or 0)
            if lane < 0 or lane >= len(tags) or len(tags) <= 1:
                continue
            move_to = op.get("move_to")
            kept = []
            for note in chart.get("notes") or []:
                note_lane = int(note.get("lane") or 0)
                if note_lane == lane:
                    if move_to is None:
                        continue
                    dest = int(move_to)
                    if dest > lane:
                        dest -= 1
                    note["lane"] = max(0, dest)
                    kept.append(note)
                else:
                    if note_lane > lane:
                        note["lane"] = note_lane - 1
                    kept.append(note)
            tags.pop(lane)
            chart["lanes"] = tags
            chart["keys"] = len(tags)
            chart["notes"] = kept
        elif action == "move_lane":
            tags = lane_tags(chart)
            src = int(op.get("from") or 0)
            dst = int(op.get("to") or 0)
            if src < 0 or src >= len(tags) or dst < 0 or dst >= len(tags) or src == dst:
                continue
            tag = tags.pop(src)
            tags.insert(dst, tag)
            for note in chart.get("notes") or []:
                lane = int(note.get("lane") or 0)
                if lane == src:
                    note["lane"] = dst
                elif src < dst and src < lane <= dst:
                    note["lane"] = lane - 1
                elif dst < src and dst <= lane < src:
                    note["lane"] = lane + 1
            chart["lanes"] = tags
            chart["keys"] = len(tags)
        elif action == "reorder_charts":
            order = [str(x) for x in (op.get("ids") or [])]
            rank = {cid: i for i, cid in enumerate(order)}
            charts.sort(key=lambda c: rank.get(str(c.get("id")), len(rank)))
            by_id = {str(c.get("id")): c for c in charts}
    charts = [normalize_chart(c) for c in charts]
    for chart in charts:
        chart["notes"] = sorted(chart.get("notes") or [], key=lambda n: (float(n.get("t") or 0), int(n.get("lane") or 0)))
        chart["keys"] = len(lane_tags(chart))
    return charts


def charts_to_events(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events = []
    for chart in charts or []:
        lanes = lane_tags(chart)
        tags = chart.get("tags") or [chart.get("tag") or "other"]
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
                    "source": note.get("source") or chart.get("route") or chart.get("source") or "auto",
                    "flag": note.get("flag"),
                }
            )
    events.sort(key=lambda e: (e["t"], str(e.get("id") or "")))
    return events


def serialize_charts(charts: list[dict[str, Any]], route: str, timing_points: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out = []
    for chart in charts:
        item = normalize_chart(chart)
        item["keys"] = len(lane_tags(item))
        item["lanes"] = lanes_as_objects(lane_tags(item))
        out.append(item)
    return {
        "schema_version": 2,
        "route": route,
        "timing_points": list(timing_points or []),
        "charts": out,
    }


def column_x(lane: int, keys: int) -> int:
    keys = max(1, keys)
    return int(math.floor((lane + 0.5) * 512 / keys))


def write_osu(chart: dict[str, Any], bpm: float, audio_name: str, title: str) -> str:
    keys = int(chart.get("keys") or len(lane_tags(chart)) or 4)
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
    return normalize_chart(chart)


def load_charts_file(project: str) -> dict[str, Any] | None:
    path = os.path.join(project, "charts.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_charts(project: str, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    data = load_charts_file(project)
    if data is not None:
        return [normalize_chart(c) for c in list(data.get("charts") or [])]
    charts = charts_from_events(events)
    for name in sorted(os.listdir(project)):
        if name.endswith(".osu"):
            with open(os.path.join(project, name), encoding="utf-8", errors="replace") as f:
                imported = parse_osu(f.read())
            if imported:
                charts.append(imported)
                break
    return charts
