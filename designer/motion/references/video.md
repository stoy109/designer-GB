# Video / mograph

Load from `../guide.md`. Storyboard before rendering. Lock cuts and accents to `audio-map.json` and `lyrics.json` via `../scripts/export_cues.py`. Do not invent timings. If the video uses Blender cameras or 3D objects, also load [../../3d/guide.md](../../3d/guide.md). For a music video or beat-synced visualizer, follow **Music-video choreography** below after the musical event map and event table in [audio.md](audio.md). For a lyric video, write the beat sheet in **Lyric-driven staging** before that storyboard.

## Timeline conversion

```
timeline = offset + (source_time - trim_start) / playback_rate
frame    = floor(timeline * fps + 0.5)
```

Convert each absolute boundary independently. Never accumulate rounded durations. Support fractional fps such as `30000/1001`.

## Pacing by section

| Section | Motion |
| --- | --- |
| Intro / calm verse | Hold 2–4 bars. Slow drift. Reveal whole lyric lines. |
| Buildup / pre-chorus | Shorten holds (2 bars → 1 bar → 2 beats). Build tension. |
| Drop / chorus | Main cuts on downbeats. Accent selected beats. Higher contrast. Short word pops. |
| Bridge / breakdown | Reset composition. Reduce density and motion. |
| Outro | Lengthen holds. Settle to a readable final frame. |

Photosensitivity: never flash on every beat. Full-screen flashes stay under 3 per second.

Section pacing still respects the hold limit in **Lyric-driven staging**: even a calm verse needs a new visual beat at least every ~8–10s or 2 lyric lines.

## Music-video choreography

1. **Story arc and visual worlds.** One cohesive story across the track. Each chapter gets its own visual world and grounded spatial identity / architecture. Do not recycle the same central motif across separate drops. Morph or twist bridges stay on the transition seam; do not cheese them by recycling one morphable primitive (a floating shard or blade array in an empty void) across every chapter.
2. **One dominant focal point in drops.** High-energy drops and climaxes keep one clear hero: a central beam, monolith, or horizon axis. Dense particle or shard layers support that hero; they do not become unstructured clutter.
3. **Twist transitions.** When the music shifts mood or genre (orchestral into synth, quiet buildup into the main drop), use a 0.5–1.5 s choreographed bridge. Outgoing-world elements transform, fracture, freeze, or get hijacked by the incoming world. Do not hard-cut to an unrelated scene function. Between chapters, use a clean crossfade or fade-to-black, or a fluid camera-motivated, light-driven, or match-cut transition with smooth non-linear easing. Mechanical flat 2D wipes (sliding bars, diagonal stripe wipes, solid-color curtain wipes) are out.
4. **Continuous vs event-driven motion.** Continuous RMS modulation is for subtle ambience, fog, lighting, and camera breathing. Discrete hits use `age = t - t_onset` from every stem's onsets (`drum_onsets`, `other_onsets`, `vocal_onsets`, and `stem_onsets` for fx / hits / synth / inst):
   - Spawn a discrete object on each sharp hit (shard, slash, beam, glyph) with a fast attack and short decay.
   - Intense or chaotic passages use impulse motion: stepped rotation jumps, recoil, velocity bursts. Avoid continuous floaty `sin(t)` oscillation there.
   - Fire directional synth streaks or ribbons from `other_onsets` + `other_centroid` + `other_pitch`. Speed, height, or angle tracks the synth melody or arpeggio (left-to-right, diagonal, and similar sweeps).
5. **Pitch and register.** Drive vertical position, streak altitude, camera pitch, and visual weight from `other_pitch` / `vocal_pitch` / `bass_pitch` and `register_shifts`. Rising high-pitch leads and sudden low-register bass-synth plunges are different pictures. Do not treat every loud section as identical.
6. **Micro-dropouts.** When `micro_dropouts` lists a 0.5–3.5 s pocket mid-drop, break the continuous groove: freeze, strip, desaturate, or spotlight the solo instrument, then slam back in when percussion returns. A stem going silent, including drums dropping while only fx plays, is a dropout even when `micro_dropouts` missed it.
7. **Depth, atmosphere, lyrics.** Prefer a lightweight procedural 3D camera: yaw / pitch / roll, near-plane clipping, painter's depth sort, distance fog. Render volumetric backdrop and light shafts at 1/4 resolution, then upsample. Any scrolling or animated noise backdrop must be seamlessly periodic / tileable. Never `np.roll` a non-periodic noise array; that leaves a visible seam. Repeating corridors, tunnels, tracks, and scrolling environments share one lattice pitch `P`. Either keep camera Z fixed (aside from local impulse recoil) and wrap instances as `z = z0 + i * P - (t * speed) % P`, or advance `cam_z = t * speed` and place instances at `floor(cam_z / P) * P + i * P`. A second, different modulo (camera `% 4.0` while arches repeat every `2.5`) teleports the loop and pops the near plane. Even with one pitch `P`, dropping the nearest repeating props (posts, string lights, arches, poles) at a hard near-clip threshold (for example `z < 1.2`) while they are still inside the horizontal or vertical viewport causes a visible 1-frame pop every loop period. The nearest instance either passes fully outside the viewport before culling, or fades alpha smoothly to 0 over a near-clip fade band (for example `z` from `3.0` down to `near_clip`) before removal. The farthest instance fades in through depth fog. Lyrics follow the kinetic choreography in [lyrics.md](lyrics.md): per-word motion from `words[]` and `drum_onsets`, the layout vocabulary and budget there, and no static centered karaoke-subtitle default.
8. **Preview before full encode.** Render stills for every chapter plus adjacent motion-pair frames. Inspect crowding, palette drift, text overlap, missing CJK / Unicode glyphs, safe margins, right-edge text clipping, single-word orphan wraps, floating lyric underlines (none unless the scene is paper), readable opening titles, clean mirrored text if using water or floor reflections, flat 2D wipes, static centered karaoke-subtitle lyrics where only word color changes across adjacent frames, and seamless loop continuity (no periodic jump or teleport in repeating corridors or scrolling layers, and no 1-frame pop of nearest repeating props still inside the viewport at a hard near-clip). For lyric videos, also confirm every lyric keyword assigned a visual beat is on screen, no scene or camera hold exceeds ~8–10s or 2 lyric lines, no camera move exceeds ~30% of runtime, chorus repeats restage rather than replay, a recurring subject performs lyric actions, and split-word hook punches (for example `SUN` + `SHINE`) render every part before the next line. Verify punches by frame-sampling at each punch timestamp. Also confirm every high-density event in the event table (>= 8 onsets in 2s, or a stem RMS spike while others drop) has a matching visual change; sample frames at those timestamps. Count layout distribution across sampled frames: no layout over ~25% of runtime or more than 3 consecutive beats unless a repeated hook or chorus echoes an earlier occurrence. Each section introduces at least one composition unused in the previous section. In cut-voice, stutter, or burst passages, sample frames at each chop timestamp and confirm >= 1 hard cut per chop; glitch, slice, or RGB-split may accent the cut, and lyrics stay readable after about 2–3 frames. Fix those before the full render. After encode, extract frames and run `ffprobe` on the finished MP4.

## Lyric-driven staging

Apply with Music-video choreography. Chapter mood and time-of-day are the backdrop layer, never the whole storyboard. Empty camera fly-throughs of mood environments are not a storyboard.

1. **Beat sheet.** Before rendering, for each lyric line or couplet, pull the concrete nouns, verbs, and emotions and assign a visual beat that shows or reacts to them: a literal object, a metaphor, or an environment change. A line that names a light, a phone picture, a selfie, a radio, clocking in, or saving money needs that beat on screen. Do not leave those words as lyrics over an unchanged backdrop. Also add every event-table row. Classify each as `vocal-line`, `vocal-chop/sample`, `instrument-trill`, `hit`, or `dropout`. Synth trills/arps, risers, hits, sampled or chopped vocals in fx/instrument stems, stutters, and dropouts each get a visual response even when no lyric is sung. The storyboard cites the event table.
2. **Cuts beat effects.** In chopped/cut-voice, stutter, or burst passages, each chop or beat hit lands as a hard cut to a new composition (new framing, scale, position, or scene). Glitch, slice, or RGB-split overlays may accent a cut; they never replace cutting, and they never make lyrics unreadable for more than about 2–3 frames. Holding one scene and laying those overlays over it fails this.
3. **Hold limit.** Do not hold one scene or camera move longer than about 8–10s or 2 lyric lines without a new beat: a cut, a camera change, a new prop entering, or a lighting/state change. When the lyric topic changes, the visual changes.
4. **Subject.** Give the video a recurring subject: a simple procedural low-poly or silhouette character, or a hero object, that performs actions from the lyrics. Build it procedurally; no hand-drawn art is required. Empty fly-throughs are not enough.
5. **Camera grammar.** Pick the camera per beat from this vocabulary: close-up insert, orbit, crane/tilt reveal, whip or match cut, static hold, push. No single move may take more than about 30% of runtime. Constant drive-forward across most chapters fails this.
6. **Layout budget.** Assign each beat a layout from the vocabulary in [lyrics.md](lyrics.md). Follow the runtime budget and the expressiveness check there.
7. **Repeated chorus.** Each chorus repeat reuses its motifs and varies the staging: new angle, time-of-day, or escalation. Layout reuse on a repeated hook or chorus is intentional and should echo the earlier occurrence. Do not replay the same loop.

## HyperFrames

```html
<div id="stage" data-composition-id="lyric" data-start="0" data-width="1920" data-height="1080">
  <audio data-start="0" data-duration="45" data-track-index="0" src="track.wav"></audio>
  <h1 id="line" class="clip" data-start="4.2" data-duration="3.1" data-track-index="1">first lyric line</h1>
</div>
```

- `data-start`, `data-duration`, `data-media-start`, `data-track-index` (Studio lane only). Stack with CSS `z-index`.
- Snap cuts within 70–100ms tolerance of the cue.
- Re-read saved HTML before editing so GUI timing survives.

```bash
npx hyperframes preview
npx hyperframes render -o lyric-cut.mp4
```

## Jitter / Lottie

Export `cues.csv` (cue ID, label, seconds, 30fps frame, 60fps frame). Lottie: `fr`, `ip`, `op` (`op` exclusive), `markers: [{"tm": frame, "cm": label, "dr": 0}]`.

Short mograph: lock boards, animate in Jitter MCP (`https://mcp.jitter.video`) or Lottie Creator MCP (`https://creator.mcp.lottiefiles.com/mcp`). Deliver a file the user can reopen. If the connector is missing, deliver HTML/CSS or Lottie JSON and name the skipped GUI step.

## Kdenlive

Inspect the connected MCP server: `D-Ogi/mcp-kdenlive` vs `mhbxyz/kdenlive-mcp`. Clip markers for beats. Timeline guides for sections. Export sections and downbeats by default, not every onset. Preserve the user's markers. Deduplicate same-frame markers.

Save and close the project before AI writes. Re-open, watch the cut, then render.

## Remotion

Use frame markers from `export_cues.py --format remotion --fps <n>`.

Check sync at the first line, a mid chorus, and the last line.
