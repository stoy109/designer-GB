---
name: designer-codex
description: >-
  Use when Codex (OpenAI Codex CLI) is doing a visual job: web/UI, posters,
  slides, Android Compose, or cross-medium motion. Same routing as the main designer
  skill, with Codex render-check and sandbox notes.
---
# Designer (Codex)

If you are Codex, follow this file instead of `../SKILL.md`. Paths below are relative to this `codex/` folder. Share the style profile and references; do not copy them.

If the user's brief has no story, mood, or flow, ask one short question for it (or propose one) before building.

## 0. Load (mandatory, in this order)
1. Read `../style-profile.md` now, every job. Codex does not load it for you.
2. Route with the table below. Load **only** that domain skill. Open `../references/anti-slop.md` for the spec template (sec 2), motion gate (sec 3), or critique list (sec 4-5). Open `../references/web-checklist.md` only at critique of web code. Use `../references/catalog.md` when picking references.

## Routing

| Job | Load |
| --- | --- |
| Web pages, landing pages, dashboards, UIs | [../web/SKILL.md](../web/SKILL.md) |
| Posters, flyers, social graphics | [../poster/SKILL.md](../poster/SKILL.md) |
| Slide decks | [../slides/SKILL.md](../slides/SKILL.md) |
| Android Jetpack Compose UI | [../android-compose/SKILL.md](../android-compose/SKILL.md) |
| Motion: web, slides, video, audio beat/flow, synced lyrics | [../motion/SKILL.md](../motion/SKILL.md) |

## 1. Non-negotiables (from the style profile)
- The layout tells a story. Visual choices say something, not just look nice.
- Deliberate misalignment is a device. Never auto-fix an oddity in the user's files; ask.
- Headlines lead. The user controls headline line breaks.
- Expressive, word-meaning fonts over stiff ones.
- Motion must mean something. Subtle spring/easing matters.
- No decorative eyebrows, kickers, small top-corner labels, decorative 01/02 numbers, rules under headings, redundant captions.
- Facts come from the brief/data only. No invented stats, reviews, quotes, customers.

**Ban (anti-slop):** default purple/blue gradients, gradient-blob heroes, gradient text, emoji or Unicode glyphs as icons, glass/glow as decoration, centered-everything, Inter/Geist as the only voice, nested cards, same-size icon-tile card grids as page structure, hero-metric strips, slop diction (seamless, unlock, unleash, cutting-edge, world-class).

## 2. Workflow
1. **Context.** Read the brief, existing assets/tokens, `../style-profile.md`. Name the mode: Persuade, Operate, Read, Experience.
2. **Route, then references (2-4 real ones).** Use Codex's `web_search` tool if listed; for live pages run with `--search` or `web_search = "live"`. Write one line per reference. Never invent a source. Attached screenshots: open with `view_image`.
   - https://recent.design/
   - https://60fps.design/
3. **Direction spec.** Fill `../references/anti-slop.md` sec 2 plus the story the layout tells. Include a background/texture plan (sec 3). Wait for a lock unless the user said "build now" or this is `codex exec` (then state the spec, then build).
4. **Build** exactly the spec using the routed domain skill. HTML/CSS/JS locally; Figma via the Codex Figma plugin if connected. No Canva/Jitter/Slides connector in Codex: deliver a format the user can open (HTML, .pptx, PDF) and say which tool step was skipped.
5. **Critique** against sec 1 above + `../references/anti-slop.md` sec 4.
6. **Render and look (mandatory for web).** Run `scripts/render_check.sh <file.html|url> [outdir]` (sec 4). Open the shots with `view_image` and critique what you *see*. Fix, re-render once.
7. **Deliver.** Absolute file path, screenshot paths, and any check you could not run.
8. **Learn.** Propose a rule + reason for `../style-profile.md`. Write it only after the user approves.

## 3. Background / playful surfaces
If the brief or a reference is playful or busy, plan a per-section background system: patterns, doodles/stickers, big outline type, color blocks. Keep text readable. Busy background is allowed; generic purple gradient blobs are not.

## 4. Render check
```
scripts/render_check.sh page.html shots/
```
- Captures 1440x900, 390x844, 320x640, plus 390 reduced-motion. Add `--cards` for story/swipe pages, `--click SEL` / `--next KEY` to step.
- Prints unclipped horizontal overflow and page/console errors.
- Fallbacks: Playwright -> Chrome/Chromium `--headless --screenshot`. If none exist, say so and check overflow via DOM only.
- A still is not a motion review. Capture frames mid-transition when motion matters.

## 5. Codex specifics
- `codex exec` is read-only by default: run with `--sandbox workspace-write` to write files. Command network is off in workspace-write unless `[sandbox_workspace_write] network_access = true`.
- Skill dir may be read-only; keep render outputs in the project folder.
- Google Fonts need network at view time; download woff2 into the project if offline delivery matters.

## Token budget
- One question max. 2-4 references. Load one domain folder. Batch fixes, then render once per breakpoint. Edit in place.
- Chat: short, casual Jakarta Indonesian (gw/lu) when the user writes that way. Never trim design quality to save tokens.
