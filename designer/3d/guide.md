# 3D

Load this file for Blender scenes, still renders, GLB assets, or interactive web 3D. Read `../style-profile.md` if needed. Spec uses [../references/anti-slop-spec.md](../references/anti-slop-spec.md). If the scene animates, load [../references/anti-slop-motion.md](../references/anti-slop-motion.md). Critique uses [../references/anti-slop-critique.md](../references/anti-slop-critique.md). Timing, easing, and reduced-motion policy come from [../motion/guide.md](../motion/guide.md). Page layout and HTML stay in [../web/guide.md](../web/guide.md). Worked web hero: [examples/lowpoly-hero/](examples/lowpoly-hero/README.md).

The scene needs a reason to be 3D: reveal structure, make a place, show an object from meaningful angles, or carry a story through space. Otherwise use CSS, a still, or a short pre-render.

## Tool choice

| Need | Choose |
| --- | --- |
| Stills, posters, slide renders, baking, kit assembly, GLB cleanup | Blender. Deliver WebP/PNG, a short video, or a GLB. |
| Interactive scene on a non-React or lightweight page | Three.js with `WebGLRenderer` |
| Interactive scene inside an existing React app | R3F + Drei |
| User wants a simple scene edited in a collaborative GUI | Spline, after checking current plan limits. Animations/events export only for Vanilla JS and React. |
| Cards, flips, layered parallax, extruded-looking type | CSS 3D (`perspective`, `preserve-3d`). Keep real DOM text. |
| 3D look on a performance-sensitive page with no interaction | Pre-rendered Blender still or short loop, plus a poster |

## Defaults

- Assets: the user's files, then free low-poly licensed kits, then procedural kitbash. Record licenses. Do not sculpt complex organic characters from scratch. When a lyric video uses a figure or object, a simple procedural low-poly or silhouette form is enough.
- Execution: headless `bpy` unless the user has an open scene with unsaved work. Then use the connected MCP bridge after saving a checkpoint copy. Never reset that scene. Discover MCP tool names at runtime.
- Web delivery: Three.js r188 `WebGPURenderer` is still experimental. Default to WebGL (Three.js or R3F) + `gltf-transform` (Meshopt or Draco, WebP or KTX2) + a poster fallback + `prefers-reduced-motion`.

## Workflow

1. Extend the locked direction spec with: scene story, hero shot, asset sources, camera, lighting, and whether the deliverable is a still, a GLB, or an interactive canvas. A lyric video also follows the beat sheet in [../motion/references/video.md](../motion/references/video.md), with scenes matching each lyric line.
2. Wait for a lock under the root rules.
3. Block out silhouettes and camera first. Then materials, lighting, and secondary detail.
4. Render review views. List at most five prioritized gaps. Fix. Stop after three passes.
5. Export a master GLB with +Y Up. Optimize a delivery copy. Reimport and check in the browser when the job is web.

## References

| Need | Load |
| --- | --- |
| Licenses, kitbash, credits | [references/assets.md](references/assets.md) |
| Headless Blender, MCP, `blender_check.py`, GLB export | [references/blender.md](references/blender.md) |
| Composition, cameras, lighting, materials, low-poly | [references/look.md](references/look.md) |
| Camera rigs, simple rigs, scroll and audio adapters | [references/animation.md](references/animation.md) |
| Three.js / R3F, WebGPU choice, budgets, fallbacks | [references/web-3d.md](references/web-3d.md) |
| Worked low-poly web hero | [examples/lowpoly-hero/README.md](examples/lowpoly-hero/README.md) |

Shared motion: [../motion/guide.md](../motion/guide.md). Shared web: [../web/guide.md](../web/guide.md).

## Credits

Checklists and production habits in this module paraphrase [arjun988/blender-skills](https://github.com/arjun988/blender-skills) (MIT, Copyright (c) 2026 blender-skills contributors): reference-first loop, non-destructive copies, shared materials, silhouette tests, export round-trip, and multi-angle QA. Style, genre, and mood stubs from that pack are not used. Art direction comes from the brief and `../style-profile.md`.
