#!/usr/bin/env python3
"""Kinetic event helpers: drum classes, fills, vocal gate, sections, events[]."""

from __future__ import annotations

import argparse

import math
import os
import tempfile
from typing import Any

FILL_CLASSES = {"kick", "snare", "tom", "crash"}
MIDI_CLASS = {
    35: "kick",
    36: "kick",
    38: "snare",
    40: "snare",
    37: "snare",
    41: "tom",
    43: "tom",
    45: "tom",
    47: "tom",
    48: "tom",
    50: "tom",
    42: "hat",
    44: "hat",
    46: "hat",
    49: "crash",
    57: "crash",
    51: "hat",
    59: "hat",
}
PRIORITY = {
    "drop": 100,
    "section": 90,
    "chart_kiai": 88,
    "gap_shot": 80,
    "fill_release": 70,
    "fill_hit": 60,
    "chart_stream": 58,
    "chart_accent": 56,
    "vocal_chop": 50,
    "untranscribed_vocal": 50,
    "lyric": 40,
    "trill": 35,
    "crash": 30,
    "kick": 25,
    "snare": 20,
    "chart_hold": 18,
    "chart_hit": 16,
    "gap": 15,
    "dropout": 12,
    "hat": 5,
}
TIER_FOR_TYPE = {
    "drop": 4,
    "section": 4,
    "chart_kiai": 4,
    "gap_shot": 4,
    "fill_release": 4,
    "fill_hit": 3,
    "chart_stream": 3,
    "chart_accent": 3,
    "vocal_chop": 4,
    "untranscribed_vocal": 4,
    "lyric": 2,
    "trill": 2,
    "crash": 2,
    "kick": 2,
    "snare": 2,
    "chart_hold": 2,
    "chart_hit": 2,
    "gap": 0,
    "dropout": 3,
    "hat": 1,
}
FILL_DENSITY_MIN = 3
RELEASE_TOL_S = 0.08
WINDOW_BEATS = 0.6
VOCAL_GATE = 0.10
VOCAL_LOOKAHEAD_S = 0.12


def median(xs: list[float]) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    m = len(s) // 2
    if len(s) % 2:
        return float(s[m])
    return 0.5 * (float(s[m - 1]) + float(s[m]))


def beat_len_at(beats: list[float], t: float) -> float:
    if len(beats) < 2:
        return 0.5
    k = 0
    for i, b in enumerate(beats):
        if b <= t:
            k = i
        else:
            break
    k = min(max(k, 0), len(beats) - 2)
    return max(1e-3, float(beats[k + 1]) - float(beats[k]))


def release_time(last_hit: float, downbeats: list[float], tol: float = RELEASE_TOL_S) -> float | None:
    if not downbeats:
        return None
    thresh = float(last_hit) - float(tol)
    later = [float(d) for d in downbeats if float(d) + 1e-9 >= thresh]
    if later:
        return round(later[0], 3)
    return round(float(downbeats[-1]), 3)


def fill_hit_times(hits: list[dict[str, Any]]) -> list[float]:
    times = []
    seen = set()
    for hit in hits:
        cls = str(hit.get("cls") or "")
        if cls not in FILL_CLASSES:
            continue
        t = round(float(hit["t"]), 3)
        if t in seen:
            continue
        seen.add(t)
        times.append(t)
    times.sort()
    return times


def detect_fills(
    hits: list[dict[str, Any]],
    beats: list[float],
    downbeats: list[float],
    sections: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    times = fill_hit_times(hits)
    if len(times) < 3:
        return []
    dens = []
    for t in times:
        window = WINDOW_BEATS * beat_len_at(beats, t)
        dens.append(sum(1 for u in times if abs(u - t) <= window + 1e-6))
    flag = [False] * len(times)
    for i, t in enumerate(times):
        bl = beat_len_at(beats, t)
        left = [dens[j] for j, u in enumerate(times) if t - 8 * bl <= u < t - 1.0 * bl]
        right = [dens[j] for j, u in enumerate(times) if t + 1.0 * bl < u <= t + 8 * bl]
        ctx_vals = [median(x) for x in (left, right) if len(x) >= 2]
        ctx = min(ctx_vals) if ctx_vals else 1.0
        flag[i] = dens[i] >= 3 and dens[i] >= ctx + 1.5
    idx = [i for i, f in enumerate(flag) if f]
    if not idx:
        return []
    groups: list[tuple[int, int]] = []
    start = prev = idx[0]
    for j in idx[1:]:
        if times[j] - times[prev] <= 1.0 * beat_len_at(beats, times[prev]) + 0.02:
            prev = j
        else:
            groups.append((start, prev))
            start = prev = j
    groups.append((start, prev))
    fills: list[dict[str, Any]] = []
    for s, p in groups:
        while s - 1 >= 0 and times[s] - times[s - 1] <= 0.6 * beat_len_at(beats, times[s]) and dens[s - 1] >= 2:
            s -= 1
        while p + 1 < len(times) and times[p + 1] - times[p] <= 0.6 * beat_len_at(beats, times[p]) and dens[p + 1] >= 2:
            p += 1
        group_hits = [round(times[k], 3) for k in range(s, p + 1)]
        if len(group_hits) < 3:
            continue
        fills.append(_fill_record(group_hits, downbeats, sections))
    return continue_fills_past_release(fills, times, dens, beats, downbeats, sections)


def _fill_record(
    group_hits: list[float],
    downbeats: list[float],
    sections: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    last = group_hits[-1]
    rel = release_time(last, downbeats)
    kind = "burst" if (group_hits[-1] - group_hits[0]) <= 1.2 else "fill"
    release_kind = "payoff"
    if rel is not None and sections:
        before = _section_energy(sections, last)
        after = _section_energy(sections, rel + 0.05)
        if after + 1e-6 < before * 0.85:
            release_kind = "settle"
    return {
        "start": group_hits[0],
        "end": last,
        "start_s": group_hits[0],
        "end_s": last,
        "duration_s": round(last - group_hits[0], 3),
        "hits": group_hits,
        "count": len(group_hits),
        "kind": kind,
        "stem": "drums",
        "release_s": rel,
        "release_kind": release_kind,
    }


def continue_fills_past_release(
    fills: list[dict[str, Any]],
    times: list[float],
    dens: list[int],
    beats: list[float],
    downbeats: list[float],
    sections: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if not fills:
        return fills
    dens_at = {round(t, 3): dens[i] for i, t in enumerate(times)}
    density_times = [t for t in times if dens_at.get(round(t, 3), 0) >= 2]

    def extend_hits(hits: list[float]) -> list[float]:
        owned = [round(float(t), 3) for t in hits]
        last = owned[-1]
        rel = release_time(last, downbeats)
        changed = True
        while changed:
            changed = False
            for t in density_times:
                if t <= last + 1e-9:
                    continue
                bl = beat_len_at(beats, last)
                near_last = t - last <= 1.0 * bl + 0.02
                near_rel = rel is not None and 0.0 < t - float(rel) <= 1.0 * beat_len_at(beats, float(rel)) + 0.02
                if near_last or near_rel:
                    owned.append(round(t, 3))
                    last = owned[-1]
                    rel = release_time(last, downbeats)
                    changed = True
                    break
        return owned

    def cap_after_density_rest(hits: list[float]) -> list[float]:
        owned = [round(float(t), 3) for t in hits]
        dense = [t for t in owned if dens_at.get(round(t, 3), 0) >= FILL_DENSITY_MIN]
        if not dense:
            return owned
        last_dense = dense[-1]
        limit = last_dense + 1.0 * beat_len_at(beats, last_dense) + 0.02
        capped = [t for t in owned if t <= limit + 1e-9]
        return capped or owned

    extended = [_fill_record(extend_hits(list(fill.get("hits") or [])), downbeats, sections) for fill in fills]
    merged: list[dict[str, Any]] = []
    for fill in extended:
        if not merged:
            merged.append(fill)
            continue
        prev = merged[-1]
        gap = float(fill["start"]) - float(prev["end"])
        bl = beat_len_at(beats, float(prev["end"]))
        rel = prev.get("release_s")
        join = gap <= 1.0 * bl + 0.02 or (
            rel is not None and 0.0 <= float(fill["start"]) - float(rel) <= 1.0 * beat_len_at(beats, float(rel)) + 0.02
        )
        if join:
            hits = sorted({round(float(t), 3) for t in list(prev.get("hits") or []) + list(fill.get("hits") or [])})
            merged[-1] = _fill_record(hits, downbeats, sections)
        else:
            merged.append(fill)
    # Final invariant: no release may be followed by fill-density hits within 1 beat.
    # Cap: burst ends when fill-density hits have stopped for more than 1 beat.
    out: list[dict[str, Any]] = []
    for fill in merged:
        hits = cap_after_density_rest(extend_hits(list(fill.get("hits") or [])))
        out.append(_fill_record(hits, downbeats, sections))
    return out


def _section_energy(sections: list[dict[str, Any]], t: float) -> float:
    for sec in sections:
        if float(sec.get("start") or 0) - 1e-6 <= t <= float(sec.get("end") or 0) + 1e-6:
            return float(sec.get("energy") or 0.0)
    return 0.0


def percentile(xs: list[float], p: float) -> float:
    if not xs:
        return 0.0
    s = sorted(float(x) for x in xs)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * (p / 100.0)
    lo = int(math.floor(k))
    hi = min(len(s) - 1, lo + 1)
    frac = k - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def gate_vocal_onsets(
    onsets: list[float],
    rms: list[float],
    hz: float,
    t0: float = 0.0,
    ratio: float = VOCAL_GATE,
    lookahead: float = VOCAL_LOOKAHEAD_S,
) -> list[dict[str, Any]]:
    if not onsets:
        return []
    p95 = percentile(rms, 95) if rms else 0.0
    floor = max(1e-6, ratio * p95)
    kept: list[dict[str, Any]] = []
    for t in onsets:
        tt = float(t)
        if not rms or hz <= 0:
            kept.append({"t": round(tt, 3), "stem": "vocals"})
            continue
        i0 = max(0, int((tt - t0) * hz))
        i1 = min(len(rms), max(i0 + 1, int(math.ceil((tt + lookahead - t0) * hz))))
        peak = max(rms[i0:i1]) if i0 < len(rms) else 0.0
        if peak >= floor:
            kept.append({"t": round(tt, 3), "stem": "vocals", "level": round(float(peak), 4)})
    return kept


def apply_priority(events: list[dict[str, Any]], fps: float = 30.0) -> list[dict[str, Any]]:
    if not events:
        return []
    window = 2.0 / max(fps, 1.0)
    ordered = sorted(events, key=lambda e: (float(e["t"]), -PRIORITY.get(str(e.get("type")), 0)))
    kept: list[dict[str, Any]] = []
    for event in ordered:
        t = float(event["t"])
        pri = PRIORITY.get(str(event.get("type")), 0)
        collided = False
        for i, prev in enumerate(kept):
            if abs(float(prev["t"]) - t) <= window + 1e-9:
                prev_pri = PRIORITY.get(str(prev.get("type")), 0)
                if pri > prev_pri:
                    kept[i] = event
                collided = True
                break
        if not collided:
            kept.append(event)
    kept.sort(key=lambda e: (float(e["t"]), str(e.get("type"))))
    # density cap: at most one T4 inside 2 frames
    capped: list[dict[str, Any]] = []
    last_t4 = -1e9
    t4_window = 2.0 / max(fps, 1.0)
    merge_window = 3.0 / max(fps, 1.0)
    for event in kept:
        tier = int(event.get("tier") or 0)
        t = float(event["t"])
        if capped and t - float(capped[-1]["t"]) < merge_window and int(capped[-1].get("tier") or 0) >= tier:
            continue
        if tier >= 4 and t - last_t4 < t4_window:
            continue
        if tier >= 4:
            last_t4 = t
        capped.append(event)
    return capped


def snap_to_downbeat(t: float, downbeats: list[float], max_dt: float = 0.45) -> float:
    if not downbeats:
        return round(float(t), 3)
    best = min(downbeats, key=lambda d: abs(float(d) - float(t)))
    if abs(float(best) - float(t)) <= max_dt:
        return round(float(best), 3)
    return round(float(t), 3)


def union_section_bounds(
    duration: float,
    downbeats: list[float],
    energy_bounds: list[float],
    extra_bounds: list[float] | None = None,
) -> list[float]:
    raw = [0.0, float(duration)]
    raw.extend(float(x) for x in energy_bounds)
    raw.extend(float(x) for x in (extra_bounds or []))
    snapped = []
    for t in raw:
        if t <= 0.05:
            snapped.append(0.0)
        elif t >= duration - 0.05:
            snapped.append(round(float(duration), 3))
        else:
            snapped.append(snap_to_downbeat(t, downbeats))
    clean: list[float] = []
    for t in sorted(snapped):
        if not clean or t - clean[-1] >= 0.35:
            clean.append(t)
    if clean[-1] != round(float(duration), 3):
        clean.append(round(float(duration), 3))
    return clean


def stem_state_bounds(
    stems_energy: dict[str, Any] | None,
    downbeats: list[float],
    duration: float,
) -> list[float]:
    if not stems_energy or len(downbeats) < 3:
        return []
    hz = float(stems_energy.get("hz") or 10.0)
    names = [k for k in ("drums", "bass", "vocals", "other") if isinstance(stems_energy.get(k), list)]
    if len(names) < 2:
        return []
    bounds: list[float] = []
    for name in names:
        curve = [float(x) for x in stems_energy[name]]
        if not curve:
            continue
        p95 = max(percentile(curve, 95), 1e-6)
        active = [v >= 0.12 * p95 for v in curve]
        # stem entering or leaving for >= 1 bar
        i = 0
        n = len(active)
        while i < n:
            j = i
            while j < n and active[j] == active[i]:
                j += 1
            dur = (j - i) / hz
            if i > 0 and dur >= 1.5:
                bounds.append(i / hz)
            i = j
        # per-stem RMS vs its own level 2 bars earlier
    if len(downbeats) >= 3:
        bar = median([downbeats[i + 1] - downbeats[i] for i in range(len(downbeats) - 1)]) or 2.0
        for i in range(2, len(downbeats)):
            t = downbeats[i]
            t_prev = downbeats[i] - 2 * bar
            jump = 0.0
            for name in names:
                curve = [float(x) for x in stems_energy[name]]
                a = _curve_mean(curve, hz, t_prev, t_prev + bar)
                b = _curve_mean(curve, hz, t, min(duration, t + bar))
                jump = max(jump, abs(b - a) / max(a, b, 1e-6))
            if jump >= 0.55:
                bounds.append(float(t))
    return bounds


def _curve_mean(curve: list[float], hz: float, start: float, end: float) -> float:
    if not curve or hz <= 0:
        return 0.0
    i0 = max(0, int(start * hz))
    i1 = min(len(curve), max(i0 + 1, int(math.ceil(end * hz))))
    sl = curve[i0:i1]
    return sum(sl) / len(sl) if sl else 0.0


def detect_trills(onsets: list[float], group_s: float = 0.03, max_ioi: float = 0.13, min_n: int = 5) -> list[dict[str, Any]]:
    times = sorted(float(t) for t in onsets)
    if not times:
        return []
    grouped = [times[0]]
    for t in times[1:]:
        if t - grouped[-1] <= group_s:
            continue
        grouped.append(t)
    runs: list[dict[str, Any]] = []
    i = 0
    while i < len(grouped) - 1:
        j = i
        while j + 1 < len(grouped) and 0.02 < grouped[j + 1] - grouped[j] <= max_ioi:
            j += 1
        if j - i + 1 >= min_n:
            hits = [round(grouped[k], 3) for k in range(i, j + 1)]
            runs.append({"start": hits[0], "end": hits[-1], "hits": hits, "count": len(hits)})
            i = j + 1
        else:
            i += 1
    return runs


def detect_buildups(
    combined: list[float],
    hz: float,
    downbeats: list[float],
    drops: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not combined or hz <= 0 or len(downbeats) < 3:
        return []
    bar = median([downbeats[i + 1] - downbeats[i] for i in range(len(downbeats) - 1)]) or 2.0
    out: list[dict[str, Any]] = []
    drop_times = [float(d["t"] if isinstance(d, dict) else d) for d in drops]
    for drop_t in drop_times:
        start = drop_t - 2 * bar
        if start < 0:
            continue
        first = _curve_mean(combined, hz, start, start + bar)
        second = _curve_mean(combined, hz, start + bar, drop_t)
        if second > first * 1.08 or second - first >= 0.05:
            slope = (second - first) / max(bar, 1e-3)
            out.append(
                {
                    "start": round(max(0.0, start), 3),
                    "end": round(drop_t, 3),
                    "target_drop_s": round(drop_t, 3),
                    "slope": round(float(slope), 4),
                }
            )
    return out


def classify_band_onsets(y: Any, sr: int, onsets: list[float]) -> list[dict[str, Any]]:
    import numpy as np

    hits: list[dict[str, Any]] = []
    n = len(y)
    win = max(32, int(0.04 * sr))
    for t in onsets:
        start = int(float(t) * sr)
        sl = y[start : min(n, start + win)]
        if len(sl) < 16:
            continue
        pre = y[max(0, start - win) : start]
        if len(pre) == len(sl):
            sl = sl - pre
        windowed = sl * np.hanning(len(sl))
        spec = np.abs(np.fft.rfft(windowed))
        freqs = np.fft.rfftfreq(len(sl), 1.0 / sr)
        mag = spec + 1e-12
        centroid = float((freqs * mag).sum() / mag.sum())

        def band(lo: float, hi: float) -> float:
            mask = (freqs >= lo) & (freqs < hi)
            return float(spec[mask].sum()) if mask.any() else 0.0

        low = band(20, 150)
        mid = band(150, 2500)
        high = band(5000, min(12000, sr / 2 - 1))
        total = low + mid + high + 1e-9
        if high / total >= 0.48 and low / total < 0.22:
            cls = "hat"
        elif high / total >= 0.28 and low / total >= 0.12 and mid / total >= 0.18:
            cls = "crash"
        elif centroid <= 280 or low >= max(mid, high):
            cls = "kick"
        else:
            cls = "snare"
        strength = min(1.0, float(np.max(np.abs(y[start : min(n, start + win)]))))
        hits.append({"t": round(float(t), 3), "cls": cls, "strength": round(strength, 3)})
    return hits


def parse_midi_drum_hits(path: str) -> list[dict[str, Any]]:
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"MThd":
        return []
    hdr_len = int.from_bytes(data[4:8], "big")
    ppq = int.from_bytes(data[12:14], "big") or 480
    i = 8 + hdr_len
    tempo = 500000  # us per quarter
    hits: list[dict[str, Any]] = []
    while i + 8 <= len(data):
        if data[i : i + 4] != b"MTrk":
            break
        size = int.from_bytes(data[i + 4 : i + 8], "big")
        i += 8
        end = i + size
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
                running = status
            if status == 0xFF:
                meta = data[i]
                i += 1
                ln, i = _read_vlq(data, i)
                payload = data[i : i + ln]
                i += ln
                if meta == 0x51 and ln == 3:
                    tempo = int.from_bytes(payload, "big")
                continue
            if status in {0xF0, 0xF7}:
                ln, i = _read_vlq(data, i)
                i += ln
                continue
            kind = status & 0xF0
            if kind in {0xC0, 0xD0}:
                i += 1
                continue
            note = data[i]
            vel = data[i + 1] if i + 1 < len(data) else 0
            i += 2
            if kind == 0x90 and vel > 0:
                t = tick * (tempo / 1_000_000.0) / ppq
                cls = MIDI_CLASS.get(int(note), "snare")
                hits.append({"t": round(float(t), 3), "cls": cls, "strength": round(vel / 127.0, 3)})
        i = end
    hits.sort(key=lambda h: h["t"])
    return hits


def _read_vlq(data: bytes, i: int) -> tuple[int, int]:
    value = 0
    while i < len(data):
        byte = data[i]
        i += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            break
    return value, i


def transcribe_adtof(wav_path: str) -> list[dict[str, Any]] | None:
    try:
        from adtof_pytorch import transcribe_to_midi
    except ImportError:
        return None
    try:
        with tempfile.TemporaryDirectory(prefix="adtof-") as tmp:
            midi_path = os.path.join(tmp, "drums.mid")
            transcribe_to_midi(wav_path, midi_path)
            if not os.path.isfile(midi_path):
                return None
            return parse_midi_drum_hits(midi_path)
    except Exception:
        return None


def make_event(
    t: float,
    typ: str,
    stem: str,
    strength: float = 0.7,
    group_id: str | None = None,
    release_s: float | None = None,
    tier: int | None = None,
) -> dict[str, Any]:
    item = {
        "t": round(float(t), 3),
        "type": typ,
        "stem": stem,
        "strength": round(max(0.0, min(1.0, float(strength))), 3),
        "tier": int(tier if tier is not None else TIER_FOR_TYPE.get(typ, 2)),
    }
    if group_id:
        item["group_id"] = group_id
    if release_s is not None:
        item["release_s"] = round(float(release_s), 3)
    return item


def build_events(amap: dict[str, Any], fps: float = 30.0) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    sections = list(amap.get("sections") or [])
    for i, sec in enumerate(sections):
        if i == 0:
            continue
        events.append(make_event(float(sec["start"]), "section", "mix", 0.9, group_id=f"sec-{i}"))
    for drop in amap.get("drop_downbeats") or []:
        t = float(drop["t"] if isinstance(drop, dict) else drop)
        events.append(make_event(t, "drop", "mix", 1.0))
    for i, fill in enumerate(amap.get("fills") or amap.get("drum_bursts") or []):
        gid = f"fill-{i}"
        rel = fill.get("release_s")
        for hit in fill.get("hits") or []:
            events.append(make_event(float(hit), "fill_hit", "drums", 0.85, group_id=gid, release_s=rel, tier=3))
        if rel is not None:
            tier = 3 if fill.get("release_kind") == "settle" else 4
            events.append(make_event(float(rel), "fill_release", "drums", 0.95, group_id=gid, release_s=rel, tier=tier))
    for gap in amap.get("gaps") or []:
        events.append(make_event(float(gap["start_s"]), "gap", "mix", 0.4, tier=0))
        if gap.get("next_hit_s") is not None:
            events.append(make_event(float(gap["next_hit_s"]), "gap_shot", "mix", 1.0, tier=4))
    for item in amap.get("untranscribed_vocals") or []:
        t = float(item["t"] if isinstance(item, dict) else item)
        events.append(make_event(t, "untranscribed_vocal", "vocals", 0.8, tier=4))
    drop_times = [float(d["t"] if isinstance(d, dict) else d) for d in (amap.get("drop_downbeats") or [])]
    drop_spans = []
    for sec in sections:
        if str(sec.get("label") or "") in {"drop", "peak", "chorus"}:
            drop_spans.append((float(sec["start"]), float(sec["end"])))
    for hit in amap.get("drum_hits") or []:
        t = float(hit["t"])
        cls = str(hit.get("cls") or "")
        strength = float(hit.get("strength") or 0.5)
        in_drop = any(a - 1e-6 <= t <= b + 1e-6 for a, b in drop_spans) or any(abs(t - d) < 0.05 for d in drop_times)
        if cls == "kick" and in_drop:
            events.append(make_event(t, "kick", "drums", strength, tier=2))
        elif cls == "snare":
            events.append(make_event(t, "snare", "drums", strength, tier=2))
        elif cls == "crash":
            events.append(make_event(t, "crash", "drums", strength, tier=2))
        elif cls == "hat":
            events.append(make_event(t, "hat", "drums", min(strength, 0.4), tier=1))
    for trill in amap.get("trills") or []:
        for hit in trill.get("hits") or []:
            events.append(make_event(float(hit), "trill", "other", 0.6, tier=2))
    for item in amap.get("micro_dropouts") or []:
        events.append(make_event(float(item["start_s"]), "dropout", str(item.get("lead_stem") or "mix"), 0.6, tier=3))
    for line in amap.get("lyrics") or []:
        words = line.get("words") or []
        timed = [w for w in words if isinstance(w, dict) and w.get("start") is not None]
        if not timed and line.get("start") is not None:
            timed = [{"start": line.get("start"), "text": line.get("text") or ""}]
        for word in timed:
            item = make_event(float(word["start"]), "lyric", "vocals", 0.55, tier=2)
            text = str(word.get("text") or "").strip()
            if text:
                item["lyric"] = text
            events.append(item)
    events.sort(key=lambda e: (float(e["t"]), str(e.get("type"))))
    return apply_priority(events, fps=fps)


def tag_gap_fill_sequence(gaps: list[dict[str, Any]], fills: list[dict[str, Any]], beats: list[float]) -> list[dict[str, Any]]:
    out = []
    for gap in gaps:
        item = dict(gap)
        nxt = gap.get("next_hit_s")
        followed = False
        if nxt is not None:
            bar = 4 * (median([beats[i + 1] - beats[i] for i in range(len(beats) - 1)]) if len(beats) > 1 else 0.5)
            for fill in fills:
                start = float(fill.get("start", fill.get("start_s") or 0))
                if 0 <= start - float(nxt) <= bar + 0.05:
                    followed = True
                    break
        item["followed_by_fill"] = followed
        out.append(item)
    return out


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Kinetic helpers used by analyze_audio.py. Import this module; do not run analysis here.")
    return p.parse_args()


if __name__ == "__main__":
    parse_args()
    print("kinetic helpers: import from analyze_audio.py")
