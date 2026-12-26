# Precision / instrument

Load from `../SKILL.md` when the surface is a dense tool, dashboard, or instrument panel. Copy these recipes; adapt tokens to the locked spec.

## 1. Joined 12-col 1px-gap instrument panel

The 1px gap is the only separator. Focus ring is inset so it is not clipped by `overflow: clip`.

```html
<section class="panel" aria-label="Transport">
  <button class="cell" type="button">Play</button>
  <button class="cell" type="button">Cue</button>
  <output class="cell readout">00:12:04</output>
  <label class="cell">Gain <input type="range" min="0" max="100" value="64"></label>
</section>
```

```css
.panel {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 1px;
  background: #9FC3E6;
  overflow: clip;
  border-radius: 8px;
}
.cell {
  grid-column: span 3;
  min-height: 44px;
  margin: 0;
  border: 0;
  background: #070A10;
  color: #EAF3FC;
  padding: 0.75rem 0.9rem;
  font: inherit;
}
.cell:focus-visible {
  outline: 2px solid #9FC3E6;
  outline-offset: -3px;
}
.readout { font-variant-numeric: tabular-nums; display: grid; place-items: center; }
@media (max-width: 720px) {
  .cell { grid-column: span 6; }
}
```

## 2. SVG dial synced to a native range

Keep the native `<input type="range">` as the control. The SVG is a readout.

```html
<div class="dial">
  <svg viewBox="0 0 120 120" width="120" height="120" aria-hidden="true">
    <circle cx="60" cy="60" r="46" fill="none" stroke="#1b2838" stroke-width="8"/>
    <circle class="dial__arc" cx="60" cy="60" r="46" fill="none" stroke="#9FC3E6"
            stroke-width="8" pathLength="100" stroke-dasharray="100" stroke-dashoffset="36"
            transform="rotate(-90 60 60)" stroke-linecap="butt"/>
  </svg>
  <label>
    Tempo
    <input id="tempo" type="range" min="0" max="100" value="64">
  </label>
  <output id="tempo-out" for="tempo">64</output>
</div>
<script>
  const tempo = document.getElementById("tempo");
  const out = document.getElementById("tempo-out");
  const arc = document.querySelector(".dial__arc");
  const sync = () => {
    out.value = tempo.value;
    arc.style.strokeDashoffset = String(100 - Number(tempo.value));
  };
  tempo.addEventListener("input", sync);
  sync();
</script>
```

```css
.dial { display: grid; justify-items: start; gap: 0.5rem; color: #EAF3FC; }
.dial output { font-variant-numeric: tabular-nums; }
```

## 3. CSS subgrid dense rows + container query

```html
<ul class="rows">
  <li class="row"><span>ENG-812</span><span>Refresh navigation</span><span>In Progress</span></li>
  <li class="row"><span>ENG-895</span><span>Improve app performance</span><span>Todo</span></li>
</ul>
```

```css
.rows {
  display: grid;
  grid-template-columns: 7rem minmax(0, 1fr) 8rem;
  gap: 0;
  container-type: inline-size;
  padding: 0;
  margin: 0;
  list-style: none;
}
.row {
  display: grid;
  grid-template-columns: subgrid;
  grid-column: 1 / -1;
  gap: 0.75rem;
  padding: 0.55rem 0.75rem;
  border-bottom: 1px solid #d7dee8;
  font-variant-numeric: tabular-nums;
}
@container (max-width: 420px) {
  .rows { grid-template-columns: 1fr; }
  .row { grid-template-columns: 1fr; }
}
```

No entrance animation on working data.

## 4. Optical alignment and text-box trim

```css
h1, h2 { text-wrap: balance; }
p { text-wrap: pretty; max-width: 65ch; }

.icon-btn {
  --radius: 10px;
  --inset: 1px;
  display: inline-grid;
  place-items: center;
  min-width: 44px;
  min-height: 44px;
  padding: 10px;
  border-radius: var(--radius);
}
.icon-btn:has(> svg) { padding: 8px; }
.icon-btn > svg { display: block; width: 20px; height: 20px; }

.card {
  --radius: 16px;
  --inset: 8px;
  border-radius: var(--radius);
  padding: var(--inset);
}
.card > .inner {
  border-radius: calc(var(--radius) - var(--inset));
}

@supports (text-box: trim-both cap alphabetic) {
  h1, h2, .label {
    text-box: trim-both cap alphabetic;
  }
}
```
