#!/usr/bin/env python3
"""Fetch osu! beatmap charts as local timing data and align them to a track."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from typing import Any

USER_AGENT = "designer-motion/2.0 (+https://github.com/stoy109/designer-GB)"
OSU_TOKEN_URL = "https://osu.ppy.sh/oauth/token"
OSU_SEARCH_URL = "https://osu.ppy.sh/api/v2/beatmapsets/search"
OSU_FILE_URL = "https://osu.ppy.sh/osu/{map_id}"
DIRECT_SEARCH_URL = "https://osu.direct/api/v2/search"
DIRECT_DOWNLOAD_URL = "https://osu.direct/api/d/{set_id}"
DIRECT_OSU_URL = "https://osu.direct/api/osu/{map_id}"
ALIGN_SR = 22050
ALIGN_HOP = 512
CONFIRM_S = 0.030
MIN_ALIGN_CONFIDENCE = 0.42
MIN_CONFIRM_RATIO = 0.18
MODE_NAME = {0: "osu", 1: "taiko", 2: "fruits", 3: "mania"}
AUDIO_EXTS = (".mp3", ".ogg", ".wav", ".flac", ".m4a")
DEFAULT_SLIDER_MULTIPLIER = 1.4
SV_MIN = 0.1
SV_MAX = 10.0


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Search, parse, and align osu! charts as local kinetic timing data."
    )
    p.add_argument("--audio", default="", help="local audio to align against")
    p.add_argument("--audio-map", default="", help="audio-map.json to merge chart events into")
    p.add_argument("--osz", default="", help="local .osz path; skip search")
    p.add_argument("--title", default="", help="song title")
    p.add_argument("--artist", default="", help="artist name")
    p.add_argument("--title-unicode", default="", help="original-script title")
    p.add_argument("--artist-unicode", default="", help="original-script artist")
    p.add_argument("--cache-dir", default="", help="directory for downloaded .osz files")
    p.add_argument("--out", default="", help="write chart JSON here")
    p.add_argument("--skip-search", action="store_true", help="do not query remote catalogs")
    return p.parse_args()


def http_request(
    url: str,
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
    timeout: int = 30,
    method: str | None = None,
) -> tuple[int, bytes, dict[str, str]]:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as e:
        body = e.read() if e.fp else b""
        return e.code, body, {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
    except urllib.error.URLError as e:
        return 0, str(e.reason).encode("utf-8", "replace"), {}


def official_token() -> str:
    client_id = os.environ.get("OSU_CLIENT_ID") or ""
    client_secret = os.environ.get("OSU_CLIENT_SECRET") or ""
    if not client_id or not client_secret:
        return ""
    payload = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
            "scope": "public",
        }
    ).encode("utf-8")
    status, body, _ = http_request(
        OSU_TOKEN_URL,
        headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
        data=payload,
        method="POST",
    )
    if status != 200:
        return ""
    try:
        data = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        return ""
    return str(data.get("access_token") or "")


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def search_queries(title: str, artist: str, title_unicode: str = "", artist_unicode: str = "") -> list[str]:
    pairs = [
        (artist, title),
        (artist_unicode, title_unicode),
        (artist, title_unicode),
        (artist_unicode, title),
        ("", title),
        ("", title_unicode),
    ]
    out: list[str] = []
    seen: set[str] = set()
    for art, tit in pairs:
        q = " ".join(part for part in (art.strip(), tit.strip()) if part)
        key = q.lower()
        if q and key not in seen:
            seen.add(key)
            out.append(q)
    return out


def _set_modes(item: dict[str, Any]) -> set[str]:
    modes: set[str] = set()
    for raw in item.get("modes") or []:
        if isinstance(raw, int):
            modes.add(MODE_NAME.get(raw, str(raw)))
        else:
            modes.add(str(raw))
    for beatmap in item.get("beatmaps") or []:
        mode = beatmap.get("mode")
        if mode:
            modes.add(str(mode))
        elif beatmap.get("mode_int") is not None:
            modes.add(MODE_NAME.get(int(beatmap["mode_int"]), str(beatmap["mode_int"])))
    return modes


def score_beatmapset(item: dict[str, Any], title: str, artist: str) -> float:
    status = str(item.get("status") or "").lower()
    ranked = 3.0 if status in {"ranked", "approved"} else 1.5 if status == "loved" else 0.4
    plays = float(item.get("play_count") or 0.0)
    favs = float(item.get("favourite_count") or 0.0)
    title_hit = 2.0 if title and _norm(title) and _norm(title) in _norm(str(item.get("title") or "") + str(item.get("title_unicode") or "")) else 0.0
    artist_hit = 2.0 if artist and _norm(artist) and _norm(artist) in _norm(str(item.get("artist") or "") + str(item.get("artist_unicode") or "")) else 0.0
    modes = _set_modes(item)
    mode_bonus = 0.0
    if "mania" in modes:
        mode_bonus += 1.4
    if "taiko" in modes:
        mode_bonus += 1.1
    if "osu" in modes:
        mode_bonus += 0.6
    return ranked * 10.0 + title_hit + artist_hit + mode_bonus + (plays ** 0.5) / 40.0 + favs / 200.0


def parse_search_payload(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        rows = payload.get("beatmapsets") or payload.get("data") or []
    else:
        rows = payload
    if not isinstance(rows, list):
        return []
    out = []
    for item in rows:
        if isinstance(item, dict) and item.get("id") is not None:
            out.append(item)
    return out


def search_osu_direct(query: str, mode: str = "") -> list[dict[str, Any]]:
    params = {"q": query, "amount": "50"}
    if mode:
        params["mode"] = mode
    url = DIRECT_SEARCH_URL + "?" + urllib.parse.urlencode(params)
    status, body, _ = http_request(url, headers={"Accept": "application/json"})
    if status != 200:
        return []
    try:
        return parse_search_payload(json.loads(body.decode("utf-8")))
    except json.JSONDecodeError:
        return []


def search_official(query: str, token: str) -> list[dict[str, Any]]:
    if not token:
        return []
    url = OSU_SEARCH_URL + "?" + urllib.parse.urlencode({"q": query})
    status, body, _ = http_request(
        url,
        headers={"Accept": "application/json", "Authorization": f"Bearer {token}"},
    )
    if status != 200:
        return []
    try:
        return parse_search_payload(json.loads(body.decode("utf-8")))
    except json.JSONDecodeError:
        return []


def pick_beatmapset(
    title: str,
    artist: str,
    title_unicode: str = "",
    artist_unicode: str = "",
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    meta: dict[str, Any] = {"queries": [], "sources": [], "candidates": 0}
    found: dict[int, dict[str, Any]] = {}
    token = official_token()
    if token:
        meta["sources"].append("osu.ppy.sh/api/v2")
    meta["sources"].append("osu.direct")
    for query in search_queries(title, artist, title_unicode, artist_unicode):
        meta["queries"].append(query)
        rows = search_official(query, token) if token else []
        if not rows:
            rows = search_osu_direct(query)
        for item in rows:
            found[int(item["id"])] = item
        if found:
            break
    meta["candidates"] = len(found)
    if not found:
        return None, meta
    ranked = sorted(found.values(), key=lambda item: score_beatmapset(item, title, artist), reverse=True)
    return ranked[0], meta


def download_osz(set_id: int, dest: str) -> bool:
    os.makedirs(os.path.dirname(os.path.abspath(dest)) or ".", exist_ok=True)
    urls = [
        DIRECT_DOWNLOAD_URL.format(set_id=int(set_id)) + "?noVideo=1",
        DIRECT_DOWNLOAD_URL.format(set_id=int(set_id)),
    ]
    for url in urls:
        status, body, headers = http_request(url, timeout=90)
        if status == 200 and body[:2] == b"PK":
            with open(dest, "wb") as f:
                f.write(body)
            return True
        if status == 429:
            continue
        _ = headers
    return False


def _safe_extract_member(zf: zipfile.ZipFile, name: str, dest_dir: str) -> str:
    base = os.path.basename(name)
    if not base or base in {".", ".."}:
        raise ValueError("unsafe zip member")
    target = os.path.join(dest_dir, base)
    with zf.open(name) as src, open(target, "wb") as out:
        shutil.copyfileobj(src, out)
    return target


def list_osz(path: str) -> list[str]:
    with zipfile.ZipFile(path) as zf:
        return zf.namelist()


def parse_osu_text(text: str, filename: str = "") -> dict[str, Any]:
    section = ""
    general: dict[str, str] = {}
    metadata: dict[str, str] = {}
    difficulty: dict[str, str] = {}
    timing: list[dict[str, Any]] = []
    objects: list[dict[str, Any]] = []
    events_lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if section == "Events":
            events_lines.append(raw.rstrip("\n"))
            continue
        if section in {"General", "Metadata", "Difficulty", "Editor"} and ":" in line:
            key, value = line.split(":", 1)
            bucket = {"General": general, "Metadata": metadata, "Difficulty": difficulty}.get(section)
            if bucket is not None:
                bucket[key.strip()] = value.strip()
            continue
        if section == "TimingPoints":
            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 2:
                continue
            time_ms = float(parts[0])
            beat_length = float(parts[1])
            meter = int(float(parts[2])) if len(parts) > 2 and parts[2] else 4
            uninherited = int(float(parts[6])) if len(parts) > 6 and parts[6] else (1 if beat_length > 0 else 0)
            effects = int(float(parts[7])) if len(parts) > 7 and parts[7] else 0
            bpm = None
            if uninherited and beat_length > 0:
                bpm = 60000.0 / beat_length
            timing.append(
                {
                    "t": round(time_ms / 1000.0, 4),
                    "beat_length_ms": beat_length,
                    "meter": meter,
                    "uninherited": bool(uninherited),
                    "kiai": bool(effects & 1),
                    "bpm": None if bpm is None else round(bpm, 3),
                }
            )
            continue
        if section == "HitObjects":
            parts = line.split(",")
            if len(parts) < 5:
                continue
            x = float(parts[0])
            y = float(parts[1])
            time_ms = float(parts[2])
            typ = int(parts[3])
            hit_sound = int(parts[4])
            extra = parts[5:]
            objects.append(
                {
                    "x": x,
                    "y": y,
                    "t": round(time_ms / 1000.0, 4),
                    "type": typ,
                    "hit_sound": hit_sound,
                    "extra": extra,
                    "circle": bool(typ & 1),
                    "slider": bool(typ & 2),
                    "spinner": bool(typ & 8),
                    "hold": bool(typ & 128),
                    "new_combo": bool(typ & 4),
                }
            )
    mode = int(general.get("Mode") or 0)
    keys = int(float(difficulty.get("CircleSize") or 4))
    try:
        slider_multiplier = float(difficulty.get("SliderMultiplier") or DEFAULT_SLIDER_MULTIPLIER)
    except ValueError:
        slider_multiplier = DEFAULT_SLIDER_MULTIPLIER
    if slider_multiplier <= 0:
        slider_multiplier = DEFAULT_SLIDER_MULTIPLIER
    storyboard_cues = parse_storyboard_cues("\n".join(events_lines))
    return {
        "file": filename,
        "mode": mode,
        "mode_name": MODE_NAME.get(mode, str(mode)),
        "audio_filename": general.get("AudioFilename") or "",
        "title": metadata.get("Title") or "",
        "title_unicode": metadata.get("TitleUnicode") or "",
        "artist": metadata.get("Artist") or "",
        "artist_unicode": metadata.get("ArtistUnicode") or "",
        "version": metadata.get("Version") or "",
        "keys": keys,
        "slider_multiplier": slider_multiplier,
        "timing": timing,
        "hit_objects": objects,
        "storyboard_cues": storyboard_cues,
    }


def parse_osu_file(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8", errors="replace") as f:
        return parse_osu_text(f.read(), filename=os.path.basename(path))


def _slider_velocity_at(timing: list[dict[str, Any]], t: float) -> float:
    sv = 1.0
    for point in timing:
        if float(point["t"]) - 1e-6 > t:
            break
        if point.get("uninherited"):
            sv = 1.0
            continue
        beat_length = float(point.get("beat_length_ms") or 0)
        if beat_length < 0:
            sv = min(SV_MAX, max(SV_MIN, -100.0 / beat_length))
    return sv


def _beat_length_at(timing: list[dict[str, Any]], t: float) -> float:
    beat = 500.0
    for point in timing:
        if float(point["t"]) - 1e-6 > t:
            break
        if point.get("uninherited") and float(point.get("beat_length_ms") or 0) > 0:
            beat = float(point["beat_length_ms"])
    return beat


def object_end_s(obj: dict[str, Any], chart: dict[str, Any]) -> float:
    extra = list(obj.get("extra") or [])
    t = float(obj["t"])
    if obj.get("spinner") and extra:
        try:
            return float(extra[0]) / 1000.0
        except ValueError:
            return t
    if obj.get("hold") and extra:
        try:
            return float(str(extra[0]).split(":")[0]) / 1000.0
        except ValueError:
            return t
    if obj.get("slider") and len(extra) >= 3:
        try:
            slides = max(1, int(float(extra[1])))
            length = float(extra[2])
        except ValueError:
            return t
        duration = slider_duration_s(chart, t, length, slides)
        return t + max(0.0, duration)
    return t


def slider_multiplier_of(chart: dict[str, Any]) -> float:
    try:
        value = float(chart.get("slider_multiplier") or DEFAULT_SLIDER_MULTIPLIER)
    except (TypeError, ValueError):
        value = DEFAULT_SLIDER_MULTIPLIER
    return value if value > 0 else DEFAULT_SLIDER_MULTIPLIER


def slider_duration_s(chart: dict[str, Any], t: float, length: float, slides: int) -> float:
    # pixelLength / (SliderMultiplier * 100 * SV) * beatLength * slides
    beat = _beat_length_at(chart.get("timing") or [], t)
    sv = _slider_velocity_at(chart.get("timing") or [], t)
    multiplier = slider_multiplier_of(chart)
    slides = max(1, int(slides))
    return (float(length) / (100.0 * multiplier * sv)) * (beat / 1000.0) * slides


def hitsound_weight(mask: int) -> dict[str, Any]:
    bits = int(mask or 0)
    finish = bool(bits & 4)
    clap = bool(bits & 8)
    whistle = bool(bits & 2)
    if finish:
        weight = "heavy"
        recovery = "long"
    elif clap or whistle:
        weight = "light"
        recovery = "short"
    else:
        weight = "medium"
        recovery = "medium"
    return {
        "mask": bits,
        "finish": finish,
        "clap": clap,
        "whistle": whistle,
        "weight": weight,
        "recovery": recovery,
    }


def parse_storyboard_cues(text: str) -> list[dict[str, Any]]:
    cues: list[dict[str, Any]] = []
    if not text:
        return cues
    cmd_re = re.compile(r"^\s*_?(S|M|MX|MY|V|R|F)\s*,", re.IGNORECASE)
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("//") or not cmd_re.match(line):
            continue
        parts = [p.strip() for p in line.lstrip("_").split(",")]
        if len(parts) < 4:
            continue
        kind = parts[0].upper()
        try:
            start_ms = float(parts[2])
            end_ms = float(parts[3]) if parts[3] else start_ms
        except ValueError:
            continue
        hint = "camera"
        if kind == "S" and len(parts) >= 5:
            try:
                start_scale = float(parts[4])
                end_scale = float(parts[5]) if len(parts) > 5 and parts[5] else start_scale
            except ValueError:
                start_scale = end_scale = 1.0
            if end_scale > start_scale + 1e-6:
                hint = "tight_crop"
            elif end_scale < start_scale - 1e-6:
                hint = "reveal"
            else:
                hint = "scale_hold"
        elif kind == "V" and len(parts) >= 6:
            try:
                sx, sy = float(parts[4]), float(parts[5])
                ex = float(parts[6]) if len(parts) > 6 and parts[6] else sx
                ey = float(parts[7]) if len(parts) > 7 and parts[7] else sy
            except ValueError:
                sx = sy = ex = ey = 1.0
            if (ex + ey) > (sx + sy) + 1e-6:
                hint = "tight_crop"
            elif (ex + ey) < (sx + sy) - 1e-6:
                hint = "reveal"
            else:
                hint = "scale_hold"
        elif kind in {"M", "MX", "MY"}:
            hint = "pan"
        elif kind == "R":
            hint = "roll"
        elif kind == "F":
            hint = "fade"
        cues.append(
            {
                "t": round(start_ms / 1000.0, 3),
                "end": round(end_ms / 1000.0, 3),
                "type": "storyboard_camera",
                "hint": hint,
                "command": kind,
            }
        )
    cues.sort(key=lambda c: (float(c["t"]), str(c.get("hint"))))
    return cues


def chart_cues_from_parsed(chart: dict[str, Any]) -> list[dict[str, Any]]:
    cues: list[dict[str, Any]] = []
    mode_name = str(chart.get("mode_name") or MODE_NAME.get(int(chart.get("mode") or 0), "osu"))
    for obj in chart.get("hit_objects") or []:
        t = float(obj["t"])
        sound = hitsound_weight(int(obj.get("hit_sound") or 0))
        base = {
            "mode": mode_name,
            "hitsound": sound["mask"],
            "weight": sound["weight"],
            "recovery": sound["recovery"],
        }
        if obj.get("new_combo"):
            cues.append({"t": round(t, 3), "type": "new_combo", "hint": "phrase_start", **base})
        if obj.get("slider"):
            extra = list(obj.get("extra") or [])
            try:
                slides = max(1, int(float(extra[1])))
                length = float(extra[2])
            except (IndexError, ValueError):
                slides, length = 1, 0.0
            span = slider_duration_s(chart, t, length, 1) if length else 0.0
            for i in range(slides + 1):
                edge_t = t + i * span
                if i == 0:
                    edge_type, hint = "slider_head", "travel_start"
                elif i == slides:
                    edge_type, hint = "slider_tail", "gesture_end"
                else:
                    edge_type, hint = "slider_reversal", "redirect"
                cues.append({"t": round(edge_t, 3), "type": edge_type, "hint": hint, **base})
            continue
        if obj.get("spinner") or obj.get("hold"):
            end = object_end_s(obj, chart)
            cues.append(
                {
                    "t": round(t, 3),
                    "end": round(end, 3),
                    "type": "hold_start",
                    "hint": "hold",
                    **base,
                }
            )
            cues.append({"t": round(end, 3), "type": "hold_end" if obj.get("hold") else "spinner_end", "hint": "release", **base})
            continue
        cues.append({"t": round(t, 3), "type": "hit", "hint": "onset", **base})
    for cue in chart.get("storyboard_cues") or []:
        cues.append(dict(cue))
    cues.sort(key=lambda c: (float(c["t"]), str(c.get("type"))))
    return cues


def kiai_spans(timing: list[dict[str, Any]]) -> list[tuple[float, float | None]]:
    spans: list[tuple[float, float | None]] = []
    active = False
    start = 0.0
    for point in timing:
        kiai = bool(point.get("kiai"))
        t = float(point["t"])
        if kiai and not active:
            start = t
            active = True
        elif (not kiai) and active:
            spans.append((start, t))
            active = False
    if active:
        spans.append((start, None))
    return spans


def _in_kiai(t: float, spans: list[tuple[float, float | None]]) -> bool:
    for start, end in spans:
        if t + 1e-6 >= start and (end is None or t < end - 1e-6):
            return True
    return False


def _mania_column(x: float, keys: int) -> int:
    keys = max(1, int(keys))
    return max(0, min(keys - 1, int(x * keys / 512.0)))


def chart_events_from_parsed(chart: dict[str, Any]) -> list[dict[str, Any]]:
    mode = int(chart.get("mode") or 0)
    keys = int(chart.get("keys") or 4)
    timing = list(chart.get("timing") or [])
    spans = kiai_spans(timing)
    events: list[dict[str, Any]] = []
    for start, _end in spans:
        events.append(
            {
                "t": round(start, 3),
                "type": "chart_kiai",
                "stem": "mix",
                "strength": 0.95,
                "tier": 4,
                "mode": MODE_NAME.get(mode, str(mode)),
                "hint": "section_or_drop",
            }
        )
    hits = list(chart.get("hit_objects") or [])
    by_time: dict[float, list[dict[str, Any]]] = {}
    for obj in hits:
        by_time.setdefault(round(float(obj["t"]), 3), []).append(obj)
    times = sorted(float(obj["t"]) for obj in hits)
    for obj in hits:
        t = float(obj["t"])
        hint = "hit"
        tier = 2
        strength = 0.55
        typ = "chart_hit"
        if obj.get("spinner") or obj.get("hold"):
            hint = "hold"
            typ = "chart_hold"
            tier = 2
            strength = 0.7
            end = object_end_s(obj, chart)
            events.append(
                {
                    "t": round(t, 3),
                    "type": typ,
                    "stem": "mix",
                    "strength": strength,
                    "tier": tier,
                    "mode": MODE_NAME.get(mode, str(mode)),
                    "hint": hint,
                    "end": round(end, 3),
                }
            )
            continue
        chord = by_time.get(round(t, 3), [])
        finish = bool(int(obj.get("hit_sound") or 0) & 4)
        whistle_or_clap = bool(int(obj.get("hit_sound") or 0) & 10)
        if mode == 1 and finish:
            hint = "accent"
            typ = "chart_accent"
            tier = 2
            strength = 0.9
        elif mode == 3 and len(chord) >= 2:
            hint = "accent"
            typ = "chart_accent"
            tier = 2
            strength = 0.88
        elif obj.get("slider") and finish:
            hint = "accent"
            typ = "chart_accent"
            tier = 2
            strength = 0.8
        elif mode == 1 and whistle_or_clap:
            hint = "kat"
            strength = 0.6
        elif mode == 3:
            hint = f"column_{_mania_column(float(obj['x']), keys)}"
        events.append(
            {
                "t": round(t, 3),
                "type": typ,
                "stem": "drums" if mode in {1, 3} else "other",
                "strength": strength,
                "tier": tier,
                "mode": MODE_NAME.get(mode, str(mode)),
                "hint": hint,
                "kiai": _in_kiai(t, spans),
            }
        )
        if obj.get("new_combo"):
            events.append(
                {
                    "t": round(t, 3),
                    "type": "chart_phrase",
                    "stem": "mix",
                    "strength": 0.7,
                    "tier": 2,
                    "mode": MODE_NAME.get(mode, str(mode)),
                    "hint": "phrase_start",
                    "kiai": _in_kiai(t, spans),
                }
            )
    # dense streams -> accent runs, not cuts
    i = 0
    while i < len(times):
        j = i
        while j + 1 < len(times) and times[j + 1] - times[j] <= 0.13:
            j += 1
        if j - i + 1 >= 6:
            stream = [round(times[k], 3) for k in range(i, j + 1)]
            for t in stream:
                events.append(
                    {
                        "t": t,
                        "type": "chart_stream",
                        "stem": "drums",
                        "strength": 0.82,
                        "tier": 2,
                        "mode": MODE_NAME.get(mode, str(mode)),
                        "hint": "accent_run",
                    }
                )
            i = j + 1
        else:
            i += 1
    events.sort(key=lambda e: (float(e["t"]), str(e.get("type"))))
    return events


def pick_difficulties(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_mode: dict[int, list[dict[str, Any]]] = {}
    for chart in charts:
        by_mode.setdefault(int(chart.get("mode") or 0), []).append(chart)
    picked: list[dict[str, Any]] = []
    for mode in (3, 1, 0, 2):
        rows = by_mode.get(mode) or []
        if not rows:
            continue
        rows = sorted(rows, key=lambda c: (len(c.get("hit_objects") or []), str(c.get("version") or "")), reverse=True)
        picked.append(rows[0])
    return picked


def merge_chart_events(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    for chart in pick_difficulties(charts):
        merged.extend(chart_events_from_parsed(chart))
    merged.sort(key=lambda e: (float(e["t"]), str(e.get("type"))))
    return merged


def merge_chart_cues(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen_story: set[tuple[Any, ...]] = set()
    for chart in pick_difficulties(charts):
        for cue in chart_cues_from_parsed(chart):
            if cue.get("type") == "storyboard_camera":
                key = (round(float(cue["t"]), 3), cue.get("hint"), cue.get("command"), cue.get("end"))
                if key in seen_story:
                    continue
                seen_story.add(key)
            merged.append(cue)
    merged.sort(key=lambda e: (float(e["t"]), str(e.get("type"))))
    return merged


def load_osz_charts(path: str) -> tuple[list[dict[str, Any]], str, bytes]:
    charts: list[dict[str, Any]] = []
    audio_name = ""
    audio_bytes = b""
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        osu_names = [n for n in names if n.lower().endswith(".osu")]
        for name in osu_names:
            text = zf.read(name).decode("utf-8", "replace")
            charts.append(parse_osu_text(text, filename=os.path.basename(name)))
        osb_cues: list[dict[str, Any]] = []
        for name in names:
            if name.lower().endswith(".osb"):
                osb_cues.extend(parse_storyboard_cues(zf.read(name).decode("utf-8", "replace")))
        if osb_cues:
            for chart in charts:
                existing = list(chart.get("storyboard_cues") or [])
                chart["storyboard_cues"] = existing + osb_cues
        preferred = ""
        for chart in charts:
            if chart.get("audio_filename"):
                preferred = str(chart["audio_filename"])
                break
        audio_candidates = [n for n in names if n.lower().endswith(AUDIO_EXTS)]
        chosen = ""
        if preferred:
            for name in audio_candidates:
                if os.path.basename(name).lower() == os.path.basename(preferred).lower():
                    chosen = name
                    break
        if not chosen and audio_candidates:
            chosen = audio_candidates[0]
        if chosen:
            audio_name = os.path.basename(chosen)
            audio_bytes = zf.read(chosen)
    return charts, audio_name, audio_bytes


def decode_audio_bytes(data: bytes, suffix: str, sr: int = ALIGN_SR) -> tuple[Any, int]:
    import numpy as np

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        die("ffmpeg is required to decode chart audio")
    with tempfile.TemporaryDirectory(prefix="osu-audio-") as tmp:
        src = os.path.join(tmp, "chart" + (suffix or ".bin"))
        dst = os.path.join(tmp, "chart.wav")
        with open(src, "wb") as f:
            f.write(data)
        proc = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", dst],
            capture_output=True,
        )
        if proc.returncode != 0 or not os.path.isfile(dst):
            die("ffmpeg failed to decode chart audio")
        return _load_wav_mono(dst)


def decode_audio_file(path: str, sr: int = ALIGN_SR) -> tuple[Any, int]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        die("ffmpeg is required to decode audio")
    with tempfile.TemporaryDirectory(prefix="osu-local-") as tmp:
        dst = os.path.join(tmp, "local.wav")
        proc = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", dst],
            capture_output=True,
        )
        if proc.returncode != 0 or not os.path.isfile(dst):
            die(f"ffmpeg failed to decode {path}")
        return _load_wav_mono(dst)


def _load_wav_mono(path: str) -> tuple[Any, int]:
    import wave
    import numpy as np

    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
    if sw != 2:
        die("expected 16-bit WAV after decode")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, sr


def onset_envelope(y: Any, sr: int) -> Any:
    import numpy as np

    hop = ALIGN_HOP
    win = 1024
    if len(y) < win:
        return np.zeros(1, dtype=np.float32)
    n = 1 + (len(y) - win) // hop
    env = np.zeros(n, dtype=np.float32)
    prev = None
    window = np.hanning(win).astype(np.float32)
    for i in range(n):
        frame = y[i * hop : i * hop + win] * window
        spec = np.abs(np.fft.rfft(frame))
        if prev is None:
            env[i] = 0.0
        else:
            diff = spec - prev
            env[i] = float(np.maximum(diff, 0.0).sum())
        prev = spec
    if env.max() > 0:
        env = env / float(env.max())
    return env


def _best_lag(a: Any, b: Any) -> tuple[int, float]:
    import numpy as np

    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    if len(a) < 4 or len(b) < 4:
        return 0, 0.0
    a = a - float(a.mean())
    b = b - float(b.mean())
    corr = np.correlate(a, b, mode="full")
    denom = float(np.linalg.norm(a) * np.linalg.norm(b)) + 1e-9
    corr = corr / denom
    idx = int(np.argmax(corr))
    lag = idx - (len(b) - 1)
    return lag, float(corr[idx])


def align_chart_audio(chart_y: Any, local_y: Any, sr: int) -> dict[str, Any]:
    import numpy as np

    chart_env = onset_envelope(chart_y, sr)
    local_env = onset_envelope(local_y, sr)
    hop_s = ALIGN_HOP / float(sr)
    lag, peak = _best_lag(local_env, chart_env)
    offset_s = lag * hop_s
    stretch = 1.0
    # duration ratio as a stretch hint when tempos differ
    if len(chart_y) > sr and len(local_y) > sr:
        ratio = (len(local_y) / float(sr)) / max(len(chart_y) / float(sr), 1e-6)
        if 0.92 <= ratio <= 1.08 and abs(ratio - 1.0) >= 0.008:
            stretch = float(ratio)
            stretched = np.interp(
                np.linspace(0, len(chart_env) - 1, max(4, int(round(len(chart_env) * stretch)))),
                np.arange(len(chart_env)),
                chart_env,
            )
            lag2, peak2 = _best_lag(local_env, stretched)
            if peak2 > peak + 0.02:
                peak = peak2
                offset_s = lag2 * hop_s
            else:
                stretch = 1.0
    # segment-wise offsets to detect a cut
    win = max(8, int(round(8.0 / hop_s)))
    seg_offsets: list[float] = []
    if len(chart_env) > win and len(local_env) > win:
        step = win
        for start in range(0, len(chart_env) - win, step):
            piece = chart_env[start : start + win]
            search = local_env[max(0, start + lag - win) : min(len(local_env), start + lag + win + win)]
            if len(search) < win:
                continue
            local_lag, local_peak = _best_lag(search, piece)
            if local_peak < 0.25:
                continue
            abs_lag = (max(0, start + lag - win) + local_lag - start) * hop_s
            seg_offsets.append(abs_lag)
    cut = False
    if len(seg_offsets) >= 3:
        med = float(sorted(seg_offsets)[len(seg_offsets) // 2])
        if max(abs(x - med) for x in seg_offsets) > 0.18:
            cut = True
            offset_s = med
    confidence = max(0.0, min(1.0, peak))
    if cut:
        confidence *= 0.85
    return {
        "offset_s": round(float(offset_s), 4),
        "stretch": round(float(stretch), 5),
        "confidence": round(float(confidence), 4),
        "cut": bool(cut),
        "peak": round(float(peak), 4),
        "segment_offsets": [round(x, 4) for x in seg_offsets[:12]],
    }


def map_chart_time(t: float, align: dict[str, Any]) -> float:
    return float(t) * float(align.get("stretch") or 1.0) + float(align.get("offset_s") or 0.0)


def confirm_against_onsets(events: list[dict[str, Any]], onsets: list[float], window: float = CONFIRM_S) -> dict[str, Any]:
    if not events:
        return {"confirmed": 0, "total": 0, "ratio": 0.0}
    hits = [float(e["t"]) for e in events if str(e.get("type") or "").startswith("chart_")]
    if not hits or not onsets:
        return {"confirmed": 0, "total": len(hits), "ratio": 0.0}
    confirmed = 0
    onset_sorted = sorted(float(t) for t in onsets)
    j = 0
    for t in hits:
        while j < len(onset_sorted) and onset_sorted[j] < t - window:
            j += 1
        ok = False
        for k in range(j, min(len(onset_sorted), j + 4)):
            if abs(onset_sorted[k] - t) <= window:
                ok = True
                break
        if ok:
            confirmed += 1
    total = len(hits)
    return {"confirmed": confirmed, "total": total, "ratio": round(confirmed / max(total, 1), 4)}


def shift_events(events: list[dict[str, Any]], align: dict[str, Any], duration: float | None = None) -> list[dict[str, Any]]:
    out = []
    for event in events:
        item = dict(event)
        item["t"] = round(map_chart_time(float(event["t"]), align), 3)
        if item.get("end") is not None:
            item["end"] = round(map_chart_time(float(event["end"]), align), 3)
        if duration is not None and (item["t"] < -0.05 or item["t"] > duration + 0.05):
            continue
        item["t"] = max(0.0, float(item["t"]))
        out.append(item)
    return out


def collect_onsets(amap: dict[str, Any]) -> list[float]:
    times: list[float] = []
    for key in ("onsets", "drum_onsets", "vocal_onsets"):
        for item in amap.get(key) or []:
            times.append(float(item["t"] if isinstance(item, dict) else item))
    for hit in amap.get("drum_hits") or []:
        times.append(float(hit["t"] if isinstance(hit, dict) else hit))
    for beat in amap.get("beats") or []:
        times.append(float(beat))
    return times


def attach_osu_charts(
    amap: dict[str, Any],
    audio_path: str,
    title: str = "",
    artist: str = "",
    title_unicode: str = "",
    artist_unicode: str = "",
    osz_path: str = "",
    cache_dir: str = "",
    skip_search: bool = False,
) -> dict[str, Any]:
    analysis = amap.setdefault("analysis", {})
    info: dict[str, Any] = {
        "used": False,
        "rejected": False,
        "reason": "",
        "source": "",
        "set_id": None,
        "modes": [],
    }
    local_osz = osz_path
    tmp_dir = cache_dir or tempfile.mkdtemp(prefix="osu-charts-")
    os.makedirs(tmp_dir, exist_ok=True)
    try:
        if not local_osz:
            if skip_search or not (title or artist or title_unicode or artist_unicode):
                info["reason"] = "no title/artist or local osz"
                analysis["osu"] = info
                return info
            chosen, search_meta = pick_beatmapset(title, artist, title_unicode, artist_unicode)
            info["search"] = search_meta
            if not chosen:
                info["reason"] = "no beatmapset found"
                analysis["osu"] = info
                return info
            set_id = int(chosen["id"])
            info["set_id"] = set_id
            info["set_title"] = chosen.get("title")
            info["set_artist"] = chosen.get("artist")
            info["play_count"] = chosen.get("play_count")
            local_osz = os.path.join(tmp_dir, f"{set_id}.osz")
            if not download_osz(set_id, local_osz):
                info["reason"] = "download failed"
                analysis["osu"] = info
                return info
            info["source"] = "osu.direct"
        else:
            info["source"] = "local-osz"
        charts, audio_name, audio_bytes = load_osz_charts(local_osz)
        if not charts:
            info["reason"] = "osz contained no .osu files"
            analysis["osu"] = info
            return info
        info["modes"] = sorted({str(c.get("mode_name")) for c in charts})
        events = merge_chart_events(charts)
        cues = merge_chart_cues(charts)
        if not audio_bytes:
            info["reason"] = "osz contained no audio"
            analysis["osu"] = info
            return info
        suffix = os.path.splitext(audio_name)[1] or ".bin"
        chart_y, sr = decode_audio_bytes(audio_bytes, suffix, ALIGN_SR)
        local_y, _ = decode_audio_file(audio_path, ALIGN_SR)
        align = align_chart_audio(chart_y, local_y, sr)
        info["align"] = align
        duration = float((amap.get("source") or {}).get("duration_s") or (len(local_y) / float(sr)))
        shifted = shift_events(events, align, duration=duration)
        shifted_cues = shift_events(cues, align, duration=duration)
        confirm = confirm_against_onsets(shifted, collect_onsets(amap))
        info["confirm"] = confirm
        if float(align.get("confidence") or 0) < MIN_ALIGN_CONFIDENCE:
            info["rejected"] = True
            info["reason"] = "low alignment confidence"
            analysis["osu"] = info
            amap["osu_events"] = []
            amap["chart_cues"] = []
            return info
        if confirm["total"] >= 12 and float(confirm["ratio"]) < MIN_CONFIRM_RATIO:
            info["rejected"] = True
            info["reason"] = "chart hits did not match detected onsets"
            analysis["osu"] = info
            amap["osu_events"] = []
            amap["chart_cues"] = []
            return info
        amap["osu_events"] = shifted
        amap["chart_cues"] = shifted_cues
        info["used"] = True
        info["n_events"] = len(shifted)
        info["n_chart_cues"] = len(shifted_cues)
        analysis["osu"] = info
        return info
    finally:
        if not cache_dir and os.path.isdir(tmp_dir) and tmp_dir.startswith(tempfile.gettempdir()):
            shutil.rmtree(tmp_dir, ignore_errors=True)


def merge_osu_events(amap: dict[str, Any]) -> None:
    chart = list(amap.get("osu_events") or [])
    if not chart:
        return
    import kinetic

    events = list(amap.get("events") or [])
    events.extend(chart)
    amap["events"] = kinetic.apply_priority(events)


def main() -> None:
    args = parse_args()
    if args.osz:
        charts, audio_name, _audio = load_osz_charts(args.osz)
        payload = {
            "charts": [
                {
                    "file": c.get("file"),
                    "mode": c.get("mode_name"),
                    "n_objects": len(c.get("hit_objects") or []),
                    "n_timing": len(c.get("timing") or []),
                }
                for c in charts
            ],
            "audio_filename": audio_name,
            "events": merge_chart_events(charts),
            "chart_cues": merge_chart_cues(charts),
        }
    elif args.title or args.artist:
        chosen, meta = pick_beatmapset(args.title, args.artist, args.title_unicode, args.artist_unicode)
        payload = {"search": meta, "set": None if not chosen else {"id": chosen.get("id"), "title": chosen.get("title"), "artist": chosen.get("artist")}}
    else:
        die("provide --osz or --title/--artist")
    if args.audio_map and args.audio:
        with open(args.audio_map, encoding="utf-8") as f:
            amap = json.load(f)
        attach_osu_charts(
            amap,
            args.audio,
            title=args.title,
            artist=args.artist,
            title_unicode=args.title_unicode,
            artist_unicode=args.artist_unicode,
            osz_path=args.osz,
            cache_dir=args.cache_dir,
            skip_search=args.skip_search,
        )
        merge_osu_events(amap)
        with open(args.audio_map, "w", encoding="utf-8") as f:
            json.dump(amap, f, separators=(",", ":"), ensure_ascii=True)
        payload = amap.get("analysis", {}).get("osu") or payload
    text = json.dumps(payload, ensure_ascii=True)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote: {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
