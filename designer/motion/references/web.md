# Web motion

Load from `../SKILL.md`. Shared physics and the frequency gate live there. Spatial recipes: [../../web/references/spatial.md](../../web/references/spatial.md).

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
  { duration: reduce ? 120 : 220, easing: "cubic-bezier(0.22, 1, 0.36, 1)", fill: "both" },
);
```

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
```

Keep opacity/color/state. Drop spatial travel. Skip View Transitions when reduced motion is on, or when keyboard navigation would delay focus.

Loops longer than 5s need a pause control and must stop when offscreen.

## Verify

Render at **1440px** and **390px**. Capture frames mid-transition. Confirm reduced motion, keyboard, and rapid re-trigger. A still is not a motion review.

## Optional audio-reactive sync

If the page reacts to a track, load `audio-map.json` (from `../scripts/analyze_audio.py`). Drive CSS variables or Web Audio API `AnalyserNode` from beats/energy. Do not flash full-screen on every beat. Honor reduced motion: freeze reactive motion, keep the audio controls.
