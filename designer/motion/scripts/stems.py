#!/usr/bin/env python3
"""Optional 4-stem separation backends with a graceful fallback chain."""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutTimeout
from typing import Any, Callable

STEM_NAMES = ("drums", "bass", "vocals", "other")
EXTRA_STEM_NAMES = ("fx", "hits", "synth", "inst")
MIDI_EXTS = {".mid", ".midi"}
AUTO_ORDER = ("modal", "mvsep", "hf", "onnx", "demucs")
USER_AGENT = "designer-motion/1.0 (+https://github.com/stoy109/designer-GB)"
AUDIO_EXTS = {".wav", ".flac", ".mp3", ".ogg", ".m4a"}
MODAL_TIMEOUT = 180
MVSEP_TIMEOUT = 600
HF_TIMEOUT = 90
LOCAL_TIMEOUT = 900
MVSEP_CREATE = "https://mvsep.com/api/separation/create"
MVSEP_GET = "https://mvsep.com/api/separation/get"


class StemSkip(Exception):
    """Backend is unconfigured or unavailable; try the next one."""


def _which(name: str) -> str | None:
    return shutil.which(name)


def _run(cmd: list[str], timeout: int, cwd: str | None = None) -> None:
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, cwd=cwd
        )
    except FileNotFoundError as e:
        raise StemSkip(f"not installed: {cmd[0]}") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"timeout after {timeout}s") from e
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = err[-1] if err else f"exit {proc.returncode}"
        raise RuntimeError(tail)


def _http(
    url: str,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 60,
    method: str | None = None,
) -> tuple[int, bytes, str]:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            return resp.status, resp.read(), ctype
    except urllib.error.HTTPError as e:
        body = e.read() if e.fp else b""
        ctype = (e.headers.get("Content-Type") or "").split(";")[0].strip().lower() if e.headers else ""
        return e.code, body, ctype
    except urllib.error.URLError as e:
        raise RuntimeError(f"network error: {e.reason}") from e


def _multipart(fields: dict[str, str], files: dict[str, tuple[str, bytes, str]]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode())
    for key, (filename, payload, mime) in files.items():
        head = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"; "
            f"filename=\"{filename}\"\r\nContent-Type: {mime}\r\n\r\n"
        )
        chunks.append(head.encode() + payload + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _name_matches(base: str, name: str) -> bool:
    return re.search(rf"(^|[^a-z]){re.escape(name)}([^a-z]|$)", base) is not None


def stem_from_name(path: str) -> str | None:
    base = os.path.splitext(os.path.basename(path).lower())[0]
    for name in STEM_NAMES:
        if _name_matches(base, name):
            return name
    return None


def extra_stem_from_name(path: str) -> str | None:
    base = os.path.splitext(os.path.basename(path).lower())[0]
    aliases = {
        "fx": ("fx", "sfx", "effects"),
        "hits": ("hits", "hit"),
        "synth": ("synth",),
        "inst": ("inst", "instrumental", "instruments"),
    }
    for name, keys in aliases.items():
        if any(_name_matches(base, key) for key in keys):
            return name
    return None


def collect_stem_files(root: str) -> dict[str, str]:
    found: dict[str, str] = {}
    if not os.path.isdir(root):
        return found
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in AUDIO_EXTS:
                continue
            name = stem_from_name(fn)
            if name and name not in found:
                found[name] = os.path.join(dirpath, fn)
    return found


def collect_extra_stem_files(root: str, used: dict[str, str] | None = None) -> dict[str, str]:
    found: dict[str, str] = {}
    used_paths = {os.path.abspath(p) for p in (used or {}).values() if p}
    if not os.path.isdir(root):
        return found
    for dirpath, _, filenames in os.walk(root):
        for fn in filenames:
            path = os.path.join(dirpath, fn)
            ext = os.path.splitext(fn)[1].lower()
            if ext in MIDI_EXTS:
                if "melody" not in found:
                    found["melody"] = path
                continue
            if ext not in AUDIO_EXTS:
                continue
            if os.path.abspath(path) in used_paths:
                continue
            if stem_from_name(fn):
                continue
            name = extra_stem_from_name(fn)
            if name and name not in found:
                found[name] = path
    return found


def _ffmpeg_wav(src: str, dst: str) -> None:
    ffmpeg = _which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is required to write stem WAVs")
    _run([ffmpeg, "-y", "-i", src, "-ac", "2", "-sample_fmt", "s16", dst], timeout=120)


def normalize_stems(raw: dict[str, str] | str, dest_dir: str) -> dict[str, str] | None:
    os.makedirs(dest_dir, exist_ok=True)
    found = raw if isinstance(raw, dict) else collect_stem_files(raw)
    if not all(name in found and os.path.isfile(found[name]) for name in STEM_NAMES):
        extra = collect_stem_files(dest_dir)
        for name in STEM_NAMES:
            found.setdefault(name, extra.get(name, ""))
    if not all(found.get(name) and os.path.isfile(found[name]) for name in STEM_NAMES):
        return None
    out: dict[str, str] = {}
    for name in STEM_NAMES:
        src = found[name]
        dst = os.path.join(dest_dir, f"{name}.wav")
        same = os.path.abspath(src) == os.path.abspath(dst)
        if not same and src.lower().endswith(".wav"):
            shutil.copy2(src, dst)
        elif not same or not src.lower().endswith(".wav"):
            _ffmpeg_wav(src, dst)
        if not os.path.isfile(dst) or os.path.getsize(dst) < 44:
            return None
        out[name] = os.path.abspath(dst)
    return out


def load_cached_stems(stems_dir: str) -> dict[str, str] | None:
    if not stems_dir or not os.path.isdir(stems_dir):
        return None
    paths = {name: os.path.join(stems_dir, f"{name}.wav") for name in STEM_NAMES}
    for path in paths.values():
        if not os.path.isfile(path) or os.path.getsize(path) < 44:
            return None
    return {name: os.path.abspath(path) for name, path in paths.items()}


def _write_bytes(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def _save_modal_payload(body: bytes, ctype: str, dest_dir: str) -> dict[str, str]:
    os.makedirs(dest_dir, exist_ok=True)
    if ctype in {"application/zip", "application/x-zip-compressed"} or body[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            zf.extractall(dest_dir)
        return collect_stem_files(dest_dir)
    payload = json.loads(body.decode("utf-8"))
    stems = payload.get("stems") if isinstance(payload, dict) else None
    urls = payload.get("stems_urls") if isinstance(payload, dict) else None
    if isinstance(stems, dict):
        for name in STEM_NAMES:
            item = stems.get(name)
            if isinstance(item, str) and item:
                raw = base64.b64decode(item)
                _write_bytes(os.path.join(dest_dir, f"{name}.wav"), raw)
    if isinstance(urls, dict):
        for name in STEM_NAMES:
            url = urls.get(name)
            if isinstance(url, str) and url:
                status, data, _ = _http(url, timeout=120)
                if status != 200:
                    raise RuntimeError(f"modal stem download failed for {name}")
                ext = os.path.splitext(urllib.parse.urlparse(url).path)[1] or ".wav"
                _write_bytes(os.path.join(dest_dir, f"{name}{ext}"), data)
    return collect_stem_files(dest_dir)


def backend_modal(audio_path: str, dest_dir: str) -> dict[str, str]:
    url = (os.environ.get("MODAL_STEMS_URL") or "").strip()
    if not url:
        raise StemSkip("MODAL_STEMS_URL unset")
    with open(audio_path, "rb") as f:
        audio = f.read()
    body, ctype = _multipart({}, {"audio": (os.path.basename(audio_path), audio, "application/octet-stream")})
    headers = {"Content-Type": ctype, "Accept": "*/*"}
    token = (os.environ.get("MODAL_STEMS_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    status, resp, resp_type = _http(url, data=body, headers=headers, timeout=MODAL_TIMEOUT, method="POST")
    if status != 200:
        raise RuntimeError(f"modal HTTP {status}")
    found = _save_modal_payload(resp, resp_type, dest_dir)
    if not all(name in found for name in STEM_NAMES):
        raise RuntimeError("modal response missing stems")
    return found


def backend_mvsep(audio_path: str, dest_dir: str) -> dict[str, str]:
    token = (os.environ.get("MVSEP_API_TOKEN") or "").strip()
    if not token:
        raise StemSkip("MVSEP_API_TOKEN unset")
    with open(audio_path, "rb") as f:
        audio = f.read()
    body, ctype = _multipart(
        {
            "api_token": token,
            "sep_type": "20",
            "add_opt1": "1",
            "output_format": "1",
            "is_demo": "0",
        },
        {"audiofile": (os.path.basename(audio_path), audio, "application/octet-stream")},
    )
    status, resp, _ = _http(
        MVSEP_CREATE, data=body, headers={"Content-Type": ctype}, timeout=120, method="POST"
    )
    if status != 200:
        raise RuntimeError(f"mvsep create HTTP {status}")
    created = json.loads(resp.decode("utf-8"))
    job_hash = ((created.get("data") or {}) if isinstance(created, dict) else {}).get("hash")
    if not created.get("success") or not job_hash:
        msg = ((created.get("data") or {}) if isinstance(created, dict) else {}).get("message") or "create failed"
        raise RuntimeError(str(msg))
    deadline = time.time() + MVSEP_TIMEOUT
    files: list[Any] = []
    while time.time() < deadline:
        q = urllib.parse.urlencode({"hash": job_hash})
        st, raw, _ = _http(f"{MVSEP_GET}?{q}", timeout=60)
        if st != 200:
            raise RuntimeError(f"mvsep poll HTTP {st}")
        info = json.loads(raw.decode("utf-8"))
        state = str(info.get("status") or "")
        if state == "done":
            files = ((info.get("data") or {}).get("files") or []) if isinstance(info, dict) else []
            break
        if state in {"failed", "not_found"}:
            msg = ((info.get("data") or {}) if isinstance(info, dict) else {}).get("message") or state
            raise RuntimeError(str(msg))
        time.sleep(5)
    else:
        raise RuntimeError("mvsep timeout")
    os.makedirs(dest_dir, exist_ok=True)
    for item in files:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").replace("\\/", "/")
        filename = str(item.get("download") or item.get("name") or os.path.basename(urllib.parse.urlparse(url).path))
        if not url or not filename:
            continue
        st, data, _ = _http(url, timeout=120)
        if st != 200:
            raise RuntimeError(f"mvsep download failed: {filename}")
        _write_bytes(os.path.join(dest_dir, os.path.basename(filename)), data)
    found = collect_stem_files(dest_dir)
    if not all(name in found for name in STEM_NAMES):
        raise RuntimeError("mvsep result missing stems")
    return found


def _flatten_paths(obj: Any, out: list[str]) -> None:
    if isinstance(obj, str) and os.path.isfile(obj):
        out.append(obj)
    elif isinstance(obj, dict):
        for key in ("path", "name", "orig_name"):
            val = obj.get(key)
            if isinstance(val, str) and os.path.isfile(val):
                out.append(val)
                return
        for val in obj.values():
            _flatten_paths(val, out)
    elif isinstance(obj, (list, tuple)):
        for val in obj:
            _flatten_paths(val, out)


def backend_hf(audio_path: str, dest_dir: str) -> dict[str, str]:
    space = (os.environ.get("HF_STEMS_SPACE") or "").strip()
    if not space:
        raise StemSkip("HF_STEMS_SPACE unset")
    try:
        from gradio_client import Client, handle_file
    except ImportError as e:
        raise StemSkip("gradio_client not installed") from e
    token = (os.environ.get("HF_TOKEN") or "").strip() or None
    timeout = float(os.environ.get("HF_STEMS_TIMEOUT") or HF_TIMEOUT)

    def _predict() -> Any:
        kwargs: dict[str, Any] = {}
        if token:
            kwargs["hf_token"] = token
        client = Client(space, **kwargs)
        audio = handle_file(audio_path)
        last_err: Exception | None = None
        for api_name in ("/predict", "/separate", None):
            try:
                if api_name:
                    return client.predict(audio, api_name=api_name)
                return client.predict(audio)
            except Exception as e:  # noqa: BLE001 — Space APIs vary
                last_err = e
        raise RuntimeError(str(last_err) if last_err else "hf predict failed")

    with ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(_predict)
        try:
            result = fut.result(timeout=timeout)
        except FutTimeout as e:
            raise RuntimeError("hf timeout") from e
    paths: list[str] = []
    _flatten_paths(result, paths)
    os.makedirs(dest_dir, exist_ok=True)
    found: dict[str, str] = {}
    for path in paths:
        name = stem_from_name(path)
        if name and name not in found:
            found[name] = path
    if len(found) < 4 and len(paths) >= 4:
        # Common Space order: vocals, drums, bass, other
        order = ("vocals", "drums", "bass", "other")
        for name, path in zip(order, paths[:4]):
            found.setdefault(name, path)
    for name, src in list(found.items()):
        dst = os.path.join(dest_dir, f"{name}{os.path.splitext(src)[1] or '.wav'}")
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy2(src, dst)
        found[name] = dst
    if not all(name in found for name in STEM_NAMES):
        raise RuntimeError("hf result missing stems")
    return found


def backend_onnx(audio_path: str, dest_dir: str) -> dict[str, str]:
    os.makedirs(dest_dir, exist_ok=True)
    cli = _which("demucs-onnx")
    if cli:
        _run([cli, "separate", audio_path, dest_dir, "--providers", "cpu"], timeout=LOCAL_TIMEOUT)
        found = collect_stem_files(dest_dir)
        if all(name in found for name in STEM_NAMES):
            return found
        raise RuntimeError("demucs-onnx produced incomplete stems")
    try:
        import demucs_onnx  # type: ignore
    except ImportError:
        demucs_onnx = None
    if demucs_onnx is not None and hasattr(demucs_onnx, "separate"):
        demucs_onnx.separate(audio_path, dest_dir, providers="cpu", progress=False)
        found = collect_stem_files(dest_dir)
        if all(name in found for name in STEM_NAMES):
            return found
        raise RuntimeError("demucs_onnx produced incomplete stems")
    try:
        import onnxruntime  # noqa: F401
    except ImportError as e:
        raise StemSkip("onnx backend unavailable") from e
    raise StemSkip("demucs-onnx not installed")


def backend_demucs(audio_path: str, dest_dir: str) -> dict[str, str]:
    os.makedirs(dest_dir, exist_ok=True)
    if _which("demucs"):
        cmd = ["demucs", "-n", "htdemucs", "-o", dest_dir, audio_path]
    elif _which("uvx"):
        cmd = ["uvx", "demucs", "-n", "htdemucs", "-o", dest_dir, audio_path]
    else:
        raise StemSkip("demucs/uvx unavailable")
    _run(cmd, timeout=LOCAL_TIMEOUT)
    found = collect_stem_files(dest_dir)
    if not all(name in found for name in STEM_NAMES):
        raise RuntimeError("demucs produced incomplete stems")
    return found


BACKENDS: dict[str, Callable[[str, str], dict[str, str]]] = {
    "modal": backend_modal,
    "mvsep": backend_mvsep,
    "hf": backend_hf,
    "onnx": backend_onnx,
    "demucs": backend_demucs,
}


def separate_stems(
    audio_path: str, backend: str, stems_dir: str
) -> tuple[dict[str, str] | None, dict[str, Any]]:
    os.makedirs(stems_dir, exist_ok=True)
    cached = load_cached_stems(stems_dir)
    if cached:
        return cached, {
            "backend": "cache",
            "stems_dir": os.path.abspath(stems_dir),
            "stems": cached,
        }
    order = AUTO_ORDER if backend == "auto" else (backend,)
    skipped: dict[str, str] = {}
    for name in order:
        fn = BACKENDS.get(name)
        if fn is None:
            skipped[name] = "unknown backend"
            continue
        work = tempfile.mkdtemp(prefix=f"stems-{name}-", dir=stems_dir)
        try:
            raw = fn(audio_path, work)
            paths = normalize_stems(raw, stems_dir)
            if not paths:
                skipped[name] = "incomplete stems"
                continue
            return paths, {
                "backend": name,
                "stems_dir": os.path.abspath(stems_dir),
                "stems": paths,
            }
        except StemSkip as e:
            skipped[name] = str(e) or "skipped"
        except Exception as e:  # noqa: BLE001 — any backend error falls through
            skipped[name] = f"error: {e}"
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return None, {"backend": "none", "skipped_reasons": skipped}


def summarize_skip(meta: dict[str, Any]) -> str:
    reasons = meta.get("skipped_reasons") or {}
    bits = ",".join(f"{k}:{v}" for k, v in reasons.items())
    return f"stems: backend=none skipped={bits}" if bits else "stems: backend=none"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Stem separation helpers used by analyze_audio.py.")
    return p.parse_args()


if __name__ == "__main__":
    parse_args()
    print("stems: helper module; run analyze_audio.py --stems", file=sys.stderr)
