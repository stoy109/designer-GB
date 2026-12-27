# Web 3D

Load from [../guide.md](../guide.md) when the deliverable is an interactive canvas or a GLB on a page. Layout, type, and HTML stay in [../../web/guide.md](../../web/guide.md). Check installed `three`, R3F, and Drei versions before writing code. APIs move: in recent Three.js, `RGBELoader` is a deprecated alias of `HDRLoader`, and `Clock` is deprecated in favor of `Timer`.

## Renderer default

Three.js r188 `WebGPURenderer` is still experimental. Default to `WebGLRenderer` for landing pages and existing R3F/Drei stacks.

Choose `WebGPURenderer` + TSL only when the project needs GPU compute, very large particle counts, or one shader system for both backends. `ShaderMaterial`, `RawShaderMaterial`, `onBeforeCompile`, and the old `EffectComposer` are not supported there. Test with `forceWebGL: true`. If neither WebGPU nor WebGL 2 works, show the poster.

## Stack

- Vanilla Three.js for a static or non-React page. Do not add React just for one canvas.
- R3F when the site is already React. One persistent canvas. Lazy-load on the client. Reserve space with a fixed aspect ratio and a poster.
- Put continuous changes in `useFrame` through refs. Do not call React state every frame.
- `frameloop="demand"` when the scene changes only on interaction; call `invalidate()` after imperative changes. Pause when offscreen or when the tab is hidden.
- Drei: only what the scene needs (`useGLTF`, `Environment`, `Lightformer`, `ContactShadows`, `Html`, `Instances`, `PerformanceMonitor`). Prefer HTML overlays for important text.
- Post-processing: start without it. If needed, one composer and one or two effects; disable expensive effects on low-tier devices.

## Assets on the page

Configure the matching loaders: `MeshoptDecoder`, `DRACOLoader`, `KTX2Loader`. Self-host decoder files.

- Meshopt: default for web.
- Draco: when a geometry-heavy static mesh becomes meaningfully smaller and the decoder cost is acceptable. Compare sizes.
- WebP: smaller download, uncompressed GPU memory after decode.
- KTX2/Basis: stays compressed on the GPU. ETC1S for most color textures, UASTC for normals. Needs KTX-Software.

```bash
npx @gltf-transform/cli optimize scene.glb scene.web.glb --compress meshopt --texture-compress webp
npx @gltf-transform/cli optimize scene.glb scene.web.glb --compress meshopt --texture-compress ktx2
```

Use `InstancedMesh` for many copies. Merge static objects that share a material and never move independently.

## Starting budgets

Measure and adjust. Landing-page scene:

| Metric | Mobile | Desktop |
| --- | --- | --- |
| Initial 3D transfer (model + textures + environment, excluding JS) | ≤ 2 MB | ≤ 5 MB |
| Visible triangles | ≤ 100k | ≤ 300k |
| Draw calls | ≤ 50–80 | ≤ 100–150 |
| Texture size | 512–1024 px | 1024–2048 px |
| Device pixel ratio | 1–1.5 | 1–2 |
| Frame-rate target | stable 30–60 fps | 60 fps |

A 2048×2048 RGBA8 texture is about 16 MiB of GPU memory before mipmaps. Test on a mid-range phone or with CPU throttling. A desktop screenshot is not a performance test.

## Fallbacks

- Render a poster from the same hero camera. It is the loading state, the no-JS state, and the fallback.
- Wrap the scene in an error boundary; use R3F `fallback`. Handle `webglcontextlost` and failed loads by restoring the poster.
- Honor Save-Data or very low capability by keeping the poster, optionally with a button to load the scene.
- Under `prefers-reduced-motion`, show the poster or a still. See [animation.md](animation.md).
- Pause control for any loop longer than five seconds. Canvas actions need an equivalent keyboard-accessible HTML control. Decorative canvases: `aria-hidden`.

Check 1440, 390, and 320 widths. The canvas must not cause horizontal overflow. Shared browser captures: `../../scripts/render_check.sh`.
