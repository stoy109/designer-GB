#!/usr/bin/env python3
"""Parse or fetch synced lyrics and normalize into audio-map lyrics schema."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

USER_AGENT = "designer-motion/1.0 (+https://github.com/stoy109/designer-GB)"
TTML_NS = {
    "tt": "http://www.w3.org/ns/ttml",
    "ttm": "http://www.w3.org/ns/ttml#metadata",
    "itunes": "http://music.apple.com/lyric-ttml-internal",
    "xml": "http://www.w3.org/XML/1998/namespace",
}


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Align or fetch per-line and per-word synced lyrics.")
    p.add_argument("--file", default="", help="local .ttml / Enhanced .lrc / .lrc / .eslrc")
    p.add_argument("--title", default="", help="track title")
    p.add_argument("--artist", default="", help="artist name")
    p.add_argument("--album", default="", help="album name")
    p.add_argument("--duration", type=float, default=0, help="duration in seconds")
    p.add_argument("--video-id", default="", help="YouTube video id for Unison and description fallback")
    p.add_argument("--isrc", default="", help="12-char ISRC")
    p.add_argument("--spotify-id", default="", help="Spotify track id")
    p.add_argument("--amll-platform", default="", help="ncm|qq|am|spotify for AMLL TTML DB")
    p.add_argument("--amll-id", default="", help="platform track id for AMLL TTML DB")
    p.add_argument("--contact-email", default="", help="required contact email for lrc.red User-Agent")
    p.add_argument("--betterlyrics-key", default="", help="optional Better Lyrics X-API-Key")
    p.add_argument("--skip-lookup", action="store_true", help="do not query remote catalogs")
    p.add_argument("--out", default="", help="write lyrics JSON here (default: stdout summary + lyrics.json)")
    p.add_argument("--merge-into", default="", help="merge lyrics into an existing audio-map.json")
    p.add_argument("--plain", default="", help="plain lyrics text file (stored unsynced if no timed source)")
    return p.parse_args()


def http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> tuple[int, bytes, dict[str, str]]:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as e:
        body = e.read() if e.fp else b""
        return e.code, body, {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
    except urllib.error.URLError as e:
        die(f"network error for {url}: {e.reason}")
    return 0, b"", {}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def meta_ok(got_title: str, got_artist: str, got_dur: float | None, args: argparse.Namespace) -> bool:
    if args.title and got_title and norm(args.title) not in norm(got_title) and norm(got_title) not in norm(args.title):
        return False
    if args.artist and got_artist:
        a, b = norm(args.artist), norm(got_artist)
        if a not in b and b not in a and not any(tok and tok in b for tok in re.split(r"[^a-z0-9]+", args.artist.lower()) if len(tok) > 2):
            return False
    if args.duration and got_dur and abs(float(got_dur) - float(args.duration)) > 2.5:
        return False
    return True


def parse_timestamp(value: str) -> float | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    if s.endswith("ms"):
        return float(s[:-2]) / 1000.0
    if s.endswith("s") and s[:-1].replace(".", "", 1).isdigit():
        return float(s[:-1])
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return float(s)
    parts = s.split(":")
    try:
        if len(parts) == 3:
            h, m, rest = parts
            return int(h) * 3600 + int(m) * 60 + float(rest)
        if len(parts) == 2:
            m, rest = parts
            return int(m) * 60 + float(rest)
    except ValueError:
        return None
    return None


def local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if tag else ""


def attr(el: ET.Element, name: str) -> str | None:
    if name in el.attrib:
        return el.attrib[name]
    for k, v in el.attrib.items():
        if local_name(k) == name or k.endswith("}" + name):
            return v
    return None


def role_of(el: ET.Element) -> str:
    return (attr(el, "role") or "").lower()


def agent_of(el: ET.Element) -> str | None:
    return attr(el, "agent")


def collect_text(el: ET.Element) -> str:
    parts: list[str] = []
    if el.text:
        parts.append(el.text)
    for child in list(el):
        parts.append(collect_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


def lyric_ws(raw: str | None) -> str:
    """Keep compact-TTML join spaces; drop pretty-print indent/newlines."""
    if not raw:
        return ""
    if "\n" in raw or "\r" in raw:
        stripped = raw.strip()
        if not stripped:
            return ""
        return stripped
    return raw


def parse_ttml(text: str) -> dict[str, Any]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        die(f"invalid TTML: {e}")
    lines: list[dict[str, Any]] = []
    translations: dict[str, str] = {}
    romans: dict[str, str] = {}

    for el in root.iter():
        ln = local_name(el.tag)
        role = role_of(el)
        key = attr(el, "id") or ""
        if role in ("x-translation", "translation") or ln == "translation":
            translations[key] = collect_text(el).strip()
        if role in ("x-roman", "x-transliteration", "roman") or ln in ("transliteration",):
            romans[key] = collect_text(el).strip()

    body_ps = [el for el in root.iter() if local_name(el.tag) == "p"]
    for p in body_ps:
        begin = parse_timestamp(attr(p, "begin") or "")
        end = parse_timestamp(attr(p, "end") or "")
        words: list[dict[str, Any]] = []
        spans = [c for c in list(p) if local_name(c.tag) == "span"]
        agent = agent_of(p)
        bg = role_of(p) in ("x-bg", "background")
        if spans:
            built = []
            head = lyric_ws(p.text)
            if head:
                built.append(head)
            for span in spans:
                raw = lyric_ws("".join(span.itertext()))
                w_begin = parse_timestamp(attr(span, "begin") or "") or begin
                w_end = parse_timestamp(attr(span, "end") or "") or end
                span_role = role_of(span)
                words.append(
                    {
                        "start": None if w_begin is None else round(w_begin, 3),
                        "end": None if w_end is None else round(w_end, 3),
                        "text": raw,
                        "bg": span_role in ("x-bg", "background") or bg,
                        "agent": agent_of(span) or agent,
                    }
                )
                built.append(raw)
                tail = lyric_ws(span.tail)
                if tail:
                    built.append(tail)
                    words[-1]["text"] = words[-1]["text"] + tail
            text_line = "".join(built)
        else:
            text_line = lyric_ws(collect_text(p)) or collect_text(p).strip()
        if begin is None and not text_line.strip():
            continue
        pid = attr(p, "id") or ""
        line = {
            "start": None if begin is None else round(begin, 3),
            "end": None if end is None else round(end, 3),
            "text": text_line,
            "agent": agent,
            "bg": bg,
            "translation": translations.get(pid) or None,
            "roman": romans.get(pid) or None,
            "words": words,
        }
        lines.append(line)
    sync = "word" if any(l.get("words") for l in lines) else ("line" if lines else "plain")
    return {"sync": sync, "lines": lines, "format": "ttml"}


LRC_LINE = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]")
LRC_WORD_ANGLE = re.compile(r"<(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?>")
LRC_WORD_BRACKET = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]")
OFFSET_RE = re.compile(r"\[offset:\s*([+-]?\d+)\s*\]", re.I)
META_RE = re.compile(r"^\[(ar|ti|al|by|re|ve|length):(.*)\]\s*$", re.I)


def lrc_time(m: re.Match[str]) -> float:
    mm = int(m.group(1))
    ss = int(m.group(2))
    frac = m.group(3) or "0"
    if len(frac) == 1:
        ms = int(frac) * 100
    elif len(frac) == 2:
        ms = int(frac) * 10
    else:
        ms = int(frac[:3])
    return mm * 60 + ss + ms / 1000.0


def parse_lrc(text: str) -> dict[str, Any]:
    offset_ms = 0
    meta: dict[str, str] = {}
    raw_lines = text.splitlines()
    entries: list[tuple[float, str]] = []
    for raw in raw_lines:
        om = OFFSET_RE.search(raw)
        if om:
            offset_ms = int(om.group(1))
            continue
        mm = META_RE.match(raw.strip())
        if mm:
            meta[mm.group(1).lower()] = mm.group(2).strip()
            continue
        stamps = list(LRC_LINE.finditer(raw))
        if not stamps:
            continue
        # line timestamp is the first bracket stamp that starts the line
        first = stamps[0]
        body = raw[first.end() :]
        t = lrc_time(first)
        entries.append((t, body))
    # LRC offset sign rule: positive offset => lyrics earlier
    shift = -offset_ms / 1000.0
    lines: list[dict[str, Any]] = []
    word_sync = False
    for i, (t, body) in enumerate(entries):
        start = round(t + shift, 3)
        end = round((entries[i + 1][0] + shift) if i + 1 < len(entries) else start + 4.0, 3)
        words: list[dict[str, Any]] = []
        if LRC_WORD_ANGLE.search(body) or (body.count("[") >= 1 and LRC_WORD_BRACKET.search(body)):
            word_sync = True
            tokens = re.split(r"(<[^>]+>|\[[^\]]+\])", body)
            cursor = start
            pending_text = ""
            for tok in tokens:
                if not tok:
                    continue
                am = LRC_WORD_ANGLE.fullmatch(tok) or (
                    LRC_WORD_BRACKET.fullmatch(tok) if tok.startswith("[") else None
                )
                if am:
                    if pending_text:
                        words.append({"start": round(cursor, 3), "end": None, "text": pending_text, "bg": False, "agent": None})
                        pending_text = ""
                    cursor = lrc_time(am) + shift
                else:
                    pending_text += tok
            if pending_text:
                words.append({"start": round(cursor, 3), "end": None, "text": pending_text, "bg": False, "agent": None})
            for j, w in enumerate(words):
                w["end"] = words[j + 1]["start"] if j + 1 < len(words) else end
            text_line = "".join(w["text"] for w in words)
        else:
            text_line = body
        if not text_line.strip() and not words:
            continue
        lines.append(
            {
                "start": start,
                "end": end,
                "text": text_line,
                "agent": None,
                "bg": False,
                "translation": None,
                "roman": None,
                "words": words,
            }
        )
    sync = "word" if word_sync else ("line" if lines else "plain")
    return {"sync": sync, "lines": lines, "format": "lrc", "meta": meta, "offset_ms": offset_ms}


def parse_plain(text: str) -> dict[str, Any]:
    lines = []
    for raw in text.splitlines():
        if raw.strip():
            lines.append(
                {
                    "start": None,
                    "end": None,
                    "text": raw,
                    "agent": None,
                    "bg": False,
                    "translation": None,
                    "roman": None,
                    "words": [],
                }
            )
    return {"sync": "plain", "lines": lines, "format": "plain"}


def parse_lyricsfile_yaml(text: str) -> dict[str, Any] | None:
    """Minimal Lyricsfile reader for LRCLIB word sync. No PyYAML required."""
    if not text or "lines:" not in text:
        return None
    lines: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    in_words = False
    word: dict[str, Any] | None = None
    for raw in text.splitlines():
        if re.match(r"^\s*-\s+text:", raw) and not in_words:
            if current:
                lines.append(current)
            current = {"start": None, "end": None, "text": raw.split(":", 1)[1].strip().strip("'\""), "agent": None, "bg": False, "translation": None, "roman": None, "words": []}
            in_words = False
            word = None
            continue
        if current is None:
            continue
        if re.match(r"^\s+start:", raw) and not in_words:
            try:
                current["start"] = float(raw.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif re.match(r"^\s+end:", raw) and not in_words:
            try:
                current["end"] = float(raw.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif re.match(r"^\s+words:\s*$", raw):
            in_words = True
        elif in_words and re.match(r"^\s+-\s+text:", raw):
            if word:
                current["words"].append(word)
            word = {"start": None, "end": None, "text": raw.split(":", 1)[1].strip().strip("'\""), "bg": False, "agent": None}
        elif in_words and word is not None and re.match(r"^\s+start:", raw):
            try:
                word["start"] = float(raw.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif in_words and word is not None and re.match(r"^\s+end:", raw):
            try:
                word["end"] = float(raw.split(":", 1)[1].strip())
            except ValueError:
                pass
        elif re.match(r"^\s+-\s+", raw) and not in_words:
            in_words = False
    if word and current is not None:
        current["words"].append(word)
    if current:
        lines.append(current)
    if not lines:
        return None
    sync = "word" if any(l.get("words") for l in lines) else "line"
    return {"sync": sync, "lines": lines, "format": "lyricsfile"}


def detect_and_parse(text: str, filename: str = "") -> dict[str, Any]:
    stripped = text.lstrip()
    lower = filename.lower()
    if lower.endswith(".ttml") or stripped.startswith("<") or "<tt" in stripped[:200].lower():
        return parse_ttml(text)
    if lower.endswith((".lrc", ".eslrc")) or LRC_LINE.search(text) or OFFSET_RE.search(text):
        return parse_lrc(text)
    return parse_plain(text)


def pack(parsed: dict[str, Any], source: str, extra_meta: dict[str, Any] | None = None) -> dict[str, Any]:
    meta = {
        "source": source,
        "sync": parsed.get("sync"),
        "format": parsed.get("format"),
        "title": (parsed.get("meta") or {}).get("ti"),
        "artist": (parsed.get("meta") or {}).get("ar"),
        "attribution": extra_meta.get("attribution") if extra_meta else None,
    }
    if extra_meta:
        meta.update({k: v for k, v in extra_meta.items() if v is not None})
    if parsed.get("needs_alignment"):
        meta["needs_alignment"] = True
    return {"lyrics_meta": meta, "lyrics": parsed.get("lines") or []}


def parse_unison_record(data: dict[str, Any], args: argparse.Namespace) -> dict[str, Any] | None:
    if not data:
        return None
    if not meta_ok(data.get("song") or "", data.get("artist") or "", None, args):
        return None
    lyrics = data.get("lyrics") or ""
    if not lyrics:
        return None
    fmt = (data.get("format") or "").lower()
    parsed = parse_ttml(lyrics) if fmt == "ttml" or lyrics.lstrip().startswith("<") else (
        parse_lrc(lyrics) if fmt == "lrc" else parse_plain(lyrics)
    )
    return pack(
        parsed,
        "unison",
        {
            "title": data.get("song"),
            "artist": data.get("artist"),
            "video_id": data.get("videoId"),
            "sync_type": data.get("syncType"),
            "attribution": "Lyrics from Unison (https://unison.betterlyrics.org)",
        },
    )


def fetch_unison_payload(url: str) -> Any:
    status, body, _ = http_get(url)
    if status != 200:
        return None
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        return None
    if not payload.get("success"):
        return None
    return payload.get("data")


def fetch_unison_by_video(video_id: str, args: argparse.Namespace) -> dict[str, Any] | None:
    url = "https://unison.betterlyrics.org/lyrics?" + urllib.parse.urlencode({"v": video_id})
    data = fetch_unison_payload(url)
    if not isinstance(data, dict):
        return None
    return parse_unison_record(data, args)


def fetch_unison(args: argparse.Namespace) -> dict[str, Any] | None:
    if args.video_id:
        return fetch_unison_by_video(args.video_id, args)
    params: dict[str, str] = {}
    if args.isrc:
        params["isrc"] = args.isrc
        if args.title:
            params["song"] = args.title
        if args.artist:
            params["artist"] = args.artist
        url = "https://unison.betterlyrics.org/lyrics?" + urllib.parse.urlencode(params)
        data = fetch_unison_payload(url)
        if isinstance(data, dict):
            return parse_unison_record(data, args)
        return None
    if args.title and args.artist:
        params["song"] = args.title
        params["artist"] = args.artist
        if args.album:
            params["album"] = args.album
        if args.duration:
            params["duration"] = str(int(round(args.duration)))
        url = "https://unison.betterlyrics.org/lyrics/search?" + urllib.parse.urlencode(params)
        data = fetch_unison_payload(url)
        records: list[dict[str, Any]] = []
        if isinstance(data, list):
            records = [row for row in data if isinstance(row, dict)]
        elif isinstance(data, dict):
            records = [data]
        ttml_hit = None
        other_hit = None
        for cand in records:
            if not meta_ok(cand.get("song") or "", cand.get("artist") or "", None, args):
                continue
            parsed = parse_unison_record(cand, args)
            if not parsed or not parsed.get("lyrics"):
                video_id = cand.get("videoId")
                if video_id:
                    parsed = fetch_unison_by_video(str(video_id), args)
            if not parsed or not parsed.get("lyrics"):
                continue
            if is_ttml_or_richsync(parsed):
                ttml_hit = parsed
                break
            if other_hit is None:
                other_hit = parsed
        return ttml_hit or other_hit
    return None


def fetch_betterlyrics(args: argparse.Namespace) -> dict[str, Any] | None:
    if not (args.title and args.artist):
        return None
    q = {
        "s": args.title,
        "a": args.artist,
        "al": args.album or "",
        "d": str(int(round(args.duration))) if args.duration else "",
    }
    url = "https://api.betterlyrics.org/getLyrics?" + urllib.parse.urlencode(q)
    headers = {}
    if args.betterlyrics_key:
        headers["X-API-Key"] = args.betterlyrics_key
    status, body, _ = http_get(url, headers=headers)
    if status != 200:
        return None
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        return None
    ttml = payload.get("ttml") or payload.get("lyrics")
    if not ttml:
        return None
    parsed = parse_ttml(ttml)
    return pack(parsed, "betterlyrics", {"title": args.title, "artist": args.artist, "score": payload.get("score")})


def lrc_red_headers(args: argparse.Namespace) -> dict[str, str]:
    if not args.contact_email:
        return {}
    ua = f"designer-motion/1.0 (https://github.com/stoy109/designer-GB; {args.contact_email})"
    return {"User-Agent": ua, "X-Client-ID": ua}


def fetch_lrcred(args: argparse.Namespace) -> dict[str, Any] | None:
    if not args.contact_email:
        return None
    headers = lrc_red_headers(args)
    isrc = re.sub(r"[^A-Za-z0-9]", "", args.isrc or "").upper()
    hit = None
    if len(isrc) == 12:
        hit = {"isrc": isrc, "title": args.title, "artist": args.artist, "duration": args.duration}
    else:
        if args.title or args.artist:
            q = {"title": args.title, "artist": args.artist}
            if args.album:
                q["album"] = args.album
            if args.duration:
                q["duration"] = str(args.duration)
            url = "https://lrc.red/match.json?" + urllib.parse.urlencode({k: v for k, v in q.items() if v})
            status, body, _ = http_get(url, headers=headers)
            if status == 200:
                try:
                    hit = json.loads(body.decode("utf-8"))
                except json.JSONDecodeError:
                    hit = None
        if not hit:
            term = " ".join(x for x in (args.title, args.artist) if x)
            if not term:
                return None
            url = "https://lrc.red/search.json?" + urllib.parse.urlencode({"q": term})
            status, body, _ = http_get(url, headers=headers)
            if status != 200:
                return None
            try:
                hits = (json.loads(body.decode("utf-8")) or {}).get("hits") or []
            except json.JSONDecodeError:
                return None
            for cand in hits:
                if meta_ok(cand.get("title") or "", cand.get("artist") or "", cand.get("duration"), args):
                    hit = cand
                    break
    if not hit or not hit.get("isrc"):
        return None
    if not meta_ok(hit.get("title") or args.title, hit.get("artist") or args.artist, hit.get("duration"), args):
        return None
    isrc = hit["isrc"]
    status, body, _ = http_get(f"https://lrc.red/s/{isrc}.ttml", headers=headers)
    if status != 200:
        status, body, _ = http_get(f"https://lrc.red/s/{isrc}.lrc", headers=headers)
        if status != 200:
            return None
        parsed = parse_lrc(body.decode("utf-8", "replace"))
    else:
        parsed = parse_ttml(body.decode("utf-8", "replace"))
    return pack(
        parsed,
        "lrc.red",
        {
            "title": hit.get("title") or args.title,
            "artist": hit.get("artist") or args.artist,
            "isrc": isrc,
            "attribution": "Lyrics from lrc.red",
        },
    )


AMLL_FOLDERS = {"ncm": "ncm-lyrics", "qq": "qq-lyrics", "am": "am-lyrics", "spotify": "spotify-lyrics"}


def fetch_amll(args: argparse.Namespace) -> dict[str, Any] | None:
    folder = AMLL_FOLDERS.get((args.amll_platform or "").lower())
    if not folder or not args.amll_id:
        return None
    base = f"https://raw.githubusercontent.com/amll-dev/amll-ttml-db/refs/heads/main/{folder}/{args.amll_id}"
    for ext, parser in ((".ttml", parse_ttml), (".eslrc", parse_lrc), (".lrc", parse_lrc)):
        status, body, _ = http_get(base + ext)
        if status == 200 and body.strip():
            parsed = parser(body.decode("utf-8", "replace"))
            return pack(parsed, "amll-ttml-db", {"attribution": "AMLL TTML DB (CC0-1.0)", "amll_id": args.amll_id})
    return None


def fetch_lrclib(args: argparse.Namespace) -> dict[str, Any] | None:
    if not (args.title and args.artist):
        return None
    q = {"track_name": args.title, "artist_name": args.artist}
    if args.album:
        q["album_name"] = args.album
    if args.duration:
        q["duration"] = str(int(round(args.duration)))
    url = "https://lrclib.net/api/get?" + urllib.parse.urlencode(q)
    status, body, _ = http_get(url, headers={"User-Agent": USER_AGENT})
    record = None
    if status == 200:
        try:
            record = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            record = None
    if record is None:
        search = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": f"{args.artist} {args.title}"})
        status, body, _ = http_get(search, headers={"User-Agent": USER_AGENT})
        if status != 200:
            return None
        try:
            results = json.loads(body.decode("utf-8"))
        except json.JSONDecodeError:
            return None
        for cand in results or []:
            if meta_ok(cand.get("trackName") or "", cand.get("artistName") or "", cand.get("duration"), args):
                record = cand
                break
    if not record:
        return None
    if not meta_ok(record.get("trackName") or "", record.get("artistName") or "", record.get("duration"), args):
        return None
    parsed = None
    if record.get("hasWordSync") and record.get("lyricsfile"):
        parsed = parse_lyricsfile_yaml(record["lyricsfile"])
    if parsed is None and record.get("syncedLyrics"):
        parsed = parse_lrc(record["syncedLyrics"])
    if parsed is None and record.get("plainLyrics"):
        parsed = parse_plain(record["plainLyrics"])
    if not parsed:
        return None
    return pack(
        parsed,
        "lrclib",
        {
            "title": record.get("trackName"),
            "artist": record.get("artistName"),
            "duration": record.get("duration"),
            "attribution": "LRCLIB",
        },
    )


def spicy_words_from_syllables(syllables: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    words: list[dict[str, Any]] = []
    texts: list[str] = []
    buf = ""
    buf_start = None
    buf_end = None
    for i, syl in enumerate(syllables):
        text = syl.get("Text") or ""
        start = syl.get("StartTime")
        end = syl.get("EndTime")
        part = bool(syl.get("IsPartOfWord"))
        if buf_start is None:
            buf_start = start
        buf += text
        buf_end = end
        join_next = part
        if not join_next:
            spacer = "" if i == len(syllables) - 1 else " "
            words.append({"start": buf_start, "end": buf_end, "text": buf + spacer, "bg": False, "agent": None})
            texts.append(buf + spacer)
            buf, buf_start, buf_end = "", None, None
    if buf:
        words.append({"start": buf_start, "end": buf_end, "text": buf, "bg": False, "agent": None})
        texts.append(buf)
    return "".join(texts).rstrip(), words


def fetch_spicy(args: argparse.Namespace) -> dict[str, Any] | None:
    key = os.environ.get("SPICY_LYRICS_API_KEY") or ""
    track = args.spotify_id or args.isrc
    if not key or not track:
        return None
    url = f"https://api.spicylyrics.org/v1/lyrics/{urllib.parse.quote(track)}"
    status, body, _ = http_get(url, headers={"Authorization": f"Bearer {key}"})
    if status != 200:
        return None
    try:
        payload = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError:
        return None
    body_obj = payload.get("Body") or payload
    typ = body_obj.get("Type")
    lines: list[dict[str, Any]] = []
    if typ == "Syllable":
        for item in body_obj.get("Content") or []:
            lead = item.get("Lead") or {}
            text, words = spicy_words_from_syllables(lead.get("Syllables") or [])
            lines.append(
                {
                    "start": lead.get("StartTime") or item.get("StartTime"),
                    "end": lead.get("EndTime") or item.get("EndTime"),
                    "text": text,
                    "agent": "v2" if item.get("OppositeAligned") else "v1",
                    "bg": False,
                    "translation": lead.get("TranslatedText") or item.get("TranslatedText"),
                    "roman": lead.get("TransliteratedText") or item.get("TransliteratedText"),
                    "words": words,
                }
            )
            for bg in item.get("Background") or []:
                btext, bwords = spicy_words_from_syllables(bg.get("Syllables") or [])
                lines.append(
                    {
                        "start": bg.get("StartTime"),
                        "end": bg.get("EndTime"),
                        "text": btext,
                        "agent": None,
                        "bg": True,
                        "translation": bg.get("TranslatedText"),
                        "roman": bg.get("TransliteratedText"),
                        "words": bwords,
                    }
                )
        parsed = {"sync": "word", "lines": lines, "format": "spicy-syllable"}
    elif typ == "Line":
        for item in body_obj.get("Content") or []:
            lines.append(
                {
                    "start": item.get("StartTime"),
                    "end": item.get("EndTime"),
                    "text": item.get("Text") or "",
                    "agent": "v2" if item.get("OppositeAligned") else "v1",
                    "bg": False,
                    "translation": item.get("TranslatedText"),
                    "roman": item.get("TransliteratedText"),
                    "words": [],
                }
            )
        parsed = {"sync": "line", "lines": lines, "format": "spicy-line"}
    else:
        for item in body_obj.get("Lines") or []:
            lines.append(
                {
                    "start": None,
                    "end": None,
                    "text": item.get("Text") or "",
                    "agent": None,
                    "bg": False,
                    "translation": item.get("TranslatedText"),
                    "roman": item.get("TransliteratedText"),
                    "words": [],
                }
            )
        parsed = {"sync": "plain", "lines": lines, "format": "spicy-static"}
    attr = body_obj.get("UploadAttribution") or {}
    uploader = ((attr.get("Uploader") or {}).get("username")) if attr else None
    return pack(
        parsed,
        "spicylyrics",
        {
            "spicy_source": body_obj.get("source"),
            "attribution": f"Spicy Lyrics{(' / ' + uploader) if uploader else ''}",
        },
    )


YT_SKIP_LINE = re.compile(r"^(https?://|www\.)", re.I)
YT_HASHTAG_LINE = re.compile(r"^(?:#\w+\s*)+$")


def parse_youtube_description(text: str) -> dict[str, Any]:
    lines: list[dict[str, Any]] = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or YT_SKIP_LINE.match(line) or YT_HASHTAG_LINE.match(line):
            continue
        lines.append(
            {
                "start": None,
                "end": None,
                "text": raw.rstrip(),
                "agent": None,
                "bg": False,
                "translation": None,
                "roman": None,
                "words": [],
            }
        )
    return {"sync": "plain", "lines": lines, "format": "plain", "needs_alignment": True}


def fetch_youtube_description(args: argparse.Namespace) -> dict[str, Any] | None:
    video_id = (args.video_id or "").strip()
    if not video_id:
        return None
    yt_dlp = shutil.which("yt-dlp")
    if not yt_dlp:
        print("warning: yt-dlp not found; skipping YouTube description fallback", file=sys.stderr)
        return None
    url = f"https://www.youtube.com/watch?v={urllib.parse.quote(video_id)}"
    try:
        proc = subprocess.run(
            [yt_dlp, "--print", "description", "--skip-download", "--", url],
            capture_output=True,
            text=True,
            timeout=45,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"warning: youtube-description lookup failed: {e}", file=sys.stderr)
        return None
    if proc.returncode != 0 or not (proc.stdout or "").strip():
        return None
    parsed = parse_youtube_description(proc.stdout)
    if not parsed.get("lines"):
        return None
    return pack(
        parsed,
        "youtube-description",
        {
            "video_id": video_id,
            "needs_alignment": True,
            "attribution": "YouTube video description",
        },
    )


TTML_CASCADE = ("unison", "spicylyrics", "betterlyrics", "lrc.red", "amll")
LINE_CASCADE = ("lrclib",)
PLAIN_CASCADE = ("youtube-description",)


def cascade_fetchers() -> dict[str, Any]:
    return {
        "unison": fetch_unison,
        "spicylyrics": fetch_spicy,
        "betterlyrics": fetch_betterlyrics,
        "lrc.red": fetch_lrcred,
        "amll": fetch_amll,
        "lrclib": fetch_lrclib,
        "youtube-description": fetch_youtube_description,
    }


def is_ttml_or_richsync(got: dict[str, Any] | None) -> bool:
    if not got:
        return False
    meta = got.get("lyrics_meta") or {}
    fmt = str(meta.get("format") or "").lower()
    sync = str(meta.get("sync") or "").lower()
    sync_type = str(meta.get("sync_type") or "").lower()
    if fmt in {"ttml", "spicy-syllable"}:
        return True
    if sync == "word" or sync_type == "richsync":
        return True
    return False


def is_line_sync(got: dict[str, Any] | None) -> bool:
    if not got:
        return False
    meta = got.get("lyrics_meta") or {}
    sync = str(meta.get("sync") or "").lower()
    fmt = str(meta.get("format") or "").lower()
    return sync == "line" or fmt in {"lrc", "spicy-line", "lyricsfile"}


def run_fetch(name: str, args: argparse.Namespace) -> dict[str, Any] | None:
    fn = cascade_fetchers()[name]
    try:
        got = fn(args)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001 — keep cascade moving
        print(f"warning: {name} lookup failed: {e}", file=sys.stderr)
        got = None
    if got and got.get("lyrics"):
        return got
    print(f"miss: {name}")
    return None


def lookup(args: argparse.Namespace, include_plain: bool = True) -> dict[str, Any] | None:
    held_line: dict[str, Any] | None = None
    held_plain: dict[str, Any] | None = None
    spicy_key = (os.environ.get("SPICY_LYRICS_API_KEY") or "").strip()

    for name in TTML_CASCADE:
        if name == "spicylyrics" and not spicy_key:
            print("skip: spicylyrics (SPICY_LYRICS_API_KEY unset)")
            continue
        got = run_fetch(name, args)
        if not got:
            continue
        if is_ttml_or_richsync(got):
            print(f"matched: {name} ({(got.get('lyrics_meta') or {}).get('sync')})")
            return got
        if is_line_sync(got) and held_line is None:
            held_line = got
            print(f"held: {name} (line sync; still looking for TTML/richsync)")
            continue
        if held_plain is None:
            held_plain = got
            print(f"held: {name} (plain; still looking for TTML/richsync)")

    if held_line:
        name = (held_line.get("lyrics_meta") or {}).get("source") or "line"
        print(f"matched: {name} ({(held_line.get('lyrics_meta') or {}).get('sync')})")
        return held_line

    for name in LINE_CASCADE:
        got = run_fetch(name, args)
        if got:
            print(f"matched: {name} ({(got.get('lyrics_meta') or {}).get('sync')})")
            return got

    if held_plain:
        name = (held_plain.get("lyrics_meta") or {}).get("source") or "plain"
        print(f"matched: {name} (plain)")
        return held_plain

    if include_plain:
        for name in PLAIN_CASCADE:
            got = run_fetch(name, args)
            if got:
                print(f"matched: {name} (plain; needs alignment)")
                return got
    return None


def summarize(result: dict[str, Any]) -> None:
    meta = result.get("lyrics_meta") or {}
    lines = result.get("lyrics") or []
    words = sum(len(l.get("words") or []) for l in lines)
    print(
        f"lyrics: source={meta.get('source')} sync={meta.get('sync')} "
        f"lines={len(lines)} words={words}"
    )


def main() -> None:
    args = parse_args()
    result: dict[str, Any] | None = None
    if args.file:
        if not os.path.isfile(args.file):
            die(f"lyrics file not found: {args.file}")
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
        parsed = detect_and_parse(text, args.file)
        result = pack(parsed, "user-file", {"path": os.path.abspath(args.file), "title": args.title or None, "artist": args.artist or None})
    elif not args.skip_lookup:
        result = lookup(args, include_plain=not bool(args.plain))
    if result is None and args.plain:
        with open(args.plain, encoding="utf-8") as f:
            result = pack(parse_plain(f.read()), "plain-fallback", {"needs_alignment": True})
        print("note: no timed lyrics found; stored plain text. Run forced alignment (see references/lyrics.md).")
    if result is None and not args.skip_lookup:
        result = fetch_youtube_description(args)
        if result:
            print("matched: youtube-description (plain; needs alignment)")
    if result is None:
        die("no lyrics found. Supply --file, catalog identifiers, --plain, or --video-id.")
    if (result.get("lyrics_meta") or {}).get("needs_alignment") or (result.get("lyrics_meta") or {}).get("sync") == "plain":
        print("note: plain lyrics need forced alignment (see references/lyrics.md).")

    out_path = args.out or ("lyrics.json" if not args.merge_into else "")
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, separators=(",", ":"), ensure_ascii=False)
        print(f"wrote: {out_path}")
    if args.merge_into:
        if not os.path.isfile(args.merge_into):
            die(f"audio-map not found: {args.merge_into}")
        with open(args.merge_into, encoding="utf-8") as f:
            amap = json.load(f)
        amap["lyrics_meta"] = result.get("lyrics_meta")
        amap["lyrics"] = result.get("lyrics")
        script_dir = os.path.dirname(os.path.abspath(__file__))
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        try:
            import analyze_audio as analyze_mod  # noqa: E402

            analyze_mod.refresh_kinetic_events(amap)
        except Exception as e:  # noqa: BLE001 — lyric merge must still succeed
            print(f"note: event table refresh skipped ({e})")
        with open(args.merge_into, "w", encoding="utf-8") as f:
            json.dump(amap, f, separators=(",", ":"), ensure_ascii=False)
        print(f"merged: {args.merge_into}")
    summarize(result)


if __name__ == "__main__":
    main()
