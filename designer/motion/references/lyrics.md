# Synced lyrics

Load from `../guide.md`. Run `../scripts/align_lyrics.py`. Verify title, artist, duration, and recording version before accepting a match. Prefer word/syllable sync over line sync.

```bash
python3 "<skill-root>/motion/scripts/align_lyrics.py" --file lyrics.ttml --out lyrics.json
python3 "<skill-root>/motion/scripts/align_lyrics.py" --title "Song" --artist "Artist" --duration 214 --merge-into audio-map.json
```

## Lookup cascade (priority order)

1. **User-supplied** word/syllable TTML or Enhanced LRC. Preserve whitespace and syllable joins. Keep `ttm:agent`, `x-bg`, `x-translation`, `x-roman`. Apply `[offset:]` with the LRC sign rule: positive offset shows lyrics earlier (`t' = t - offset_ms/1000`).
2. **Unison (Better Lyrics)** — `https://unison.betterlyrics.org`. Public, no API key, 600 req/min. `GET /lyrics?v=<videoId>` or `/lyrics/search?song=&artist=`. Non-profit / open-source / personal use + attribution.
3. **Better Lyrics API** — `https://api.betterlyrics.org/getLyrics?s=&a=&al=&d=`. Syllable-level TTML. Wraps `lrc.red` as primary upstream. Do not pretty-print TTML; inter-span whitespace is the syllable join.
4. **lrc.red** — `https://lrc.red/docs`. Global synced catalog. 12-char ISRC lookup + `/match.json` + `/search.json`. Requires a contact-email client identifier per ToS (`--contact-email`). Credit lrc.red.
5. **AMLL TTML DB** — `https://github.com/amll-dev/amll-ttml-db`, CC0-1.0. Raw `.ttml` / `.eslrc` / `.lrc` by platform folder and track ID (`ncm-lyrics/`, `qq-lyrics/`, `am-lyrics/`, `spotify-lyrics/`).
6. **LRCLIB** — `https://lrclib.net/docs`. Free, no key, CORS. `GET /api/get?artist_name=&track_name=&album_name=&duration=` (±2s) and `/api/search?q=`. Returns `syncedLyrics` LRC + `hasWordSync` / `lyricsfile` YAML. Pass `User-Agent` (~90 req/min).
7. **Spicy Lyrics API** — `https://api.spicylyrics.org/v1/lyrics/<SPOTIFY_TRACK_ID>`. Optional when the user has `Bearer sl_sk_...` / `sl_pk_...` in `SPICY_LYRICS_API_KEY`. Returns Syllable / Line / Static + attribution.

## Fallback forced alignment

When no timed lyrics exist and the user supplied audio + plain lyrics:

1. Separate vocals: `demucs --two-stems=vocals`.
2. Align with **`ctc-forced-aligner`** from GitHub (`https://github.com/MahmoudAshraf97/ctc-forced-aligner`). The PyPI package of that name is a different project. Default MMS model is CC-BY-NC 4.0.
3. No text at all: `whisperX` (transcription + alignment) in a separate env. `stable-ts` is archived.

Write normalized `lyrics` + `lyrics_meta` (per-line and per-word). Merge into `audio-map.json` with `--merge-into`. Then export cues with `../scripts/export_cues.py`.

## On-screen treatment

Lyrics in a music video are kinetic and part of the composition. Vary treatment by chapter: masked reveals, perspective-plane placement, dramatic word-level emphasis. Integrate the type into the scene. Keep contrast from composition, negative space, or subtle edge separation. Heavy dark oval or elliptical shadow scrims over the focal art are out. Standalone kinetic lyrics floating over a scene have no underline. Reserve an underline for a literal written message, letter, journal, or notebook-paper scene, where a pen stroke or ruled line belongs on that surface, and place it below full descender depth (`g`, `j`, `p`, `q`, `y`). In preview stills, verify missing CJK / Unicode glyphs, zero right-edge text clipping, zero awkward single-word orphan wraps, readable opening titles, and clean mirrored text when using water or floor reflections (characters stay in reading order).
