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
            centroid = data.get("other_centroid")
            self.assertIsInstance(centroid, list)
            self.assertEqual(len(centroid), len(main))
            for value in centroid:
                self.assertIsInstance(value, (int, float))
                self.assertGreaterEqual(float(value), 0.0)
                self.assertLessEqual(float(value), 1.0)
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run analyze_audio --stems tests.")
    return parser.parse_args()


if __name__ == "__main__":
    parse_args()
    unittest.main(argv=[sys.argv[0]])
