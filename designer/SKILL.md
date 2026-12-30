---
name: designer
description: >-
  Design, redesign, or critique visual work: web/UI, posters, social graphics,
  slides, Android Compose, motion/video/lyrics, and 3D/Blender/Three.js scenes.
  Use when asked to make a page, site, UI, poster, deck, or scene look good, or
  when the user says "desain", "skill designer", or "bikin UI".
---
# Designer

Resolve skill paths from the directory containing this root `SKILL.md`.
Linked files do not load automatically. Read `style-profile.md` now, every job.
Then read only the active harness file, the domain `guide.md` files this job needs, and the references named below.

## Harness
Before researching or using tools, identify the current harness from this session's instructions and available tools. Read only its file, once:
- Codex: [harnesses/codex.md](harnesses/codex.md)
- Claude Code: [harnesses/claude-code.md](harnesses/claude-code.md)
- Cursor: [harnesses/cursor.md](harnesses/cursor.md)
- OpenCode: [harnesses/opencode.md](harnesses/opencode.md)
- Antigravity (`agy`): [harnesses/antigravity.md](harnesses/antigravity.md)
- Other or unknown: [harnesses/other.md](harnesses/other.md)

## Token budget
- One question max, only if the answer changes the work.
- Research 2-4 references. Fetch once, write a 1-line takeaway, drop the page.
- Don't re-read files already read. Batch fixes, then render once per breakpoint.
- Edit in place. Chat stays short. Never trim design quality to save tokens.
- Work sequentially by default. Delegate only independent research or review when the user asks or the task is unusually large. Pass the brief, locked spec, and absolute paths. Wait for results.

## Workflow
1. **Context.** Brief, assets, `style-profile.md`. Mode: Persuade, Operate, Read, Experience. Redesign rebuilds from the design source. If the brief has no story, mood, or flow, ask one short question or propose one.
2. **Route.** Open the primary domain guide from the table. Mixed jobs keep that guide loaded and add supporting modules.
3. **References.** 2-4 from `references/catalog.md`, plus https://recent.design/ and https://60fps.design/. Never invent a source. Open attached screenshots and inspect them.
4. **Spec.** Fill `references/anti-slop-spec.md`, including the story and a background/texture plan. For 3D, add the fields in `3d/guide.md`. Wait for a lock unless the user said "build now." In a non-interactive or cloud run where the user requested a build and cannot answer, state the spec, then continue. If the user only asked for a proposal, stop after the spec.
5. **Build** the spec with that domain guide's steps. Use Figma, Canva, Jitter, or Slides if the requested tool is connected. Otherwise deliver HTML, `.pptx`, PDF, or another openable file and name the skipped step.
6. **Motion.** If the job animates, load `references/anti-slop-motion.md`. Also load `motion/guide.md` when motion, slides-in-motion, video, beat-sync, or lyric-sync is the job. Music-video jobs analyze every stem and storyboard from `events[]` in the audio map. Write `storyboard.json` for every music-video job. If `edits.json`, `handoff.json`, or scene notes exist, apply them with `motion/editor/apply_edits.py` before storyboarding or rebuilding; human edits win. If fills look like groove or average shot length is <~0.5 s across a section, stop and re-check the event map before rendering. When title and artist are known, analysis also tries a matching osu! chart as local timing data. Lyric videos also write a beat sheet so scenes follow each lyric line and the music, then preview chapter stills before the full encode. After encode, run `motion/scripts/qa_sync.py`. Builder agents run the lyric fetch chain themselves via `motion/scripts/align_lyrics.py` and keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.
7. **Critique.** Load `references/anti-slop-critique.md`. Web code also loads `references/web-checklist.md`.
8. **Verify.** 1440 + 390 (+320), keyboard/focus, reduced motion, contrast. For web, run `bash "<skill-root>/scripts/render_check.sh" <file.html|url> <project>/shots`, open the images, and critique what you see. The skill directory may be read-only; write renders to the project. Chrome/Chromium fallbacks capture first viewports only and skip card stepping, overflow probes, and reduced-motion; report those missing checks.
9. **Learn.** Propose a rule and reason for `style-profile.md`. Write it only after the user approves. Mark guesses "(inferred, confirm)".

## Capability missing

If a required tool is missing, stop that path, use the fallback, and name the skipped check. Never invent a tool result or skip verification in silence.

| Missing | Stop / fallback |
| --- | --- |
| Blender | Do not invent `bpy` output. If the job needs a scene or GLB, stop and report it. Otherwise deliver a still or HTML fallback and name the skipped Blender step. |
| Canva | Deliver HTML, PDF, or PNG and name the skipped Canva step. |
| Jitter | Do not claim a Jitter file. Use CSS/WAAPI or another available motion tool, and name the skipped Jitter step. |
| HyperFrames | Do not claim a HyperFrames render. Use the available video path, or stop if that render is the deliverable. |
| Figma | Do not invent frames. Build from the brief in HTML or the requested open format, and name the skipped Figma step. |
| Playwright / browser render check | If Chrome/Chromium exists, run that fallback and report skipped overflow, card-step, and reduced-motion probes. If no renderer exists, stop visual verify and report it. Do not claim those checks passed. |

## Routing

| Job | Load |
| --- | --- |
| Web pages, landing pages, dashboards, UIs | [web/guide.md](web/guide.md) |
| Posters, flyers, social graphics | [poster/guide.md](poster/guide.md) |
| Slide decks | [slides/guide.md](slides/guide.md) |
| Android Jetpack Compose UI | [android-compose/guide.md](android-compose/guide.md) |
| Motion: web, slides, video, audio beat/flow, synced lyrics | [motion/guide.md](motion/guide.md) |
| 3D scenes, Blender renders, interactive 3D | [3d/guide.md](3d/guide.md) |

Mixed jobs: load the primary surface guide, then add a supporting module when that medium is part of the deliverable. Examples: `web` + `3d` for a page with a real-time scene or rendered 3D asset; `web` + `motion` when motion is the thesis; `3d` + `motion` when a scene is beat-synced or scroll-directed.

## Delivery
Return absolute file paths, screenshot paths, and any check that could not run.

## Licenses
Credit fonts, images, icons, and 3D assets. Keep notices in `references/anti-slop.md` and `references/web-checklist.md`.
