# Blender execution and verification

Load from [../guide.md](../guide.md) when building, checking, or exporting a Blender scene. Scripts are run, not read into context.

## Headless vs live MCP

| | `blender --background --python` | Blender MCP |
| --- | --- | --- |
| Best for | New scenes, batch import, optimization, export, repeatable renders | Editing a scene the user currently has open |
| Default | Yes, when there is no unsaved live scene | Only when that live scene exists |

1. If the user has unsaved work open, save a checkpoint copy, then use whichever MCP bridge is already connected. Discover tool names at runtime. Never reset the scene.
2. Otherwise write a scene script into the project and run headless `bpy`. Save outputs to new files.
3. Keep MCP bound to localhost. Community servers can execute arbitrary Python in the user's session.
4. Preserve the editable `.blend`. Re-read it before changing anything the user may have edited by hand.
5. Prefer `bpy.data` and `bmesh` over context-dependent operators. Use `--factory-startup` for clean new scenes, not when the job depends on user prefs or add-ons.

```bash
blender --background scene.blend --disable-autoexec --python-exit-code 1 \
  --python "<skill-root>/3d/scripts/blender_check.py" -- \
  --out ./review --views hero,front,side,back --export ./review/scene.glb
```

## `blender_check.py`

The script inspects evaluated meshes, triangle counts, materials, textures, bounds, unapplied scales, clip names, and authored lighting. It records a warning when the scene has no authored lights and no non-black world illumination, then may add temporary review fill lights that do not count as authored lighting. It renders `hero`, `front`, `side`, and `back` with temporary cameras, detects EEVEE (`BLENDER_EEVEE`, then `BLENDER_EEVEE_NEXT`), and falls back to Cycles CPU. It exports GLB with +Y Up, parses the GLB JSON chunk, reimports the file in Blender, and does not save over the source `.blend`. It prints a compact JSON summary and exits nonzero on hard failures (no meshes, missing textures, empty bounds, failed render or export, or missing exported mesh/node/clip names).

Open the PNGs. Compare them with the reference. A still is not a lighting check if you only rendered Workbench.

Supported here: Blender 4.x identifiers. Blender 5.0 restored `BLENDER_EEVEE`; the script tries both.

## Export

1. Work in meters. Apply scale on a copy. Keep meaningful pivots. Remove hidden geometry. Share materials.
2. Use Principled BSDF. Bake unsupported procedural shaders to textures or vertex colors, or recreate them in Three.js.
3. Export an uncompressed master GLB from Blender (+Y Up). Blender is Z-up.
4. Optimize a delivery copy with glTF-Transform. Do not reimplement compression in the skill.

```bash
npx @gltf-transform/cli inspect scene.glb
npx @gltf-transform/cli optimize scene.glb scene.web.glb --compress meshopt --texture-compress webp
```

Preserve named nodes, pivots, and separate moving parts. Joining or flattening during optimize can destroy animation hierarchy.

Round-trip: reimport the GLB into a clean scene and, for web jobs, into the browser. Check scale, axes, normals, materials, and clip names.

## Review loop

Match the camera first, block silhouettes, then secondary detail, materials, and lighting. After each render, list at most five gaps, fix, and stop after three passes. Save before executing code in a live session. Work on a copy. Keep modifiers until export.

## Credits

The reference-first loop, non-destructive copies, and export round-trip paraphrase [arjun988/blender-skills](https://github.com/arjun988/blender-skills) (MIT, Copyright (c) 2026 blender-skills contributors).
