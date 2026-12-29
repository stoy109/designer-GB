# Synced lyrics

Load from `../guide.md`. Run `../scripts/align_lyrics.py`. Verify title, artist, duration, and recording version before accepting a match. Prefer word/syllable sync over line sync.

Builder agents run this fetch chain themselves through `align_lyrics.py`. Keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.

```bash
python3 "<skill-root>/motion/scripts/align_lyrics.py" --file lyrics.ttml --out lyrics.json
python3 "<skill-root>/motion/scripts/align_lyrics.py" --video-id VIDEO_ID --title "Song" --artist "Artist" --duration 214 --merge-into audio-map.json
```

## Lookup cascade (priority order)

Principle: TTML / richsync first, line-synced LRC next, plain last. A later line-synced or plain hit never replaces an earlier TTML / richsync match. LRCLIB runs only when no TTML / richsync source exists.

1. **User-supplied** word/syllable TTML or Enhanced LRC. Preserve whitespace and syllable joins. Keep `ttm:agent`, `x-bg`, `x-translation`, `x-roman`. Apply `[offset:]` with the LRC sign rule: positive offset shows lyrics earlier (`t' = t - offset_ms/1000`).
2. **Unison** — `https://unison.betterlyrics.org`. Public, no API key, 600 req/min. `GET /lyrics?v=<videoId>` or `/lyrics/search`. TTML. Non-profit / open-source / personal use + attribution.
3. **Spicy Lyrics API** — `https://api.spicylyrics.org/v1/lyrics/<SPOTIFY_TRACK_ID>`. Used only when `SPICY_LYRICS_API_KEY` is set; otherwise skip. TTML / syllable. Optional when the user has `Bearer sl_sk_...` / `sl_pk_...`. Returns Syllable / Line / Static + attribution.
4. **Better Lyrics API** — `https://api.betterlyrics.org/getLyrics?s=&a=&al=&d=`. Syllable-level TTML. Wraps `lrc.red` as primary upstream. Do not pretty-print TTML; inter-span whitespace is the syllable join.
5. **lrc.red** — `https://lrc.red/docs`. Global synced catalog. 12-char ISRC lookup + `/match.json` + `/search.json`. Requires a contact-email client identifier per ToS (`--contact-email`). Credit lrc.red.
6. **AMLL TTML DB** — `https://github.com/amll-dev/amll-ttml-db`, CC0-1.0. Raw `.ttml` / `.eslrc` / `.lrc` by platform folder and track ID (`ncm-lyrics/`, `qq-lyrics/`, `am-lyrics/`, `spotify-lyrics/`).
7. **LRCLIB** — used only if no TTML / richsync source exists. `https://lrclib.net/docs`. Free, no key, CORS. `GET /api/get?artist_name=&track_name=&album_name=&duration=` (±2s) and `/api/search?q=`. Returns `syncedLyrics` LRC + `hasWordSync` / `lyricsfile` YAML. Pass `User-Agent` (~90 req/min).
8. **YouTube video description** — last resort. Plain text from `yt-dlp --print description`. Lines are stored as `sync: plain` with `needs_alignment: true`; timing comes from audio alignment.

## Fallback forced alignment

When no timed lyrics exist and the remaining text is plain (user `--plain`, LRCLIB plain, or a YouTube description):

1. Separate vocals: `demucs --two-stems=vocals`.
2. Align with **`ctc-forced-aligner`** from GitHub (`https://github.com/MahmoudAshraf97/ctc-forced-aligner`). The PyPI package of that name is a different project. Default MMS model is CC-BY-NC 4.0.
3. No text at all: `whisperX` (transcription + alignment) in a separate env. `stable-ts` is archived.

Write normalized `lyrics` + `lyrics_meta` (per-line and per-word). Merge into `audio-map.json` with `--merge-into`. That merge refreshes `untranscribed_vocals` and `event_table`. Then export cues with `../scripts/export_cues.py`. TTML syllable spans time the sung line. They do not replace vocal-stem onset detection: a vocal onset outside every syllable span (±60 ms) is an untranscribed chop and still needs a scene-cut visual hit. Drum-burst release follows audio `release_s`, not the lyric-line end; the sung line may continue over the new scene.

## On-screen treatment

Lyrics in a music video are kinetic and part of the composition. Drive per-word motion from `words[]` timestamps and `drum_onsets`. Vocal chops or samples in fx/instrument stems, and untranscribed vocal-stem onsets missing from the TTML, are not the sung line; they follow **Cuts beat effects** in [video.md](video.md) even when no lyric is on screen. Do not invent words for an unintelligible chop; use an abstract glyph, waveform slice, mouth/face cut, or scramble text. Static centered karaoke-subtitle mode is not the default: parking every lyric line motionless in the top or bottom center and only swapping word color from white to yellow or an accent is not kinetic typography.

Per-word kinetic motion includes masked baseline slide-up reveals, directional word glides, elastic scale or tracking punch on stressed or hook words, stutter or echo hits on repeated syllables or words (for example "I, I, I..."), and rhythmic word-by-word stacking. Split-word hook punches (for example `SUN` then `SHINE`) render every part before the next lyric line. Sample a frame at each punch timestamp.

Keep a layout vocabulary and pick from it per beat: centered hero word, left/right split, diagonal, vertical tategaki, full-bleed single glyph, scattered per-syllable, stacked type, frame-in-frame, oversized edge-cropped display type, and perspective-plane or scene-integrated placement. Left/right splits are allowed. No single layout may cover more than about 25% of the runtime or appear in more than 3 consecutive beats, unless the song's own structure repeats (repeated hook or chorus), in which case reuse is intentional and should echo the earlier occurrence. Each section introduces at least one composition not used in the previous section. Reserve calm minimal centered stillness for quiet verses so choruses feel kinetic by contrast. Textless instrumental passages are not rest: with no lyrics, typography can turn into graphic elements (giant glyphs, repeated title words, abstract shapes), but motion must still respond per beat. Never freeze or hold a still lyric frame while audio keeps going; a drop downbeat lands on motion. Do not fire a shatter, burst, or palette flip on a lyric-line boundary before the detected drop downbeat.

Keep contrast from composition, negative space, or subtle edge separation. Heavy dark oval or elliptical shadow scrims over the focal art are out. Standalone kinetic lyrics floating over a scene have no underline. Reserve an underline for a literal written message, letter, journal, or notebook-paper scene, where a pen stroke or ruled line belongs on that surface, and place it below full descender depth (`g`, `j`, `p`, `q`, `y`). In preview stills, verify missing CJK / Unicode glyphs, zero right-edge text clipping, zero awkward single-word orphan wraps, readable opening titles, and clean mirrored text when using water or floor reflections (characters stay in reading order). Reject adjacent frames where the only lyric change is a word-color swap on a static centered line.
