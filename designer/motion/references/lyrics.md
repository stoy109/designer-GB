# Synced lyrics

Load from `../guide.md`. Run `../scripts/align_lyrics.py`. Verify title, artist, duration, and recording version before accepting a match. Prefer word/syllable sync over line sync.

Builder agents run this fetch chain themselves. Keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.

```bash
python3 "<skill-root>/motion/scripts/align_lyrics.py" --file lyrics.ttml --out lyrics.json
python3 "<skill-root>/motion/scripts/align_lyrics.py" --video-id VIDEO_ID --title "Song" --artist "Artist" --duration 214 --merge-into audio-map.json
```

## Lookup cascade (priority order)

TTML / richsync first, line-synced LRC next, plain last. A later line-synced or plain hit never replaces an earlier TTML / richsync match. LRCLIB runs only when no TTML / richsync source exists.

1. **User-supplied** word/syllable TTML or Enhanced LRC. Preserve whitespace and syllable joins. Keep `ttm:agent`, `x-bg`, `x-translation`, `x-roman`. Apply `[offset:]` with the LRC sign rule: positive offset shows lyrics earlier (`t' = t - offset_ms/1000`).
2. **Unison** — `https://unison.betterlyrics.org`. Public, no API key, 600 req/min. `GET /lyrics?v=<videoId>` or `/lyrics/search`. TTML. Non-profit / open-source / personal use + attribution.
3. **Spicy Lyrics API** — `https://api.spicylyrics.org/v1/lyrics/<SPOTIFY_TRACK_ID>`. Used only when `SPICY_LYRICS_API_KEY` is set. TTML / syllable.
4. **Better Lyrics API** — `https://api.betterlyrics.org/getLyrics?s=&a=&al=&d=`. Syllable-level TTML. Do not pretty-print TTML.
5. **lrc.red** — `https://lrc.red/docs`. ISRC lookup + `/match.json` + `/search.json`. Requires `--contact-email`. Credit lrc.red.
6. **AMLL TTML DB** — `https://github.com/amll-dev/amll-ttml-db`, CC0-1.0.
7. **LRCLIB** — only if no TTML / richsync source exists. `https://lrclib.net/docs`. `GET /api/get` (±2 s) and `/api/search`. Pass `User-Agent`.
8. **YouTube video description** — last resort. Plain text from `yt-dlp --print description`. `sync: plain`, `needs_alignment: true`.

## Fallback forced alignment

When remaining text is plain:

1. Separate vocals: `demucs --two-stems=vocals`.
2. Align with **`ctc-forced-aligner`** from GitHub (`https://github.com/MahmoudAshraf97/ctc-forced-aligner`). The PyPI package of that name is a different project. Default MMS model is CC-BY-NC 4.0.
3. No text at all: `whisperX` in a separate env. `stable-ts` is archived.

Write normalized `lyrics` + `lyrics_meta`. Merge with `--merge-into`. That merge refreshes gated `untranscribed_vocals` and `events[]`. Then `../scripts/export_cues.py`. TTML syllable spans time the sung line. A vocal onset outside every syllable span (±60 ms) that also passes the 10% level gate is an untranscribed chop.

## On-screen treatment

Lyrics are kinetic and part of the composition. Drive per-word motion from `words[]`. Vocal chops follow the T4 row in [audio.md](audio.md). Do not invent words for an unintelligible chop. Static centered karaoke-subtitle mode is not the default.

Per-word motion: masked baseline slide-up, directional glides, scale or tracking punch on stressed words, stutter/echo on repeated syllables, rhythmic stacking. Split-word hook punches render every part before the next line.

Layout vocabulary: centered hero word, left/right split, diagonal, vertical tategaki, full-bleed single glyph, scattered per-syllable, stacked type, frame-in-frame, oversized edge-cropped display type, perspective-plane or scene-integrated placement. No single layout over ~25% of runtime or more than 3 consecutive beats, unless a repeated hook or chorus echoes an earlier occurrence. Each section introduces at least one composition unused in the previous section. Rotate layout on section changes, phrase changes, and T3/T4 hits, not on every groove or chart note. Reserve calm centered stillness for quiet verses. Textless passages still keep T1/T2 motion; they do not need a cut per beat.

Keep contrast from composition, negative space, or subtle edge separation. No heavy dark oval scrims. No underline unless the scene is a written page, and then below full descender depth. If an event is tied to a lyric syllable, that word must be readable at the event frame. Preview: missing CJK glyphs, right-edge clipping, orphan wraps, readable titles, mirrored text in reading order. Reject adjacent frames whose only lyric change is a word-color swap on a static centered line.

Give words a physical reason to move: attach them to a prop, pull them, or push them with the subject. Project attached text through the same camera as the prop; on release, sample its last position and detach it into readable placement. Small T1/T2 hits may use a secondary response; T3/T4 still require a real foreground change. Keep translations stable in screen space, outside camera zoom and roll. Stretches of held vowels can extend travel; split fragments must reassemble readably. For a written letter only, put paper, rules, writing, and underline under one transform.
In multi-part objects, derive attached children from the drawn parent geometry. If joints drift, trace both points independently in output pixels and run [../scripts/check_anchors.py](../scripts/check_anchors.py). Changing worlds or releasing a fill mid-line must carry the still-sung lyric legibly into the new composition.

## On-screen text

On-screen text may only be the original lyric, its approved translation or romanization line, and an end/credit card if requested. Invented labels, years, BPM readouts, section names, and giant faint ghost copies of lyric characters are forbidden. The renderer writes `text-manifest.json`: every drawn string with frame range, bbox, opacity, and size, plus a subject bbox log. `qa_sync.py` fails any string outside lyrics / translation / the allowed list, and any lyric glyph drawn below 35% opacity or larger than the main lyric as background decoration unless explicitly allowed. If tesseract with `jpn+eng` is available, QA OCR-samples frames for text missing from the manifest.
