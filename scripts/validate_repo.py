#!/usr/bin/env python3
"""Repository quality checks for designer-GB."""

from __future__ import annotations

import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "designer" / "SKILL.md"
FORBIDDEN_NAME = "".join(("her", "aldo"))
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SKIP_DIRS = {".git", ".hg", ".svn", "__pycache__", "node_modules"}


class CheckError(Exception):
    pass


def fail(msg: str) -> None:
    raise CheckError(msg)


def iter_files(suffixes: tuple[str, ...] | None = None) -> Iterable[Path]:
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            if suffixes and path.suffix.lower() not in suffixes:
                continue
            yield path


def check_personal_names() -> None:
    hits: list[str] = []
    for path in iter_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if FORBIDDEN_NAME in text.lower():
            hits.append(str(path.relative_to(ROOT)))
    grep = subprocess.run(
        ["git", "grep", "-i", "-n", FORBIDDEN_NAME],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if grep.returncode == 0 and grep.stdout.strip():
        hits.append("git grep matched tracked files")
    if hits:
        fail("personal name found in: " + ", ".join(hits[:12]))


def check_sole_skill() -> None:
    found = sorted(p.relative_to(ROOT).as_posix() for p in ROOT.rglob("SKILL.md") if ".git" not in p.parts)
    if found != ["designer/SKILL.md"]:
        fail(f"expected only designer/SKILL.md, found: {found}")


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        fail("SKILL.md is missing YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        fail("SKILL.md frontmatter is not closed")
    block = text[4:end]
    data: dict[str, str] = {}
    key = ""
    folded: list[str] = []
    mode = ""
    for raw in block.splitlines():
        if mode == "fold":
            if raw.startswith("  ") or raw.startswith("\t"):
                folded.append(raw.strip())
                continue
            data[key] = " ".join(folded).strip()
            mode = ""
            folded = []
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if ":" not in raw:
            fail(f"invalid frontmatter line: {raw}")
        key, value = raw.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value in {">", ">-", "|", "|-"}:
            mode = "fold"
            folded = []
            continue
        data[key] = value.strip("\"'")
    if mode == "fold":
        data[key] = " ".join(folded).strip()
    return data


def check_skill_frontmatter() -> None:
    data = parse_frontmatter(SKILL.read_text(encoding="utf-8"))
    name = data.get("name") or ""
    description = data.get("description") or ""
    if not NAME_RE.fullmatch(name) or not (1 <= len(name) <= 64):
        fail(f"invalid skill name: {name!r}")
    if name != SKILL.parent.name:
        fail(f"skill name {name!r} must match parent directory {SKILL.parent.name!r}")
    if not (1 <= len(description) <= 1024):
        fail("skill description must be 1-1024 characters")


def markdown_targets(text: str) -> list[str]:
    hrefs: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in LINK_RE.finditer(line):
            hrefs.append(match.group(1).strip())
    return hrefs


def check_markdown_links() -> None:
    broken: list[str] = []
    for path in iter_files((".md",)):
        text = path.read_text(encoding="utf-8")
        for href in markdown_targets(text):
            target = href.split()[0].strip("<>")
            parsed = urlparse(target)
            if parsed.scheme in {"http", "https", "mailto"} or target.startswith("#"):
                continue
            rel = unquote(parsed.path)
            if not rel:
                continue
            dest = (path.parent / rel).resolve()
            try:
                dest.relative_to(ROOT.resolve())
            except ValueError:
                broken.append(f"{path.relative_to(ROOT)} -> {target} (escapes repo)")
                continue
            if not dest.exists():
                broken.append(f"{path.relative_to(ROOT)} -> {target}")
    if broken:
        fail("broken relative Markdown links:\n  " + "\n  ".join(broken[:20]))


def run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd or ROOT, capture_output=True, text=True)


def check_shell_scripts() -> None:
    scripts = list(iter_files((".sh",)))
    if not scripts:
        fail("no .sh scripts found")
    for path in scripts:
        proc = run(["bash", "-n", str(path)])
        if proc.returncode != 0:
            fail(f"bash -n failed for {path.relative_to(ROOT)}: {proc.stderr.strip()}")


def check_python_scripts() -> None:
    scripts = [p for p in iter_files((".py",))]
    if not scripts:
        fail("no .py scripts found")
    for path in scripts:
        try:
            py_compile.compile(str(path), doraise=True)
        except py_compile.PyCompileError as e:
            fail(f"py_compile failed for {path.relative_to(ROOT)}: {e}")
        proc = run([sys.executable, str(path), "--help"])
        if proc.returncode != 0:
            fail(f"--help failed for {path.relative_to(ROOT)}: {proc.stderr.strip() or proc.stdout.strip()}")


def check_align_lyrics() -> None:
    script = ROOT / "designer" / "motion" / "scripts" / "align_lyrics.py"
    fixtures = {
        "sample.ttml": ROOT / "scripts" / "fixtures" / "sample.ttml",
        "sample.elrc": ROOT / "scripts" / "fixtures" / "sample.elrc",
    }
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for name, fixture in fixtures.items():
            out = tmp_path / f"{name}.json"
            proc = run(
                [
                    sys.executable,
                    str(script),
                    "--file",
                    str(fixture),
                    "--skip-lookup",
                    "--out",
                    str(out),
                ]
            )
            if proc.returncode != 0:
                fail(f"align_lyrics.py failed on {name}: {proc.stderr.strip() or proc.stdout.strip()}")
            data = json.loads(out.read_text(encoding="utf-8"))
            lines = data.get("lyrics") or []
            if len(lines) < 2:
                fail(f"align_lyrics.py parsed too few lines from {name}")
            if (data.get("lyrics_meta") or {}).get("sync") != "word":
                fail(f"align_lyrics.py did not produce word sync for {name}")


def check_export_cues() -> None:
    script = ROOT / "designer" / "motion" / "scripts" / "export_cues.py"
    fixture = ROOT / "scripts" / "fixtures" / "audio-map.json"
    with tempfile.TemporaryDirectory() as tmp:
        proc = run(
            [
                sys.executable,
                str(script),
                str(fixture),
                "--format",
                "all",
                "--out",
                tmp,
            ]
        )
        if proc.returncode != 0:
            fail(f"export_cues.py failed: {proc.stderr.strip() or proc.stdout.strip()}")
        expected = [
            "cues.csv",
            "remotion.json",
            "lottie-markers.json",
            "kdenlive-guides.json",
            "css-vars.css",
            "lyrics.srt",
        ]
        missing = [name for name in expected if not (Path(tmp) / name).is_file()]
        if missing:
            fail("export_cues.py missing outputs: " + ", ".join(missing))


def check_analyze_audio_stems() -> None:
    script = ROOT / "scripts" / "test_analyze_audio_stems.py"
    proc = run([sys.executable, str(script)])
    if proc.returncode != 0:
        fail(f"analyze_audio stems tests failed: {proc.stderr.strip() or proc.stdout.strip()}")


def check_kinetic_sync() -> None:
    script = ROOT / "scripts" / "test_kinetic_sync.py"
    proc = run([sys.executable, str(script)])
    if proc.returncode != 0:
        fail(f"kinetic sync tests failed: {proc.stderr.strip() or proc.stdout.strip()}")


def check_osu_charts() -> None:
    script = ROOT / "scripts" / "test_osu_charts.py"
    proc = run([sys.executable, str(script)])
    if proc.returncode != 0:
        fail(f"osu chart tests failed: {proc.stderr.strip() or proc.stdout.strip()}")


def check_editor() -> None:
    script = ROOT / "designer" / "motion" / "editor" / "test" / "test_editor.py"
    proc = run([sys.executable, str(script)])
    if proc.returncode != 0 or "editor tests: ok" not in proc.stdout:
        fail(f"editor tests failed: {proc.stderr.strip() or proc.stdout.strip()}")


def check_qa_sync_self_test() -> None:
    script = ROOT / "designer" / "motion" / "scripts" / "qa_sync.py"
    proc = run([sys.executable, str(script), "--self-test"])
    if proc.returncode != 0 or "self-test: ok" not in proc.stdout:
        fail(f"qa_sync.py --self-test failed: {proc.stderr.strip() or proc.stdout.strip()}")


def check_align_lyrics_cascade() -> None:
    script = ROOT / "scripts" / "test_align_lyrics.py"
    proc = run([sys.executable, str(script)])
    if proc.returncode != 0:
        fail(f"align_lyrics cascade tests failed: {proc.stderr.strip() or proc.stdout.strip()}")


def check_blender_self_test() -> None:
    script = ROOT / "designer" / "3d" / "scripts" / "blender_check.py"
    proc = run([sys.executable, str(script), "--self-test"])
    if proc.returncode != 0 or "self-test: ok" not in proc.stdout:
        fail(f"blender_check.py --self-test failed: {proc.stderr.strip() or proc.stdout.strip()}")


def parse_args() -> None:
    parser = __import__("argparse").ArgumentParser(description="Run designer-GB repository quality checks.")
    parser.parse_args()


def main() -> int:
    parse_args()
    checks = [
        ("personal names", check_personal_names),
        ("sole SKILL.md", check_sole_skill),
        ("SKILL.md frontmatter", check_skill_frontmatter),
        ("relative Markdown links", check_markdown_links),
        ("shell scripts", check_shell_scripts),
        ("python scripts", check_python_scripts),
        ("align_lyrics fixtures", check_align_lyrics),
        ("align_lyrics cascade", check_align_lyrics_cascade),
        ("export_cues smoke", check_export_cues),
        ("analyze_audio stems", check_analyze_audio_stems),
        ("kinetic sync", check_kinetic_sync),
        ("osu charts", check_osu_charts),
        ("qa_sync self-test", check_qa_sync_self_test),
        ("chart editor", check_editor),
        ("blender_check self-test", check_blender_self_test),
    ]
    failed = 0
    for label, fn in checks:
        try:
            fn()
        except CheckError as e:
            failed += 1
            print(f"FAIL {label}: {e}", file=sys.stderr)
        else:
            print(f"ok   {label}")
    if failed:
        print(f"{failed} check(s) failed", file=sys.stderr)
        return 1
    print("validate_repo: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
