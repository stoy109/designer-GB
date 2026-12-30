#!/usr/bin/env python3
"""Tests for schema v2 kinetic events, fill grouping, vocal gate, and qa_sync."""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "designer" / "motion" / "scripts" / "analyze_audio.py"
QA = ROOT / "designer" / "motion" / "scripts" / "qa_sync.py"
STEMS_MOD = ROOT / "designer" / "motion" / "scripts"
sys.path.insert(0, str(STEMS_MOD))


def write_wav(path: Path, samples: list[int], sr: int = 22050) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack("<" + "h" * len(samples), *samples))


def mix_hits(
    seconds: float,
    hits: list[tuple[float, str]],
    sr: int = 22050,
    bed_amp: float = 0.0,
    bed_freq: float = 90.0,
) -> list[int]:
    n = int(seconds * sr)
    samples = [0.0] * n
    if bed_amp:
        for i in range(n):
            samples[i] += bed_amp * math.sin(2 * math.pi * bed_freq * i / sr)
    for t, kind in hits:
        start = int(t * sr)
        if kind == "kick":
            width = int(0.04 * sr)
            freq = 70.0
            amp = 0.95
        elif kind == "snare":
            width = int(0.03 * sr)
            freq = 220.0
            amp = 0.85
        elif kind == "hat":
            width = int(0.012 * sr)
            freq = 8000.0
            amp = 0.35
        else:
            width = int(0.02 * sr)
            freq = 440.0
            amp = 0.7
        for i in range(width):
            idx = start + i
            if 0 <= idx < n:
                env = 1.0 - (i / width)
                samples[idx] += amp * env * math.sin(2 * math.pi * freq * i / sr)
    out = []
    for value in samples:
        out.append(int(max(-1.0, min(1.0, value)) * 32767))
    return out


def run_analyze(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    for key in ("MODAL_STEMS_URL", "MVSEP_API_TOKEN", "HF_STEMS_SPACE", "HF_TOKEN"):
        env.pop(key, None)
    env["DESIGNER_SKIP_LIGHT_INSTALL"] = "1"
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
    )


def analyze_stems(tmp: Path, seconds: float, drums: list[tuple[float, str]], mix_hits_extra: list[tuple[float, str]] | None = None) -> dict[str, Any]:
    wav = tmp / "mix.wav"
    out = tmp / "audio-map.json"
    stems = tmp / "stems"
    stems.mkdir()
    drum_samples = mix_hits(seconds, drums, bed_amp=0.0)
    write_wav(stems / "drums.wav", drum_samples)
    write_wav(stems / "bass.wav", mix_hits(seconds, [], bed_amp=0.25, bed_freq=55.0))
    write_wav(stems / "vocals.wav", mix_hits(seconds, [], bed_amp=0.04, bed_freq=330.0))
    write_wav(stems / "other.wav", mix_hits(seconds, [], bed_amp=0.05, bed_freq=440.0))
    mix = mix_hits(seconds, drums + (mix_hits_extra or []), bed_amp=0.12, bed_freq=90.0)
    write_wav(wav, mix)
    proc = run_analyze(
        [str(wav), "--out", str(out), "--stems", "--stems-dir", str(stems), "--tier", "1"]
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stderr + proc.stdout)
    return json.loads(out.read_text(encoding="utf-8"))


class KineticUnitTests(unittest.TestCase):
    def test_fill_groups_eighth_note_run_against_quiet_side(self) -> None:
        import kinetic

        beats = [i * 0.4 for i in range(40)]
        downbeats = [i * 1.6 for i in range(10)]
        groove = []
        t = 0.0
        while t < 12.0:
            groove.append({"t": round(t, 3), "cls": "kick", "strength": 0.7})
            t += 0.4
        fill = [{"t": round(4.0 + i * 0.2, 3), "cls": "snare", "strength": 0.9} for i in range(5)]
        hits = sorted(groove + fill, key=lambda h: h["t"])
        fills = kinetic.detect_fills(hits, beats, downbeats)
        self.assertEqual(len(fills), 1, fills)
        group = fills[0]
        self.assertGreaterEqual(len(group["hits"]), 5)
        self.assertLessEqual(group["start"] , 4.05)
        self.assertGreaterEqual(group["end"], 4.75)
        self.assertAlmostEqual(float(group["release_s"]), 4.8, delta=0.08)

    def test_fill_with_mid_burst_downbeat_stays_one_burst(self) -> None:
        import kinetic

        beats = [i * 0.42 for i in range(100)]
        downbeats = [35.643 - 1.68, 35.643, 35.643 + 1.68]
        groove = []
        t = 30.0
        while t < 40.0:
            groove.append({"t": round(t, 3), "cls": "kick", "strength": 0.6})
            t += 0.42
        burst = [33.99, 34.20, 34.41, 34.62, 34.83, 35.04, 35.25, 35.55, 35.94, 36.25, 36.46, 36.73]
        hits = sorted(
            groove + [{"t": x, "cls": "snare", "strength": 0.9} for x in burst],
            key=lambda h: h["t"],
        )
        fills = kinetic.detect_fills(hits, beats, downbeats)
        covering = [
            item
            for item in fills
            if float(item["start"]) <= 34.05 and float(item["end"]) >= 36.70
        ]
        chained = [
            item
            for item in fills
            if float(item["start"]) <= 34.05 or float(item["end"]) >= 36.70
        ]
        self.assertTrue(covering or (len(chained) >= 1 and max(float(f["end"]) for f in fills) >= 36.70), fills)
        last = max(fills, key=lambda item: float(item["end"]))
        self.assertGreaterEqual(float(last["end"]), 36.70, fills)
        self.assertGreater(float(last["release_s"]), 36.70, fills)
        for item in fills:
            rel = float(item["release_s"])
            later = [h for h in burst if rel < h <= rel + 0.42]
            self.assertEqual(later, [], (item, later))

    def test_plain_groove_is_not_a_fill(self) -> None:
        import kinetic

        beats = [i * 0.4 for i in range(40)]
        downbeats = [i * 1.6 for i in range(10)]
        hits = []
        t = 0.0
        while t < 12.0:
            hits.append({"t": round(t, 3), "cls": "kick", "strength": 0.7})
            hits.append({"t": round(t + 0.2, 3), "cls": "hat", "strength": 0.3})
            t += 0.4
        fills = kinetic.detect_fills(hits, beats, downbeats)
        self.assertEqual(fills, [])

    def test_steady_eighth_groove_yields_no_fills(self) -> None:
        import kinetic

        bpm = 176.0
        beat = 60.0 / bpm
        eighth = beat / 2.0
        beats = [i * beat for i in range(80)]
        downbeats = [i * 4.0 * beat for i in range(20)]
        hits = []
        t = 0.0
        i = 0
        while t < 16.0:
            hits.append({"t": round(t, 3), "cls": "kick" if i % 2 == 0 else "snare", "strength": 0.8})
            t += eighth
            i += 1
        fills = kinetic.detect_fills(hits, beats, downbeats)
        self.assertEqual(fills, [])

        # A quieter intro followed by the same loud groove must not chain a fill.
        intro = [{"t": round(i * beat, 3), "cls": "kick", "strength": 0.6} for i in range(8)]
        loud = []
        t = 8.0 * beat
        i = 0
        while t < 20.0:
            loud.append({"t": round(t, 3), "cls": "kick" if i % 2 == 0 else "snare", "strength": 0.85})
            t += eighth
            i += 1
        chained = kinetic.detect_fills(intro + loud, beats, downbeats)
        long = [item for item in chained if float(item.get("duration_s") or 0) > 1.3]
        self.assertEqual(long, [], chained)

    def test_one_bar_tom_fill_is_detected(self) -> None:
        import kinetic

        beats = [i * 0.4 for i in range(40)]
        downbeats = [i * 1.6 for i in range(10)]
        hits = []
        t = 0.0
        while t < 12.0:
            hits.append({"t": round(t, 3), "cls": "kick", "strength": 0.7})
            t += 0.4
        for i in range(8):
            hits.append({"t": round(6.4 + i * 0.2, 3), "cls": "tom", "strength": 0.9})
        hits.sort(key=lambda h: h["t"])
        fills = kinetic.detect_fills(hits, beats, downbeats)
        covering = [
            item
            for item in fills
            if float(item["start"]) <= 6.5 and float(item["end"]) >= 7.6
        ]
        self.assertEqual(len(covering), 1, fills)
        self.assertLessEqual(float(covering[0]["duration_s"]), 4.05)
        self.assertGreaterEqual(int(covering[0]["count"]), 6)

    def test_calm_fill_hits_are_t2_accents(self) -> None:
        import kinetic

        amap = {
            "sections": [
                {"start": 0.0, "end": 8.0, "label": "verse", "energy": 0.3, "energy_level": "calm"}
            ],
            "beats": [i * 0.4 for i in range(24)],
            "downbeats": [i * 1.6 for i in range(6)],
            "fills": [
                {
                    "start": 3.2,
                    "end": 4.6,
                    "start_s": 3.2,
                    "end_s": 4.6,
                    "duration_s": 1.4,
                    "hits": [3.2, 3.4, 3.6, 3.8, 4.0, 4.2, 4.4, 4.6],
                    "kind": "fill",
                    "release_s": 4.8,
                    "release_kind": "payoff",
                }
            ],
        }
        events = kinetic.build_events(amap)
        fill_hits = [e for e in events if e.get("type") == "fill_hit"]
        self.assertTrue(fill_hits)
        self.assertTrue(all(int(e.get("tier") or 0) == 2 for e in fill_hits), fill_hits)
        self.assertEqual(amap["sections"][0]["energy_level"], "calm")

    def test_release_uses_downbeat_at_or_after_last_hit_with_tolerance(self) -> None:
        import kinetic

        downbeats = [0.0, 2.0, 4.0, 6.0]
        self.assertAlmostEqual(kinetic.release_time(3.96, downbeats), 4.0, places=3)
        self.assertAlmostEqual(kinetic.release_time(4.00, downbeats), 4.0, places=3)
        self.assertAlmostEqual(kinetic.release_time(4.05, downbeats), 4.0, places=3)
        self.assertAlmostEqual(kinetic.release_time(4.20, downbeats), 6.0, places=3)

    def test_vocal_gate_drops_near_silent_bleed(self) -> None:
        import kinetic

        hz = 10.0
        rms = [0.02] * 20 + [0.40] * 5 + [0.01] * 20
        kept = kinetic.gate_vocal_onsets([0.5, 2.1, 3.5], rms, hz)
        times = [float(item["t"] if isinstance(item, dict) else item) for item in kept]
        self.assertTrue(any(abs(t - 2.1) < 0.05 for t in times), times)
        self.assertFalse(any(abs(t - 0.5) < 0.05 for t in times), times)
        self.assertFalse(any(abs(t - 3.5) < 0.05 for t in times), times)

    def test_light_tools_attempt_install_before_fallback(self) -> None:
        import analyze_audio

        calls: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            calls.append(list(cmd))
            class Proc:
                returncode = 1
                stdout = ""
                stderr = "simulated install failure"
            return Proc()

        with mock.patch.object(analyze_audio, "light_tool_available", return_value=False), mock.patch.object(
            analyze_audio.subprocess, "run", side_effect=fake_run
        ):
            status = analyze_audio.ensure_light_tools(want_beat_this=True, want_adtof=True)
        joined = [" ".join(c) for c in calls]
        self.assertTrue(any("download.pytorch.org/whl/cpu" in line for line in joined), joined)
        self.assertTrue(any("beat-this" in line or "beat_this" in line for line in joined), joined)
        self.assertTrue(any("ADTOF-pytorch" in line for line in joined), joined)
        self.assertFalse(status["beat_this"])
        self.assertFalse(status["adtof"])
        self.assertTrue(status["beat_this_error"])
        self.assertTrue(status["adtof_error"])
        self.assertTrue(status["install_attempted"])

    def test_priority_keeps_highest_tier_when_events_collide(self) -> None:
        import kinetic

        events = [
            {"t": 1.000, "type": "fill_hit", "tier": 3, "stem": "drums", "strength": 0.8},
            {"t": 1.020, "type": "drop", "tier": 4, "stem": "mix", "strength": 1.0},
            {"t": 1.200, "type": "hat", "tier": 1, "stem": "drums", "strength": 0.2},
        ]
        merged = kinetic.apply_priority(events, fps=30.0)
        types = [e["type"] for e in merged]
        self.assertIn("drop", types)
        self.assertNotIn("fill_hit", types)
        self.assertIn("hat", types)


class KineticAudioTests(unittest.TestCase):
    def test_schema_v2_events_and_low_confidence_librosa_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data = analyze_stems(
                Path(tmp),
                seconds=4.0,
                drums=[(0.5, "kick"), (1.0, "kick"), (1.5, "kick"), (2.0, "kick")],
            )
            self.assertEqual(data.get("schema_version"), 2)
            self.assertIsInstance(data.get("events"), list)
            self.assertIsInstance(data.get("drum_hits"), list)
            self.assertGreaterEqual(len(data.get("drum_hits") or []), 1)
            analysis = data.get("analysis") or {}
            self.assertIn(analysis.get("downbeat_confidence"), {"low", "high"})
            self.assertTrue(data.get("events") == sorted(data["events"], key=lambda e: (float(e["t"]), str(e.get("type")))))
            for event in data["events"]:
                self.assertIn("t", event)
                self.assertIn("type", event)
                self.assertIn("tier", event)

    def test_five_hit_fill_in_loud_groove_is_one_burst(self) -> None:
        seconds = 8.0
        groove: list[tuple[float, str]] = []
        t = 0.25
        while t < seconds - 0.1:
            groove.append((t, "kick"))
            groove.append((t + 0.2, "hat"))
            t += 0.4
        fill = [(3.20 + i * 0.2, "snare") for i in range(5)]
        with tempfile.TemporaryDirectory() as tmp:
            data = analyze_stems(Path(tmp), seconds=seconds, drums=groove + fill)
            fills = data.get("fills") or data.get("drum_bursts") or []
            covering = []
            for item in fills:
                start = float(item.get("start", item.get("start_s")))
                end = float(item.get("end", item.get("end_s")))
                if start <= 3.30 and end >= 3.90:
                    covering.append(item)
            self.assertEqual(len(covering), 1, fills)
            hits = covering[0].get("hits") or []
            self.assertGreaterEqual(len(hits), 5)
            self.assertIn("release_s", covering[0])

    def test_plain_loud_groove_is_not_a_burst(self) -> None:
        seconds = 8.0
        groove: list[tuple[float, str]] = []
        t = 0.25
        while t < seconds - 0.1:
            groove.append((t, "kick"))
            groove.append((t + 0.2, "hat"))
            t += 0.4
        with tempfile.TemporaryDirectory() as tmp:
            data = analyze_stems(Path(tmp), seconds=seconds, drums=groove)
            fills = data.get("fills") or []
            long = [
                item
                for item in fills
                if float(item.get("end", item.get("end_s", 0))) - float(item.get("start", item.get("start_s", 0))) >= 0.5
            ]
            self.assertEqual(long, [], fills)

    def test_untranscribed_vocal_level_gate(self) -> None:
        seconds = 3.0
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "mix.wav"
            out = tmp_path / "audio-map.json"
            stems = tmp_path / "stems"
            stems.mkdir()
            write_wav(wav, mix_hits(seconds, [(0.4, "kick"), (1.2, "kick")]))
            write_wav(stems / "drums.wav", mix_hits(seconds, [(0.4, "kick"), (1.2, "kick")]))
            write_wav(stems / "bass.wav", mix_hits(seconds, [], bed_amp=0.2, bed_freq=60.0))
            vocal = mix_hits(seconds, [(0.50, "snare"), (1.80, "snare")], bed_amp=0.0)
            # bury a near-silent click
            quiet = mix_hits(seconds, [(2.40, "hat")])
            mixed = [max(-32767, min(32767, a + int(0.04 * b))) for a, b in zip(vocal, quiet)]
            write_wav(stems / "vocals.wav", mixed)
            write_wav(stems / "other.wav", mix_hits(seconds, [], bed_amp=0.05, bed_freq=500.0))
            proc = run_analyze(
                [str(wav), "--out", str(out), "--stems", "--stems-dir", str(stems), "--tier", "1"]
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            ttml = tmp_path / "lyrics.ttml"
            ttml.write_text(
                """<?xml version="1.0" encoding="utf-8"?>
<tt xmlns="http://www.w3.org/ns/ttml"><body><div>
<p begin="0.45s" end="0.70s"><span begin="0.45s" end="0.70s">covered</span></p>
</div></body></tt>
""",
                encoding="utf-8",
            )
            merge = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "designer" / "motion" / "scripts" / "align_lyrics.py"),
                    "--file",
                    str(ttml),
                    "--skip-lookup",
                    "--merge-into",
                    str(out),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(merge.returncode, 0, merge.stderr + merge.stdout)
            merged = json.loads(out.read_text(encoding="utf-8"))
            times = [float(item["t"] if isinstance(item, dict) else item) for item in (merged.get("untranscribed_vocals") or [])]
            self.assertTrue(any(abs(t - 1.80) <= 0.12 for t in times), times)
            self.assertFalse(any(abs(t - 2.40) <= 0.08 for t in times), times)


class QaSyncTests(unittest.TestCase):
    def test_help_and_self_test(self) -> None:
        help_proc = subprocess.run([sys.executable, str(QA), "--help"], capture_output=True, text=True)
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertNotIn("--mad-threshold", help_proc.stdout)
        self.assertNotIn("--layout-threshold", help_proc.stdout)
        proc = subprocess.run([sys.executable, str(QA), "--self-test"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("self-test: ok", proc.stdout)

    def test_qa_exits_1_on_miss_and_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            video = tmp_path / "miss.mp4"
            # 1s of near-static gray frames: a T4 event must miss
            proc = subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=gray:s=160x90:d=1:r=30",
                    "-pix_fmt", "yuv420p", str(video),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            amap = {
                "schema_version": 2,
                "events": [{"t": 0.40, "type": "drop", "tier": 4, "stem": "mix", "strength": 1.0}],
                "fills": [],
                "gaps": [],
                "buildups": [],
                "audio_gaps": [],
            }
            map_path = tmp_path / "audio-map.json"
            map_path.write_text(json.dumps(amap), encoding="utf-8")
            report = tmp_path / "qa_report.json"
            qa = subprocess.run(
                [sys.executable, str(QA), "--video", str(video), "--audio-map", str(map_path), "--out", str(report)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(qa.returncode, 1, qa.stdout + qa.stderr)
            self.assertTrue(report.is_file())
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertGreaterEqual(len(payload.get("misses") or []), 1)

    def test_panel_slide_is_not_t3_or_t4(self) -> None:
        import numpy as np
        import qa_sync

        n = 40
        frames = np.full((n, qa_sync.H, qa_sync.W), 25, dtype=np.float32)
        frames[:, 15:75, 20:90] = 80
        frames[10:, 15:75, 20:90] = 160  # recolor inside one held composition
        mad, layout, hist, structure = qa_sync.features(frames)
        m = qa_sync.measure_at(mad, layout, hist, 10 / 30.0, 30.0, structure)
        old_t3 = m["layout"] >= max(0.25, 2.5 * m["layout_med"]) or m["mad"] >= max(12.0, 3.0 * m["mad_med"])
        self.assertTrue(old_t3)
        self.assertFalse(
            qa_sync.hit_t3(
                m["mad"], m["layout"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"], m["hist"]
            )
        )
        self.assertFalse(
            qa_sync.hit_t4(
                m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]
            )
        )

    def test_composition_jump_counts_as_t3(self) -> None:
        import numpy as np
        import qa_sync

        n = 40
        frames = np.full((n, qa_sync.H, qa_sync.W), 20, dtype=np.float32)
        frames[:20, 10:40, 10:50] = 200
        frames[20:, :, :] = 20
        frames[20:, 50:80, 90:150] = 220
        mad, layout, hist, structure = qa_sync.features(frames)
        m = qa_sync.measure_at(mad, layout, hist, 20 / 30.0, 30.0, structure)
        self.assertTrue(
            qa_sync.hit_t3(
                m["mad"], m["layout"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"], m["hist"]
            )
            or qa_sync.hit_t4(
                m["mad"], m["layout"], m["hist"], m["mad_med"], m["layout_med"], m["structure"], m["structure_med"]
            )
        )

    def test_flat_buildup_and_early_drop_t4_fail(self) -> None:
        import numpy as np
        import qa_sync

        fps = 30.0
        n = 180
        frames = np.full((n, qa_sync.H, qa_sync.W), 25, dtype=np.float32)
        # early T4-like cut 0.8s before drop at t=5.0
        frames[int(4.2 * fps) :] = 200
        amap = {
            "events": [{"t": 5.0, "type": "drop", "tier": 4}],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "drop_downbeats": [{"t": 5.0}],
            "buildups": [{"start": 2.0, "end": 5.0}],
            "beats": [i * 0.5 for i in range(20)],
        }
        report = qa_sync.qa_map(frames, amap, fps)
        types = {m["type"] for m in report["misses"]}
        self.assertIn("buildup_ramp", types)
        self.assertIn("early_drop_t4", types)

    def test_slow_drift_is_low_motion_not_identical_freeze(self) -> None:
        import numpy as np
        import qa_sync

        fps = 30.0
        n = 45
        frames = np.zeros((n, qa_sync.H, qa_sync.W), dtype=np.float32)
        for i in range(n):
            frames[i] = 40.0 + 0.45 * i  # slow drift: above identical, below STATIC_MAD
        amap = {"events": [], "fills": [], "gaps": [], "audio_gaps": [], "buildups": [], "beats": [i * 0.5 for i in range(8)]}
        report = qa_sync.qa_map(frames, amap, fps)
        types = {m["type"] for m in report["misses"]}
        self.assertIn("low_motion", types)
        self.assertNotIn("freeze", types)

        frozen = np.full((n, qa_sync.H, qa_sync.W), 40, dtype=np.float32)
        frozen_report = qa_sync.qa_map(frozen, amap, fps)
        frozen_types = {m["type"] for m in frozen_report["misses"]}
        self.assertIn("freeze", frozen_types)

    def test_cut_spam_and_short_shots_fail_outside_bursts(self) -> None:
        import numpy as np
        import qa_sync

        fps = 30.0
        n = 90
        frames = np.full((n, qa_sync.H, qa_sync.W), 20, dtype=np.float32)
        # composition jump every 4 frames (~0.13s) across a mid-energy section
        for i in range(0, n, 4):
            frames[i:] = 30 + (i * 7) % 180
            frames[i:, 10:40, 10:50] = 220 if (i // 4) % 2 == 0 else 40
            frames[i:, 50:80, 90:150] = 40 if (i // 4) % 2 == 0 else 220
        amap = {
            "events": [],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "buildups": [],
            "beats": [i * 0.34 for i in range(20)],
            "downbeats": [i * 1.36 for i in range(6)],
            "sections": [{"start": 0.0, "end": 3.0, "label": "verse", "energy": 0.4, "energy_level": "mid"}],
        }
        report = qa_sync.qa_map(frames, amap, fps)
        types = {m["type"] for m in report["misses"]}
        self.assertTrue({"strobe", "short_shot", "cut_density"} & types, report["misses"])

    def test_lyric_syllable_must_be_readable_at_event(self) -> None:
        import numpy as np
        import qa_sync

        fps = 30.0
        n = 60
        frames = np.full((n, qa_sync.H, qa_sync.W), 18, dtype=np.float32)
        # word appears ~0.7s late
        frames[40:50, 30:50, 40:110] = 230
        amap = {
            "events": [{"t": 0.70, "type": "lyric", "tier": 2, "lyric": "stay"}],
            "lyrics": [{"start": 0.70, "end": 1.10, "text": "stay", "words": [{"start": 0.70, "end": 1.10, "text": "stay"}]}],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "buildups": [],
        }
        report = qa_sync.qa_map(frames, amap, fps)
        types = {m["type"] for m in report["misses"]}
        self.assertIn("lyric_unreadable", types)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run kinetic sync tests.")
    return parser.parse_args()


if __name__ == "__main__":
    parse_args()
    unittest.main(argv=[sys.argv[0]])
