#!/usr/bin/env python3
"""Tests for lyric lookup cascade order and YouTube-description fallback."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "designer" / "motion" / "scripts" / "align_lyrics.py"
SCRIPT_DIR = SCRIPT.parent
sys.path.insert(0, str(SCRIPT_DIR))

import align_lyrics  # noqa: E402

TTML = """<?xml version="1.0" encoding="UTF-8"?>
<tt xmlns="http://www.w3.org/ns/ttml">
  <body><div>
    <p begin="00:00:01.000" end="00:00:03.000">
      <span begin="00:00:01.000" end="00:00:02.000">Night</span>
      <span begin="00:00:02.000" end="00:00:03.000"> frequency</span>
    </p>
  </div></body>
</tt>
"""

LRC = "[00:01.00]Night frequency\n[00:03.00]Ride home\n"

EXPECTED_TTML_ORDER = ("unison", "spicylyrics", "betterlyrics", "lrc.red", "amll")
EXPECTED_LINE_ORDER = ("lrclib",)
EXPECTED_PLAIN_ORDER = ("youtube-description",)


def ns(**kwargs: Any) -> argparse.Namespace:
    defaults = dict(
        file="",
        title="Song",
        artist="Artist",
        album="",
        duration=0.0,
        video_id="abc123xyz01",
        isrc="",
        spotify_id="spotifytrackid0001",
        amll_platform="",
        amll_id="",
        contact_email="",
        betterlyrics_key="",
        skip_lookup=False,
        out="",
        merge_into="",
        plain="",
    )
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)


def packed(source: str, sync: str, fmt: str, text: str = "Night frequency") -> dict[str, Any]:
    return {
        "lyrics_meta": {"source": source, "sync": sync, "format": fmt},
        "lyrics": [{"start": 1.0 if sync != "plain" else None, "end": 3.0 if sync != "plain" else None, "text": text, "words": []}],
    }


class CascadeOrderTests(unittest.TestCase):
    def test_documented_cascade_constants(self) -> None:
        self.assertEqual(tuple(align_lyrics.TTML_CASCADE), EXPECTED_TTML_ORDER)
        self.assertEqual(tuple(align_lyrics.LINE_CASCADE), EXPECTED_LINE_ORDER)
        self.assertEqual(tuple(align_lyrics.PLAIN_CASCADE), EXPECTED_PLAIN_ORDER)

    def test_spicy_runs_before_betterlyrics_when_key_set(self) -> None:
        calls: list[str] = []

        def track(name: str, result: dict[str, Any] | None):
            def _fn(_args: argparse.Namespace) -> dict[str, Any] | None:
                calls.append(name)
                return result

            return _fn

        patches = {
            "fetch_unison": track("unison", None),
            "fetch_spicy": track("spicylyrics", packed("spicylyrics", "word", "spicy-syllable")),
            "fetch_betterlyrics": track("betterlyrics", packed("betterlyrics", "word", "ttml")),
            "fetch_lrcred": track("lrc.red", None),
            "fetch_amll": track("amll", None),
            "fetch_lrclib": track("lrclib", packed("lrclib", "line", "lrc")),
            "fetch_youtube_description": track("youtube-description", packed("youtube-description", "plain", "plain")),
        }
        with mock.patch.dict(os.environ, {"SPICY_LYRICS_API_KEY": "sl_sk_test"}, clear=False):
            with mock.patch.multiple(align_lyrics, **patches):
                got = align_lyrics.lookup(ns())
        self.assertIsNotNone(got)
        self.assertEqual((got or {}).get("lyrics_meta", {}).get("source"), "spicylyrics")
        self.assertEqual(calls, ["unison", "spicylyrics"])

    def test_spicy_skipped_without_api_key(self) -> None:
        calls: list[str] = []

        def track(name: str, result: dict[str, Any] | None):
            def _fn(_args: argparse.Namespace) -> dict[str, Any] | None:
                calls.append(name)
                return result

            return _fn

        patches = {
            "fetch_unison": track("unison", None),
            "fetch_spicy": track("spicylyrics", packed("spicylyrics", "word", "spicy-syllable")),
            "fetch_betterlyrics": track("betterlyrics", packed("betterlyrics", "word", "ttml")),
            "fetch_lrcred": track("lrc.red", None),
            "fetch_amll": track("amll", None),
            "fetch_lrclib": track("lrclib", packed("lrclib", "line", "lrc")),
            "fetch_youtube_description": track("youtube-description", None),
        }
        env = {k: v for k, v in os.environ.items() if k != "SPICY_LYRICS_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.multiple(align_lyrics, **patches):
                got = align_lyrics.lookup(ns())
        self.assertEqual((got or {}).get("lyrics_meta", {}).get("source"), "betterlyrics")
        self.assertNotIn("spicylyrics", calls)
        self.assertEqual(calls[:2], ["unison", "betterlyrics"])

    def test_lrclib_unused_when_ttml_source_hits(self) -> None:
        calls: list[str] = []

        def track(name: str, result: dict[str, Any] | None):
            def _fn(_args: argparse.Namespace) -> dict[str, Any] | None:
                calls.append(name)
                return result

            return _fn

        patches = {
            "fetch_unison": track("unison", packed("unison", "word", "ttml")),
            "fetch_spicy": track("spicylyrics", None),
            "fetch_betterlyrics": track("betterlyrics", packed("betterlyrics", "word", "ttml")),
            "fetch_lrcred": track("lrc.red", None),
            "fetch_amll": track("amll", None),
            "fetch_lrclib": track("lrclib", packed("lrclib", "line", "lrc")),
            "fetch_youtube_description": track("youtube-description", packed("youtube-description", "plain", "plain")),
        }
        with mock.patch.multiple(align_lyrics, **patches):
            got = align_lyrics.lookup(ns())
        self.assertEqual((got or {}).get("lyrics_meta", {}).get("source"), "unison")
        self.assertNotIn("lrclib", calls)
        self.assertNotIn("youtube-description", calls)

    def test_lrclib_used_only_after_ttml_sources_miss(self) -> None:
        calls: list[str] = []

        def track(name: str, result: dict[str, Any] | None):
            def _fn(_args: argparse.Namespace) -> dict[str, Any] | None:
                calls.append(name)
                return result

            return _fn

        patches = {
            "fetch_unison": track("unison", None),
            "fetch_spicy": track("spicylyrics", None),
            "fetch_betterlyrics": track("betterlyrics", None),
            "fetch_lrcred": track("lrc.red", None),
            "fetch_amll": track("amll", None),
            "fetch_lrclib": track("lrclib", packed("lrclib", "line", "lrc")),
            "fetch_youtube_description": track("youtube-description", packed("youtube-description", "plain", "plain")),
        }
        env = {k: v for k, v in os.environ.items() if k != "SPICY_LYRICS_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.multiple(align_lyrics, **patches):
                got = align_lyrics.lookup(ns())
        self.assertEqual((got or {}).get("lyrics_meta", {}).get("source"), "lrclib")
        self.assertEqual(calls, ["unison", "betterlyrics", "lrc.red", "amll", "lrclib"])
        self.assertNotIn("youtube-description", calls)

    def test_line_sync_from_ttml_source_does_not_block_later_ttml(self) -> None:
        calls: list[str] = []

        def track(name: str, result: dict[str, Any] | None):
            def _fn(_args: argparse.Namespace) -> dict[str, Any] | None:
                calls.append(name)
                return result

            return _fn

        patches = {
            "fetch_unison": track("unison", packed("unison", "line", "lrc")),
            "fetch_spicy": track("spicylyrics", None),
            "fetch_betterlyrics": track("betterlyrics", packed("betterlyrics", "word", "ttml")),
            "fetch_lrcred": track("lrc.red", None),
            "fetch_amll": track("amll", None),
            "fetch_lrclib": track("lrclib", packed("lrclib", "line", "lrc")),
            "fetch_youtube_description": track("youtube-description", None),
        }
        env = {k: v for k, v in os.environ.items() if k != "SPICY_LYRICS_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.multiple(align_lyrics, **patches):
                got = align_lyrics.lookup(ns())
        self.assertEqual((got or {}).get("lyrics_meta", {}).get("source"), "betterlyrics")
        self.assertIn("betterlyrics", calls)
        self.assertNotIn("lrclib", calls)

    def test_youtube_description_is_last_resort(self) -> None:
        calls: list[str] = []

        def track(name: str, result: dict[str, Any] | None):
            def _fn(_args: argparse.Namespace) -> dict[str, Any] | None:
                calls.append(name)
                return result

            return _fn

        patches = {
            "fetch_unison": track("unison", None),
            "fetch_spicy": track("spicylyrics", None),
            "fetch_betterlyrics": track("betterlyrics", None),
            "fetch_lrcred": track("lrc.red", None),
            "fetch_amll": track("amll", None),
            "fetch_lrclib": track("lrclib", None),
            "fetch_youtube_description": track(
                "youtube-description", packed("youtube-description", "plain", "plain")
            ),
        }
        env = {k: v for k, v in os.environ.items() if k != "SPICY_LYRICS_API_KEY"}
        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.multiple(align_lyrics, **patches):
                got = align_lyrics.lookup(ns())
        self.assertEqual((got or {}).get("lyrics_meta", {}).get("source"), "youtube-description")
        self.assertEqual(calls[-1], "youtube-description")
        self.assertEqual(calls, ["unison", "betterlyrics", "lrc.red", "amll", "lrclib", "youtube-description"])


class YoutubeDescriptionTests(unittest.TestCase):
    def test_parse_description_marks_plain_needs_alignment(self) -> None:
        text = "Night frequency\nRide home\n\nhttps://example.com\n#tag\n"
        parsed = align_lyrics.parse_youtube_description(text)
        self.assertEqual(parsed.get("sync"), "plain")
        self.assertEqual(parsed.get("format"), "plain")
        self.assertTrue(parsed.get("needs_alignment"))
        lines = parsed.get("lines") or []
        self.assertGreaterEqual(len(lines), 2)
        self.assertEqual(lines[0]["text"], "Night frequency")
        self.assertIsNone(lines[0]["start"])

    def test_fetch_uses_yt_dlp_print_description(self) -> None:
        desc = "Night frequency\nRide home\n"
        proc = mock.Mock(returncode=0, stdout=desc, stderr="")
        with mock.patch.object(align_lyrics.shutil, "which", return_value="/usr/bin/yt-dlp"):
            with mock.patch.object(align_lyrics.subprocess, "run", return_value=proc) as run:
                got = align_lyrics.fetch_youtube_description(ns())
        self.assertIsNotNone(got)
        meta = (got or {}).get("lyrics_meta") or {}
        self.assertEqual(meta.get("source"), "youtube-description")
        self.assertEqual(meta.get("sync"), "plain")
        self.assertTrue(meta.get("needs_alignment"))
        cmd = run.call_args[0][0]
        self.assertEqual(Path(cmd[0]).name, "yt-dlp")
        self.assertIn("--print", cmd)
        self.assertIn("description", cmd)
        self.assertTrue(any("abc123xyz01" in str(part) for part in cmd))


class CliFallbackTests(unittest.TestCase):
    def test_user_file_stays_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ttml_path = Path(tmp) / "lyrics.ttml"
            ttml_path.write_text(TTML, encoding="utf-8")
            out = Path(tmp) / "lyrics.json"
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--file", str(ttml_path), "--skip-lookup", "--out", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual((data.get("lyrics_meta") or {}).get("source"), "user-file")

    def test_plain_file_does_not_skip_lookup_without_flag(self) -> None:
        help_proc = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(help_proc.returncode, 0, help_proc.stderr)
        self.assertIn("--video-id", help_proc.stdout)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run align_lyrics cascade tests.")
    return parser.parse_args()


if __name__ == "__main__":
    parse_args()
    unittest.main(argv=[sys.argv[0]])
