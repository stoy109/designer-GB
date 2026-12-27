# Slides

Load this file for decks. Read `../style-profile.md` if needed. Spec from [../references/anti-slop-spec.md](../references/anti-slop-spec.md). Critique from [../references/anti-slop-critique.md](../references/anti-slop-critique.md). Default for the user: Google Slides on a proper theme/master. Explain master setup before building. Do not load web recipes unless the deck is an HTML site. When slide transitions or Morph/Magic Move matter, also load [../references/anti-slop-motion.md](../references/anti-slop-motion.md) and [../motion/guide.md](../motion/guide.md). If a slide uses a Blender render or 3D asset, also load [../3d/guide.md](../3d/guide.md).

## Shared deck rules
- One idea per slide. If a slide needs two headlines, split it.
- Real Master/Theme: colors, fonts, and layouts live on the master. Slides use placeholders. No hand-positioned chaos.
- 16:9 unless the user names another size.
- Two fonts, 3-4 color tokens, large type (titles often 32-44 pt, body ≥ 18 pt).
- Anti-slop: no decorative eyebrows, no 01/02 unless sequence is the point, no icon-tile grids as the whole deck, no invented metrics.
- Ibadah lyric decks: follow the user's template if provided.

## Google Slides (preferred)
1. Create the deck. Open **Slide → Edit theme** (master).
2. On the master: set theme colors (text, background, accent), heading font, body font. Apply to title, section, title+body, and blank layouts.
3. Put logo, page number, and footer on the master only if the user asked. Keep them off the live title area.
4. Explain this setup to the user in 3-4 short lines before filling content.
5. Build slides from those layouts. Duplicate a layout; do not draw a new text box for every line.
6. Title slide: one title, one line of context. Section slides: one phrase. Body slides: one claim + 3 bullets max, or one visual.
7. Check every slide at present mode: overflow, contrast, leftover placeholder text (`Click to add title`).
8. Share the editable Slides link. Do not flatten to images unless asked.

## .pptx with python-pptx
Drive layouts from a template master. Do not place every shape by absolute inches unless the template is missing.

```python
from pptx import Presentation
from pptx.util import Inches, Pt

prs = Presentation("template.pptx")  # master already has fonts/colors
# layout 0 = title, 1 = title+body — confirm with: [l.name for l in prs.slide_layouts]
title_layout = prs.slide_layouts[0]
body_layout = prs.slide_layouts[1]

s = prs.slides.add_slide(title_layout)
s.shapes.title.text = "Night frequency"
s.placeholders[1].text = "A radio for the ride home"

s = prs.slides.add_slide(body_layout)
s.shapes.title.text = "The wet glass stays"
body = s.placeholders[1].text_frame
body.text = "One idea on this slide."
for p in body.paragraphs:
    for r in p.runs:
        r.font.size = Pt(20)

prs.save("deck.pptx")
```

If no template exists, create a master-like deck: set slide width/height to 13.333 × 7.5 in, then still use `slide_layouts` rather than free-positioned boxes.

Render check:

```bash
soffice --headless --convert-to pdf deck.pptx
pdftoppm -png -r 100 deck.pdf slide
# or: soffice --headless --convert-to png deck.pptx
```

Open the PNGs. Fix overflow, contrast, and empty placeholders. Re-export once.

## HTML pitch deck
```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Deck</title>
<style>
  html, body { margin: 0; height: 100%; background: #10132B; color: #F4F8FF; }
  .deck { height: 100%; }
  .slide {
    display: none;
    box-sizing: border-box;
    width: min(100vw, calc(100vh * 16 / 9));
    height: min(100vh, calc(100vw * 9 / 16));
    margin: auto;
    padding: 6vh 6vw;
  }
  .slide.is-on { display: grid; align-content: center; }
  h1, h2 { font-size: clamp(2rem, 5vw, 4rem); margin: 0 0 0.4em; }
</style>
<div class="deck">
  <section class="slide is-on"><h1>Night frequency</h1><p>A radio for the ride home.</p></section>
  <section class="slide"><h2>The wet glass stays</h2><p>One idea.</p></section>
</div>
<script>
  const slides = [...document.querySelectorAll(".slide")];
  let i = 0;
  const show = (n) => {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, k) => s.classList.toggle("is-on", k === i));
  };
  addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight" || e.key === "PageDown" || e.key === " ") { e.preventDefault(); show(i + 1); }
    if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); show(i - 1); }
    if (e.key === "Home") show(0);
    if (e.key === "End") show(slides.length - 1);
  });
</script>
</html>
```

```css
@media (prefers-reduced-motion: reduce) {
  .slide { transition: none; animation: none; }
}
```

Verify: keyboard next/prev, 16:9 letterboxing, no overflow at 1280×720 and 390-wide present mode, reduced motion, one idea per slide.
