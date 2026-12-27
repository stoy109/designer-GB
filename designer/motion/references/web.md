# Web motion

Load from `../guide.md`. Shared physics and the frequency gate live there. Spatial recipes: [../../web/references/spatial.md](../../web/references/spatial.md).

## Decision ladder

1. **CSS transitions / WAAPI** for micro-interactions. No library for a fade.
2. **Motion (Framer Motion) or GSAP + ScrollTrigger** for scroll narrative and choreography.
3. **View Transitions API** for route/state morphs (`document.startViewTransition` + `view-transition-name`).

Cheapest tool that works. Hover only inside `@media (hover: hover) and (pointer: fine)`.

## Properties

Animate GPU-composited properties only: `transform`, `opacity`, `clip-path`. Do not animate layout-thrashing properties (`width`, `height`, `top`, `left`, `margin`, `padding`). Never `transition: all`. Never `scale(0)`; start from `scale(0.9–0.97)` + `opacity: 0`.

## Interruptibility and reduced motion

Use transitions or WAAPI, not one-shot keyframes, for anything the user can fire twice in a second. Rapid re-triggers must reverse or retarget from the current computed style.

```js
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
el.animate(
  reduce
    ? [{ opacity: 0.6 }, { opacity: 1 }]
    : [{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }],
  { duration: reduce ? 120 : 220, easing: "cubic-bezier(0.23, 1, 0.32, 1)", fill: "both" },
);
```

Under reduced motion, keep opacity, color, and meaningful state changes. Drop spatial travel, delays, and looping movement. Do not blanket-kill every animation to `0.01ms`; that also removes useful state feedback. Skip View Transitions when reduced motion is on, or when keyboard navigation would delay focus.

Loops longer than 5s need a pause control and must stop when offscreen.

## Verify

Render at **1440px** and **390px**. Capture frames mid-transition. Confirm reduced motion, keyboard, and rapid re-trigger. A still is not a motion review.

## Optional audio-reactive sync

If the page reacts to a track, load `audio-map.json` (from `../scripts/analyze_audio.py`). Drive CSS variables from `beats`, `downbeats`, and normalized `energy_curve.rms`. Use `AnalyserNode` only for live input with no precomputed map. Do not flash full-screen on every beat. Honor reduced motion: freeze reactive motion, keep the audio controls. If the page also has a 3D canvas, load [../../3d/references/animation.md](../../3d/references/animation.md).
