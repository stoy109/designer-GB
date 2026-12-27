# Poster

Load this file for posters, flyers, and social graphics. Read `../style-profile.md` if needed. Spec from [../references/anti-slop-spec.md](../references/anti-slop-spec.md). Critique from [../references/anti-slop-critique.md](../references/anti-slop-critique.md). Do not load web recipes unless the deliverable is also a web page. If the poster uses a Blender still or 3D object, also load [../3d/guide.md](../3d/guide.md).

## Choose the path
- **Canva** when the user wants to edit the file by hand (style profile default for posters).
- **HTML/CSS to PDF or PNG** when the user asked for code, print export, or a local file and Canva is unavailable.

Lock first: exact canvas size, 2-font pairing, 3-4 color tokens, one dominant focal visual, the story in one sentence.

## Shared poster rules
- 3-tier hierarchy readable from across the room: (1) event/offer, (2) when/where or CTA, (3) details.
- One focal visual. Supporting type stays quieter.
- Safe margins: keep live text ≥ 0.5 in / 12 mm inside trim. If bleed is required, extend background 0.125 in / 3 mm past trim; never put type in the bleed.
- Contrast: body ≥ 4.5:1, large text ≥ 3:1. On photos or gradient bands, put type on a solid or scrim panel; do not rely on the image.
- Two fonts max. No decorative eyebrows, kickers, or fake 01/02 labels.

## Canva implementation (preferred for GUI editing)
1. Create a design at the exact size: e.g. A3 `297 × 420 mm`, US Letter, Instagram `1080 × 1350`, Story `1080 × 1920`.
2. Set document colors to the 3-4 locked tokens. Do not leave Canva default purple/blue.
3. Lock the pairing: display font for the headline, body font for details. Two families only.
4. Place one dominant visual (photo, illustration, or object). Crop; do not stretch.
5. Build the 3-tier stack: headline largest, logistics second, fine print last. Squint-test from thumbnail zoom.
6. Keep a safe margin guide. Align to a simple grid (usually 1 or 2 columns), not scattered boxes.
7. If type sits on a photo, add a solid band or ≥ 60% scrim and re-check contrast.
8. Leave the file editable: named pages, unlocked text the user must change, no flattened screenshot as the only deliverable.
9. Export PDF Print (with bleed if requested) and PNG for preview. Check that no text is clipped at the edge.

## HTML to PDF / PNG
Use a fixed canvas, print CSS, and Chromium/Playwright.

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Poster</title>
<style>
  @page { size: 297mm 420mm; margin: 0; }
  html, body { margin: 0; }
  .sheet {
    width: 297mm;
    height: 420mm;
    box-sizing: border-box;
    padding: 16mm;
    background: #173D36;
    color: #EAF5F1;
    display: grid;
    grid-template-rows: auto 1fr auto;
    gap: 8mm;
  }
  h1 { font: 700 64px/0.95 "Fredoka", sans-serif; margin: 0; max-width: 12ch; }
  .focal { width: 100%; height: 180mm; object-fit: cover; }
  .meta { font: 500 18px/1.35 "Nunito", sans-serif; }
</style>
<article class="sheet">
  <h1>Night market</h1>
  <img class="focal" src="stall.jpg" alt="" width="1200" height="1500">
  <p class="meta">Saturday 18:00 · Riverside Hall<br>Free entry</p>
</article>
</html>
```

Export:

```bash
# PNG at print-ish density (A3 at ~150 dpi ≈ 1754×2480; use 2x for sharper type)
npx --yes playwright screenshot --viewport-size=1123,1587 poster.html poster.png

# PDF with Chromium
chromium --headless --disable-gpu --print-to-pdf=poster.pdf --no-pdf-header-footer poster.html
```

Checklist before delivery:
- Canvas size matches the ask.
- No clipped text at 100% and at thumbnail.
- Bleed/safe zone respected if print.
- Contrast holds on photo/gradient bands.
- Stand-in photos labeled.
- User can edit the source (Canva link or HTML), not only a flattened PNG.
