#!/usr/bin/env python3
"""Optional cloud calls for heavy analysis. Never prints secret env values."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

UA = "designer-motion/2.0"
REPLICATE = "https://api.replicate.com/v1/predictions"
ALLIN1_VERSION = "cwalo/all-in-one-music-structure-analysis:6deeba047db17da69e9826c0285cd137cd2a81af05eb44ff496b7acd69b3a383"
BASIC_PITCH_VERSION = "rhelsing/basic-pitch:a7cf33cf63fca9c71f2235332af5a9fdfb7d23c459a0dc429daa203ff8e80c78"
MVSEP_CREATE = "https://mvsep.com/api/separation/create"
MVSEP_GET = "https://mvsep.com/api/separation/get"


def die(msg: str, code: int = 1) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(code)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Cloud helpers for all-in-one, RoFormer vocals, and basic-pitch.")
    p.add_argument("job", choices=("allin1", "roformer", "basic-pitch"))
    p.add_argument("audio", help="local audio path or https URL")
    p.add_argument("--out", default="", help="output JSON or directory")
    return p.parse_args()


def _token(name: str) -> str:
    value = (os.environ.get(name) or "").strip()
    if not value:
        die(f"{name} is unset")
    return value


def _http(url: str, data: bytes | None = None, headers: dict[str, str] | None = None, timeout: int = 60) -> tuple[int, bytes]:
    req_headers = {"User-Agent": UA}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() if e.fp else b""


def replicate_predict(version: str, payload: dict[str, Any], token: str) -> Any:
    body = json.dumps({"version": version.split(":")[-1], "input": payload}).encode("utf-8")
    status, raw = _http(
        REPLICATE,
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Prefer": "wait",
        },
        timeout=120,
    )
    if status not in {200, 201}:
        die(f"replicate HTTP {status}")
    info = json.loads(raw.decode("utf-8"))
    get_url = ((info.get("urls") or {}).get("get")) or ""
    deadline = time.time() + 300
    while info.get("status") not in {"succeeded", "failed", "canceled"} and get_url and time.time() < deadline:
        time.sleep(2)
        st, raw = _http(get_url, headers={"Authorization": f"Bearer {token}"}, timeout=60)
        if st != 200:
            die(f"replicate poll HTTP {st}")
        info = json.loads(raw.decode("utf-8"))
    if info.get("status") != "succeeded":
        die(f"replicate status {info.get('status')}")
    return info.get("output")


def run_allin1(audio: str, out: str) -> None:
    token = _token("REPLICATE_API_TOKEN")
    if not audio.startswith("http"):
        die("allin1 cloud helper needs a public https URL for music_input")
    output = replicate_predict(ALLIN1_VERSION, {"music_input": audio, "model": "harmonix-all"}, token)
    dest = out or "allin1-cloud.json"
    with open(dest, "w", encoding="utf-8") as f:
        json.dump({"source": "replicate-cwalo-allin1", "output": output}, f)
    print(f"wrote: {dest}")


def run_basic_pitch(audio: str, out: str) -> None:
    token = _token("REPLICATE_API_TOKEN")
    if not audio.startswith("http"):
        die("basic-pitch cloud helper needs a public https URL for audio_file")
    output = replicate_predict(BASIC_PITCH_VERSION, {"audio_file": audio}, token)
    dest = out or "basic-pitch-cloud.json"
    with open(dest, "w", encoding="utf-8") as f:
        json.dump({"source": "replicate-rhelsing-basic-pitch", "output": output}, f)
    print(f"wrote: {dest}")


def run_roformer(audio: str, out: str) -> None:
    token = _token("MVSEP_API_TOKEN")
    if audio.startswith("http"):
        fields = urllib.parse.urlencode(
            {"api_token": token, "url": audio, "sep_type": "48", "add_opt1": "4", "output_format": "1", "is_demo": "0"}
        ).encode("utf-8")
        status, raw = _http(MVSEP_CREATE, data=fields, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=120)
    else:
        if not os.path.isfile(audio):
            die(f"audio not found: {audio}")
        boundary = "----designercloud"
        with open(audio, "rb") as f:
            blob = f.read()
        parts = []
        for key, value in {
            "api_token": token,
            "sep_type": "48",
            "add_opt1": "4",
            "output_format": "1",
            "is_demo": "0",
        }.items():
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n{value}\r\n".encode("utf-8"))
        parts.append(
            (
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"audiofile\"; filename=\"{os.path.basename(audio)}\"\r\n"
                "Content-Type: application/octet-stream\r\n\r\n"
            ).encode("utf-8")
            + blob
            + b"\r\n"
        )
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        status, raw = _http(
            MVSEP_CREATE,
            data=b"".join(parts),
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            timeout=120,
        )
    if status != 200:
        die(f"mvsep create HTTP {status}")
    created = json.loads(raw.decode("utf-8"))
    job_hash = ((created.get("data") or {}) if isinstance(created, dict) else {}).get("hash")
    if not created.get("success") or not job_hash:
        die("mvsep create failed")
    deadline = time.time() + 600
    files: list[Any] = []
    while time.time() < deadline:
        st, raw = _http(f"{MVSEP_GET}?{urllib.parse.urlencode({'hash': job_hash})}", timeout=60)
        if st != 200:
            die(f"mvsep poll HTTP {st}")
        info = json.loads(raw.decode("utf-8"))
        state = str(info.get("status") or "")
        if state == "done":
            files = ((info.get("data") or {}).get("files") or []) if isinstance(info, dict) else []
            break
        if state in {"failed", "not_found"}:
            die(f"mvsep {state}")
        time.sleep(5)
    else:
        die("mvsep timeout")
    dest_dir = out or "roformer-vocals"
    os.makedirs(dest_dir, exist_ok=True)
    saved = []
    for item in files:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").replace("\\/", "/")
        name = os.path.basename(str(item.get("download") or item.get("name") or urllib.parse.urlparse(url).path))
        if not url or not name:
            continue
        st, data = _http(url, timeout=120)
        if st != 200:
            die(f"mvsep download failed: {name}")
        path = os.path.join(dest_dir, name)
        with open(path, "wb") as f:
            f.write(data)
        saved.append(path)
    print("wrote: " + ", ".join(saved) if saved else "wrote: none")


def main() -> None:
    args = parse_args()
    if args.job == "allin1":
        run_allin1(args.audio, args.out)
    elif args.job == "basic-pitch":
        run_basic_pitch(args.audio, args.out)
    else:
        run_roformer(args.audio, args.out)


if __name__ == "__main__":
    main()
