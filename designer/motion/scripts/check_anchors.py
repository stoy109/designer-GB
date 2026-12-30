#!/usr/bin/env python3
"""Measure rendered joint errors from a renderer trace. Optionally crop the worst frame."""
import argparse
import csv
import math
from pathlib import Path
import subprocess
import sys

FIELDS = "frame joint target_x target_y root_x root_y".split()


def measure(path, tolerance):
    stats = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("CSV needs " + ",".join(FIELDS))
        for row in reader:
            try:
                frame = int(row["frame"])
                joint = row["joint"].strip()
                coords = tuple(float(row[k]) for k in FIELDS[2:])
                gap = math.dist(coords[:2], coords[2:])
                if frame < 0 or not joint or not math.isfinite(gap):
                    raise ValueError("invalid frame, joint or coordinates")
                if (frame, joint) in seen:
                    raise ValueError("duplicate frame and joint")
            except (AttributeError, TypeError, ValueError) as exc:
                raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc
            seen.add((frame, joint))
            counts = stats.setdefault(joint, [0, 0, None])
            counts[0] += 1
            counts[1] += gap > tolerance
            if counts[2] is None or gap > counts[2][0]:
                counts[2] = (gap, frame, coords)
    if not stats:
        raise ValueError("empty trace")
    return stats


def crop(video, output, peak):
    _, frame, (x, y, a, b) = peak
    # Count decoded frames so timestamps and fractional rates cannot move the crop.
    cx, cy = round((x + a) / 2), round((y + b) / 2)
    w, h = max(320, math.ceil(abs(x - a)) + 128), max(220, math.ceil(abs(y - b)) + 128)
    filters = (
        rf"select=eq(n\,{frame}),format=rgb24,"
        f"crop='min(iw,{w})':'min(ih,{h})':{cx}-ow/2:{cy}-oh/2"
    )
    png = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(video),
            "-an",
            "-vf",
            filters,
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "-",
        ]
    )
    if not png:
        raise ValueError(f"frame {frame} unavailable")
    with output.open("xb") as stream:
        stream.write(png)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path)
    p.add_argument("--tolerance", type=float, default=1, help="allowed gap in output pixels")
    p.add_argument("--video", type=Path)
    p.add_argument("--crop", type=Path, help="new PNG path for the largest gap")
    args = p.parse_args()
    if bool(args.video) != bool(args.crop):
        p.error("supply --video and --crop together")
    if not math.isfinite(args.tolerance) or args.tolerance < 0:
        p.error("invalid tolerance")
    try:
        stats = measure(args.trace, args.tolerance)
        for name, (count, bad, (gap, frame, points)) in stats.items():
            print(f"{name}  {bad}/{count} over tolerance  max {gap:.3f}px  frame {frame}  {points}")
        if args.crop:
            crop(args.video, args.crop, max(v[2] for v in stats.values()))
    except (ValueError, OSError, subprocess.CalledProcessError, csv.Error) as exc:
        p.error(str(exc))
    return int(any(v[1] for v in stats.values()))


if __name__ == "__main__":
    sys.exit(main())
