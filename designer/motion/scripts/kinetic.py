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
    "chart_stream": 36,
    "chart_accent": 34,
    "chart_phrase": 37,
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
    "chart_stream": 2,
    "chart_accent": 2,
    "chart_phrase": 2,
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
FILL_MAX_BARS = 2.0
FILL_MAX_S = 4.0
BURST_MAX_S = 1.2
SECTION_FILL_FRAC = 0.25
SONG_FILL_FRAC_WARN = 0.30
CALM_LABELS = {"intro", "verse", "bridge", "breakdown", "outro"}
PEAK_LABELS = {"drop", "peak", "chorus"}
MIN_SHOT_BEATS = 1.0
STROBE_S = 0.25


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


def bar_len_at(beats: list[float], downbeats: list[float], t: float) -> float:
    if len(downbeats) >= 2:
        k = 0
        for i, d in enumerate(downbeats):
            if float(d) <= t:
                k = i
            else:
                break
        k = min(max(k, 0), len(downbeats) - 2)
        return max(1e-3, float(downbeats[k + 1]) - float(downbeats[k]))
    return 4.0 * beat_len_at(beats, t)


def fill_cap_s(beats: list[float], downbeats: list[float], t: float) -> float:
    return min(FILL_MAX_S, FILL_MAX_BARS * bar_len_at(beats, downbeats, t))


def _classes_at(hits: list[dict[str, Any]]) -> dict[float, set[str]]:
    out: dict[float, set[str]] = {}
    for hit in hits:
        cls = str(hit.get("cls") or "")
        if cls not in FILL_CLASSES:
            continue
        t = round(float(hit["t"]), 3)
        out.setdefault(t, set()).add(cls)
    return out


def _window_stats(
    times: list[float],
    classes_at: dict[float, set[str]],
    t0: float,
    t1: float,
) -> tuple[float, float, float]:
    sl = [t for t in times if t0 - 1e-9 <= t <= t1 + 1e-9]
    if not sl:
        return 0.0, 0.0, 0.0
    toms = sum(1 for t in sl if "tom" in classes_at.get(round(t, 3), set()))
    iois = [sl[i + 1] - sl[i] for i in range(len(sl) - 1)]
    dens = float(len(sl))
    return dens, (toms / max(len(sl), 1)), (median(iois) if iois else 0.0)


def _side_density(times: list[float], dens: list[int], beats: list[float], t: float, side: str) -> float | None:
    bl = beat_len_at(beats, t)
    if side == "left":
        vals = [dens[j] for j, u in enumerate(times) if t - 8 * bl <= u < t - 1.0 * bl]
    else:
        vals = [dens[j] for j, u in enumerate(times) if t + 1.0 * bl < u <= t + 8 * bl]
    if len(vals) < 2:
        return None
    return median(vals)


def _pattern_spike(
    times: list[float],
    classes_at: dict[float, set[str]],
    beats: list[float],
    t: float,
) -> bool:
    bl = beat_len_at(beats, t)
    local = _window_stats(times, classes_at, t - 0.6 * bl, t + 0.6 * bl)
    left = _window_stats(times, classes_at, t - 8 * bl, t - 1.0 * bl)
    right = _window_stats(times, classes_at, t + 1.0 * bl, t + 8 * bl)
    tom_sides = [x[1] for x in (left, right) if x[0] >= 2]
    ioi_sides = [x[2] for x in (left, right) if x[0] >= 2 and x[2] > 0]
    tom_base = min(tom_sides) if tom_sides else 0.0
    ioi_base = max(ioi_sides) if ioi_sides else 0.0
    tom_jump = local[1] >= tom_base + 0.35 and local[1] >= 0.40
    ioi_jump = ioi_base > 0 and local[2] > 0 and local[2] <= 0.72 * ioi_base
    return tom_jump or ioi_jump


def _pre_groove_density(times: list[float], dens: list[int], beats: list[float], t: float) -> float:
    bl = beat_len_at(beats, t)
    left = [dens[j] for j, u in enumerate(times) if t - 8 * bl <= u < t - 1.0 * bl]
    if len(left) >= 2:
        return median(left)
    right = [dens[j] for j, u in enumerate(times) if t + 1.0 * bl < u <= t + 8 * bl]
    if len(right) >= 2:
        return median(right)
    return 1.0


def _hit_is_candidate(
    i: int,
    times: list[float],
    dens: list[int],
    beats: list[float],
    classes_at: dict[float, set[str]],
) -> bool:
    t = times[i]
    left = _side_density(times, dens, beats, t, "left")
    right = _side_density(times, dens, beats, t, "right")
    ctx_vals = [x for x in (left, right) if x is not None]
    ctx = min(ctx_vals) if ctx_vals else 1.0
    dens_jump = dens[i] >= FILL_DENSITY_MIN and dens[i] >= ctx + 1.5
    pattern = dens[i] >= FILL_DENSITY_MIN and _pattern_spike(times, classes_at, beats, t)
    if not (dens_jump or pattern):
        return False
    # A louder groove that continues is not a fill.
    if right is not None and dens[i] <= right + 0.5 and (left is None or dens[i] >= (left or 0) + 1.5):
        if not pattern:
            return False
    return True


def _median_density_between(times: list[float], dens: list[int], t0: float, t1: float) -> float:
    vals = [dens[j] for j, u in enumerate(times) if t0 - 1e-9 <= u <= t1 + 1e-9]
    return median(vals) if vals else 0.0


def _group_returns_to_groove(
    times: list[float],
    dens: list[int],
    beats: list[float],
    classes_at: dict[float, set[str]],
    start: float,
    end: float,
) -> bool:
    bl = beat_len_at(beats, end)
    during = _median_density_between(times, dens, start, end)
    after = _median_density_between(times, dens, end + 0.75 * bl, end + 8 * bl)
    before = _median_density_between(times, dens, start - 8 * bl, start - 0.75 * bl)
    groove = before if before > 0 else after
    if after <= 0 and before <= 0:
        return True
    dens_returns = after > 0 and after <= max(groove, 1.0) + 0.75 and during >= after + 1.0
    tom_during = _window_stats(times, classes_at, start, end)[1]
    tom_after = _window_stats(times, classes_at, end + 0.5 * bl, end + 8 * bl)[1]
    tom_before = _window_stats(times, classes_at, start - 8 * bl, start - 0.5 * bl)[1]
    pattern_returns = tom_during >= 0.40 and tom_after <= max(tom_before, 0.15) + 0.10
    # If the next stretch stays as dense as the candidate, this is a new groove.
    if after > 0 and during <= after + 0.5 and not pattern_returns:
        return False
    return dens_returns or pattern_returns or (after > 0 and after + 1.0 <= during)


def detect_fills(
    hits: list[dict[str, Any]],
    beats: list[float],
    downbeats: list[float],
    sections: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    times = fill_hit_times(hits)
    if len(times) < 3:
        return []
    classes_at = _classes_at(hits)
    dens = []
    for t in times:
        window = WINDOW_BEATS * beat_len_at(beats, t)
        dens.append(sum(1 for u in times if abs(u - t) <= window + 1e-6))
    flag = [_hit_is_candidate(i, times, dens, beats, classes_at) for i in range(len(times))]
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
        groove = _pre_groove_density(times, dens, beats, times[s])
        while (
            s - 1 >= 0
            and times[s] - times[s - 1] <= 0.6 * beat_len_at(beats, times[s])
            and dens[s - 1] >= 2
            and (
                flag[s - 1]
                or dens[s - 1] >= groove + 1.0
                or _pattern_spike(times, classes_at, beats, times[s - 1])
            )
        ):
            s -= 1
        while (
            p + 1 < len(times)
            and times[p + 1] - times[p] <= 0.6 * beat_len_at(beats, times[p])
            and dens[p + 1] >= 2
            and (
                flag[p + 1]
                or dens[p + 1] >= groove + 1.0
                or _pattern_spike(times, classes_at, beats, times[p + 1])
            )
        ):
            p += 1
        group_hits = [round(times[k], 3) for k in range(s, p + 1)]
        group_hits = _cap_fill_hits(group_hits, beats, downbeats)
        if len(group_hits) < 3:
            continue
        if not _group_returns_to_groove(times, dens, beats, classes_at, group_hits[0], group_hits[-1]):
            continue
        fills.append(_fill_record(group_hits, downbeats, sections))
    fills = continue_fills_past_release(fills, times, dens, beats, downbeats, sections, classes_at)
    kept = []
    for fill in fills:
        if _group_returns_to_groove(
            times, dens, beats, classes_at, float(fill["start"]), float(fill["end"])
        ):
            kept.append(fill)
    return drop_section_covering_fills(kept, sections)


def _cap_fill_hits(group_hits: list[float], beats: list[float], downbeats: list[float]) -> list[float]:
    if not group_hits:
        return group_hits
    cap = fill_cap_s(beats, downbeats, group_hits[0])
    start = group_hits[0]
    return [t for t in group_hits if t - start <= cap + 1e-6]


def drop_section_covering_fills(
    fills: list[dict[str, Any]],
    sections: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    if not fills or not sections:
        return fills
    kept: list[dict[str, Any]] = []
    for fill in fills:
        kind = str(fill.get("kind") or "")
        dur = float(fill.get("duration_s") or 0.0)
        if kind == "burst" or dur <= BURST_MAX_S + 1e-6:
            kept.append(fill)
            continue
        start = float(fill.get("start") or fill.get("start_s") or 0.0)
        end = float(fill.get("end") or fill.get("end_s") or start)
        drop = False
        for sec in sections:
            a = float(sec.get("start") or 0.0)
            b = float(sec.get("end") or 0.0)
            span = max(b - a, 1e-6)
            overlap = max(0.0, min(end, b) - max(start, a))
            if overlap / span > SECTION_FILL_FRAC + 1e-9:
                drop = True
                break
        if not drop:
            kept.append(fill)
    return kept


def fill_coverage_report(
    fills: list[dict[str, Any]],
    duration: float,
) -> dict[str, Any]:
    dur = max(float(duration or 0.0), 1e-6)
    spans = []
    for fill in fills:
        start = float(fill.get("start") or fill.get("start_s") or 0.0)
        end = float(fill.get("end") or fill.get("end_s") or start)
        spans.append((start, max(start, end)))
    spans.sort()
    covered = 0.0
    cur_a = cur_b = None
    for a, b in spans:
        if cur_a is None:
            cur_a, cur_b = a, b
            continue
        if a <= float(cur_b) + 1e-6:
            cur_b = max(float(cur_b), b)
        else:
            covered += float(cur_b) - float(cur_a)
            cur_a, cur_b = a, b
    if cur_a is not None:
        covered += float(cur_b) - float(cur_a)
    frac = covered / dur
    warn = frac > SONG_FILL_FRAC_WARN + 1e-9
    return {
        "fill_cover_s": round(covered, 3),
        "fill_cover_frac": round(frac, 4),
        "fill_cover_warn": warn,
    }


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
    classes_at: dict[float, set[str]] | None = None,
) -> list[dict[str, Any]]:
    if not fills:
        return fills
    classes_at = classes_at or {}
    dens_at = {round(t, 3): dens[i] for i, t in enumerate(times)}
    index_at = {round(t, 3): i for i, t in enumerate(times)}

    def elevated_vs_groove(t: float, groove: float) -> bool:
        d = dens_at.get(round(t, 3), 0)
        i = index_at.get(round(t, 3))
        pattern = False
        if i is not None:
            pattern = _pattern_spike(times, classes_at, beats, times[i])
        return d >= 2 and (d >= groove + 1.0 or (pattern and d + 1e-9 >= groove))

    def extend_hits(hits: list[float]) -> list[float]:
        owned = [round(float(t), 3) for t in hits]
        if not owned:
            return owned
        start = owned[0]
        last = owned[-1]
        rel = release_time(last, downbeats)
        cap = fill_cap_s(beats, downbeats, start)
        groove = _pre_groove_density(times, dens, beats, start)
        changed = True
        while changed:
            changed = False
            for t in times:
                if t <= last + 1e-9:
                    continue
                if t - start > cap + 1e-6:
                    break
                bl = beat_len_at(beats, last)
                near_last = t - last <= 1.0 * bl + 0.02
                near_rel = rel is not None and 0.0 < t - float(rel) <= 1.0 * beat_len_at(beats, float(rel)) + 0.02
                if not (near_last or near_rel):
                    continue
                if not elevated_vs_groove(t, groove):
                    continue
                owned.append(round(t, 3))
                last = owned[-1]
                rel = release_time(last, downbeats)
                changed = True
                break
        return _cap_fill_hits(owned, beats, downbeats)

    def cap_after_density_rest(hits: list[float]) -> list[float]:
        owned = [round(float(t), 3) for t in hits]
        if not owned:
            return owned
        groove = _pre_groove_density(times, dens, beats, owned[0])
        dense = [t for t in owned if elevated_vs_groove(t, groove)]
        if not dense:
            dense = [t for t in owned if dens_at.get(round(t, 3), 0) >= FILL_DENSITY_MIN]
        if not dense:
            return owned
        last_dense = dense[-1]
        limit = last_dense + 1.0 * beat_len_at(beats, last_dense) + 0.02
        capped = [t for t in owned if t <= limit + 1e-9]
        return _cap_fill_hits(capped or owned, beats, downbeats)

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
        joined_hits = sorted({round(float(t), 3) for t in list(prev.get("hits") or []) + list(fill.get("hits") or [])})
        cap = fill_cap_s(beats, downbeats, float(prev["start"]))
        too_long = joined_hits and (joined_hits[-1] - joined_hits[0] > cap + 1e-6)
        groove = _pre_groove_density(times, dens, beats, float(prev["start"]))
        nxt = float(fill["start"])
        groove_resumed = not elevated_vs_groove(nxt, groove)
        if join and not too_long and not groove_resumed:
            merged[-1] = _fill_record(_cap_fill_hits(joined_hits, beats, downbeats), downbeats, sections)
        else:
            merged.append(fill)
    # Final invariant: no release may be followed by fill-density hits within 1 beat.
    # Cap: burst ends when fill-density hits have stopped for more than 1 beat.
    out: list[dict[str, Any]] = []
    for fill in merged:
        hits = cap_after_density_rest(extend_hits(list(fill.get("hits") or [])))
        if len(hits) >= 3:
            out.append(_fill_record(hits, downbeats, sections))
    return out


def _section_energy(sections: list[dict[str, Any]], t: float) -> float:
    for sec in sections:
        if float(sec.get("start") or 0) - 1e-6 <= t <= float(sec.get("end") or 0) + 1e-6:
            return float(sec.get("energy") or 0.0)
    return 0.0


def energy_level_for_section(sec: dict[str, Any], max_energy: float = 0.0) -> str:
    existing = str(sec.get("energy_level") or "")
    if existing in {"calm", "mid", "peak"}:
        return existing
    label = str(sec.get("label") or "")
    energy = float(sec.get("energy") or 0.0)
    if label in PEAK_LABELS:
        return "peak"
    if label == "buildup":
        return "mid"
    if label in CALM_LABELS:
        if max_energy > 0 and energy >= 0.75 * max_energy and label == "verse":
            return "mid"
        return "calm"
    if max_energy > 0 and energy >= 0.75 * max_energy:
        return "peak"
    if max_energy > 0 and energy <= 0.45 * max_energy:
        return "calm"
    return "mid"


def annotate_section_energy_levels(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    max_e = max((float(s.get("energy") or 0.0) for s in sections), default=0.0)
    for sec in sections:
        sec["energy_level"] = energy_level_for_section(sec, max_e)
    return sections


def energy_level_at(sections: list[dict[str, Any]], t: float) -> str:
    max_e = max((float(s.get("energy") or 0.0) for s in sections), default=0.0)
    for sec in sections:
        if float(sec.get("start") or 0) - 1e-6 <= t <= float(sec.get("end") or 0) + 1e-6:
            return energy_level_for_section(sec, max_e)
    return "mid"


def t3_budget_per_bar(level: str) -> float:
    if level == "calm":
        return 0.5
    if level == "peak":
        return 4.0
    return 1.0


def is_true_burst(fill: dict[str, Any]) -> bool:
    kind = str(fill.get("kind") or "")
    dur = float(fill.get("duration_s") or 0.0)
    if dur <= 0:
        start = float(fill.get("start") or fill.get("start_s") or 0.0)
        end = float(fill.get("end") or fill.get("end_s") or start)
        dur = max(0.0, end - start)
    return kind == "burst" or dur <= BURST_MAX_S + 1e-6


def in_burst_span(t: float, fills: list[dict[str, Any]]) -> bool:
    for fill in fills:
        if not is_true_burst(fill):
            continue
        start = float(fill.get("start") or fill.get("start_s") or 0.0)
        end = float(fill.get("end") or fill.get("end_s") or start)
        if start - 1e-6 <= t <= end + 1e-6:
            return True
    return False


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
    sections = annotate_section_energy_levels(list(amap.get("sections") or []))
    amap["sections"] = sections
    fills = list(amap.get("fills") or amap.get("drum_bursts") or [])
    beats = [float(t) for t in (amap.get("beats") or [])]
    downbeats = [float(t) for t in (amap.get("downbeats") or [])]
    t3_used: dict[tuple[int, int], int] = {}
    for i, sec in enumerate(sections):
        if i == 0:
            continue
        events.append(make_event(float(sec["start"]), "section", "mix", 0.9, group_id=f"sec-{i}"))
    for drop in amap.get("drop_downbeats") or []:
        t = float(drop["t"] if isinstance(drop, dict) else drop)
        events.append(make_event(t, "drop", "mix", 1.0))
    for i, fill in enumerate(fills):
        gid = f"fill-{i}"
        rel = fill.get("release_s")
        burst = is_true_burst(fill)
        for hit in fill.get("hits") or []:
            t = float(hit)
            level = energy_level_at(sections, t)
            if burst:
                tier = 3
            elif level == "calm":
                tier = 2
            else:
                bar = bar_len_at(beats, downbeats, t)
                bar_i = int(math.floor(t / max(bar, 1e-3)))
                key = (bar_i, 0)
                used = t3_used.get(key, 0)
                budget = t3_budget_per_bar(level)
                allow = used < 1 if budget < 1.0 else used < budget - 1e-9
                if budget < 1.0:
                    allow = used < 1 and (bar_i % 2 == 0)
                if allow:
                    t3_used[key] = used + 1
                    tier = 3
                else:
                    tier = 2
            events.append(make_event(t, "fill_hit", "drums", 0.85, group_id=gid, release_s=rel, tier=tier))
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
    events = merge_short_shot_events(events, beats, fills)
    return apply_priority(events, fps=fps)


def merge_short_shot_events(
    events: list[dict[str, Any]],
    beats: list[float],
    fills: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    last_cut = -1e9
    out: list[dict[str, Any]] = []
    for event in events:
        item = dict(event)
        tier = int(item.get("tier") or 0)
        t = float(item["t"])
        typ = str(item.get("type") or "")
        hard = typ in {"drop", "section", "gap_shot", "vocal_chop", "untranscribed_vocal", "chart_kiai"}
        if tier >= 3 and not hard and not in_burst_span(t, fills):
            min_shot = MIN_SHOT_BEATS * beat_len_at(beats, t)
            if t - last_cut < min_shot - 1e-6:
                item["tier"] = 2
            else:
                last_cut = t
        elif tier >= 3:
            last_cut = t
        out.append(item)
    return out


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
