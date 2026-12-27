# Anti-slop motion

Load when animating. Do not load the spec or critique files for this gate.

## 3. Motion rules

Run this sequence in order. Zero animation can be the right result.

1. **Should it animate?** 100+/day and any keyboard-initiated action: no animation, ever. Tens/day: near-imperceptible or none. Occasional (modal, drawer, toast): standard. Rare / first-time: this is where delight lives.
2. **Purpose, one word:** feedback, spatial consistency, state indication, preventing a jarring change, explanation, or delight (delight only at the rare tier). Can't name it? Don't build it.
3. **One authored moment** for the surface, not one identical entrance on every section. A generic fade-and-rise, hover lift, parallax layer, or scroll reveal is not a thesis. Scroll-driven motion only when the scroll relationship itself carries meaning, with a fallback. Carousels are allowed when interruptible. Content must be complete at rest, with script off, and under reduced motion. Nothing stays hidden.
4. **Tool:** cheapest that works (CSS transition, `@starting-style`, CSS animation, WAAPI, then a motion library). Do not add a library for a fade. Prefer `transform` and `opacity`. `clip-path` and accordion height are allowed exceptions. Bounded blur, mask, and shadow may serve the authored moment or a real layering job, not decoration. Animated blur stays under 20px. Never animate width, height, top, left, margin, or padding. Never `transition: all`. Never `scale(0)`; start from `scale(0.9–0.97)` + `opacity: 0`.
5. **Ease and time.** Never `ease-in` on UI. Enter or exit: ease-out. Move on screen: ease-in-out. Hover/color: ease. Loops: linear. If the project has tokens, use them; do not invent a parallel curve. Otherwise:
   - `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`
   - `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)`
   - `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)`
   Button press 100–160ms (`scale(0.97)` on `:active`). Tooltips 125–200ms. Dropdowns 150–250ms. UI stays under 300ms. Modals, drawers, sheets, and toasts may go to 500ms. Marketing / the one authored entrance may go longer (about 500–800ms). Exit faster than entrance. No bounce or elastic by reflex; subtle spring bounce (0.1–0.3) only for interruptible gestures or a playful world the brief named.
6. **Choreography.** One entrance per container: if the panel moves in, its content is already there. Never stagger high-frequency or keyboard UI. Uniform stagger is forbidden. Product stagger 30–80ms, total under ~300ms; long lists stagger only the first handful. Motion never blocks interaction. Exits are simultaneous, shorter, and simpler, and they leave the way they entered. Popovers scale from the trigger; modals stay centered.
7. **Hover and interruption.** Gate hover with `@media (hover: hover) and (pointer: fine)`. Do not move the pointer target or a neighbor; move a child of the hovered element. Transitions or springs, not keyframes, for anything a user can fire twice in a second. Loops longer than 5s need a pause control and must stop when offscreen.
8. **Reduced motion.** Ship it with the animation. Fewer and gentler, not zero: keep opacity, color, and meaningful state changes; drop spatial movement. Collapse choreography (no delays, group appears together).

License credits: [anti-slop.md](anti-slop.md).
