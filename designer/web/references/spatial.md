# Spatial / motion-first

Load from `../SKILL.md` when scroll, snap, or shared-element transitions carry the story. Default markup is complete and static. Motion is an enhancement.

## 1. Sticky scroll-driven chapter

Static fallback is the default. Enable the timeline only when the browser supports it **and** the user allows motion.

```html
<section class="chapter">
  <div class="chapter__pin">
    <h2>Water Lilies</h2>
    <p>The pond becomes the whole room.</p>
  </div>
  <div class="chapter__copy">
    <p>Walk the sequence. Each painting is a stop, not a fade-in.</p>
  </div>
</section>
```

```css
.chapter { display: grid; gap: 1.5rem; }
.chapter__pin { position: sticky; top: 0; min-height: 70vh; display: grid; align-content: end; padding: 2rem; }
.chapter__copy { min-height: 120vh; padding: 2rem; }

@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .chapter {
      view-timeline: --chapter block;
    }
    .chapter__pin h2 {
      animation: chapter-shift linear both;
      animation-timeline: --chapter;
      animation-range: contain 0% contain 100%;
    }
  }
}
@keyframes chapter-shift {
  from { translate: 0 12px; opacity: 0.72; }
  to   { translate: 0 0; opacity: 1; }
}
```

If `@supports` fails or reduced motion is on, the heading stays fully visible with no animation.

## 2. Interruptible scroll-snap carousel

```html
<div class="carousel">
  <button type="button" class="carousel__prev" aria-controls="rail">Previous</button>
  <ul id="rail" class="rail" tabindex="0">
    <li>Dawn</li>
    <li>Parasol</li>
    <li>Station</li>
  </ul>
  <button type="button" class="carousel__next" aria-controls="rail">Next</button>
</div>
<script>
  const rail = document.getElementById("rail");
  const step = () => rail.querySelector("li").getBoundingClientRect().width;
  document.querySelector(".carousel__prev").addEventListener("click", () => {
    rail.scrollBy({ left: -step(), behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  });
  document.querySelector(".carousel__next").addEventListener("click", () => {
    rail.scrollBy({ left: step(), behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  });
</script>
```

```css
.carousel { display: grid; grid-template-columns: auto 1fr auto; gap: 0.5rem; align-items: center; }
.rail {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(70%, 22rem);
  gap: 0.75rem;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  scroll-padding-inline: 0.75rem;
  list-style: none;
  margin: 0;
  padding: 0.25rem;
}
.rail li {
  scroll-snap-align: start;
  min-height: 12rem;
  padding: 1rem;
  background: #f4efe6;
}
.carousel button { min-width: 44px; min-height: 44px; }
```

The user can swipe or drag at any time; buttons never lock the rail.

## 3. View Transitions API

Same-document:

```html
<img class="hero-thumb" src="painting.jpg" alt="Impression, Sunrise" width="320" height="240">
<script>
  const thumb = document.querySelector(".hero-thumb");
  thumb.addEventListener("click", () => {
    const go = () => document.body.classList.toggle("is-detail");
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!document.startViewTransition || reduce) { go(); return; }
    document.startViewTransition(go);
  });
</script>
```

```css
.hero-thumb { view-transition-name: painting; }
.is-detail .hero-stage { view-transition-name: painting; }

@media (prefers-reduced-motion: reduce) {
  ::view-transition-group(*),
  ::view-transition-old(*),
  ::view-transition-new(*) { animation: none !important; }
}
```

Cross-document (MPA):

```css
@view-transition { navigation: auto; }
```

Keyboard bypass: if the navigation was triggered by keyboard and motion would delay focus, skip `startViewTransition` and update the DOM immediately, then move focus to the destination heading.

```js
function navigate(update, { keyboard } = {}) {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (keyboard || reduce || !document.startViewTransition) {
    update();
    document.querySelector("h1")?.focus();
    return;
  }
  document.startViewTransition(update);
}
```
