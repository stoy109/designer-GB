# Web

Load this file for web surfaces. Then load **one** direction recipe from the table. Do not load poster, slides, or Compose guides unless that is also the deliverable.

Also read `../style-profile.md` if not already loaded. Spec uses `../references/anti-slop-spec.md`. If the page animates, load `../references/anti-slop-motion.md`. Critique uses `../references/anti-slop-critique.md`. At critique of web code, load `../references/web-checklist.md`. When motion matters, also load [../motion/guide.md](../motion/guide.md). If the page contains a real-time 3D scene or a rendered 3D asset, also load [../3d/guide.md](../3d/guide.md).

## Direction router

| Direction | Load when | Recipe |
| --- | --- | --- |
| Kinetic / editorial | Story pages, slanted type, overlapping art, magazine grids | [references/kinetic.md](references/kinetic.md) |
| Tactile / toy-like | Pressable controls, mascots, stationery, playful products | [references/tactile.md](references/tactile.md) |
| Precision / instrument | Dashboards, dense tools, dials, joined panels | [references/precision.md](references/precision.md) |
| Spatial / motion-first | Sticky chapters, carousels, shared-element page changes | [references/spatial.md](references/spatial.md) |

If two directions compete, pick the one that matches the story. Mix at most one device from a second recipe.

## Shared CSS / Tailwind rules
- Tokens first: palette roles, type pairing, 4px spacing, radius, one elevation system. Map them to CSS variables; in Tailwind, extend `theme` from those variables.
- Real fonts (Google Fonts or Fontsource). Body 45-75ch. `text-wrap: balance` on headings, `pretty` on body.
- `:focus-visible` ring, never `outline: none` without a replacement. Tap targets ~44px.
- Prefer `transform` and `opacity`. Never `transition: all`. Never animate width/height/top/left/margin/padding.
- `@media (prefers-reduced-motion: reduce)`: keep opacity/color/state; drop spatial movement. Content complete at rest and with script off.
- Images: explicit `width`/`height`, subject-safe crop on 390px. No stretched photos.
- Layout: equal left/right content edges. Use `overflow-x: clip` on the page wrapper when a child must bleed; do not use `overflow-x: hidden` on `html`/`body` if a descendant is `position: sticky`.

## Implement
1. Lock the spec (palette hex + roles, type, grid, motion thesis, states).
2. Build semantic HTML. One `h1`. Landmarks: `header`, `nav`, `main`, `footer`.
3. Apply the chosen recipe's copy-ready CSS/HTML. Keep unused recipes unloaded.
4. Add hover only inside `@media (hover: hover) and (pointer: fine)`.
5. Verify 1440, 390, 320, keyboard, reduced motion, contrast on photo/gradient bands.

## Tailwind starter
```html
<main class="mx-auto grid max-w-[72rem] grid-cols-12 gap-x-4 px-4 md:gap-x-6">
  <h1 class="col-span-12 text-balance md:col-span-7">Headline the user locked</h1>
  <p class="col-span-12 max-w-[65ch] text-pretty md:col-span-5">Support copy.</p>
</main>
```
