---
name: designer-motion
description: >-
  Use when the job is motion, micro-interactions, mograph, lyric videos, or
  longer video assembly. Applies the frequency gate, then the matching
  CSS/WAAPI or collaborative AI+GUI pipeline.
---
# Motion

Load this file when motion or video is the deliverable, or after another domain skill if the spec includes a motion thesis. Read `../references/anti-slop.md` section 3 if not already loaded.

## Frequency gate
1. 100+/day or any keyboard-initiated action: **no animation**.
2. Tens/day: near-imperceptible or none.
3. Occasional (modal, drawer, toast): standard, under 300ms.
4. Rare / first-time / milestone: delight is allowed.
5. Name one purpose: feedback, spatial consistency, state, explanation, or delight. If you cannot name it, do not build it.
6. One authored moment per surface. Content stays complete at rest, with script off, and under reduced motion.

## Tokens
```css
:root {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);
  --dur-press: 140ms;
  --dur-ui: 200ms;
  --dur-panel: 320ms;
}
```
Never `ease-in` on UI. Never `transition: all`. Never `scale(0)`. Prefer `transform` and `opacity`. Exit faster than entrance.

## Web: CSS / WAAPI / View Transitions
- CSS transition for interruptible UI. Keyframes only for authored, non-repeated moments.
- WAAPI when you need playback control without a library:

```js
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
el.animate(
  reduce ? [{ opacity: 0.6 }, { opacity: 1 }] : [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
  { duration: reduce ? 120 : 220, easing: "cubic-bezier(.23,1,.32,1)", fill: "both" },
);
```

- View Transitions: `document.startViewTransition` + `view-transition-name`. Skip when `prefers-reduced-motion: reduce` or the change was keyboard-initiated and focus would lag. Recipe: [../web/references/spatial.md](../web/references/spatial.md).
- Hover motion only inside `@media (hover: hover) and (pointer: fine)`.
- Loops longer than 5s need a pause control and must stop when offscreen.

## Collaborative AI + GUI pipeline

The user keeps a GUI they can edit. AI drafts; the user (or the GUI) owns timing.

### Short mograph (seconds to ~15s)
1. Lock boards in Figma (type, palette, one motion thesis).
2. Animate in **Jitter** via MCP (`https://mcp.jitter.video`) or the Jitter editor. Or **Lottie Creator MCP** (`https://creator.mcp.lottiefiles.com/mcp`) when the deliverable is Lottie/dotLottie. Or **Figma Motion** when the team stays inside Figma.
3. Export a format the user can reopen (Jitter file, Lottie, or Figma). Do not deliver only a flattened MP4 if they asked to edit.
4. If Codex has no Jitter/Canva connector, deliver HTML/CSS motion or Lottie JSON and say which GUI step was skipped.

### 30-60s+ and lyric videos — HyperFrames
Local HTML/CSS/JS composition plus a two-way GUI timeline.

```bash
npx hyperframes init lyric-cut
cd lyric-cut
npx hyperframes preview   # browser timeline / keyframe editor
npx hyperframes render -o lyric-cut.mp4
```

Minimal composition:

```html
<div id="stage" data-composition-id="lyric" data-start="0" data-width="1920" data-height="1080">
  <audio data-start="0" data-duration="45" data-track-index="0" src="track.wav"></audio>
  <h1 id="line" class="clip" data-start="4.2" data-duration="3.1" data-track-index="1">first lyric line</h1>
</div>
```

Workflow:
1. Put the locked track and lyrics in the project.
2. AI writes or edits `index.html` timings.
3. User opens `preview`, nudges clips/keyframes in the GUI, saves.
4. AI re-reads the saved HTML before the next change. Do not overwrite GUI timing blindly.
5. Render MP4. Check sync at the first line, a mid chorus, and the last line.

### Long-form assembly — Kdenlive + mcp-kdenlive
1. Assemble in Kdenlive (cuts, titles, audio). This is the source of truth.
2. **Save and close the project** before AI edits. `mcp-kdenlive` must not write a project that is open.
3. Connect MCP (`mcp-kdenlive` / `kdenlive-mcp`). Ask for inspect → cut list → apply.
4. Re-open in Kdenlive, watch the cut, then render.

Do not invent footage, lyrics, or timings the user did not supply. Label stand-in audio and temp titles.
