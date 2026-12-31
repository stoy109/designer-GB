#!/usr/bin/env python3
"""Merge layered human edits onto auto audio-map and storyboard files.

Never overwrites audio-map.json or storyboard.json. Human edits win; conflicts
are written to merge-report.json.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import sys

import charts as chartlib
from datetime import datetime, timezone
from typing import Any

SCHEMA_VERSION = 1
AUTO_MAP = "audio-map.json"
AUTO_BOARD = "storyboard.json"
EDITS = "edits.json"
HANDOFF = "handoff.json"
MERGED_MAP = "audio-map.merged.json"
MERGED_BOARD = "storyboard.merged.json"
REPORT = "merge-report.json"
SCENE_NOTES = "scene-notes.json"


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump_json(path: str, data: Any) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=True)
        f.write("\n")
    os.replace(tmp, path)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def find_audio(project: str) -> str:
    names = (
        "master.wav",
        "master.mp3",
        "master.flac",
        "master.ogg",
        "audio.wav",
        "audio.mp3",
        "track.wav",
        "track.mp3",
    )
    for name in names:
        path = os.path.join(project, name)
        if os.path.isfile(path):
            return path
    for name in sorted(os.listdir(project)):
        lower = name.lower()
        if lower.endswith((".wav", ".mp3", ".flac", ".ogg", ".m4a")):
            return os.path.join(project, name)
    return ""


def event_id(event: dict[str, Any], index: int) -> str:
    existing = str(event.get("id") or "").strip()
    if existing:
        return existing
    t = float(event.get("t") or 0.0)
    typ = str(event.get("type") or "event")
    return f"ev:{typ}:{t:.3f}:{index}"


def lyric_line_id(line: dict[str, Any], index: int) -> str:
    existing = str(line.get("id") or "").strip()
    if existing:
        return existing
    start = float(line.get("start") or 0.0)
    return f"ly:{index}:{start:.3f}"


def lyric_word_id(line_id: str, word: dict[str, Any], index: int) -> str:
    existing = str(word.get("id") or "").strip()
    if existing:
        return existing
    start = float(word.get("start") or 0.0)
    return f"{line_id}:w{index}:{start:.3f}"


def section_id(sec: dict[str, Any], index: int) -> str:
    existing = str(sec.get("id") or "").strip()
    if existing:
        return existing
    start = float(sec.get("start") or 0.0)
    return f"sec:{index}:{start:.3f}"


def shot_id(shot: dict[str, Any], index: int) -> str:
    existing = str(shot.get("id") or "").strip()
    if existing:
        return existing
    start = float(shot.get("start") or 0.0)
    return f"shot:{index}:{start:.3f}"


def assign_ids(amap: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(amap)
    events = []
    for i, event in enumerate(out.get("events") or []):
        item = dict(event)
        item["id"] = event_id(item, i)
        events.append(item)
    out["events"] = events
    lyrics = []
    for i, line in enumerate(out.get("lyrics") or []):
        item = dict(line)
        lid = lyric_line_id(item, i)
        item["id"] = lid
        words = []
        for j, word in enumerate(item.get("words") or []):
            w = dict(word)
            w["id"] = lyric_word_id(lid, w, j)
            words.append(w)
        item["words"] = words
        lyrics.append(item)
    out["lyrics"] = lyrics
    sections = []
    for i, sec in enumerate(out.get("sections") or []):
        item = dict(sec)
        item["id"] = section_id(item, i)
        sections.append(item)
    out["sections"] = sections
    return out


def assign_shot_ids(board: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(board) if board else {"schema_version": 1, "shots": []}
    shots = []
    for i, shot in enumerate(out.get("shots") or []):
        item = dict(shot)
        item["id"] = shot_id(item, i)
        shots.append(item)
    out["shots"] = shots
    out.setdefault("schema_version", 1)
    return out


def index_by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(item.get("id")): item for item in items if item.get("id")}


def nearly(a: Any, b: Any, eps: float = 0.0015) -> bool:
    try:
        return abs(float(a) - float(b)) <= eps
    except (TypeError, ValueError):
        return a == b


def conflict(report: list[dict[str, Any]], kind: str, item_id: str, detail: str) -> None:
    report.append({"kind": kind, "id": item_id, "detail": detail})


def apply_event_ops(
    events: list[dict[str, Any]],
    ops: list[dict[str, Any]],
    report: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_id = index_by_id(events)
    order = [str(e["id"]) for e in events]
    removed: set[str] = set()
    flags: dict[str, str] = {}
    for op in ops:
        kind = str(op.get("kind") or op.get("target") or "event")
        if kind not in {"event", ""}:
            continue
        action = str(op.get("op") or "")
        item_id = str(op.get("id") or "")
        if action == "add":
            data = dict(op.get("data") or {})
            new_id = str(data.get("id") or item_id or f"usr:{len(order)}")
            data["id"] = new_id
            data.setdefault("source", "human")
            if new_id in by_id:
                conflict(report, "event", new_id, "add collided with existing id; human add kept")
            by_id[new_id] = data
            if new_id not in order:
                order.append(new_id)
            removed.discard(new_id)
        elif action == "remove":
            if item_id not in by_id:
                conflict(report, "event", item_id, "remove target missing from auto map")
            removed.add(item_id)
        elif action == "modify":
            current = by_id.get(item_id)
            if current is None:
                conflict(report, "event", item_id, "modify target missing from auto map; skipped")
                continue
            base = op.get("base") or {}
            fields = dict(op.get("fields") or {})
            for key, old in base.items():
                if key in current and not nearly(current.get(key), old) and current.get(key) != old:
                    conflict(
                        report,
                        "event",
                        item_id,
                        f"auto {key} changed from {old!r} to {current.get(key)!r}; human edit kept",
                    )
            current.update(fields)
            current["source"] = "human"
            by_id[item_id] = current
        elif action == "flag":
            flag = str(op.get("flag") or "")
            if item_id not in by_id and flag != "miss":
                conflict(report, "event", item_id, f"flag {flag} target missing")
            flags[item_id] = flag
            if flag == "false_positive":
                removed.add(item_id)
            elif flag == "miss":
                current = by_id.get(item_id)
                if current is not None:
                    current["flag"] = "miss"
                    current["source"] = "human"
    out = []
    for item_id in order:
        if item_id in removed:
            continue
        item = by_id.get(item_id)
        if not item:
            continue
        if item_id in flags:
            item = dict(item)
            item["flag"] = flags[item_id]
        out.append(item)
    out.sort(key=lambda e: (float(e.get("t") or 0.0), str(e.get("type") or ""), str(e.get("id") or "")))
    return out


def apply_lyric_ops(
    lyrics: list[dict[str, Any]],
    ops: list[dict[str, Any]],
    replacement: list[dict[str, Any]] | None,
    report: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if replacement is not None:
        return copy.deepcopy(replacement)
    by_id = index_by_id(lyrics)
    word_index: dict[str, tuple[str, dict[str, Any]]] = {}
    for line in lyrics:
        for word in line.get("words") or []:
            word_index[str(word.get("id"))] = (str(line.get("id")), word)
    for op in ops:
        kind = str(op.get("kind") or "")
        action = str(op.get("op") or "")
        item_id = str(op.get("id") or "")
        fields = dict(op.get("fields") or op.get("data") or {})
        if kind == "lyric_line":
            line = by_id.get(item_id)
            if line is None:
                if action == "add":
                    data = dict(op.get("data") or {})
                    data["id"] = item_id or data.get("id")
                    lyrics.append(data)
                    by_id[str(data["id"])] = data
                    continue
                conflict(report, "lyric_line", item_id, "lyric line missing; skipped")
                continue
            if action == "remove":
                lyrics[:] = [ln for ln in lyrics if str(ln.get("id")) != item_id]
                by_id.pop(item_id, None)
                continue
            base = op.get("base") or {}
            for key, old in base.items():
                if key in line and not nearly(line.get(key), old) and line.get(key) != old:
                    conflict(report, "lyric_line", item_id, f"auto {key} drifted; human edit kept")
            line.update(fields)
        elif kind == "lyric_word" and action == "add":
            data = dict(op.get("data") or {})
            data["id"] = item_id or data.get("id")
            line = by_id.get(str(data.get("line_id") or ""))
            if line is None:
                conflict(report, "lyric_word", item_id, "lyric line missing; word skipped")
                continue
            words = list(line.get("words") or [])
            words.append(data)
            line["words"] = words
            word_index[str(data["id"])] = (str(line.get("id")), data)
            continue
        elif kind == "lyric_word":
            found = word_index.get(item_id)
            if not found:
                conflict(report, "lyric_word", item_id, "lyric word missing; skipped")
                continue
            _lid, word = found
            base = op.get("base") or {}
            for key, old in base.items():
                if key in word and not nearly(word.get(key), old) and word.get(key) != old:
                    conflict(report, "lyric_word", item_id, f"auto {key} drifted; human edit kept")
            word.update(fields)
    lyrics.sort(key=lambda ln: float(ln.get("start") or 0.0))
    return lyrics


def apply_section_ops(
    sections: list[dict[str, Any]],
    ops: list[dict[str, Any]],
    replacement: list[dict[str, Any]] | None,
    report: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if replacement is not None:
        return copy.deepcopy(replacement)
    by_id = index_by_id(sections)
    for op in ops:
        if str(op.get("kind") or "") != "section":
            continue
        action = str(op.get("op") or "")
        item_id = str(op.get("id") or "")
        if action == "add":
            data = dict(op.get("data") or {})
            data["id"] = str(data.get("id") or item_id)
            sections.append(data)
            continue
        sec = by_id.get(item_id)
        if sec is None:
            conflict(report, "section", item_id, "section missing; skipped")
            continue
        if action == "remove":
            sections[:] = [s for s in sections if str(s.get("id")) != item_id]
            continue
        base = op.get("base") or {}
        fields = dict(op.get("fields") or {})
        for key, old in base.items():
            if key in sec and not nearly(sec.get(key), old) and sec.get(key) != old:
                conflict(report, "section", item_id, f"auto {key} drifted; human edit kept")
        sec.update(fields)
    sections.sort(key=lambda s: float(s.get("start") or 0.0))
    return sections


def apply_beat_ops(
    beats: list[Any],
    downbeats: list[Any],
    ops: list[dict[str, Any]],
    timing: dict[str, Any] | None,
) -> tuple[list[float], list[float]]:
    offset = float((timing or {}).get("offset_s") or 0.0)
    beat_times = [float(t) + offset for t in beats]
    down_times = [float(t) + offset for t in downbeats]
    for op in ops:
        t = float(op.get("t") or 0.0)
        kind = str(op.get("kind") or "beat")
        action = str(op.get("op") or "add")
        target = down_times if kind == "downbeat" else beat_times
        if action == "remove":
            target[:] = [x for x in target if abs(x - t) > 0.001]
            if kind == "downbeat":
                beat_times[:] = [x for x in beat_times if abs(x - t) > 0.001]
        elif not any(abs(x - t) < 0.001 for x in target):
            target.append(t)
            if kind == "downbeat" and not any(abs(x - t) < 0.001 for x in beat_times):
                beat_times.append(t)
    beat_times.sort()
    down_times.sort()
    return beat_times, down_times


def apply_shot_ops(
    shots: list[dict[str, Any]],
    ops: list[dict[str, Any]],
    report: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_id = index_by_id(shots)
    order = [str(s["id"]) for s in shots]
    removed: set[str] = set()
    for op in ops:
        action = str(op.get("op") or "")
        item_id = str(op.get("id") or "")
        if action == "add":
            data = dict(op.get("data") or {})
            new_id = str(data.get("id") or item_id or f"shot-h{len(order)}")
            data["id"] = new_id
            by_id[new_id] = data
            if new_id not in order:
                order.append(new_id)
            removed.discard(new_id)
        elif action == "remove":
            if item_id not in by_id:
                conflict(report, "shot", item_id, "shot missing; remove noted")
            removed.add(item_id)
        elif action == "modify":
            current = by_id.get(item_id)
            if current is None:
                conflict(report, "shot", item_id, "shot missing; skipped")
                continue
            base = op.get("base") or {}
            fields = dict(op.get("fields") or {})
            for key, old in base.items():
                if key in current and current.get(key) != old and not nearly(current.get(key), old):
                    conflict(report, "shot", item_id, f"auto {key} drifted; human edit kept")
            current.update(fields)
            by_id[item_id] = current
    out = [by_id[i] for i in order if i in by_id and i not in removed]
    out.sort(key=lambda s: float(s.get("start") or 0.0))
    return out


def edits_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if str(payload.get("kind") or "") == "motion-handoff":
        inner = dict(payload.get("edits") or {})
        if payload.get("scene_notes") and not inner.get("scene_notes"):
            inner["scene_notes"] = payload.get("scene_notes")
        if payload.get("bookmarks") and not inner.get("bookmarks"):
            inner["bookmarks"] = payload.get("bookmarks")
        if payload.get("notes") and not inner.get("notes"):
            inner["notes"] = payload.get("notes")
        if payload.get("storyboard_ops") and not inner.get("storyboard_ops"):
            inner["storyboard_ops"] = payload.get("storyboard_ops")
        return inner
    return payload


def pick_edits(project: str, explicit: str = "") -> tuple[dict[str, Any], str]:
    if explicit:
        path = explicit if os.path.isabs(explicit) else os.path.join(project, explicit)
        if not os.path.isfile(path):
            die(f"edits file not found: {path}")
        return edits_from_payload(load_json(path)), path
    handoff = os.path.join(project, HANDOFF)
    edits = os.path.join(project, EDITS)
    if os.path.isfile(handoff) and os.path.isfile(edits):
        if os.path.getmtime(handoff) >= os.path.getmtime(edits):
            return edits_from_payload(load_json(handoff)), handoff
        return load_json(edits), edits
    if os.path.isfile(handoff):
        return edits_from_payload(load_json(handoff)), handoff
    if os.path.isfile(edits):
        return load_json(edits), edits
    return {}, ""


def merge_project(project: str, edits_path: str = "") -> dict[str, Any]:
    project = os.path.abspath(project)
    map_path = os.path.join(project, AUTO_MAP)
    if not os.path.isfile(map_path):
        die(f"audio-map.json not found in {project}")
    amap = assign_ids(load_json(map_path))
    board_path = os.path.join(project, AUTO_BOARD)
    board = assign_shot_ids(load_json(board_path) if os.path.isfile(board_path) else {"shots": []})
    edits, used = pick_edits(project, edits_path)
    report: list[dict[str, Any]] = []
    ops = list(edits.get("ops") or [])
    event_ops = [op for op in ops if str(op.get("kind") or op.get("target") or "event") in {"event", ""}]
    lyric_ops = [op for op in ops if str(op.get("kind") or "").startswith("lyric")]
    section_ops = [op for op in ops if str(op.get("kind") or "") == "section"]
    merged = copy.deepcopy(amap)
    edited_events = apply_event_ops(list(amap.get("events") or []), event_ops, report)
    merged["events"] = edited_events
    lyric_replacement = edits.get("lyrics") if isinstance(edits.get("lyrics"), list) else None
    section_replacement = edits.get("sections") if isinstance(edits.get("sections"), list) else None
    merged["lyrics"] = apply_lyric_ops(list(amap.get("lyrics") or []), lyric_ops, lyric_replacement, report)
    route = "auto"
    charts_path = os.path.join(project, "charts.json")
    if os.path.isfile(charts_path):
        route = str(load_json(charts_path).get("route") or "auto")
    if str(edits.get("route") or "") == "manual":
        route = "manual"
    base_sections = [] if route == "manual" else list(amap.get("sections") or [])
    merged["sections"] = apply_section_ops(base_sections, section_ops, section_replacement, report)
    merged["route"] = route
    merged["beats"], merged["downbeats"] = apply_beat_ops(
        list(amap.get("beats") or []),
        list(amap.get("downbeats") or []),
        list(edits.get("beat_ops") or []),
        edits.get("timing") if isinstance(edits.get("timing"), dict) else None,
    )
    if isinstance(edits.get("timing"), dict) and edits["timing"].get("bpm") is not None:
        merged["bpm"] = edits["timing"]["bpm"]
    charts_file = chartlib.load_charts_file(project)
    if charts_file is not None:
        charts = [chartlib.normalize_chart(c) for c in list(charts_file.get("charts") or [])]
        if charts_file.get("route"):
            route = str(charts_file.get("route") or route)
            merged["route"] = route
    elif isinstance(edits.get("charts"), list):
        charts = [chartlib.normalize_chart(c) for c in copy.deepcopy(edits["charts"])]
    elif route == "manual":
        charts = []
    else:
        charts = chartlib.load_charts(project, list(amap.get("events") or []))
    if event_ops:
        charts = chartlib.migrate_event_ops(charts, event_ops)
    charts = chartlib.apply_chart_ops(charts, list(edits.get("chart_ops") or []), report)
    merged["charts"] = charts
    # Charts are the source of truth for hits. Legacy event ops are migrated
    # onto notes first, so deletions stay gone after charts_to_events.
    merged["events"] = chartlib.charts_to_events(charts)
    merged["bookmarks"] = list(edits.get("bookmarks") or [])
    merged["notes"] = list(edits.get("notes") or [])
    merged["human_edits"] = {
        "source": os.path.basename(used) if used else "",
        "applied_at": utc_now(),
        "n_ops": len(ops),
    }
    shots = apply_shot_ops(list(board.get("shots") or []), list(edits.get("storyboard_ops") or []), report)
    merged_board = copy.deepcopy(board)
    merged_board["shots"] = shots
    scene_notes = list(edits.get("scene_notes") or [])
    audio_path = find_audio(project)
    audio_meta = {
        "file": os.path.basename(audio_path) if audio_path else "",
        "sha256": sha256_file(audio_path) if audio_path else "",
        "duration_s": edits.get("audio", {}).get("duration_s") if isinstance(edits.get("audio"), dict) else None,
    }
    stored_hash = ""
    audio_block = edits.get("audio") if isinstance(edits.get("audio"), dict) else {}
    stored_hash = str(audio_block.get("sha256") or "")
    if stored_hash and audio_meta["sha256"] and stored_hash != audio_meta["sha256"]:
        conflict(report, "audio", audio_meta["file"], "audio hash differs from the hash stored with the edits")
    result = {
        "schema_version": SCHEMA_VERSION,
        "project": project,
        "edits_source": used,
        "conflicts": report,
        "audio": audio_meta,
        "map": merged,
        "storyboard": merged_board,
        "scene_notes": scene_notes,
    }
    dump_json(os.path.join(project, MERGED_MAP), merged)
    dump_json(os.path.join(project, MERGED_BOARD), merged_board)
    dump_json(
        os.path.join(project, REPORT),
        {
            "schema_version": SCHEMA_VERSION,
            "applied_at": utc_now(),
            "edits_source": os.path.basename(used) if used else "",
            "conflicts": report,
            "n_events": len(merged.get("events") or []),
            "n_shots": len(shots),
        },
    )
    dump_json(os.path.join(project, SCENE_NOTES), {"schema_version": SCHEMA_VERSION, "notes": scene_notes})
    return result


def load_map_for_pipeline(audio_map_path: str) -> dict[str, Any]:
    """Load audio-map.json, applying sibling edits.json or handoff.json when present."""
    path = os.path.abspath(audio_map_path)
    project = os.path.dirname(path)
    amap = load_json(path)
    edits_file = os.path.join(project, EDITS)
    handoff_file = os.path.join(project, HANDOFF)
    if os.path.basename(path) == MERGED_MAP:
        return assign_ids(amap)
    if os.path.isfile(edits_file) or os.path.isfile(handoff_file):
        result = merge_project(project)
        return result["map"]
    return assign_ids(amap)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Merge edits.json or handoff.json onto auto audio-map and storyboard.")
    p.add_argument("project", nargs="?", default=".", help="project folder with audio-map.json")
    p.add_argument("--edits", default="", help="edits.json or handoff.json (default: newest in the project)")
    p.add_argument("--print-conflicts", action="store_true", help="print conflicts to stdout")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    result = merge_project(args.project, args.edits)
    n = len(result["conflicts"])
    print(
        f"apply_edits: events={len(result['map'].get('events') or [])} "
        f"shots={len(result['storyboard'].get('shots') or [])} conflicts={n} "
        f"wrote={MERGED_MAP},{MERGED_BOARD},{REPORT}"
    )
    if args.print_conflicts:
        for item in result["conflicts"]:
            print(f"conflict {item['kind']} {item['id']}: {item['detail']}")
    if n:
        raise SystemExit(0)


if __name__ == "__main__":
    main()
