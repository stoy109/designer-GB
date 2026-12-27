# 3D look

Load from [../guide.md](../guide.md) when composing, lighting, or shading a scene. Camera *paths* live in [animation.md](animation.md). When and why the camera moves lives in [../../motion/guide.md](../../motion/guide.md).

## Composition

- Author the first frame as a shot: foreground, subject, background. Leave room for HTML text on web jobs.
- Asymmetry is fine when it is intentional.
- Ground objects with a floor, contact shadow, or baked shadow.
- Low-poly does not mean every surface is the same flat plastic. Give materials distinct roughness and value.
- Silhouette test: the subject should read as a solid shape at thumbnail size.
- Use at most one signature shader or post effect, tied to the story. Bloom only on elements that are actually emissive.

## Camera

- Perspective FOV in Three.js is vertical. Portrait viewports lose horizontal coverage; recompute framing on resize.
- Starting fit for a bounding sphere of radius `r`: `hFov = 2 * atan(tan(vFov / 2) * aspect)`, then `distance = r / sin(min(vFov, hFov) / 2)`, plus a margin.
- Author separate desktop and mobile compositions when the crop would otherwise hide the subject or the type.
- Keep near and far planes reasonably tight.

Lens by intent, as a starting point: wider for places and rooms, longer for product isolation. Check start, middle, and end of any move.

## Lighting and color

- Motivated light. One directional key with shadows, environment fill, rim or back light for separation.
- Web HDRI: 1K by default (512 px–1K on mobile); 2K only if the HDRI is the visible background. Self-host it. Drei `<Environment preset=...>` loads from an external URL; prefer local `files`, `Lightformer`, or `RoomEnvironment`.
- Generate PMREM once, assign `scene.environment`, dispose the generator. Set the visible background separately.
- One shadow-casting light, tightly fitted shadow camera, 1024–2048 px maps. On mobile, prefer baked or contact shadows.
- Three.js `WebGLRenderer` defaults to `NoToneMapping`. Set `ACESFilmicToneMapping` with exposure around 1, or compare AgX / Neutral when brand colors must stay closer. Set `outputColorSpace = SRGBColorSpace`.
- Color textures use sRGB. Normal, roughness, metalness, and AO maps stay linear.
- Blender AgX will not match the browser exactly. Compare the exported scene in the page.

Wattage and sample counts are scene-scale starting values, not universal rules.

## Materials

- Reuse master materials. Keep material counts inside the draw-call budget in [web-3d.md](web-3d.md).
- Metallic/roughness ranges should match the substance, not a default plastic.
- Wear masks are useful when the story needs age; skip them on a clean product shot.
- Separate emissive materials from structural ones.

## Low-poly

Flat or lightly smoothed shading, shared atlases, 256–512 px textures unless a hero surface needs more. Vertex colors are enough for many kits. Take general low-poly rules only; do not import a PS1/PS2 horror look unless the brief asks for it.

## Critique extras

In addition to [../../references/anti-slop-critique.md](../../references/anti-slop-critique.md):

- No centered primitive, constant rotation, neon bloom, free orbit, and black background as a default stack.
- OrbitControls only when inspecting the object is the task. Limit angles and zoom; do not trap page scroll.
- Headlines, nav, and essential information stay in semantic HTML.

## Credits

Lighting, camera, material, and low-poly checks paraphrase [arjun988/blender-skills](https://github.com/arjun988/blender-skills) (MIT, Copyright (c) 2026 blender-skills contributors).
