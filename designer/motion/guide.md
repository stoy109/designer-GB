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
| Stem backends / heavy cloud analysis | [references/stems-backends.md](references/stems-backends.md) only if separation or a heavy model is needed |
| Per-line and per-word synced lyrics | [references/lyrics.md](references/lyrics.md) + run `scripts/align_lyrics.py` (TTML / richsync first, line-synced LRC next, plain last) |
| Mobile (Android Compose / native) | [../android-compose/guide.md](../android-compose/guide.md) |
| 3D scene, Blender animation, or interactive 3D | [../3d/guide.md](../3d/guide.md) |
| Characters, multi-part props, or letter scenes | [references/scene-craft.md](references/scene-craft.md) only when needed |

Optional review tools: `scripts/check_anchors.py`, `scripts/compare_phrases.py`.

iOS and other native UI follow the same universal rules in this file. Do not duplicate mobile recipes here.

## Sync rules (once)

Lyric or beat-synced video: analyze audio first, align lyrics second, export cues, then storyboard from `events[]` and the tier table in [references/audio.md](references/audio.md). Builder agents run `align_lyrics.py` themselves and keep looking for a TTML source before accepting plain `lyrics.txt`. Analyze every stem file in the folder. If a supplied map omits a stem that exists, analyze it before designing.

Open the chart and storyboard editor when auto detection misses a hit or a shot needs a hand fix. Auto files stay unchanged.

```bash
python3 "<skill-root>/motion/editor/serve.py" <project_dir> --port 5178
python3 "<skill-root>/motion/editor/apply_edits.py" <project_dir>
```

The editor writes `edits.json` and `charts.json`. Charts are horizontal tracks: one chart is one track, and lanes are rows inside it. Export writes `handoff.json` plus `handoff-prompt.txt`, including those charts. The user can also export a chart as osu!mania `.osu` for playtest. Builders accept `handoff.json` as input: apply it with `apply_edits.py`, then rebuild only the listed events and shots unless a scene note asks for more. Human edits win over auto detection. Read `scene-notes.json` and `storyboard.json` before (re)building. `qa_sync.py` loads the merged map when edits or a handoff sit next to `audio-map.json`. Copy the whole `editor/` folder to move the tool; see [editor/README.md](editor/README.md).

Write `storyboard.json` with shots `{id, start, end, trigger_event_ids, intent, lyric, layout, camera, effects, transition, assets, text}`. Read `edits.json` or `handoff.json` and scene notes before rebuilding. Follow `events[]`. Do not storyboard from section labels alone. Visual intensity follows `energy_curve.combined` and section `energy_level`. No freeze while audio plays; a hold is allowed only inside `audio_gaps` or `gaps`. Keep slow drift on held shots. Drop impacts land on the drop downbeat. True burst hits change composition; capped-fill hits on calm groove are T2 accents. Release on `release_s`. Carry camera/subject pose across shot boundaries unless the cut is a true burst or section change. If fills look like groove, `analysis.fill_cover_warn` is set, or average shot length is <~0.5 s across a section, stop and re-check the event map before rendering. When title and artist are known, run the osu! chart step in [references/audio.md](references/audio.md). Chart notes are accents, not cuts. Light tools (Beat This!, ADTOF) must be install-attempted before fallback. For a lyric video, write the beat sheet in [references/video.md](references/video.md) and assign layouts from [references/lyrics.md](references/lyrics.md). After encode, run `scripts/qa_sync.py` and fix every miss. Builders may not write their own hit thresholds.

Do not invent footage, lyrics, or timings the user did not supply. Label stand-in audio and temp titles.
