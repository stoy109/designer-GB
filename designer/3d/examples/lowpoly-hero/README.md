# Low-poly web hero

Self-contained Three.js example for a dusk-workbench radio. Procedural meshes only; no binary assets.

Open [index.html](index.html) in a browser. Three.js loads from jsDelivr, so the first view needs network.

## Design tokens

| Token | Value | Role |
| --- | --- | --- |
| `--bg` | `#1B2430` | page field |
| `--surface` | `#243140` | canvas well |
| `--ink` | `#F2EDE4` | headlines and body |
| `--muted` | `#B7C0C8` | supporting copy |
| `--accent` | `#D9844A` | CTA and radio body |
| `--accent-ink` | `#1B2430` | text on accent |
| `--rim` | `#8FB7C9` | cool rim light |

Type: `"Fraunces"` for the headline, `"Source Sans 3"` for body. Measure stays under 65ch.

## Scene

- `WebGLRenderer` with `ACESFilmicToneMapping`, exposure `1.0`, `SRGBColorSpace`
- 3-point lighting: warm key with shadows, cooler fill, plus a rim/back light
- Camera distance recomputed from the bounding sphere on resize so portrait crops keep the radio
- Idle yaw runs only when `prefers-reduced-motion: no-preference`. A Pause control stops the loop. Reduced motion renders one still frame
- If WebGL fails, the HTML copy stays complete and the canvas well shows a static poster label

## Verify

```bash
bash "<skill-root>/scripts/render_check.sh" designer/3d/examples/lowpoly-hero/index.html ./shots
```

Open the 1440, 390, and 320 captures. Confirm the radio stays in frame, the headline is HTML, and reduced-motion (Playwright path) shows a still. Chrome fallbacks skip overflow and reduced-motion probes; report those missing checks.
