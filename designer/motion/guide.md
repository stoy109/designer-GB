# Motion

Load this file when motion, video, slides-in-motion, beat-sync, or lyric-sync is the deliverable, or after another domain guide if the spec includes a motion thesis. Read [../references/anti-slop-motion.md](../references/anti-slop-motion.md) if not already loaded. Then load **one** medium reference from the table. Do not load unused references.

Scripts live in `scripts/`. Run them via CLI. Do not read script bodies into context.

## Shared core physics and anti-slop

1. **Motion Frequency Gate.** High-frequency UI (buttons, tabs, hovers, menus) = fast and quiet (`100–200ms`, zero bouncy springs). Hero / page transitions / showcase = expressive (`300–700ms`). Ambient loops stay subtle or disableable. Keyboard-initiated actions: no animation.
2. **Easing and physics.** Use the tokens in [../references/anti-slop-motion.md](../references/anti-slop-motion.md): `ease-out` for entrances and exits, `ease-in-out` for movement on screen, linear for loops, marquee, and progress. Springs only for tactile/physical interactions. Never `ease-in` on UI. Never tacky `bounce` or `swivel`.
3. **1 focal point per beat.** Never animate unrelated elements simultaneously.
4. **Interruptibility and reduced motion.** Every interactive, web, or deck transition must handle rapid re-triggers cleanly and honor `prefers-reduced-motion`.
5. Name one purpose: feedback, spatial consistency, state, explanation, or delight. If you cannot name it, do not build it.
6. Content stays complete at rest, with script off, and under reduced motion.

```css
:root {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);
  --dur-ui: 200ms;
  --dur-hero: 480ms;
}
```

## Routing

| Job | Load |
| --- | --- |
| Web UI / scroll narrative / View Transitions | [references/web.md](references/web.md) |
| Slides / PPT / Keynote / Google Slides / HTML decks | [references/slides.md](references/slides.md) |
| Video / kinetic typography / HyperFrames / Jitter / Lottie / Kdenlive / Remotion | [references/video.md](references/video.md) |
| Audio beat / downbeat / section flow analysis | [references/audio.md](references/audio.md) + run `scripts/analyze_audio.py` (`--stems` when stems exist or can be separated) |
| Per-line and per-word synced lyrics | [references/lyrics.md](references/lyrics.md) + run `scripts/align_lyrics.py` (TTML / richsync first, line-synced LRC next, plain last) |
| Mobile (Android Compose / native) | [../android-compose/guide.md](../android-compose/guide.md) |
| 3D scene, Blender animation, or interactive 3D | [../3d/guide.md](../3d/guide.md) |

iOS and other native UI follow the same universal rules in this file. Do not duplicate mobile recipes here.

Lyric or beat-synced video: analyze audio first, align lyrics second, then `scripts/export_cues.py`, then the video reference. Builder agents run `scripts/align_lyrics.py` themselves and keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`. Analyze every stem file in the folder. When stems ran, write the verified musical event map and event table in [references/audio.md](references/audio.md) before chapters, including pitch contours, `micro_dropouts`, `register_shifts`, `audio_gaps`, `gaps`, `drum_bursts`, `untranscribed_vocals`, `drop_downbeats`, `energy_curve.combined`, and every stem's onsets / density / RMS. If a supplied map omits a stem file, analyze the missing stems before designing. Match visual intensity to the combined energy curve and the build-up / drop labels. For a lyric video, write the beat sheet in [references/video.md](references/video.md) and assign layouts from the vocabulary and budget in [references/lyrics.md](references/lyrics.md) before the storyboard. Chopped, stutter, drum-burst, or untranscribed-vocal passages cut to a new composition on each hit. Each drum-burst hit is a hard cut or full composition change, escalating across the burst; the release lands on `release_s` from audio, not the lyric-line end. A `gap` holds the picture on the silence, then the next hit impacts. Verify burst hits and releases with `scripts/verify_visual_hits.py`. Build-ups escalate; drops explode on every kick and strong bass hit; shatter, explosion, palette flip, and burst land on the detected drop downbeat; never freeze the picture while audio keeps going.

Do not invent footage, lyrics, or timings the user did not supply. Label stand-in audio and temp titles.
