#!/usr/bin/env python3
"""Render a page at several widths and report overflow / errors. Needs: pip playwright + chromium."""
import argparse, json, pathlib, sys

ap = argparse.ArgumentParser()
ap.add_argument("target"); ap.add_argument("outdir", nargs="?", default="shots")
ap.add_argument("--cards", action="store_true", help="story page: one shot per step")
ap.add_argument("--card-selector", default=".card")
ap.add_argument("--next", default="ArrowRight", help="key to advance a card")
ap.add_argument("--click", action="append", default=[], help="selector to click before shooting")
ap.add_argument("--wait", type=int, default=700, help="ms to settle after each step")
ap.add_argument("--rm-steps", type=int, default=3, help="with --cards: how many steps to shoot in reduced-motion mode")
ap.add_argument("--max-cards", type=int, default=30)
ap.add_argument("--scale", type=float, default=1, help="device scale factor; 1 keeps PNGs small for viewing")
ap.add_argument("--no-sheet", action="store_true", help="skip contact sheets")
a = ap.parse_args()
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("playwright is not installed. Use render_check.sh for the Chrome fallback.", file=sys.stderr)
    raise SystemExit(2)

url = a.target if "://" in a.target else pathlib.Path(a.target).resolve().as_uri()
out = pathlib.Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
sizes = [("1440", 1440, 900, "no-preference"), ("390", 390, 844, "no-preference"),
         ("320", 320, 640, "no-preference"), ("390rm", 390, 844, "reduce")]

OVERFLOW_JS = """(sel) => {
  const d = document.documentElement, out = {};
  const clipped = (el, axis) => {  // an ancestor clips this axis -> decorative bleed, not scrollable overflow
    for (let p = el.parentElement; p && p !== d; p = p.parentElement) {
      const o = getComputedStyle(p)[axis === 'x' ? 'overflowX' : 'overflowY'];
      if (o !== 'visible') return true;
    }
    return ['hidden', 'clip'].includes(getComputedStyle(d)[axis === 'x' ? 'overflowX' : 'overflowY'])
        || ['hidden', 'clip'].includes(getComputedStyle(document.body)[axis === 'x' ? 'overflowX' : 'overflowY']);
  };
  const hx = [];
  for (const el of document.body.querySelectorAll('*')) {
    const b = el.getBoundingClientRect();
    if (!b.width || !b.height) continue;
    if (b.right > innerWidth + 1 || b.left < -1) {
      const cs = getComputedStyle(el);
      if (cs.position === 'fixed' || cs.visibility === 'hidden' || cs.display === 'none') continue;
      if (clipped(el, 'x')) continue;
      hx.push(label(el));
      if (hx.length >= 5) break;
    }
  }
  if (hx.length) out.horizontal = hx;
  const c = document.querySelector(sel + '.on') || document.querySelector(sel);
  if (c && c.scrollHeight - c.clientHeight > 8) out.cardVerticalScroll = c.scrollHeight - c.clientHeight;
  return out;
}"""

LABEL_JS = """
  const label = (el) => (el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') +
    (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\\s+/).join('.') : '')).slice(0, 80);
"""

report = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    for name, w, h, rm in sizes:
        ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion=rm, device_scale_factor=a.scale)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        pg.goto(url); pg.wait_for_load_state("load")
        try: pg.evaluate("document.fonts && document.fonts.ready")
        except Exception: pass
        for sel in a.click: pg.locator(sel).first.click()
        pg.wait_for_timeout(a.wait)
        steps = 1
        if a.cards:
            if name == "390rm": a.max_cards = min(a.max_cards, a.rm_steps)
            steps = min(a.max_cards, pg.evaluate(f"document.querySelectorAll({json.dumps(a.card_selector)}).length") or 1)
        shots = []
        for i in range(steps):
            f = out / (f"{name}-{i+1:02d}.png" if a.cards else f"{name}.png")
            pg.screenshot(path=str(f)); shots.append(str(f.resolve()))
            ov = pg.evaluate("(() => {" + LABEL_JS + " return " + OVERFLOW_JS + "; })()", a.card_selector)
            if ov: print(f"{name} step {i+1}: {json.dumps(ov)}")
            if i < steps - 1:
                pg.keyboard.press(a.next); pg.wait_for_timeout(a.wait)
        if errs: print(f"{name}: errors {errs[:5]}")
        report[name] = {"shots": shots, "errors": errs}
        ctx.close()
    b.close()
if not a.no_sheet:
    try:
        from PIL import Image
        for name in ("1440", "390"):
            files = report.get(name, {}).get("shots", [])
            if len(files) < 2: continue
            ims = [Image.open(f).convert("RGB") for f in files]
            tw = 320 if name == "390" else 480
            ims = [im.resize((tw, round(im.height * tw / im.width))) for im in ims]
            cols = min(7, len(ims)); rows = -(-len(ims) // cols); th = ims[0].height
            sheet = Image.new("RGB", (cols * tw, rows * th), "white")
            for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
            f = (out / f"sheet-{name}.png").resolve(); sheet.save(f)
            print(f"contact sheet ({name}, card order left-to-right, top-to-bottom): {f}")
    except ImportError:
        print("PIL not installed: no contact sheet")
for k, v in report.items(): print(k, len(v["shots"]), "shots in", out.resolve())
