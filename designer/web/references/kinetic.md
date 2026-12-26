# Kinetic / editorial

Load from `../SKILL.md` when the direction is kinetic or editorial. Copy these recipes; adapt tokens to the locked spec.

## 1. Asymmetric 12-col story grid

`overflow-x: clip` on `.page` clips bleed without creating a scroll container, so `position: sticky` still works. `overflow-x: hidden` on `html`/`body` can break sticky.

```html
<div class="page">
  <article class="story">
    <h1 class="story__title">Night frequency</h1>
    <figure class="story__art"><img src="hero.jpg" alt="" width="1200" height="1500"></figure>
    <p class="story__deck">The radio stays in the wet glass while the city slides past.</p>
  </article>
</div>
```

```css
.page { overflow-x: clip; }
.story {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 1rem 1.25rem;
  max-width: 72rem;
  margin-inline: auto;
  padding: 2rem 1.25rem 4rem;
}
.story__title { grid-column: 1 / 8; position: sticky; top: 1.5rem; }
.story__art   { grid-column: 7 / 13; margin: 0; }
.story__deck  { grid-column: 2 / 7; max-width: 65ch; }

@media (max-width: 720px) {
  .story__title,
  .story__art,
  .story__deck { grid-column: 1 / -1; position: static; }
}
```

## 2. Diagonal wedge (text stays upright)

Put the slant on `::before`, not on the text. `:focus-visible` stays unclipped because the control itself is not clipped.

```html
<a class="wedge" href="#listen">Tune in</a>
```

```css
.wedge {
  position: relative;
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0.7rem 1.4rem;
  color: #F4F8FF;
  text-decoration: none;
  isolation: isolate;
}
.wedge::before {
  content: "";
  position: absolute;
  inset: 0;
  z-index: -1;
  background: #16B8F3;
  clip-path: polygon(16px 0, 100% 0, calc(100% - 16px) 100%, 0 100%);
}
.wedge:focus-visible {
  outline: 3px solid #F4F8FF;
  outline-offset: 3px;
}
```

## 3. Signal headline reveal

Default is fully visible. Animate only when the user allows motion.

```css
.signal { color: inherit; }
@media (prefers-reduced-motion: no-preference) {
  .signal {
    animation: signal-in 480ms steps(1, end) both;
  }
}
@keyframes signal-in {
  0%   { opacity: 0; clip-path: inset(0 100% 0 0); }
  35%  { opacity: 1; clip-path: inset(0 62% 0 0); filter: none; }
  36%  { clip-path: inset(0 58% 0 0); translate: 2px 0; }
  55%  { clip-path: inset(0 20% 0 0); translate: -1px 0; }
  100% { opacity: 1; clip-path: inset(0 0 0 0); translate: 0; }
}
```

## 4. 4:5 editorial image crop hover

Move the image inside the crop, not the card. Gate hover.

```html
<figure class="crop">
  <img src="essay.jpg" alt="Studio desk under a lamp" width="800" height="1000">
</figure>
```

```css
.crop {
  margin: 0;
  aspect-ratio: 4 / 5;
  overflow: clip;
  background: #10132B;
}
.crop img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: 50% 30%;
}
@media (hover: hover) and (pointer: fine) {
  .crop img {
    transition: transform 280ms cubic-bezier(.23, 1, .32, 1);
  }
  .crop:hover img { transform: scale(1.04); }
}
@media (prefers-reduced-motion: reduce) {
  .crop img { transition: none; transform: none; }
}
```
