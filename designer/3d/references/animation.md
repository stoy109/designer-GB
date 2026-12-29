# 3D animation

Load from [../guide.md](../guide.md) when cameras, objects, or shaders move. Load [../../motion/guide.md](../../motion/guide.md) once for the frequency gate, easing, and reduced motion. Do not invent a second audio format.

A 3D scene with no authored motion does not load the motion module beyond [../../references/anti-slop-motion.md](../../references/anti-slop-motion.md).

## Ownership

- [look.md](look.md) owns lens, framing, and composition.
- This file owns camera rigs, paths, and how cues drive 3D parameters.
- `motion/` owns when and why something moves.

## Rigs

Reuse existing rigged assets. For props, use empty pivots and simple constraints. Bake constraints or drivers before glTF export. Name clips for the receiving tool. Keep the `.blend` editable.

Blocking, then breakdowns, then spline, then polish. Check loop seams and root motion. Cuts and holds are valid; not every camera move needs smooth Bezier interpolation.

## Scroll

Map normalized section progress (0–1) to a camera path and a small number of object states. Use native scroll or the motion module's chosen library. Write progress into a ref or uniform and render from the existing loop. Keep native scrolling, make the motion reversible, and define a static composition for each chapter.

Animate a parent rig or follow a `CatmullRomCurve3` through authored camera positions, with a separate target curve. Use frame-rate-independent damping such as `THREE.MathUtils.damp`.

Sticky HTML chapters still follow [../../web/references/spatial.md](../../web/references/spatial.md) and [../../motion/references/web.md](../../motion/references/web.md).

## Audio map (merged `audio-map.json` schema)

Consume the file produced by `../../motion/scripts/analyze_audio.py`. Do not run a second analysis. Check `schema_version` (currently `1`).

Top-level keys written by the merged motion scripts:

- `schema_version`, `source`, `analysis`, `bpm` (nullable), `time_signature`
- `beats`, `downbeats`, `onsets`: arrays of times in seconds
- `energy_curve`: `{ "hz": 10, "t0": 0.0, "rms": [ ... ] }` — RMS values are raw; normalize before driving visual parameters
- Optional `--stems` keys: `stems_meta`, `stems_energy` (10 Hz RMS per `drums` / `bass` / `vocals` / `other`), `drum_onsets`, and when `other.wav` exists `other_onsets` plus `other_centroid` (10 Hz, 0..1). Also `other_pitch` / `vocal_pitch` / `bass_pitch` (`hz`, `midi`, `norm`), `micro_dropouts`, `register_shifts`, `drum_bursts` (including `release_s`), `gaps`, `untranscribed_vocals`, and `event_table`
- `sections`: `{ start, end, label, energy }`
- `cue_points`: `{ t, kind, label }` — analysis writes section and downbeat cues
- `lyrics_meta`, `lyrics`: filled by `align_lyrics.py`. Each lyric line has `start`, `end`, `text`, `agent`, `bg`, `translation`, `roman`, `words`. Each word has `start`, `end`, `text`, `bg`, `agent`.

Sample energy at time `t`:

```
i = floor((t - energy_curve.t0) * energy_curve.hz)
rms = energy_curve.rms[i]
```

In Blender, convert cue times to frames with the scene frame rate and frame start, and store cues as timeline markers. In Three.js, sample the same data from the media element's `currentTime` for live playback, and from the exact frame time for rendered video. In Remotion, drive from `useCurrentFrame()`.

Map sections to scene states, downbeats or section changes to camera moves, and a few accents to one object's motion. Smooth continuous energy with a fast attack and slower release for ambience, fog, lighting, and camera breathing. Drive discrete object spawn, impulse motion, and synth streaks from every stem's onsets (`drum_onsets`, `other_onsets`, and `stem_onsets` for fx / hits / synth / inst) (`age = t - t_onset`) and `other_centroid`. Drive camera pitch, object altitude, and visual weight from pitch contours and `register_shifts`. Honor `micro_dropouts` as sudden stops. Each chapter keeps its own grounded spatial identity. Lyric videos also follow the beat sheet, hold limit, subject, and camera grammar in [../../motion/references/video.md](../../motion/references/video.md); a chapter-long drive-forward through a mood backdrop is not a storyboard. Repeating corridors and scrolling lattices use the single-pitch wrap in that video reference: one period `P` for camera and geometry. Even with that single pitch, dropping the nearest repeating props (posts, string lights, arches, poles) at a hard near-clip threshold (for example `z < 1.2`) while they are still inside the horizontal or vertical viewport causes a visible 1-frame pop every loop period. The nearest instance either passes fully outside the viewport before culling, or fades alpha smoothly to 0 over a near-clip fade band (for example `z` from `3.0` down to `near_clip`) before removal. The farthest instance fades in through depth fog. Do not move every object on every beat. Do not flash the full screen. Follow the WCAG three-flash threshold. Music-video chapter rules live in that same video reference.

Start audio only after a user gesture. Use `AnalyserNode` only for live input such as a microphone, where no precomputed map exists.

Cue export for editors stays in `../../motion/scripts/export_cues.py`.

## Reduced motion

Under `prefers-reduced-motion`, show the poster or a still frame on demand. Remove auto-rotation, camera travel, parallax, and beat-driven movement. Keep state changes readable through cuts or opacity. CSS reduced-motion rules do not stop a JavaScript render loop; check the media query in JS and listen for changes.

## Credits

Blocking order and loop-seam checks paraphrase [arjun988/blender-skills](https://github.com/arjun988/blender-skills) (MIT, Copyright (c) 2026 blender-skills contributors). Absolute rules from that pack that conflict with cuts, holds, or stylized scale keys are not copied.
