#!/usr/bin/env bash
# Usage: render_check.sh <file.html|url> [outdir] [--cards] [--click SEL] ...
# Tries: python playwright -> npx playwright -> chrome/chromium headless screenshot.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
target="${1:?usage: render_check.sh <file.html|url> [outdir]}"; shift
outdir="shots"; if [ $# -gt 0 ] && [[ "$1" != --* ]]; then outdir="$1"; shift; fi
mkdir -p "$outdir"
if python3 -c 'import playwright' 2>/dev/null; then
  exec python3 "$here/render_check.py" "$target" "$outdir" "$@"
fi
url="$target"; [[ "$url" == *://* ]] || url="file://$(realpath "$target")"
chrome=""
for c in google-chrome google-chrome-stable chromium chromium-browser; do
  command -v "$c" >/dev/null 2>&1 && { chrome="$c"; break; }
done
if [ -z "$chrome" ]; then
  for c in "$HOME"/.cache/ms-playwright/chromium-*/chrome-linux*/chrome; do [ -x "$c" ] && chrome="$c"; done
fi
if [ -z "$chrome" ] && command -v npx >/dev/null 2>&1; then
  echo "no python playwright; trying npx playwright screenshot"
  for s in 1440,900 390,844 320,640; do
    npx --yes playwright screenshot --viewport-size="$s" "$url" "$outdir/${s%,*}.png" && continue
  done
  [ -f "$outdir/1440.png" ] && exit 0
fi
[ -z "$chrome" ] && { echo "NO RENDERER: install playwright (pip install playwright && playwright install chromium) or chromium"; exit 2; }
profile="$(mktemp -d "${TMPDIR:-/tmp}/render-check-chrome.XXXXXX")"
trap 'rm -rf "$profile"' EXIT
for s in 1440,900 390,844 320,640; do
  timeout 25 "$chrome" --headless=new --disable-gpu --hide-scrollbars --no-first-run \
    --user-data-dir="$profile" --virtual-time-budget=3000 \
    --window-size="$s" --screenshot="$outdir/${s%,*}.png" "$url" >/dev/null 2>&1 || true
done
echo "chrome fallback: first viewport only, no card stepping, no overflow probe. PNGs in $outdir"
ls "$outdir"
