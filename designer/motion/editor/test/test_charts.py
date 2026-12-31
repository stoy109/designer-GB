#!/usr/bin/env python3
"""Chart model, lane mapping, ops, and event-op migration."""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EDITOR = os.path.dirname(HERE)
sys.path.insert(0, EDITOR)

import charts as chartlib  # noqa: E402


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def test_lane_mapping() -> None:
    events = [
        {"id": "c1", "t": 1.0, "type": "vocal_chop"},
        {"id": "c2", "t": 1.2, "type": "untranscribed_vocal"},
        {"id": "n1", "t": 2.0, "type": "chart_note"},
        {"id": "n2", "t": 2.2, "type": "chart_kiai"},
        {"id": "n3", "t": 2.4, "type": "chart_stream"},
        {"id": "k1", "t": 0.0, "type": "kick"},
        {"id": "s1", "t": 0.5, "type": "snare"},
        {"id": "h1", "t": 0.25, "type": "hat"},
    ]
    charts = {c["id"]: c for c in chartlib.charts_from_events(events)}
    chops = charts["chart:chops"]
    by_id = {n["id"]: n for n in chops["notes"]}
    if by_id["c1"]["lane"] != 0:
        fail(f"vocal_chop should sit on chop lane, got {by_id['c1']}")
    if by_id["c2"]["lane"] != 1:
        fail(f"untranscribed_vocal should sit on untranscribed lane, got {by_id['c2']}")
    osu = charts["chart:osu"]
    lanes = {n["id"]: n["lane"] for n in osu["notes"]}
    if lanes != {"n1": 0, "n2": 1, "n3": 2}:
        fail(f"chart notes mapped to wrong lanes: {lanes}")
    drums = charts["chart:drums"]
    drum_lanes = {n["id"]: n["lane"] for n in drums["notes"]}
    if drum_lanes != {"k1": 0, "h1": 2, "s1": 1}:
        fail(f"drum lanes wrong: {drum_lanes}")


def test_remove_chart_and_lanes() -> None:
    charts = [
        chartlib.empty_chart("chart:drums", "Drums", ["drums"], 3, ["kick", "snare", "hat"], "auto", "drums"),
    ]
    charts[0]["notes"] = [
        {"id": "a", "t": 0.0, "lane": 0},
        {"id": "b", "t": 0.5, "lane": 1},
        {"id": "c", "t": 1.0, "lane": 2},
    ]
    report: list = []
    charts = chartlib.apply_chart_ops(
        charts,
        [
            {"op": "add_lane", "chart": "chart:drums", "tag": "tom"},
            {"op": "move_lane", "chart": "chart:drums", "from": 3, "to": 0},
            {"op": "remove_lane", "chart": "chart:drums", "lane": 1, "move_to": 0},
        ],
        report,
    )
    tags = chartlib.lane_tags(charts[0])
    if tags[0] != "tom":
        fail(f"move_lane did not put tom first: {tags}")
    if any(int(n["lane"]) >= len(tags) for n in charts[0]["notes"]):
        fail("notes still point past the last lane")
    charts = chartlib.apply_chart_ops(charts, [{"op": "remove_chart", "id": "chart:drums"}], report)
    if charts:
        fail(f"remove_chart left charts: {charts}")


def test_orphan_notes_move_to_unassigned() -> None:
    chart = chartlib.empty_chart("chart:drums", "Drums", ["drums"], 1, ["kick"], "auto", "drums")
    chart["notes"] = [{"id": "n", "t": 0.0, "lane": 2}]
    fixed = chartlib.normalize_chart(chart)
    tags = chartlib.lane_tags(fixed)
    if "unassigned" not in tags:
        fail(f"orphan lane was not given an unassigned lane: {tags}")
    if int(fixed["notes"][0]["lane"]) != tags.index("unassigned"):
        fail(f"orphan note not moved: {fixed['notes'][0]}")


def test_migrate_event_ops() -> None:
    events = [
        {"id": "ev:kick:0.000:0", "t": 0.0, "type": "kick", "tier": 2},
        {"id": "ev:hat:0.500:1", "t": 0.5, "type": "hat", "tier": 1},
        {"id": "ev:snare:1.000:2", "t": 1.0, "type": "snare", "tier": 2},
    ]
    charts = chartlib.charts_from_events(events)
    ops = [
        {"op": "modify", "kind": "event", "id": "ev:kick:0.000:0", "fields": {"t": 0.02, "tier": 3}},
        {"op": "remove", "kind": "event", "id": "ev:hat:0.500:1"},
        {
            "op": "add",
            "kind": "event",
            "id": "usr:miss-1",
            "data": {"id": "usr:miss-1", "t": 4.0, "type": "snare", "tier": 2},
        },
        {"op": "flag", "kind": "event", "id": "ev:snare:1.000:2", "flag": "false_positive"},
    ]
    charts = chartlib.migrate_event_ops(charts, ops)
    drums = next(c for c in charts if c["id"] == "chart:drums")
    ids = {n["id"]: n for n in drums["notes"]}
    if "ev:hat:0.500:1" in ids:
        fail("migrated hat deletion missing")
    if "ev:snare:1.000:2" in ids:
        fail("false positive snare still on the drums chart")
    kick = ids.get("ev:kick:0.000:0")
    if not kick or abs(float(kick["t"]) - 0.02) > 1e-6 or int(kick["tier"]) != 3:
        fail(f"migrated kick edit missing: {kick}")
    if "usr:miss-1" not in ids:
        fail("migrated added snare missing")
    events_out = chartlib.charts_to_events(charts)
    out_ids = {e["id"] for e in events_out}
    if "ev:hat:0.500:1" in out_ids or "ev:snare:1.000:2" in out_ids:
        fail("charts_to_events restored deleted notes")
    kick_ev = next(e for e in events_out if e["id"] == "ev:kick:0.000:0")
    for key in ("type", "tags", "chart_id", "chart_tags", "lane_tag"):
        if key not in kick_ev:
            fail(f"builder event missing {key}: {kick_ev}")


def main() -> None:
    test_lane_mapping()
    test_remove_chart_and_lanes()
    test_orphan_notes_move_to_unassigned()
    test_migrate_event_ops()
    print("chart tests: ok")


if __name__ == "__main__":
    main()
