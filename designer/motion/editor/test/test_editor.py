#!/usr/bin/env python3
"""Cheap editor checks: fixture merge, path escape, save edits.json."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
EDITOR = os.path.dirname(HERE)
MAKE = os.path.join(HERE, "make_fixture.py")
APPLY = os.path.join(EDITOR, "apply_edits.py")
SERVE = os.path.join(EDITOR, "serve.py")


def fail(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True)


def run_env(cmd: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def http(url: str, data: bytes | None = None, method: str = "GET") -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            return res.status, res.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run chart editor merge and server checks.")
    p.add_argument("--port", type=int, default=5199, help="temporary server port")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        proc = run([sys.executable, MAKE, "--out", tmp])
        if proc.returncode != 0:
            fail(proc.stderr or proc.stdout)
        board = json.load(open(os.path.join(tmp, "storyboard.json"), encoding="utf-8"))
        if len(board.get("shots") or []) < 50:
            fail("fixture needs about 50 shots for the scene list")
        auto_map = os.path.join(tmp, "audio-map.json")
        auto_board = os.path.join(tmp, "storyboard.json")
        before_map = open(auto_map, encoding="utf-8").read()
        before_board = open(auto_board, encoding="utf-8").read()
        edits = {
            "schema_version": 1,
            "project_id": "fixture",
            "updated_at": "2026-12-30T00:00:00Z",
            "audio": {"file": "master.wav", "duration_s": 8.0, "sha256": ""},
            "ops": [
                {
                    "op": "modify",
                    "kind": "event",
                    "id": "ev:kick:0.000:2",
                    "fields": {"t": 0.02, "tier": 3},
                    "base": {"t": 0.0, "tier": 2},
                },
                {
                    "op": "add",
                    "kind": "event",
                    "id": "usr:miss-1",
                    "data": {
                        "id": "usr:miss-1",
                        "t": 4.0,
                        "type": "snare",
                        "stem": "drums",
                        "strength": 0.8,
                        "tier": 2,
                        "flag": "miss",
                    },
                },
                {"op": "flag", "kind": "event", "id": "ev:hat:0.500:4", "flag": "false_positive"},
                {
                    "op": "modify",
                    "kind": "lyric_word",
                    "id": "ly:0:2.100:w0:2.100",
                    "fields": {"end": 2.7},
                    "base": {"end": 2.6},
                },
            ],
            "bookmarks": [{"id": "bm:1", "t": 2.0, "label": "verse"}],
            "notes": [{"id": "nt:1", "t": 6.0, "text": "drop hit"}],
            "scene_notes": [{"id": "sn:1", "shot_id": "shot-02", "t": 2.0, "text": "hold the word longer"}],
            "storyboard_ops": [
                {
                    "op": "modify",
                    "id": "shot-02",
                    "fields": {"intent": "Hold the sung line through the chop"},
                    "base": {"intent": "Stage the first sung line"},
                }
            ],
        }
        with open(os.path.join(tmp, "edits.json"), "w", encoding="utf-8") as f:
            json.dump(edits, f)
        proc = run([sys.executable, APPLY, tmp])
        if proc.returncode != 0:
            fail(proc.stderr or proc.stdout)
        if open(auto_map, encoding="utf-8").read() != before_map:
            fail("apply_edits.py overwrote audio-map.json")
        if open(auto_board, encoding="utf-8").read() != before_board:
            fail("apply_edits.py overwrote storyboard.json")
        merged = json.load(open(os.path.join(tmp, "audio-map.merged.json"), encoding="utf-8"))
        ids = {e.get("id"): e for e in merged.get("events") or []}
        if "usr:miss-1" not in ids:
            fail("added miss event missing from merged map")
        kick = ids.get("ev:kick:0.000:2")
        if not kick or abs(float(kick["t"]) - 0.02) > 1e-6 or int(kick["tier"]) != 3:
            fail(f"kick edit not applied: {kick}")
        if kick.get("id") != "ev:kick:0.000:2":
            fail("moved kick lost its stable id")
        if sum(1 for e in merged.get("events") or [] if e.get("id") == "ev:kick:0.000:2") != 1:
            fail("moved kick disappeared or was duplicated")
        edits["ops"].append(
            {
                "op": "add",
                "kind": "section",
                "id": "sec:human-1",
                "data": {"id": "sec:human-1", "start": 7.0, "end": 8.0, "label": "outro", "energy_level": "calm"},
            }
        )
        edits["beat_ops"] = [{"op": "add", "kind": "downbeat", "t": 7.5}]
        with open(os.path.join(tmp, "edits.json"), "w", encoding="utf-8") as f:
            json.dump(edits, f)
        proc = run([sys.executable, APPLY, tmp])
        if proc.returncode != 0:
            fail(proc.stderr or proc.stdout)
        merged = json.load(open(os.path.join(tmp, "audio-map.merged.json"), encoding="utf-8"))
        if not any(s.get("id") == "sec:human-1" for s in merged.get("sections") or []):
            fail("added section missing from merged map")
        if not any(abs(float(t) - 7.5) < 1e-6 for t in merged.get("downbeats") or []):
            fail("added downbeat missing from merged map")
        charts = merged.get("charts") or []
        if not any(c.get("id") == "chart:drums" for c in charts):
            fail("old project did not migrate a drums chart")
        drum = next(c for c in charts if c.get("id") == "chart:drums")
        moved = next((n for n in drum.get("notes") or [] if n.get("id") == "ev:kick:0.000:2"), None)
        if not moved or abs(float(moved.get("t") or 0) - 0.02) > 1e-6:
            fail(f"migrated kick edit missing: {moved}")
        if "ev:hat:0.500:4" in ids:
            fail("false positive hat still in merged events")
        edits["ops"].append({"op": "remove", "kind": "event", "id": "ev:snare:1.000:3"})
        with open(os.path.join(tmp, "edits.json"), "w", encoding="utf-8") as f:
            json.dump(edits, f)
        proc = run([sys.executable, APPLY, tmp])
        if proc.returncode != 0:
            fail(proc.stderr or proc.stdout)
        merged = json.load(open(os.path.join(tmp, "audio-map.merged.json"), encoding="utf-8"))
        ids = {e.get("id"): e for e in merged.get("events") or []}
        if "ev:snare:1.000:3" in ids:
            fail("deleted snare came back after charts_to_events")
        drum = next(c for c in merged.get("charts") or [] if c.get("id") == "chart:drums")
        if any(n.get("id") == "ev:snare:1.000:3" for n in drum.get("notes") or []):
            fail("deleted snare still on the drums chart")
        sample = next(iter(ids.values()), None)
        if sample:
            for key in ("type", "tags", "chart_id", "chart_tags", "lane_tag"):
                if key not in sample:
                    fail(f"merged event missing builder field {key}")
        board = json.load(open(os.path.join(tmp, "storyboard.merged.json"), encoding="utf-8"))
        shot = next(s for s in board["shots"] if s["id"] == "shot-02")
        if shot.get("intent") != "Hold the sung line through the chop":
            fail("storyboard edit not applied")
        notes = json.load(open(os.path.join(tmp, "scene-notes.json"), encoding="utf-8"))
        if not notes.get("notes"):
            fail("scene notes not written")

        server = subprocess.Popen(
            [sys.executable, SERVE, tmp, "--port", str(args.port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ok = False
            for _ in range(40):
                try:
                    code, body = http(f"http://127.0.0.1:{args.port}/api/project")
                    if code == 200:
                        ok = True
                        break
                except OSError:
                    time.sleep(0.1)
            if not ok:
                fail("serve.py did not start")
            code, body = http(f"http://127.0.0.1:{args.port}/")
            if code != 200 or b"Chart editor" not in body:
                fail("index.html not served")
            code, body = http(f"http://127.0.0.1:{args.port}/api/spectrogram?name=master.wav")
            if code != 200:
                fail(f"spectrogram endpoint failed: {code}")
            spec = json.loads(body.decode("utf-8"))
            if not spec.get("ok") or not spec.get("db"):
                fail("spectrogram payload missing db grid")
            code, _ = http(f"http://127.0.0.1:{args.port}/api/file?name=../serve.py")
            if code != 403:
                fail(f"path escape was not blocked: {code}")
            payload = json.dumps(edits).encode("utf-8")
            code, body = http(
                f"http://127.0.0.1:{args.port}/api/file?name=edits.json",
                data=payload,
                method="PUT",
            )
            if code != 200:
                fail(f"save edits failed: {code} {body!r}")
            saved = json.load(open(os.path.join(tmp, "edits.json"), encoding="utf-8"))
            if saved.get("ops")[1]["id"] != "usr:miss-1":
                fail("saved edits.json missing add op")
            charts_put = {
                "schema_version": 2,
                "route": "manual",
                "timing_points": [{"id": "tp:0", "offset": 0, "bpm": 120, "meter": 4}],
                "charts": [],
            }
            code, body = http(
                f"http://127.0.0.1:{args.port}/api/file?name=charts.json",
                data=json.dumps(charts_put).encode("utf-8"),
                method="PUT",
            )
            if code != 200:
                fail(f"save charts failed: {code} {body!r}")
            handoff = {
                "schema_version": 1,
                "kind": "motion-handoff",
                "project_id": "fixture",
                "created_at": "2026-12-30T00:00:00Z",
                "updated_at": "2026-12-30T00:00:00Z",
                "audio": edits["audio"],
                "edits": edits,
                "scene_notes": edits["scene_notes"],
                "storyboard_ops": edits["storyboard_ops"],
            }
            code, body = http(
                f"http://127.0.0.1:{args.port}/api/file?name=handoff.json",
                data=json.dumps(handoff).encode("utf-8"),
                method="PUT",
            )
            if code != 200:
                fail("save handoff failed")
            try:
                import playwright  # noqa: F401
            except ImportError:
                print("layout tests: skipped (playwright missing)")
            else:
                empty = subprocess.Popen(
                    [sys.executable, "-m", "http.server", str(args.port + 1), "--bind", "127.0.0.1"],
                    cwd=EDITOR,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                try:
                    env = os.environ.copy()
                    env["EDITOR_LAYOUT_URL"] = f"http://127.0.0.1:{args.port}/"
                    env["EDITOR_EMPTY_URL"] = f"http://127.0.0.1:{args.port + 1}/index.html"
                    layout = os.path.join(HERE, "test_layout.py")
                    proc = run_env([sys.executable, layout], env)
                    if proc.returncode != 0 or "layout tests: ok" not in proc.stdout:
                        fail(proc.stderr or proc.stdout or "layout tests failed")
                finally:
                    empty.terminate()
                    try:
                        empty.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        empty.kill()
        finally:
            server.terminate()
            try:
                server.wait(timeout=3)
            except subprocess.TimeoutExpired:
                server.kill()
        charts = os.path.join(HERE, "test_charts.py")
        proc = run([sys.executable, charts])
        if proc.returncode != 0 or "chart tests: ok" not in proc.stdout:
            fail(proc.stderr or proc.stdout or "chart tests failed")
    print("editor tests: ok")


if __name__ == "__main__":
    main()
