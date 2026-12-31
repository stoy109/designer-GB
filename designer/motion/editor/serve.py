#!/usr/bin/env python3
"""Serve the portable chart/storyboard editor for one project folder.

Python 3 stdlib only. Reads and writes stay inside the project directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import mimetypes
import os
import posixpath
import sys
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

EDITOR_DIR = os.path.dirname(os.path.abspath(__file__))
WRITE_NAMES = {
    "edits.json",
    "handoff.json",
    "handoff-prompt.txt",
    "scene-notes.json",
    "charts.json",
}
READ_JSON = {
    "audio-map.json",
    "audio-map.merged.json",
    "edits.json",
    "handoff.json",
    "storyboard.json",
    "storyboard.merged.json",
    "scene-notes.json",
    "lyrics.json",
    "cues.json",
    "remotion.json",
    "merge-report.json",
    "qa_report.json",
    "charts.json",
}
AUDIO_EXT = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}
VIDEO_EXT = {".mp4", ".webm", ".mov"}
STEM_DIRS = ("stems", "separated")


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_join(root: str, rel: str) -> str:
    rel = rel.replace("\\", "/").lstrip("/")
    if not rel or rel.startswith("../") or "/../" in f"/{rel}/" or rel == "..":
        raise ValueError("path escape")
    full = os.path.abspath(os.path.join(root, rel))
    root_abs = os.path.abspath(root)
    if full != root_abs and not full.startswith(root_abs + os.sep):
        raise ValueError("path escape")
    return full


def _fft(re: list[float], im: list[float]) -> None:
    n = len(re)
    j = 0
    for i in range(n):
        if i < j:
            re[i], re[j] = re[j], re[i]
            im[i], im[j] = im[j], im[i]
        m = n >> 1
        while m >= 1 and j >= m:
            j -= m
            m >>= 1
        j += m
    size = 2
    while size <= n:
        half = size >> 1
        step = -2.0 * math.pi / size
        for i in range(0, n, size):
            for k in range(half):
                ang = step * k
                wr = math.cos(ang)
                wi = math.sin(ang)
                ur = re[i + k]
                ui = im[i + k]
                vr = re[i + k + half] * wr - im[i + k + half] * wi
                vi = re[i + k + half] * wi + im[i + k + half] * wr
                re[i + k] = ur + vr
                im[i + k] = ui + vi
                re[i + k + half] = ur - vr
                im[i + k + half] = ui - vi
        size <<= 1


def coarse_spectrogram(path: str, frames_out: int = 240, bins_out: int = 64) -> dict[str, Any]:
    import wave

    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        nch = w.getnchannels()
        sw = w.getsampwidth()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError("only 16-bit wav")
    samples = []
    step = nch * 2
    for i in range(0, len(raw), step):
        samples.append(int.from_bytes(raw[i : i + 2], "little", signed=True) / 32768.0)
    nfft = 512
    hop = max(1, (len(samples) - nfft) // max(1, frames_out))
    win = [0.5 * (1 - math.cos(2 * math.pi * i / (nfft - 1))) for i in range(nfft)]
    grid = []
    frames = 0
    pos = 0
    while pos + nfft <= len(samples) and frames < frames_out:
        re = [samples[pos + i] * win[i] for i in range(nfft)]
        im = [0.0] * nfft
        _fft(re, im)
        col = []
        half = nfft // 2
        for b in range(bins_out):
            src = int(b * (half - 1) / max(1, bins_out - 1))
            mag = math.sqrt(re[src] * re[src] + im[src] * im[src]) / nfft
            col.append(round(20.0 * math.log10(mag + 1e-12), 2))
        grid.append(col)
        frames += 1
        pos += hop
    return {
        "ok": True,
        "sample_rate": sr,
        "frames": len(grid),
        "bins": bins_out,
        "db": grid,
    }


def list_media(project: str) -> dict[str, Any]:
    audio = []
    video = []
    stems = []
    json_files = []
    if not os.path.isdir(project):
        return {"audio": audio, "video": video, "stems": stems, "json": json_files}
    for name in sorted(os.listdir(project)):
        path = os.path.join(project, name)
        if not os.path.isfile(path):
            continue
        lower = name.lower()
        ext = os.path.splitext(lower)[1]
        if ext in AUDIO_EXT:
            audio.append(name)
        elif ext in VIDEO_EXT:
            video.append(name)
        elif name in READ_JSON or lower.endswith(".json"):
            json_files.append(name)
    for stem_dir in STEM_DIRS:
        folder = os.path.join(project, stem_dir)
        if not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            ext = os.path.splitext(name.lower())[1]
            if ext in AUDIO_EXT:
                stems.append(f"{stem_dir}/{name}")
    preferred_audio = ""
    for cand in ("master.wav", "master.mp3", "audio.wav", "track.wav"):
        if cand in audio:
            preferred_audio = cand
            break
    if not preferred_audio and audio:
        preferred_audio = audio[0]
    preferred_video = ""
    for cand in ("preview.mp4", "cut.mp4", "final.mp4", "render.mp4", "out.mp4"):
        if cand in video:
            preferred_video = cand
            break
    if not preferred_video and video:
        preferred_video = video[0]
    return {
        "audio": audio,
        "video": video,
        "stems": stems,
        "json": json_files,
        "master": preferred_audio,
        "preview": preferred_video,
    }


def project_payload(project: str) -> dict[str, Any]:
    media = list_media(project)
    audio_hash = ""
    duration_hint = None
    master = media.get("master") or ""
    if master:
        path = os.path.join(project, master)
        if os.path.isfile(path):
            audio_hash = sha256_file(path)
    map_path = os.path.join(project, "audio-map.json")
    if os.path.isfile(map_path):
        try:
            with open(map_path, encoding="utf-8") as f:
                amap = json.load(f)
            duration_hint = amap.get("duration") or amap.get("duration_s")
        except (OSError, json.JSONDecodeError):
            duration_hint = None
    return {
        "ok": True,
        "project_id": os.path.basename(os.path.abspath(project)),
        "project_dir": os.path.abspath(project),
        "media": media,
        "audio_sha256": audio_hash,
        "duration_s": duration_hint,
        "has_map": os.path.isfile(map_path),
        "has_edits": os.path.isfile(os.path.join(project, "edits.json")),
        "has_storyboard": os.path.isfile(os.path.join(project, "storyboard.json")),
        "has_handoff": os.path.isfile(os.path.join(project, "handoff.json")),
    }


PICKER_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chart editor — pick a project</title>
  <link rel="stylesheet" href="/editor/css/editor.css">
</head>
<body class="picker-body">
  <main class="picker">
    <h1>Chart editor</h1>
    <p>Enter the project folder that holds <code>audio-map.json</code> and the audio file.</p>
    <form method="get" action="/">
      <label for="project">Project folder</label>
      <input id="project" name="project" type="text" required autocomplete="off" spellcheck="false" placeholder="/path/to/project">
      <button type="submit">Open project</button>
    </form>
    <p class="hint">Or start with <code>python3 serve.py /path/to/project</code>.</p>
  </main>
</body>
</html>
"""


class EditorHandler(SimpleHTTPRequestHandler):
    project_dir: str = ""
    allow_picker: bool = False

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code: int, body: bytes, content_type: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self._send(code, raw, "application/json; charset=utf-8")

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0 or length > 32 * 1024 * 1024:
            raise ValueError("body too large")
        return self.rfile.read(length) if length else b""

    def _set_project_from_query(self, query: dict[str, list[str]]) -> bool:
        if self.project_dir:
            return True
        values = query.get("project") or []
        if not values:
            return False
        path = os.path.abspath(os.path.expanduser(values[0]))
        if not os.path.isdir(path):
            return False
        self.project_dir = path
        EditorHandler.project_dir = path
        return True

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        query = urllib.parse.parse_qs(parsed.query)
        if path in {"/", "/index.html"}:
            if not self.project_dir and not self._set_project_from_query(query):
                if self.allow_picker:
                    self._send(200, PICKER_HTML.encode("utf-8"), "text/html; charset=utf-8")
                    return
                self._json(400, {"ok": False, "error": "project folder required"})
                return
            index = os.path.join(EDITOR_DIR, "index.html")
            with open(index, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
            return
        static_rel = ""
        if path.startswith("/editor/"):
            static_rel = path[len("/editor/") :]
        elif path.startswith(("/css/", "/js/", "/fonts/", "/licenses/")):
            static_rel = path.lstrip("/")
        if static_rel:
            try:
                full = safe_join(EDITOR_DIR, static_rel)
            except ValueError:
                self._json(403, {"ok": False, "error": "path escape"})
                return
            if not os.path.isfile(full):
                self._json(404, {"ok": False, "error": "not found"})
                return
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if full.endswith(".js"):
                ctype = "text/javascript; charset=utf-8"
            elif full.endswith(".css"):
                ctype = "text/css; charset=utf-8"
            elif full.endswith(".otf"):
                ctype = "font/otf"
            elif full.endswith(".woff2"):
                ctype = "font/woff2"
            elif full.endswith(".txt") or full.endswith(".md"):
                ctype = "text/plain; charset=utf-8"
            with open(full, "rb") as f:
                self._send(200, f.read(), ctype)
            return
        if path == "/api/spectrogram":
            if not self.project_dir:
                self._json(400, {"ok": False, "error": "no project open"})
                return
            name = (query.get("name") or [""])[0]
            try:
                full = safe_join(self.project_dir, name)
            except ValueError:
                self._json(403, {"ok": False, "error": "path escape"})
                return
            if not os.path.isfile(full) or not full.lower().endswith(".wav"):
                self._json(404, {"ok": False, "error": "wav required"})
                return
            try:
                payload = coarse_spectrogram(full)
            except Exception as exc:
                self._json(400, {"ok": False, "error": str(exc)})
                return
            self._json(200, payload)
            return
        if path == "/api/project":
            if not self.project_dir and not self._set_project_from_query(query):
                self._json(400, {"ok": False, "error": "no project open"})
                return
            self._json(200, project_payload(self.project_dir))
            return
        if path == "/api/file":
            if not self.project_dir:
                self._json(400, {"ok": False, "error": "no project open"})
                return
            name = (query.get("name") or [""])[0]
            try:
                full = safe_join(self.project_dir, name)
            except ValueError:
                self._json(403, {"ok": False, "error": "path escape"})
                return
            if not os.path.isfile(full):
                self._json(404, {"ok": False, "error": "not found"})
                return
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            if full.endswith(".json"):
                ctype = "application/json; charset=utf-8"
            elif full.endswith(".txt"):
                ctype = "text/plain; charset=utf-8"
            with open(full, "rb") as f:
                self._send(200, f.read(), ctype)
            return
        if path.startswith("/media/"):
            if not self.project_dir:
                self._json(400, {"ok": False, "error": "no project open"})
                return
            rel = path[len("/media/") :]
            try:
                full = safe_join(self.project_dir, rel)
            except ValueError:
                self._json(403, {"ok": False, "error": "path escape"})
                return
            if not os.path.isfile(full):
                self._json(404, {"ok": False, "error": "not found"})
                return
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            self._serve_file_range(full, ctype)
            return
        self._json(404, {"ok": False, "error": "not found"})

    def _serve_file_range(self, full: str, ctype: str) -> None:
        size = os.path.getsize(full)
        range_header = self.headers.get("Range") or ""
        start = 0
        end = size - 1
        code = 200
        if range_header.startswith("bytes="):
            spec = range_header.split("=", 1)[1]
            left, _, right = spec.partition("-")
            try:
                if left:
                    start = int(left)
                if right:
                    end = int(right)
            except ValueError:
                start, end = 0, size - 1
            start = max(0, min(start, size - 1))
            end = max(start, min(end, size - 1))
            code = 206
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(full, "rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def do_PUT(self) -> None:  # noqa: N802
        self._write()

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/open":
            try:
                body = json.loads(self._read_body().decode("utf-8") or "{}")
            except (ValueError, json.JSONDecodeError):
                self._json(400, {"ok": False, "error": "invalid json"})
                return
            path = os.path.abspath(os.path.expanduser(str(body.get("project") or "")))
            if not os.path.isdir(path):
                self._json(400, {"ok": False, "error": "folder not found"})
                return
            EditorHandler.project_dir = path
            self.project_dir = path
            self._json(200, project_payload(path))
            return
        self._write()

    def _write(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if parsed.path != "/api/file":
            self._json(404, {"ok": False, "error": "not found"})
            return
        if not self.project_dir:
            self._json(400, {"ok": False, "error": "no project open"})
            return
        name = (query.get("name") or [""])[0]
        base = posixpath.basename(name.replace("\\", "/"))
        if base not in WRITE_NAMES or base != name:
            self._json(403, {"ok": False, "error": "write not allowed"})
            return
        try:
            full = safe_join(self.project_dir, base)
        except ValueError:
            self._json(403, {"ok": False, "error": "path escape"})
            return
        try:
            raw = self._read_body()
        except ValueError as exc:
            self._json(400, {"ok": False, "error": str(exc)})
            return
        if base.endswith(".json"):
            try:
                json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._json(400, {"ok": False, "error": "invalid json"})
                return
        tmp = full + ".tmp"
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(tmp, full)
        self._json(200, {"ok": True, "name": base, "bytes": len(raw)})


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Serve the portable music/scene editor for a project folder.")
    p.add_argument("project_dir", nargs="?", default="", help="project folder (omit for a picker)")
    p.add_argument("--port", type=int, default=5178, help="listen port (default 5178)")
    p.add_argument("--bind", default="127.0.0.1", help="bind address")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    project = ""
    allow_picker = False
    if args.project_dir:
        project = os.path.abspath(os.path.expanduser(args.project_dir))
        if not os.path.isdir(project):
            die(f"project folder not found: {project}")
    else:
        allow_picker = True
    EditorHandler.project_dir = project
    EditorHandler.allow_picker = allow_picker
    httpd = ThreadingHTTPServer((args.bind, args.port), EditorHandler)
    where = project or "(picker)"
    print(f"editor: http://{args.bind}:{args.port}/  project={where}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\neditor: stopped")
        httpd.server_close()


if __name__ == "__main__":
    main()
