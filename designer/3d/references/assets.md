# 3D assets and licenses

Load from [../guide.md](../guide.md) when the job needs models, HDRIs, textures, or kitbash. Do not bundle third-party assets into this skill repo.

## Priority

1. The user's own assets.
2. Free low-poly kits with a license you have actually read.
3. Procedural primitives and kitbash.
4. Other licensed downloads.

Paid or generated assets only when the user asks. Do not sculpt a complex organic character from scratch; reuse a rigged low-poly character or a simple stylized stand-in.

## Sources

| Source | License | Use |
| --- | --- | --- |
| [Kenney](https://www.kenney.nl/support) | Game assets are CC0. Attribution not required. Do not use the Kenney logo separately. | Consistent modular kits. |
| [Quaternius](https://quaternius.com/license.html) | Updated 28 August 2026: free personal and commercial use, no credit required, **no resale or redistribution of the assets themselves**, even modified. Earlier downloads keep the license in effect when obtained. | Cohesive low-poly packs and animated characters. Never label a current download CC0 without checking that pack. Do not commit these files to a public repo. |
| [Poly Pizza](https://poly.pizza/) | Per-model Creative Commons. The downloader is bound to the license at download time. Mix of CC0 and CC-BY. | Search individual low-poly models; filter by license. |
| [Sketchfab](https://sketchfab.com/developers/download-api) | Each downloadable model has its own license. Downloads need authentication. | Filter to downloadable CC0 or CC BY. Skip NC, ND, and unclear licenses. Avoid SA unless sharing terms are acceptable. |
| [Poly Haven](https://polyhaven.com/license) | All assets CC0. The live API has separate terms asking software to identify the source. | HDRIs, textures, some models. Many models are denser than a low-poly scene needs. |

## Credits file

Keep a project-level `assets-credits.json` (or add to the project's existing credits) with title, author, source URL, license, license URL, download date, and modifications. Show CC BY credit where the work is published.

## Kitbash

- Choose one pack or a few compatible packs.
- Work in meters. Put pivots on the ground or at the hinge.
- Unify the palette through shared materials or vertex colors.
- Vary repeated objects with a fixed random seed.
- Keep separate emissive materials so animating one light does not blow out the whole object.

## Credits

Production habits here paraphrase [arjun988/blender-skills](https://github.com/arjun988/blender-skills) (MIT, Copyright (c) 2026 blender-skills contributors).
