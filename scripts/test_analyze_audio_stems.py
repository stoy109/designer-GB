#!/usr/bin/env python3
"""Tests for optional --stems separation, fallback, and audio-map outputs."""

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
STEMS_MOD = ROOT / "designer" / "motion" / "scripts"
sys.path.insert(0, str(STEMS_MOD))

STEM_NAMES = ("drums", "bass", "vocals", "other")
AUTO_ORDER = ("modal", "mvsep", "hf", "onnx", "demucs")


def write_tone_wav(path: Path, seconds: float = 2.0, sr: int = 22050, freq: float = 220.0, amp: float = 0.3) -> None:
    n = int(seconds * sr)
    frames = bytearray()
    for i in range(n):
        sample = int(max(-1.0, min(1.0, amp * math.sin(2 * math.pi * freq * i / sr))) * 32767)
        frames += struct.pack("<h", sample)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))


def write_click_wav(path: Path, seconds: float = 2.0, sr: int = 22050, clicks: tuple[float, ...] = (0.25, 0.75, 1.25, 1.75)) -> None:
    n = int(seconds * sr)
    samples = [0] * n
    width = int(0.012 * sr)
    for t in clicks:
        start = int(t * sr)
        for i in range(width):
            idx = start + i
            if 0 <= idx < n:
                env = 1.0 - (i / width)
                samples[idx] = int(0.9 * env * 32767)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack("<" + "h" * n, *samples))


def write_gated_tone_wav(
    path: Path,
    seconds: float,
    freq: float,
    amp: float = 0.35,
    sr: int = 22050,
    silent_ranges: tuple[tuple[float, float], ...] = (),
) -> None:
    n = int(seconds * sr)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        silent = any(start <= t < end for start, end in silent_ranges)
        sample = 0.0 if silent else amp * math.sin(2 * math.pi * freq * i / sr)
        frames += struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))


def write_step_tone_wav(
    path: Path,
    seconds: float,
    split_s: float,
    freq_a: float,
    freq_b: float,
    amp: float = 0.35,
    sr: int = 22050,
) -> None:
    n = int(seconds * sr)
    frames = bytearray()
    for i in range(n):
        freq = freq_a if (i / sr) < split_s else freq_b
        sample = amp * math.sin(2 * math.pi * freq * i / sr)
        frames += struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))


def assert_pitch_contour(test: unittest.TestCase, contour: Any, target_len: int) -> None:
    test.assertIsInstance(contour, dict)
    test.assertEqual(contour.get("hz"), 10)
    midi = contour.get("midi")
    norm = contour.get("norm")
    test.assertIsInstance(midi, list)
    test.assertIsInstance(norm, list)
    test.assertEqual(len(midi), target_len)
    test.assertEqual(len(norm), target_len)
    for value, unit in zip(midi, norm):
        test.assertGreaterEqual(float(unit), 0.0)
        test.assertLessEqual(float(unit), 1.0)
        if value is None:
            test.assertEqual(float(unit), 0.0)
        else:
            test.assertIsInstance(value, (int, float))


def write_midi_notes(path: Path, times: tuple[float, ...], ppq: int = 480, bpm: float = 120.0) -> None:
    ticks_per_sec = ppq * bpm / 60.0

    def vlq(value: int) -> bytes:
        out = [value & 0x7F]
        value >>= 7
        while value:
            out.append(0x80 | (value & 0x7F))
            value >>= 7
        return bytes(reversed(out))

    events = bytearray()
    last = 0
    for t in times:
        tick = int(round(t * ticks_per_sec))
        events += vlq(max(0, tick - last))
        events += bytes((0x90, 60, 96))
        last = tick
        off = tick + int(round(0.08 * ticks_per_sec))
        events += vlq(max(0, off - last))
        events += bytes((0x80, 60, 0))
        last = off
    events += vlq(0) + bytes((0xFF, 0x2F, 0x00))
    header = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") + ppq.to_bytes(2, "big")
    track = b"MTrk" + len(events).to_bytes(4, "big") + bytes(events)
    path.write_bytes(header + track)


def run_analyze(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    for key in ("MODAL_STEMS_URL", "MVSEP_API_TOKEN", "HF_STEMS_SPACE", "HF_TOKEN"):
        merged.pop(key, None)
    if env:
        merged.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=merged,
    )


class AnalyzeAudioStemsTests(unittest.TestCase):
    def test_help_lists_stems_flags(self) -> None:
        proc = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--stems", proc.stdout)
        self.assertIn("--stems-backend", proc.stdout)
        self.assertIn("--stems-dir", proc.stdout)

    def test_synthetic_wav_without_stems_keeps_legacy_map(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "tone.wav"
            out = tmp_path / "audio-map.json"
            plots = tmp_path / "plots"
            write_tone_wav(wav)
            proc = run_analyze([str(wav), "--out", str(out), "--plots", str(plots)])
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data.get("schema_version"), 1)
            self.assertIn("energy_curve", data)
            self.assertNotIn("stems_meta", data)
            self.assertNotIn("stems_energy", data)
            self.assertNotIn("drum_onsets", data)
            self.assertNotIn("other_onsets", data)
            self.assertNotIn("other_centroid", data)
            self.assertNotIn("other_pitch", data)
            self.assertNotIn("vocal_pitch", data)
            self.assertNotIn("bass_pitch", data)
            self.assertNotIn("micro_dropouts", data)
            self.assertNotIn("register_shifts", data)
            hpss = data.get("hpss") or {}
            self.assertTrue(hpss.get("weaker_than_stems"))
            self.assertIsInstance(hpss.get("perc_onsets"), list)
            self.assertIsInstance(hpss.get("harm_onsets"), list)
            self.assertTrue((plots / "overview.png").is_file())
            self.assertNotIn("stems:", proc.stdout)

    def test_stems_flag_falls_back_when_no_backend_configured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "tone.wav"
            out = tmp_path / "audio-map.json"
            plots = tmp_path / "plots"
            write_tone_wav(wav)
            proc = run_analyze(
                [str(wav), "--out", str(out), "--plots", str(plots), "--stems"],
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertIn("energy_curve", data)
            self.assertIn("beats", data)
            meta = data.get("stems_meta") or {}
            self.assertEqual(meta.get("backend"), "none")
            self.assertIsInstance(meta.get("skipped_reasons"), dict)
            self.assertNotIn("stems_energy", data)
            self.assertNotIn("drum_onsets", data)
            self.assertNotIn("other_onsets", data)
            self.assertNotIn("other_centroid", data)
            self.assertNotIn("other_pitch", data)
            self.assertNotIn("vocal_pitch", data)
            self.assertNotIn("bass_pitch", data)
            self.assertNotIn("micro_dropouts", data)
            self.assertNotIn("register_shifts", data)
            hpss = data.get("hpss") or {}
            self.assertTrue(hpss.get("weaker_than_stems"))
            self.assertIsInstance(hpss.get("perc_onsets"), list)
            self.assertIsInstance(hpss.get("harm_onsets"), list)
            self.assertTrue((plots / "overview.png").is_file())
            combined = (proc.stdout + proc.stderr).lower()
            self.assertIn("stems", combined)
            self.assertTrue("none" in combined or "skip" in combined or "fallback" in combined)

    def test_cached_stems_write_energy_onsets_meta_and_plot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "tone.wav"
            out = tmp_path / "audio-map.json"
            plots = tmp_path / "plots"
            stems_dir = tmp_path / "stems"
            stems_dir.mkdir()
            write_tone_wav(wav, seconds=2.0, freq=196.0)
            write_click_wav(stems_dir / "drums.wav", seconds=2.0)
            write_tone_wav(stems_dir / "bass.wav", seconds=2.0, freq=80.0, amp=0.4)
            write_tone_wav(stems_dir / "vocals.wav", seconds=2.0, freq=440.0, amp=0.25)
            write_tone_wav(stems_dir / "other.wav", seconds=2.0, freq=330.0, amp=0.2)
            proc = run_analyze(
                [
                    str(wav),
                    "--out",
                    str(out),
                    "--plots",
                    str(plots),
                    "--stems",
                    "--stems-dir",
                    str(stems_dir),
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            meta = data.get("stems_meta") or {}
            self.assertEqual(meta.get("backend"), "cache")
            self.assertEqual(Path(meta.get("stems_dir") or "").resolve(), stems_dir.resolve())
            stems_map = meta.get("stems") or {}
            for name in STEM_NAMES:
                self.assertIn(name, stems_map)
                self.assertTrue(Path(stems_map[name]).is_file())
            energy = data.get("stems_energy") or {}
            main = data["energy_curve"]["rms"]
            self.assertEqual(energy.get("hz"), 10)
            for name in STEM_NAMES:
                curve = energy.get(name)
                self.assertIsInstance(curve, list)
                self.assertEqual(len(curve), len(main))
            onsets = data.get("drum_onsets")
            self.assertIsInstance(onsets, list)
            self.assertGreaterEqual(len(onsets), 2)
            other_onsets = data.get("other_onsets")
            self.assertIsInstance(other_onsets, list)
            stem_onsets = data.get("stem_onsets") or {}
            for name in STEM_NAMES:
                self.assertIsInstance(stem_onsets.get(name), list)
            self.assertEqual(stem_onsets.get("drums"), onsets)
            self.assertEqual(stem_onsets.get("other"), other_onsets)
            self.assertIsInstance(data.get("vocal_onsets"), list)
            self.assertIsInstance(data.get("bass_onsets"), list)
            density = data.get("stem_onset_density") or {}
            self.assertEqual(density.get("window_s"), 2.0)
            for name in STEM_NAMES:
                self.assertIsInstance(density.get(name), list)
            self.assertNotIn("hpss", data)
            centroid = data.get("other_centroid")
            self.assertIsInstance(centroid, list)
            self.assertEqual(len(centroid), len(main))
            for value in centroid:
                self.assertIsInstance(value, (int, float))
                self.assertGreaterEqual(float(value), 0.0)
                self.assertLessEqual(float(value), 1.0)
            for key in ("other_pitch", "vocal_pitch", "bass_pitch"):
                assert_pitch_contour(self, data.get(key), len(main))
            self.assertIsInstance(data.get("micro_dropouts"), list)
            self.assertIsInstance(data.get("register_shifts"), list)
            overview = plots / "overview.png"
            self.assertTrue(overview.is_file())
            self.assertGreater(overview.stat().st_size, 1000)
            self.assertIn("stems", proc.stdout.lower())

    def test_auto_fallback_order_and_first_success(self) -> None:
        import stems as stems_mod

        calls: list[str] = []

        def fake_backend(name: str, succeed: bool):
            def _run(audio_path: str, dest_dir: str) -> dict[str, str]:
                calls.append(name)
                if not succeed:
                    raise stems_mod.StemSkip(f"{name} unavailable")
                dest = Path(dest_dir)
                dest.mkdir(parents=True, exist_ok=True)
                paths = {}
                for stem in STEM_NAMES:
                    p = dest / f"{stem}.wav"
                    write_tone_wav(p, seconds=0.4, freq=110.0)
                    paths[stem] = str(p)
                return paths

            return _run

        backends = {
            "modal": fake_backend("modal", False),
            "mvsep": fake_backend("mvsep", False),
            "hf": fake_backend("hf", True),
            "onnx": fake_backend("onnx", True),
            "demucs": fake_backend("demucs", True),
        }
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "in.wav"
            dest = Path(tmp) / "out"
            write_tone_wav(audio, seconds=0.4)
            with mock.patch.dict(stems_mod.BACKENDS, backends, clear=False):
                paths, meta = stems_mod.separate_stems(str(audio), "auto", str(dest))
            self.assertEqual(calls, ["modal", "mvsep", "hf"])
            self.assertEqual(meta["backend"], "hf")
            self.assertEqual(set(paths), set(STEM_NAMES))

    def test_auto_records_skips_and_errors_without_raising(self) -> None:
        import stems as stems_mod

        def boom(audio_path: str, dest_dir: str) -> dict[str, str]:
            raise RuntimeError("backend exploded")

        def skip(audio_path: str, dest_dir: str) -> dict[str, str]:
            raise stems_mod.StemSkip("not configured")

        backends = {name: skip for name in AUTO_ORDER}
        backends["demucs"] = boom
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "in.wav"
            dest = Path(tmp) / "out"
            write_tone_wav(audio, seconds=0.3)
            with mock.patch.dict(stems_mod.BACKENDS, backends, clear=False):
                paths, meta = stems_mod.separate_stems(str(audio), "auto", str(dest))
            self.assertIsNone(paths)
            self.assertEqual(meta["backend"], "none")
            reasons = meta["skipped_reasons"]
            self.assertEqual(reasons["modal"], "not configured")
            self.assertIn("backend exploded", reasons["demucs"])

    def test_specific_backend_does_not_try_later_backends(self) -> None:
        import stems as stems_mod

        calls: list[str] = []

        def tracker(name: str):
            def _run(audio_path: str, dest_dir: str) -> dict[str, str]:
                calls.append(name)
                raise stems_mod.StemSkip(f"{name} down")

            return _run

        backends = {name: tracker(name) for name in AUTO_ORDER}
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "in.wav"
            dest = Path(tmp) / "out"
            write_tone_wav(audio, seconds=0.3)
            with mock.patch.dict(stems_mod.BACKENDS, backends, clear=False):
                paths, meta = stems_mod.separate_stems(str(audio), "mvsep", str(dest))
            self.assertEqual(calls, ["mvsep"])
            self.assertIsNone(paths)
            self.assertEqual(meta["backend"], "none")
            self.assertEqual(meta["skipped_reasons"]["mvsep"], "mvsep down")

    def test_reuse_valid_cached_stems_skips_backends(self) -> None:
        import stems as stems_mod

        def should_not_run(audio_path: str, dest_dir: str) -> dict[str, str]:
            raise AssertionError("backend should not run when cache is valid")

        backends = {name: should_not_run for name in AUTO_ORDER}
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "stems"
            dest.mkdir()
            audio = Path(tmp) / "in.wav"
            write_tone_wav(audio, seconds=0.3)
            for name in STEM_NAMES:
                write_tone_wav(dest / f"{name}.wav", seconds=0.3)
            with mock.patch.dict(stems_mod.BACKENDS, backends, clear=False):
                paths, meta = stems_mod.separate_stems(str(audio), "auto", str(dest))
            self.assertEqual(meta["backend"], "cache")
            self.assertEqual(set(paths), set(STEM_NAMES))

    def _run_cached_stems(self, tmp_path: Path, other_writer) -> dict[str, Any]:
        wav = tmp_path / "tone.wav"
        out = tmp_path / "audio-map.json"
        plots = tmp_path / "plots"
        stems_dir = tmp_path / "stems"
        stems_dir.mkdir()
        write_tone_wav(wav, seconds=2.0, freq=196.0)
        write_click_wav(stems_dir / "drums.wav", seconds=2.0)
        write_tone_wav(stems_dir / "bass.wav", seconds=2.0, freq=80.0, amp=0.4)
        write_tone_wav(stems_dir / "vocals.wav", seconds=2.0, freq=440.0, amp=0.25)
        other_writer(stems_dir / "other.wav")
        proc = run_analyze(
            [
                str(wav),
                "--out",
                str(out),
                "--plots",
                str(plots),
                "--stems",
                "--stems-dir",
                str(stems_dir),
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        return json.loads(out.read_text(encoding="utf-8"))

    def test_other_stem_exports_onsets_from_clicks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data = self._run_cached_stems(
                Path(tmp),
                lambda path: write_click_wav(path, seconds=2.0),
            )
            onsets = data.get("other_onsets")
            self.assertIsInstance(onsets, list)
            self.assertGreaterEqual(len(onsets), 2)
            for t in onsets:
                self.assertIsInstance(t, (int, float))
                self.assertGreaterEqual(float(t), 0.0)
                self.assertLessEqual(float(t), 2.05)

    def test_other_centroid_tracks_brightness_on_10hz_grid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_low, tempfile.TemporaryDirectory() as tmp_high:
            low = self._run_cached_stems(
                Path(tmp_low),
                lambda path: write_tone_wav(path, seconds=2.0, freq=180.0, amp=0.35),
            )
            high = self._run_cached_stems(
                Path(tmp_high),
                lambda path: write_tone_wav(path, seconds=2.0, freq=2400.0, amp=0.35),
            )
            low_curve = low.get("other_centroid")
            high_curve = high.get("other_centroid")
            self.assertIsInstance(low_curve, list)
            self.assertIsInstance(high_curve, list)
            self.assertEqual(len(low_curve), len(low["energy_curve"]["rms"]))
            self.assertEqual(len(high_curve), len(high["energy_curve"]["rms"]))
            self.assertGreater(len(low_curve), 10)
            for curve in (low_curve, high_curve):
                for value in curve:
                    self.assertGreaterEqual(float(value), 0.0)
                    self.assertLessEqual(float(value), 1.0)
            low_mean = sum(float(x) for x in low_curve) / len(low_curve)
            high_mean = sum(float(x) for x in high_curve) / len(high_curve)
            self.assertGreater(high_mean, low_mean)

    def _run_custom_stems(
        self,
        tmp_path: Path,
        seconds: float,
        drums_writer,
        other_writer,
        bass_writer=None,
        vocals_writer=None,
    ) -> dict[str, Any]:
        wav = tmp_path / "tone.wav"
        out = tmp_path / "audio-map.json"
        plots = tmp_path / "plots"
        stems_dir = tmp_path / "stems"
        stems_dir.mkdir()
        write_tone_wav(wav, seconds=seconds, freq=196.0)
        drums_writer(stems_dir / "drums.wav")
        (bass_writer or (lambda path: write_tone_wav(path, seconds=seconds, freq=80.0, amp=0.4)))(
            stems_dir / "bass.wav"
        )
        (vocals_writer or (lambda path: write_tone_wav(path, seconds=seconds, freq=440.0, amp=0.25)))(
            stems_dir / "vocals.wav"
        )
        other_writer(stems_dir / "other.wav")
        proc = run_analyze(
            [
                str(wav),
                "--out",
                str(out),
                "--plots",
                str(plots),
                "--stems",
                "--stems-dir",
                str(stems_dir),
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        return json.loads(out.read_text(encoding="utf-8"))

    def test_pitch_contours_track_stem_frequency_and_gate_silence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data = self._run_custom_stems(
                Path(tmp),
                seconds=3.0,
                drums_writer=lambda path: write_click_wav(path, seconds=3.0, clicks=(0.4, 1.2, 2.0, 2.6)),
                other_writer=lambda path: write_gated_tone_wav(
                    path, seconds=3.0, freq=660.0, amp=0.4, silent_ranges=((2.2, 3.0),)
                ),
                bass_writer=lambda path: write_tone_wav(path, seconds=3.0, freq=82.0, amp=0.45),
                vocals_writer=lambda path: write_tone_wav(path, seconds=3.0, freq=330.0, amp=0.35),
            )
            target_len = len(data["energy_curve"]["rms"])
            other = data.get("other_pitch") or {}
            vocals = data.get("vocal_pitch") or {}
            bass = data.get("bass_pitch") or {}
            assert_pitch_contour(self, other, target_len)
            assert_pitch_contour(self, vocals, target_len)
            assert_pitch_contour(self, bass, target_len)
            voiced_other = [float(v) for v in other["midi"][:20] if v is not None]
            voiced_bass = [float(v) for v in bass["midi"] if v is not None]
            self.assertGreaterEqual(len(voiced_other), 8)
            self.assertGreaterEqual(len(voiced_bass), 8)
            other_med = sorted(voiced_other)[len(voiced_other) // 2]
            bass_med = sorted(voiced_bass)[len(voiced_bass) // 2]
            self.assertGreater(other_med, bass_med + 12.0)
            silent_tail = other["midi"][-5:]
            self.assertTrue(all(v is None for v in silent_tail))
            self.assertTrue(all(float(v) == 0.0 for v in other["norm"][-5:]))

    def test_micro_dropouts_detect_mid_drop_drum_pocket(self) -> None:
        seconds = 6.5
        with tempfile.TemporaryDirectory() as tmp:
            data = self._run_custom_stems(
                Path(tmp),
                seconds=seconds,
                drums_writer=lambda path: write_gated_tone_wav(
                    path,
                    seconds=seconds,
                    freq=120.0,
                    amp=0.55,
                    silent_ranges=((2.4, 3.9),),
                ),
                other_writer=lambda path: write_tone_wav(path, seconds=seconds, freq=520.0, amp=0.4),
                bass_writer=lambda path: write_tone_wav(path, seconds=seconds, freq=70.0, amp=0.2),
                vocals_writer=lambda path: write_gated_tone_wav(
                    path, seconds=seconds, freq=300.0, amp=0.05, silent_ranges=((0.0, seconds),)
                ),
            )
            pockets = data.get("micro_dropouts")
            self.assertIsInstance(pockets, list)
            self.assertGreaterEqual(len(pockets), 1)
            match = None
            for item in pockets:
                self.assertIn("start_s", item)
                self.assertIn("end_s", item)
                self.assertIn("duration_s", item)
                self.assertIn("lead_stem", item)
                self.assertIn("drums_drop_ratio", item)
                if float(item["start_s"]) <= 2.7 and float(item["end_s"]) >= 3.5:
                    match = item
            self.assertIsNotNone(match)
            self.assertGreaterEqual(float(match["duration_s"]), 0.4)
            self.assertLessEqual(float(match["duration_s"]), 4.0)
            self.assertEqual(match["lead_stem"], "other")
            self.assertLess(float(match["drums_drop_ratio"]), 0.2)

    def test_register_shifts_detect_high_to_low_plunge(self) -> None:
        seconds = 6.0
        with tempfile.TemporaryDirectory() as tmp:
            data = self._run_custom_stems(
                Path(tmp),
                seconds=seconds,
                drums_writer=lambda path: write_gated_tone_wav(path, seconds=seconds, freq=110.0, amp=0.35),
                other_writer=lambda path: write_step_tone_wav(
                    path, seconds=seconds, split_s=3.0, freq_a=880.0, freq_b=110.0, amp=0.4
                ),
                bass_writer=lambda path: write_step_tone_wav(
                    path, seconds=seconds, split_s=3.0, freq_a=55.0, freq_b=41.0, amp=0.45
                ),
                vocals_writer=lambda path: write_gated_tone_wav(
                    path, seconds=seconds, freq=300.0, amp=0.04, silent_ranges=((0.0, seconds),)
                ),
            )
            shifts = data.get("register_shifts")
            self.assertIsInstance(shifts, list)
            self.assertGreaterEqual(len(shifts), 1)
            downs = [item for item in shifts if item.get("direction") == "down"]
            self.assertGreaterEqual(len(downs), 1)
            plunge = min(downs, key=lambda item: abs(float(item["t"]) - 3.0))
            self.assertLess(abs(float(plunge["t"]) - 3.0), 0.8)
            self.assertGreaterEqual(float(plunge["delta_semitones"]), 8.0)
            self.assertIn("centroid_delta", plunge)
            self.assertIn("bass_ratio", plunge)

    def test_extra_fx_hits_synth_and_midi_are_analyzed(self) -> None:
        seconds = 4.0
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "tone.wav"
            out = tmp_path / "audio-map.json"
            plots = tmp_path / "plots"
            stems_dir = tmp_path / "stems"
            stems_dir.mkdir()
            write_tone_wav(wav, seconds=seconds, freq=196.0)
            write_click_wav(stems_dir / "drums.wav", seconds=seconds)
            write_tone_wav(stems_dir / "bass.wav", seconds=seconds, freq=80.0, amp=0.4)
            write_tone_wav(stems_dir / "vocals.wav", seconds=seconds, freq=440.0, amp=0.25)
            write_tone_wav(stems_dir / "other.wav", seconds=seconds, freq=330.0, amp=0.2)
            dense = tuple(0.40 + i * 0.12 for i in range(11))
            write_click_wav(stems_dir / "fx.wav", seconds=seconds, clicks=dense)
            write_click_wav(stems_dir / "hits.wav", seconds=seconds, clicks=(1.1, 2.4))
            write_click_wav(stems_dir / "synth.wav", seconds=seconds, clicks=(0.5, 1.6, 2.7, 3.8))
            write_midi_notes(stems_dir / "melody.mid", (0.5, 1.5, 2.5, 3.5))
            proc = run_analyze(
                [
                    str(wav),
                    "--out",
                    str(out),
                    "--plots",
                    str(plots),
                    "--stems",
                    "--stems-dir",
                    str(stems_dir),
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            energy = data.get("stems_energy") or {}
            stem_onsets = data.get("stem_onsets") or {}
            density = data.get("stem_onset_density") or {}
            for name in ("fx", "hits", "synth"):
                self.assertIsInstance(energy.get(name), list)
                self.assertEqual(len(energy.get(name) or []), len(data["energy_curve"]["rms"]))
                self.assertIsInstance(stem_onsets.get(name), list)
                self.assertGreaterEqual(len(stem_onsets.get(name) or []), 2)
                self.assertIsInstance(density.get(name), list)
            self.assertGreaterEqual(max(density.get("fx") or [0]), 8)
            midi_onsets = stem_onsets.get("melody") or data.get("melody_onsets")
            self.assertIsInstance(midi_onsets, list)
            self.assertGreaterEqual(len(midi_onsets), 4)
            stems_map = ((data.get("stems_meta") or {}).get("stems") or {})
            for name in ("fx", "hits", "synth", "melody"):
                self.assertIn(name, stems_map)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run analyze_audio --stems tests.")
    return parser.parse_args()


if __name__ == "__main__":
    parse_args()
    unittest.main(argv=[sys.argv[0]])
