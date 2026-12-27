---
name: designer
description: >-
  Use for any visual job (web/UI, posters, social graphics, slides, Android
  Compose, motion across web/slides/video/audio/lyrics) or when asked to design, redesign, restyle, make a
  page/site/UI look good, or says "desain", "skill designer", "bikin UI".
  Routes to a domain skill after a short shared workflow.
---
# Designer

If you are Codex, follow `codex/SKILL.md`.

Load lazily. Read `style-profile.md` every job. After routing, load **only** the matching domain `SKILL.md` (and one web recipe if needed). Read `references/anti-slop.md` at spec, motion, and critique. Read `references/web-checklist.md` only for web-code critique. Use `references/catalog.md` when picking references.

## Token budget
- One question max, only if the answer changes the work.
- Research 2-4 references. Fetch once, write a 1-line takeaway, drop the page.
- Don't re-read files already read. Batch fixes, then render once per breakpoint.
- Edit in place. Chat stays short. Never trim design quality to save tokens.

## Workflow
1. **Context.** Brief, assets, `style-profile.md`. Mode: Persuade, Operate, Read, Experience. Redesign rebuilds from the design source.
2. **Route.** Open one domain skill from the table.
3. **References.** 2-4 from `references/catalog.md`, plus https://recent.design/ and https://60fps.design/. Never invent a source.
4. **Spec.** Fill `references/anti-slop.md` section 2, including the story. Wait for a lock unless the user said "build now."
5. **Build** the spec with that domain skill's steps.
6. **Motion.** Anti-slop section 3, or `motion/SKILL.md` when motion, slides-in-motion, video, beat-sync, or lyric-sync is the job.
7. **Critique.** Anti-slop section 4. Web code also loads `references/web-checklist.md`.
8. **Verify.** 1440 + 390 (+320), keyboard/focus, reduced motion, contrast.
9. **Learn.** After the user reacts, add a rule to `style-profile.md`. Mark guesses "(inferred, confirm)".

## Routing

| Job | Load |
| --- | --- |
| Web pages, landing pages, dashboards, UIs | [web/SKILL.md](web/SKILL.md) |
| Posters, flyers, social graphics | [poster/SKILL.md](poster/SKILL.md) |
| Slide decks | [slides/SKILL.md](slides/SKILL.md) |
| Android Jetpack Compose UI | [android-compose/SKILL.md](android-compose/SKILL.md) |
| Motion: web, slides, video, audio beat/flow, synced lyrics | [motion/SKILL.md](motion/SKILL.md) |

Mixed jobs: load the primary surface skill, then `motion/SKILL.md` only if motion is the deliverable.

## Licenses
Credit fonts, images, icons. Keep notices in `references/anti-slop.md` and `references/web-checklist.md`.
