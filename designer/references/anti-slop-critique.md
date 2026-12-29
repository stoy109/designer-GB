# Anti-slop critique

Load before delivery. Web-code audits also load [web-checklist.md](web-checklist.md).

## 4. Anti-slop critique checklist

Walk the built work, not the intention. A clean linter is a floor, not a pass.

**Ban**

- Decorative eyebrow, kicker, or pill above a heading (the heading carries its own weight)
- Nested cards; same-size icon-tile + heading + text cards as the page structure
- Invented facts, reviews, customers, or metrics; unlabeled stand-in or example data
- Gradient text; glass and glow used as decoration; colored side-stripe >1px on a card
- Emoji or Unicode glyphs as the icon system; a drawn fake of a real logo
- Copy residue (lorem, `{{tokens}}`, chatbot leftovers) and slop diction (seamless, unlock, unleash, cutting-edge, world-class, next-generation, and stock lines of that family)
- The page calling itself honest, thoughtful, or intentional

**Refuse unless the locked brief earns them**

- Inter or Geist as the only voice; italic serif display as a default editorial shortcut
- Purple-to-blue / cyan-on-dark / cream-beige reached for by reflex
- Hero-metric strip (big number, small label, supporting stats)
- Numbered section labels (01 / 02 / 03) when sequence is not the point
- Hard offset shadow, decorative grid or stripe background, radial spotlight halo
- System display faces (Impact, Arial Black) as the display voice
- A 1px hairline plus a wide soft shadow on the same card (pick one)
- Fade-in on every section; everything asking for attention at once

**Also check**

- First screen states what is offered and what to do next
- Hierarchy readable in a squint test: one lead, then support
- Body measure, wrapping (`text-wrap: pretty` / `balance`), no overflow, no skipped heading levels
- Line breaks follow sense: no lone word on a heading's last line, no name, number + unit, or quantity split across lines. Try another break or move a column edge before shrinking the type. A line break the user set wins
- Icons: one family and one style per project, same grid and stroke weight, one colour (ink or accent); colour belongs to real logos only. Check them at 16 and 24 px on light and dark grounds
- Contrast: body ≥4.5:1, large text and controls ≥3:1; no gray text on a colored surface (tint it); buttons and their labels keep contrast on gradient or photo bands
- One type scale, one button family, one radius scale, one elevation system
- Copy in the product's language; controls name the action; errors name the problem and the recovery
- Browser chrome is designed: focus ring, selection, caret, scrollbar, underline offset, tabular nums
- Worst-case data: long names, empty states, huge counts, missing images

## 5. Render and verify

Look at the rendered result at the sizes it ships. Batch what one look shows, then look again. Do not screenshot after every tweak. A single still is not a motion review. For a music video or beat-synced encode, inspect chapter preview stills and adjacent motion-pair frames before the full render, then verify extracted frames and `ffprobe` on the finished MP4. Confirm zero right-edge text clipping, zero awkward single-word orphan wraps, no underline on floating lyrics (paper underlines clear descenders), readable opening titles, clean mirrored text if the frame uses water or floor reflections, no flat 2D chapter wipes, and no static centered karaoke-subtitle lyrics where only word color changes across adjacent frames. For a lyric video, also confirm every lyric keyword assigned a visual beat is on screen, no scene or camera hold exceeds ~8–10s or 2 lyric lines, no camera move exceeds ~30% of runtime, chorus repeats restage rather than replay, a recurring subject performs lyric actions, and split-word hook punches (for example `SUN` + `SHINE`) render every part before the next line. Verify punches by frame-sampling at each punch timestamp. Confirm the event table covers every stem, and every high-density event (>= 8 onsets in 2s, or a stem RMS spike while others drop) has a matching visual change. Sample frames at those timestamps. Count layout distribution: no layout over ~25% of runtime or more than 3 consecutive beats unless a repeated hook or chorus echoes an earlier occurrence. Each section introduces at least one composition unused in the previous section. In cut-voice, stutter, or burst passages, sample frames at each chop timestamp and confirm >= 1 hard cut per chop; glitch, slice, or RGB-split may accent the cut, and lyrics stay readable after about 2–3 frames. List every drum-burst hit, burst release, gap, gap-following hit, and untranscribed-vocal event and confirm a scene-cut-level visual hit within ±1 frame of each; report misses. A burst hit or release needs a hard cut or full composition change. Count a hit only when mean abs frame difference is `>= max(12, 3x the median of the surrounding 1s)` on a 0–255 scale, or SSIM drops by the same scale. Pulses, recolors, and ~1.0 mean abs diffs are misses. Burst release follows the first downbeat or strong transient after the last hit, not the lyric-line end. Run `motion/scripts/verify_visual_hits.py` and keep misses in the QA report. Untranscribed chops use abstract glyphs or scramble text, never invented words. Plot or tabulate visual change rate against the combined energy curve. Flag any section where energy is in the top 25% but the visual change rate is below one per beat, or where one composition is held for more than about 4s during high energy. Frame-sample the drop downbeats and confirm each lands on motion, not a held frame. Confirm shatter, explosion, palette flip, and burst frames sit within ±1 frame of each detected drop downbeat; an impact fired on a lyric-section boundary or guessed bar line fails. After encode, run `ffmpeg` `mpdecimate` or a frame-diff across the render and flag any run of identical or static frames longer than about 0.25s where the audio energy is not near-silent, especially at drop downbeats. Holds are allowed only inside detected audio silences or `gaps`, and they must be shorter than the gap. Reject repeating corridors or scrolling layers that jump, teleport, or pop: even with one lattice pitch, a nearest post, string light, arch, or pole culled at a hard near-clip while still inside the viewport is a 1-frame pop every loop period. Those props must leave the viewport fully before culling, or fade alpha smoothly to 0 over a near-clip fade band before removal.

- Desktop and a phone width at minimum (1440 and 390 are a good pair). Also an intermediate width if the layout changes there. Check 320 for overflow, and at 320 again with a larger browser font size (text zoom) for broken numbers, clipped labels, and a page that grows wider.
- For web, run `bash "<skill-root>/scripts/render_check.sh" <file.html|url> <project>/shots`. Add `--cards` for story or swipe pages, `--click SEL` or `--next KEY` to step. Open the PNGs. Playwright captures 1440x900, 390x844, 320x640, and 390 reduced-motion, and prints overflow plus page/console errors. Chrome/Chromium fallbacks capture first viewports only, with no card stepping, overflow probe, or reduced-motion; report those missing checks.
- Google Fonts need network at view time. Download woff2 into the project if offline delivery matters.
- Walk the real path with pointer and keyboard. Confirm hover, focus, active, disabled, loading, empty, and error.
- Confirm reduced-motion and no-JS: the page stays complete and nothing stays hidden.
- Confirm tap targets on phone (about 44px, with space around them) and that hover motion is not required to use the control.
- Pictures are not stretched, and crops keep the subject on phone widths. On phones, check that related small text (heading + explanation, label + value) stays grouped, not scattered.
- Theme the default browser surfaces. Check text on images and overlays, not only on flat color.
- Fix overflow, overlap, broken animation, contrast, and missing states before calling the work done. Report stand-ins and any check you could not run.

If the user later corrects the work, turn each correction into a class-level rule with the user's reason (mark a guessed reason as inferred and confirm it). Propose the rule, then write it into the style profile or DESIGN.md only after the user approves. A mechanical check beats a vague sentence. Do not add rules the user did not express.

License credits: [anti-slop.md](anti-slop.md).
