# Video / mograph

Load from `../guide.md`. Storyboard before rendering. Lock cuts to `audio-map.json` `events[]` and `lyrics.json` via `../scripts/export_cues.py`. Do not invent timings. Shared freeze, drop, fill, and QA rules live in `../guide.md` and [audio.md](audio.md). If the video uses Blender cameras or 3D objects, also load [../../3d/guide.md](../../3d/guide.md). For a lyric video, write the beat sheet below before the storyboard.

## Timeline conversion

```
timeline = offset + (source_time - trim_start) / playback_rate
frame    = floor(timeline * fps + 0.5)
```

Convert each absolute boundary independently. Never accumulate rounded durations. Support fractional fps such as `30000/1001`.

## Pacing by section

| Section | Motion |
| --- | --- |
| Intro / calm verse | Hold 2–4 bars. Slow drift. Reveal whole lyric lines. Keep some motion while audio plays. |
| Build-up / pre-chorus | Escalate cut rate, camera speed, density, scale, contrast. |
| Drop / peak / chorus | Hard cut on the drop downbeat, onto motion. Kick impacts. Change about once per beat. |
| Bridge / breakdown | Reset composition. Reduce density. Keep motion if any stem plays. |
| Outro | Lengthen holds. Settle to a readable final frame. |

Calm passages may cut on downbeats. Energetic passages may cut on 8ths or 16ths. Not cutting is valid through a rest. High-energy sections (top 25% of `energy_curve.combined`) need a visual change about once per beat, and no composition hold longer than about 4 s. Even a calm verse needs a new visual beat every ~8–10 s or 2 lyric lines.

Photosensitivity: never flash on every beat. Full-screen flashes stay under 3 per second.

## Music-video choreography

1. **Story arc and visual worlds.** One cohesive story. Each chapter gets its own world. Do not recycle the same central motif across separate drops.
2. **One dominant focal point in drops.** Particles support the hero; they do not become clutter.
3. **Transitions.** A 0.5–1.5 s bridge may lead into a drop; the drop downbeat itself is a hard cut onto motion. Between non-drop chapters, use crossfade, fade-to-black, or a camera/light/match-cut. No mechanical flat 2D wipes.
4. **Continuous vs event-driven.** RMS curves drive ambience. Discrete `events[]` drive cuts and impacts. Spawn a short object on T2+ hits. Impulse motion in chaotic passages; avoid floaty `sin(t)` there. Synth streaks follow `other_onsets` + `other_centroid` + `other_pitch`.
5. **Pitch and register.** Drive height and weight from pitch contours and `register_shifts`.
6. **Dropouts.** `micro_dropouts` or a stem going silent: strip or spotlight, then slam back. Keep motion if any stem plays.
7. **Depth and loops.** Lightweight procedural camera. Volumetric backdrop at 1/4 resolution. Scrolling noise must be tileable. Repeating corridors share one lattice pitch `P`. Nearest props fade through a near-clip band instead of popping. Lyrics follow [lyrics.md](lyrics.md).
8. **Preview.** Stills for every chapter plus motion-pair frames. Check crowding, palette, text overlap, missing CJK glyphs, safe margins, right-edge clipping, orphan wraps, karaoke-subtitle defaults, loop seams, and near-clip pops. Lyric videos: assigned keywords on screen, hold limits, camera-move share ≤ ~30% runtime, chorus restage, recurring subject, split-word punches fully on screen. Sample T4/T3 `events[]` within ±1 frame. Then run `../scripts/qa_sync.py`. After encode, `ffprobe` the MP4.

## Lyric-driven staging

Chapter mood is the backdrop, not the storyboard.

1. **Beat sheet.** For each lyric line, assign a visual beat for concrete nouns, verbs, and emotions. Then apply every `events[]` row. TTML times the sung line; it is not the full vocal map.
2. **Cuts beat effects.** Chop, stutter, fill, or untranscribed-vocal hits change composition. Sliding panels or recoloring inside one held frame fails. On T3/T4 hits the main text block and/or main subject must move, scale, or rotate, or the camera framing must change. Background-only pattern or color swaps fail. Glitch/RGB-split may accent a cut and must not hide lyrics for more than ~2–3 frames. Holding one scene and overlaying effects fails. Write `text-manifest.json` with every drawn string and the subject bbox.
3. **Hold limit.** No scene or camera hold longer than ~8–10 s or 2 lyric lines. High energy: ~4 s. Topic change means picture change.
4. **Subject.** A recurring procedural subject performs lyric actions. Empty fly-throughs are not enough.
5. **Camera grammar.** close-up, orbit, crane/tilt, whip or match cut, static hold, push. No single move over ~30% of runtime.
6. **Layout budget.** Vocabulary and 25% cap in [lyrics.md](lyrics.md). Each section introduces at least one unused composition.
7. **Repeated chorus.** Reuse motifs, vary staging.

Unintelligible chops get an abstract glyph, waveform slice, mouth/face cut, or scramble text. No invented words.

## HyperFrames

```html
<div id="stage" data-composition-id="lyric" data-start="0" data-width="1920" data-height="1080">
  <audio data-start="0" data-duration="45" data-track-index="0" src="track.wav"></audio>
  <h1 id="line" class="clip" data-start="4.2" data-duration="3.1" data-track-index="1">first lyric line</h1>
</div>
```

- `data-start`, `data-duration`, `data-media-start`, `data-track-index`. Stack with CSS `z-index`.
- Snap cuts within 70–100 ms of the cue. Drop impacts snap to the drop downbeat within ±1 frame.
- Re-read saved HTML before editing.

```bash
npx hyperframes preview
npx hyperframes render -o lyric-cut.mp4
```

## Jitter / Lottie

Export `cues.csv`. Lottie: `fr`, `ip`, `op` (`op` exclusive), `markers`. Deliver a file the user can reopen. If the connector is missing, deliver HTML/CSS or Lottie JSON and name the skipped GUI step.

## Kdenlive

Inspect the connected MCP server. Clip markers for beats. Timeline guides for sections. Export sections and downbeats by default. Preserve the user's markers.

## Remotion

Use frame markers from `export_cues.py --format remotion --fps <n>`. Check sync at the first line, a mid chorus, and the last line.
