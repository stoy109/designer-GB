---
name: designer-motion
description: >-
  Use when the job is motion across web UI, slides/PPT, video/mograph, audio
  beat/flow analysis, or per-line/per-word lyric sync. Routes to one medium
  reference after shared physics and anti-slop rules.
---
# Motion

Load this file when motion, video, slides-in-motion, beat-sync, or lyric-sync is the deliverable, or after another domain skill if the spec includes a motion thesis. Read `../references/anti-slop.md` section 3 if not already loaded. Then load **one** medium reference from the table. Do not load unused references.

Scripts live in `scripts/`. Run them via CLI. Do not read script bodies into context.

## Shared core physics and anti-slop

1. **Motion Frequency Gate.** High-frequency UI (buttons, tabs, hovers, menus) = fast and quiet (`100–200ms`, zero bouncy springs). Hero / page transitions / showcase = expressive (`300–700ms`). Ambient loops stay subtle or disableable. Keyboard-initiated actions: no animation.
2. **Easing and physics.** `ease-out` for entrances and responses (`cubic-bezier(0.22, 1, 0.36, 1)`). `ease-in-out` for positional layout transitions. Springs only for tactile/physical interactions. Never `linear` except marquee/progress. Never tacky `bounce` or `swivel`.
3. **1 focal point per beat.** Never animate unrelated elements simultaneously.
4. **Interruptibility and reduced motion.** Every interactive, web, or deck transition must handle rapid re-triggers cleanly and honor `prefers-reduced-motion`.
5. Name one purpose: feedback, spatial consistency, state, explanation, or delight. If you cannot name it, do not build it.
6. Content stays complete at rest, with script off, and under reduced motion.

```css
:root {
  --ease-out: cubic-bezier(0.22, 1, 0.36, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  --dur-ui: 160ms;
  --dur-hero: 480ms;
}
```

## Routing

| Job | Load |
| --- | --- |
| Web UI / scroll narrative / View Transitions | [references/web.md](references/web.md) |
| Slides / PPT / Keynote / Google Slides / HTML decks | [references/slides.md](references/slides.md) |
| Video / kinetic typography / HyperFrames / Jitter / Lottie / Kdenlive / Remotion | [references/video.md](references/video.md) |
| Audio beat / downbeat / section flow analysis | [references/audio.md](references/audio.md) + run `scripts/analyze_audio.py` |
| Per-line and per-word synced lyrics | [references/lyrics.md](references/lyrics.md) + run `scripts/align_lyrics.py` |
| Mobile (Android Compose / native) | [../android-compose/SKILL.md](../android-compose/SKILL.md) |

iOS and other native UI follow the same universal rules in this file. Do not duplicate mobile recipes here.

Lyric or beat-synced video: analyze audio first, align lyrics second, then `scripts/export_cues.py`, then the video reference.

Do not invent footage, lyrics, or timings the user did not supply. Label stand-in audio and temp titles.
