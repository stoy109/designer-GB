#!/usr/bin/env python3
"""Parser, alignment, chart-event, and decorative-label QA tests."""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import struct
import sys
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "designer" / "motion" / "scripts"
sys.path.insert(0, str(SCRIPTS))

TINY_OSU = """osu file format v14

[General]
AudioFilename: audio.wav
Mode: 1

[Metadata]
Title:Test Song
TitleUnicode:テスト
Artist:Test Artist
ArtistUnicode:テスト歌手
Version:Oni

[Difficulty]
CircleSize:4

[TimingPoints]
1000,500,4,1,0,80,1,0
3000,-100,4,1,0,80,0,1
5000,-100,4,1,0,80,0,0

[HitObjects]
256,192,1000,5,0,0:0:0:0:
256,192,1120,1,0,0:0:0:0:
256,192,1240,1,4,0:0:0:0:
256,192,1360,1,8,0:0:0:0:
256,192,2000,12,0,3500
"""

STD_OSU = """osu file format v14

[General]
AudioFilename: audio.wav
Mode: 0

[Metadata]
Title:Test Song
Artist:Test Artist
Version:Insane

[Difficulty]
CircleSize:4

[TimingPoints]
0,400,4,1,0,80,1,0

[HitObjects]
64,192,0,1,0,0:0:0:0:
128,192,200,2,0,L|200:192,1,80
256,192,800,8,0,1400
"""

SLIDER_OSU = """osu file format v14

[General]
AudioFilename: audio.wav
Mode: 0

[Metadata]
Title:Test Song
Artist:Test Artist
Version:Insane

[Difficulty]
CircleSize:4
SliderMultiplier:1.4

[TimingPoints]
0,500,4,1,0,80,1,0
2000,-50,4,1,0,80,0,0
3000,500,4,1,0,80,1,0

[HitObjects]
64,192,1000,6,4,L|200:192,2,140
128,192,2500,2,8,L|220:192,1,140
256,192,3500,2,0,L|240:192,1,140
"""

OSB_TEXT = """[Events]
Sprite,Background,Centre,"bg.jpg",320,240
 S,0,1000,1500,1,1.4
 S,0,2000,2500,1.4,0.8
 M,0,2600,2800,320,240,400,240
"""

MANIA_OSU = """osu file format v14

[General]
AudioFilename: audio.wav
Mode: 3

[Metadata]
Title:Test Song
Artist:Test Artist
Version:4K

[Difficulty]
CircleSize:4

[TimingPoints]
0,500,4,1,0,80,1,0

[HitObjects]
64,192,0,1,0,0:0:0:0:
192,192,0,1,0,0:0:0:0:
320,192,250,128,0,750:0:0:0:0:
"""


def write_wav(path: Path, samples: list[int], sr: int = 22050) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack("<" + "h" * len(samples), *samples))


def click_track(seconds: float, hits: list[float], sr: int = 22050, offset: float = 0.0) -> list[int]:
    n = int(seconds * sr)
    samples = [0.0] * n
    for t in hits:
        start = int((t + offset) * sr)
        width = int(0.02 * sr)
        for i in range(width):
            idx = start + i
            if 0 <= idx < n:
                env = 1.0 - i / width
                samples[idx] += 0.9 * env * math.sin(2 * math.pi * 880.0 * i / sr)
    return [int(max(-1.0, min(1.0, v)) * 32767) for v in samples]


class OsuParserTests(unittest.TestCase):
    def test_parse_tiny_taiko_chart(self) -> None:
        import osu_charts

        chart = osu_charts.parse_osu_text(TINY_OSU, filename="tiny.osu")
        self.assertEqual(chart["mode"], 1)
        self.assertEqual(chart["audio_filename"], "audio.wav")
        self.assertEqual(chart["title_unicode"], "テスト")
        self.assertGreaterEqual(len(chart["timing"]), 3)
        self.assertTrue(any(p.get("kiai") for p in chart["timing"]))
        self.assertAlmostEqual(float(chart["timing"][0]["bpm"]), 120.0, places=2)
        kinds = chart["hit_objects"]
        self.assertTrue(any(o.get("spinner") for o in kinds))
        self.assertTrue(any(o.get("new_combo") for o in kinds))
        events = osu_charts.chart_events_from_parsed(chart)
        types = {e["type"] for e in events}
        self.assertIn("chart_kiai", types)
        self.assertIn("chart_accent", types)
        self.assertIn("chart_hold", types)
        accents = [e for e in events if e["type"] == "chart_accent"]
        self.assertTrue(accents)
        self.assertTrue(all(int(e.get("tier") or 0) == 2 for e in accents), accents)
        self.assertTrue(any(e["type"] == "chart_phrase" for e in events), events)
        kiai = [e for e in events if e["type"] == "chart_kiai"]
        self.assertAlmostEqual(float(kiai[0]["t"]), 3.0, places=3)

    def test_parse_std_and_mania_objects(self) -> None:
        import osu_charts

        std = osu_charts.parse_osu_text(STD_OSU)
        mania = osu_charts.parse_osu_text(MANIA_OSU)
        self.assertTrue(any(o.get("slider") for o in std["hit_objects"]))
        self.assertTrue(any(o.get("spinner") for o in std["hit_objects"]))
        self.assertTrue(any(o.get("hold") for o in mania["hit_objects"]))
        events = osu_charts.merge_chart_events([std, mania])
        self.assertTrue(any(e["type"] == "chart_accent" and e.get("mode") == "mania" for e in events))
        self.assertTrue(any(e["type"] == "chart_hold" for e in events))

    def test_osz_roundtrip_parser(self) -> None:
        import osu_charts

        with tempfile.TemporaryDirectory() as tmp:
            osz = Path(tmp) / "tiny.osz"
            wav = Path(tmp) / "audio.wav"
            write_wav(wav, click_track(2.0, [0.2, 0.6, 1.0]))
            with zipfile.ZipFile(osz, "w") as zf:
                zf.writestr("tiny.osu", STD_OSU)
                zf.write(wav, "audio.wav")
            charts, audio_name, audio_bytes = osu_charts.load_osz_charts(str(osz))
            self.assertEqual(len(charts), 1)
            self.assertEqual(audio_name, "audio.wav")
            self.assertGreater(len(audio_bytes), 44)

    def test_slider_duration_uses_multiplier_and_resets_sv(self) -> None:
        import osu_charts

        chart = osu_charts.parse_osu_text(SLIDER_OSU, filename="slider.osu")
        self.assertAlmostEqual(float(chart["slider_multiplier"]), 1.4, places=3)
        sliders = [obj for obj in chart["hit_objects"] if obj.get("slider")]
        self.assertEqual(len(sliders), 3)
        first_end = osu_charts.object_end_s(sliders[0], chart)
        second_end = osu_charts.object_end_s(sliders[1], chart)
        third_end = osu_charts.object_end_s(sliders[2], chart)
        # 140 / (1.4 * 100 * 1) * 500ms * 2 slides = 1.0s, start 1.0s → 2.0s
        self.assertAlmostEqual(first_end, 2.0, places=3)
        # SV 2 from 2.0s: 140 / (1.4 * 100 * 2) * 500ms * 1 = 0.25s, start 2.5s → 2.75s
        self.assertAlmostEqual(second_end, 2.75, places=3)
        # Uninherited point at 3.0s resets SV to 1: 140 / (1.4 * 100 * 1) * 500ms = 0.5s
        self.assertAlmostEqual(third_end, 4.0, places=3)
        # Ignoring SliderMultiplier would have ended the first slider at 2.4s.
        ignored = (140.0 / (100.0 * 1.0)) * 0.5 * 2
        self.assertAlmostEqual(1.0 + ignored, 2.4, places=3)

    def test_chart_cues_slider_edges_combo_hitsound_and_osb(self) -> None:
        import osu_charts

        chart = osu_charts.parse_osu_text(SLIDER_OSU, filename="slider.osu")
        chart["storyboard_cues"] = osu_charts.parse_storyboard_cues(OSB_TEXT)
        cues = osu_charts.chart_cues_from_parsed(chart)
        types = [c["type"] for c in cues]
        self.assertIn("slider_head", types)
        self.assertIn("slider_reversal", types)
        self.assertIn("slider_tail", types)
        self.assertIn("new_combo", types)
        heads = [c for c in cues if c["type"] == "slider_head"]
        reversals = [c for c in cues if c["type"] == "slider_reversal"]
        tails = [c for c in cues if c["type"] == "slider_tail"]
        self.assertAlmostEqual(float(heads[0]["t"]), 1.0, places=3)
        self.assertAlmostEqual(float(reversals[0]["t"]), 1.5, places=3)
        self.assertAlmostEqual(float(tails[0]["t"]), 2.0, places=3)
        self.assertEqual(heads[0]["weight"], "heavy")
        clap_heads = [c for c in heads if abs(float(c["t"]) - 2.5) < 1e-6]
        self.assertEqual(clap_heads[0]["weight"], "light")
        story = [c for c in cues if c["type"] == "storyboard_camera"]
        hints = {c["hint"] for c in story}
        self.assertIn("tight_crop", hints)
        self.assertIn("reveal", hints)
        self.assertIn("pan", hints)
        events = osu_charts.chart_events_from_parsed(chart)
        event_types = {e["type"] for e in events}
        self.assertNotIn("slider_tail", event_types)
        self.assertNotIn("storyboard_camera", event_types)

    def test_osz_reads_osb_camera_hints(self) -> None:
        import osu_charts

        with tempfile.TemporaryDirectory() as tmp:
            osz = Path(tmp) / "slider.osz"
            wav = Path(tmp) / "audio.wav"
            write_wav(wav, click_track(2.0, [0.2, 0.6, 1.0]))
            with zipfile.ZipFile(osz, "w") as zf:
                zf.writestr("slider.osu", SLIDER_OSU)
                zf.writestr("slider.osb", OSB_TEXT)
                zf.write(wav, "audio.wav")
            charts, _audio_name, _audio_bytes = osu_charts.load_osz_charts(str(osz))
            cues = osu_charts.merge_chart_cues(charts)
            self.assertTrue(any(c.get("type") == "storyboard_camera" for c in cues), cues)


class AlignmentTests(unittest.TestCase):
    def test_synthetic_offset_recovered(self) -> None:
        import osu_charts

        hits = [0.25, 0.55, 0.90, 1.20, 1.55, 1.90, 2.30]
        offset = 0.40
        with tempfile.TemporaryDirectory() as tmp:
            chart = Path(tmp) / "chart.wav"
            local = Path(tmp) / "local.wav"
            write_wav(chart, click_track(3.2, hits, offset=0.0))
            write_wav(local, click_track(3.6, hits, offset=offset))
            chart_y, sr = osu_charts.decode_audio_file(str(chart))
            local_y, _ = osu_charts.decode_audio_file(str(local))
            align = osu_charts.align_chart_audio(chart_y, local_y, sr)
            self.assertGreaterEqual(float(align["confidence"]), 0.35, align)
            self.assertAlmostEqual(float(align["offset_s"]), offset, delta=0.06)
            shifted = osu_charts.shift_events([{"t": 0.55, "type": "chart_hit"}], align)
            self.assertAlmostEqual(float(shifted[0]["t"]), 0.55 + offset, delta=0.06)

    def test_confirm_window_30ms(self) -> None:
        import osu_charts

        events = [{"t": 1.000, "type": "chart_hit"}, {"t": 1.200, "type": "chart_hit"}]
        report = osu_charts.confirm_against_onsets(events, [1.020, 1.400])
        self.assertEqual(report["confirmed"], 1)
        self.assertEqual(report["total"], 2)


class FillCapTests(unittest.TestCase):
    def test_burst_stops_when_fill_density_rests_more_than_one_beat(self) -> None:
        import kinetic

        beats = [i * 0.42 for i in range(120)]
        downbeats = [35.643 - 1.68, 35.643, 35.643 + 1.68, 38.0, 40.0, 41.68]
        hits = []
        t = 30.0
        while t < 44.0:
            hits.append({"t": round(t, 3), "cls": "kick", "strength": 0.6})
            t += 0.42
        burst = [33.99, 34.20, 34.41, 34.62, 34.83, 35.04, 35.25, 35.55, 35.94, 36.25, 36.46, 36.73]
        hits.extend({"t": x, "cls": "snare", "strength": 0.9} for x in burst)
        hits.sort(key=lambda h: h["t"])
        fills = kinetic.detect_fills(hits, beats, downbeats)
        covering = [
            item
            for item in fills
            if float(item["start"]) <= 34.05 and float(item["end"]) >= 36.60
        ]
        self.assertTrue(covering, fills)
        last = covering[0]
        self.assertLess(float(last["end"]), 38.20, fills)
        self.assertLess(float(last["end"]), 41.59, fills)
        self.assertLess(max(float(item["end"]) for item in fills), 41.59, fills)


class LabelAndMoveQaTests(unittest.TestCase):
    def test_decorative_label_and_ghost_lyric_fail(self) -> None:
        import numpy as np
        import qa_sync

        frames = np.full((20, qa_sync.H, qa_sync.W), 30, dtype=np.float32)
        frames[8:, 20:50, 20:80] = 220
        amap = {
            "lyrics": [{"start": 0.2, "end": 0.6, "text": "stay with me", "words": [{"start": 0.2, "text": "stay"}]}],
            "events": [{"t": 0.2, "type": "lyric", "tier": 2, "lyric": "stay"}],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "buildups": [],
        }
        manifest = {
            "frame_w": 1920,
            "frame_h": 1080,
            "strings": [
                {"text": "stay with me", "role": "lyric", "start_frame": 6, "end_frame": 18, "bbox": [100, 400, 800, 120], "opacity": 1.0, "size": 72},
                {"text": "SNOOZE", "role": "label", "start_frame": 0, "end_frame": 19, "bbox": [20, 20, 200, 40], "opacity": 1.0, "size": 28},
                {"text": "stay with me", "role": "ghost", "start_frame": 0, "end_frame": 19, "bbox": [0, 0, 1920, 400], "opacity": 0.18, "size": 240},
            ],
            "subjects": [
                {"start_frame": 0, "end_frame": 19, "bbox": [700, 200, 400, 600], "angle": 0, "camera": "wide"}
            ],
        }
        report = qa_sync.qa_map(frames, amap, 30.0, manifest=manifest)
        types = {m["type"] for m in report["misses"]}
        self.assertIn("decorative_label", types)
        self.assertIn("ghost_lyric", types)

    def test_background_only_t3_fails_without_text_or_subject_move(self) -> None:
        import numpy as np
        import qa_sync

        frames = np.full((30, qa_sync.H, qa_sync.W), 20, dtype=np.float32)
        frames[15:] = 180
        amap = {
            "events": [{"t": 0.50, "type": "fill_hit", "tier": 3}],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "buildups": [],
        }
        held = {
            "frame_w": 1920,
            "frame_h": 1080,
            "strings": [
                {"text": "hold", "role": "lyric", "start_frame": 0, "end_frame": 29, "bbox": [400, 400, 600, 100], "opacity": 1, "size": 64}
            ],
            "subjects": [
                {"start_frame": 0, "end_frame": 29, "bbox": [800, 200, 300, 500], "angle": 0, "camera": "wide"}
            ],
        }
        report = qa_sync.qa_map(frames, amap, 30.0, manifest=held)
        types = {m["type"] for m in report["misses"]}
        self.assertIn("background_only_hit", types)

        moved = json.loads(json.dumps(held))
        moved["strings"].append(
            {"text": "hold", "role": "lyric", "start_frame": 16, "end_frame": 29, "bbox": [80, 120, 600, 100], "opacity": 1, "size": 64}
        )
        moved["strings"][0]["end_frame"] = 15
        report_ok = qa_sync.check_hit_moves(moved, amap, 30.0)
        self.assertEqual(report_ok, [])

    def test_camera_label_change_is_not_a_hit_when_bboxes_stay_fixed(self) -> None:
        import qa_sync

        amap = {
            "events": [{"t": 0.50, "type": "fill_hit", "tier": 3}],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "buildups": [],
        }
        labeled = {
            "frame_w": 1920,
            "frame_h": 1080,
            "strings": [
                {"text": "hold", "role": "lyric", "start_frame": 0, "end_frame": 29, "bbox": [400, 400, 600, 100], "opacity": 1, "size": 64, "camera": "wide"}
            ],
            "subjects": [
                {"start_frame": 0, "end_frame": 14, "bbox": [800, 200, 300, 500], "angle": 0, "camera": "wide", "framing": "wide"},
                {"start_frame": 15, "end_frame": 29, "bbox": [800, 200, 300, 500], "angle": 0, "camera": "close", "framing": "close"},
            ],
            "camera": [
                {"start_frame": 0, "end_frame": 14, "framing": "wide"},
                {"start_frame": 15, "end_frame": 29, "framing": "close"},
            ],
        }
        misses = qa_sync.check_hit_moves(labeled, amap, 30.0)
        self.assertTrue(any(m["type"] == "background_only_hit" for m in misses), misses)

        scaled = json.loads(json.dumps(labeled))
        scaled["subjects"][1]["bbox"] = [700, 120, 480, 760]
        self.assertEqual(qa_sync.check_hit_moves(scaled, amap, 30.0), [])

    def test_primary_text_and_subject_are_the_largest_active_ones(self) -> None:
        import qa_sync

        amap = {
            "events": [{"t": 0.50, "type": "fill_hit", "tier": 3}],
            "fills": [],
            "gaps": [],
            "audio_gaps": [],
            "buildups": [],
        }
        manifest = {
            "frame_w": 1920,
            "frame_h": 1080,
            "strings": [
                {"text": "tiny", "role": "lyric", "start_frame": 0, "end_frame": 14, "bbox": [20, 20, 80, 30], "opacity": 1, "size": 18},
                {"text": "tiny", "role": "lyric", "start_frame": 15, "end_frame": 29, "bbox": [200, 80, 80, 30], "opacity": 1, "size": 18},
                {"text": "hold", "role": "lyric", "start_frame": 0, "end_frame": 29, "bbox": [400, 400, 700, 140], "opacity": 1, "size": 72},
            ],
            "subjects": [
                {"start_frame": 0, "end_frame": 29, "bbox": [800, 200, 420, 620], "angle": 0},
                {"start_frame": 0, "end_frame": 14, "bbox": [40, 40, 60, 60], "angle": 0},
                {"start_frame": 15, "end_frame": 29, "bbox": [90, 90, 60, 60], "angle": 0},
            ],
        }
        misses = qa_sync.check_hit_moves(manifest, amap, 30.0)
        self.assertTrue(any(m["type"] == "background_only_hit" for m in misses), misses)

        moved = json.loads(json.dumps(manifest))
        moved["strings"][2]["end_frame"] = 14
        moved["strings"].append(
            {"text": "hold", "role": "lyric", "start_frame": 15, "end_frame": 29, "bbox": [80, 120, 700, 140], "opacity": 1, "size": 72}
        )
        self.assertEqual(qa_sync.check_hit_moves(moved, amap, 30.0), [])

    def test_allowed_lyric_and_credit_pass_manifest(self) -> None:
        import qa_sync

        amap = {
            "lyrics": [{"text": "夜の周波数", "translation": "night frequency", "roman": "yoru no shuhasu"}],
            "lyrics_meta": {"credit": "the user"},
            "allowed_text": ["the user"],
        }
        manifest = {
            "strings": [
                {"text": "夜の周波数", "role": "lyric", "start_frame": 0, "end_frame": 10, "bbox": [10, 10, 100, 40], "opacity": 1, "size": 48},
                {"text": "night frequency", "role": "translation", "start_frame": 0, "end_frame": 10, "bbox": [10, 60, 100, 24], "opacity": 0.9, "size": 24},
                {"text": "the user", "role": "credit", "start_frame": 11, "end_frame": 20, "bbox": [10, 900, 80, 20], "opacity": 1, "size": 18},
            ]
        }
        misses = qa_sync.check_text_manifest(manifest, amap)
        self.assertEqual(misses, [])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run osu chart, alignment, and label QA tests.")
    return parser.parse_args()


if __name__ == "__main__":
    parse_args()
    unittest.main(argv=[sys.argv[0]])
