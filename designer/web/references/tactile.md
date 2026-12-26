# Tactile / toy-like

Load from `../SKILL.md` when controls should feel pressable or the world is playful. Copy these recipes; adapt tokens to the locked spec.

## 1. Spring token

```css
:root {
  --ease-spring: cubic-bezier(.23, 1, .32, 1);
  --dur-press: 140ms;
}
@supports (transition-timing-function: linear(0, 1)) {
  :root {
    --ease-spring: linear(
      0, 0.012, 0.05 2.4%, 0.184, 0.352 7.2%, 0.681 13.4%, 0.91 17.6%,
      1.012, 1.086, 1.137, 1.168 25.1%, 1.177, 1.172 29.4%, 1.141 33.2%,
      1.062 40.1%, 1.021 44.2%, 0.994, 0.981 52.4%, 0.978 58%, 0.997 70.2%,
      1.002 78%, 1
    );
  }
}
```

## 2. 3D-lip button and card

```html
<button class="lip" type="button">Start lesson</button>
<article class="lip lip--card">
  <h2>Season Zero</h2>
  <p>A new game arrives each day.</p>
</article>
```

```css
.lip {
  --lip: 4px;
  --edge: #173D36;
  --face: #FFD447;
  appearance: none;
  border: 0;
  border-radius: 14px;
  background: var(--face);
  color: #173D36;
  min-height: 44px;
  padding: 0.75rem 1.2rem;
  box-shadow: 0 var(--lip) 0 var(--edge);
  translate: 0 0;
  transition: translate var(--dur-press) var(--ease-spring),
              box-shadow var(--dur-press) var(--ease-spring);
}
.lip:active {
  translate: 0 var(--lip);
  box-shadow: 0 0 0 var(--edge);
}
.lip:focus-visible { outline: 3px solid #173D36; outline-offset: 3px; }
.lip--card { display: block; padding: 1.25rem; }
@media (prefers-reduced-motion: reduce) {
  .lip { transition: none; }
}
```

## 3. Accessible custom switch

```html
<button class="switch" type="button" role="switch" aria-checked="false" id="sound">
  <span class="switch__thumb" aria-hidden="true"></span>
  <span class="switch__label">Sound</span>
</button>
<script>
  const sw = document.getElementById("sound");
  sw.addEventListener("click", () => {
    const on = sw.getAttribute("aria-checked") !== "true";
    sw.setAttribute("aria-checked", String(on));
  });
</script>
```

```css
.switch {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
  min-height: 44px;
  border: 0;
  background: transparent;
  color: inherit;
}
.switch__thumb {
  width: 48px;
  height: 28px;
  border-radius: 999px;
  background: #c5d5cf;
  position: relative;
}
.switch__thumb::after {
  content: "";
  position: absolute;
  top: 3px; left: 3px;
  width: 22px; height: 22px;
  border-radius: 50%;
  background: #fff;
  transition: translate 160ms var(--ease-spring);
}
.switch[aria-checked="true"] .switch__thumb { background: #173D36; }
.switch[aria-checked="true"] .switch__thumb::after { translate: 20px 0; }
.switch:focus-visible { outline: 3px solid #173D36; outline-offset: 3px; }
```

## 4. Drawn SVG completion check

```html
<svg class="check" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
  <path pathLength="1" d="M5 12.5 10 17.5 19 7" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
```

```css
.check path {
  stroke-dasharray: 1;
  stroke-dashoffset: 1;
}
.is-complete .check path {
  stroke-dashoffset: 0;
  transition: stroke-dashoffset 280ms var(--ease-spring);
}
@media (prefers-reduced-motion: reduce) {
  .is-complete .check path { transition: none; stroke-dashoffset: 0; }
}
@media (forced-colors: active) {
  .check path { stroke: CanvasText; stroke-dasharray: none; stroke-dashoffset: 0; }
}
```

## 5. Dot-grid stationery

```css
.stationery {
  background-color: #EAF5F1;
  background-image: radial-gradient(#173D36 1.1px, transparent 1.2px);
  background-size: 18px 18px;
  background-position: 0 0;
}
```

Keep body text on a solid panel if the dots fight contrast.

## 6. Geometric SVG mascot

```html
<svg class="mascot" data-mood="idle" viewBox="0 0 80 80" width="80" height="80" role="img" aria-label="Guide">
  <circle cx="40" cy="42" r="26" fill="#FFD447" stroke="#173D36" stroke-width="3"/>
  <circle class="eye" cx="31" cy="40" r="4" fill="#173D36"/>
  <circle class="eye" cx="49" cy="40" r="4" fill="#173D36"/>
  <path d="M30 52c6 6 14 6 20 0" fill="none" stroke="#173D36" stroke-width="3" stroke-linecap="round"/>
</svg>
```

```css
.mascot .eye { transform-origin: center; transform-box: fill-box; transition: transform 180ms var(--ease-spring); }
.mascot[data-mood="happy"] .eye { transform: scaleY(0.35); }
.mascot[data-mood="think"] .eye:last-of-type { transform: translateY(-3px); }
.mascot[data-mood="sleepy"] .eye { transform: scaleY(0.15); }
@media (prefers-reduced-motion: reduce) {
  .mascot .eye { transition: none; }
}
```

Set `data-mood` from UI state (`idle` | `happy` | `think` | `sleepy`). Celebrate only at milestones.
