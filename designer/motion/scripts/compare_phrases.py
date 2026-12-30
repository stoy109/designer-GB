#!/usr/bin/env python3
"""Stack two passages at native speed, keeping one audio track for comparison."""
import argparse
import math
from fractions import Fraction
from pathlib import Path
import subprocess


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("top", type=float, help="top excerpt start, seconds")
    p.add_argument("bottom", type=float, help="bottom excerpt start, seconds")
    p.add_argument("duration", type=float, help="seconds")
    p.add_argument("output", type=Path)
    p.add_argument("--other", type=Path, help="alternate source for bottom row")
    p.add_argument("--audio", choices=["top", "bottom"], default="top")
    p.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg with libx264")
    a = p.parse_args()
    if any(not math.isfinite(x) or x < 0 for x in (a.top, a.bottom, a.duration)) or not a.duration:
        p.error("Use nonnegative starts and a positive duration")
    cmd = [a.ffmpeg, "-nostdin", "-v", "error", "-n"]
    rates = []
    for source, start in [(a.video, a.top), (a.other or a.video, a.bottom)]:
        rate = Fraction(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=avg_frame_rate",
                    "-of",
                    "csv=p=0",
                    str(source.resolve()),
                ],
                text=True,
            ).strip()
        )
        if rate <= 0:
            p.error("Expected a positive video rate")
        rates.append(rate)
        start = round(start * rate) / float(rate)
        dur = float(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    str(source.resolve()),
                ],
                text=True,
            )
        )
        if start + a.duration > dur + 1e-6:
            p.error(f"Window exceeds duration of {source}")
        cmd.extend(["-ss", str(start), "-t", str(a.duration), "-i", str(source.resolve())])
    fps = str(max(rates))
    layout = ";".join(
        f"[{i}:v]setpts=PTS-STARTPTS,fps={fps},scale=800:-2,setsar=1[v{i}]" for i in range(2)
    )
    layout += ";[v0][v1]vstack=inputs=2:shortest=1[v]"
    cmd.extend(
        [
            "-filter_complex",
            layout,
            "-map",
            "[v]",
            "-map",
            "0:a:0" if a.audio == "top" else "1:a:0",
            "-r",
            fps,
            "-t",
            str(a.duration),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(a.output.resolve()),
        ]
    )
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
