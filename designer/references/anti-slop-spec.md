# Anti-slop spec

Load at spec, before build. Do not load the motion or critique files yet.

Generic template. The brief and any locked identity win over these defaults, except lines marked **Ban**. Do not redirect a clear brief toward your own taste.

## 1. Pre-design checklist

Do this before choosing colors or writing markup.

- Read what already exists: product facts, incumbent UI, tokens, and the user's style profile. A missing design doc does not make the work greenfield if a coherent look already lives in the work.
- Name the surface mode from the surface, not the product: **Persuade** (landing, campaign), **Operate** (app, dashboard, settings), **Read** (docs, article), **Experience** (portfolio, showcase). A tool's marketing page is still Persuade.
- Refinement keeps identity, behavior, copy, and everything outside scope. Redesign keeps product truth and function, treats the old look as evidence, and replaces the visual world. Do not split the difference.
- Ask only what will change the work: who must act or what task they complete, what success looks like, what must stay untouched, what would make a polished result feel wrong. Do not ask for CSS values. Do not invent a look inside the questions.
- Research real references. Study structure, type, palette, and motion. Do not copy a reference's code, copy, images, or signature device.
- Facts come from the brief and the user. No invented reviews, quotes, customers, metrics, addresses, or origin stories. Label stand-in photos and example data as stand-ins.
- If the user did not say "build now," propose the direction spec and wait for a lock.

## 2. Direction spec

Write this in the open, then build exactly this. One world, not a mood board.

```
Name:
Mode: Persuade | Operate | Read | Experience
Job of this surface (one sentence):
References used (and what was taken from each):
Anti-references (what we will not repeat):

Palette (hex, each with a role):
  bg / surface / ink / muted / accent / accent-ink / border / focus / danger:
Type:
  display / body / mono (optional): family, weights, fallback
  roles: display, heading, body, label, data
  body measure: 45–75ch (aim ~65ch)
  display max: 6rem; large-heading tracking around -0.02em, floor -0.04em
Spacing: base unit (prefer 4, not 8-only), and the rhythm (tight groups, generous separation; more space above a heading than below it)
Grid / edges: columns, gutter, max width, equal left and right content edges
Radius: scale (cards often 12–16px; pills only on small controls)
Elevation: one system, border or shadow, not both on the same card
Motion thesis: the one authored moment, plus what stays still
Background / texture plan: flat field, photo, pattern, or per-section system; how text stays readable
3D (only if the job uses a scene or rendered asset): story, hero shot, asset sources, camera, lighting
Music video (only if lyric or beat-synced): event table (time, stem, type, density) covering every stem; combined energy curve and section labels (intro, build-up, drop or peak, breakdown, outro); beat sheet (line or couplet → concrete nouns/verbs/emotions → visual beat, plus instrument / fx / dropout events); scenes follow each lyric line and vary with it; camera per beat; layout per beat from the lyric vocabulary with a runtime budget; hard cuts on each chop in cut-voice, stutter, or burst passages; build-up escalation; drop impacts on every kick and strong bass hit; big release visuals locked to the detected drop downbeat; no freeze while audio plays; chorus restage plan. Chapter mood is backdrop only.
States planned: default, hover, focus, active, disabled, loading, empty, error
Copy register: the product's language, not a house voice
Open facts / stand-ins still needed:
```

If the brief or a reference is playful or busy, plan a per-section background system: patterns, doodles/stickers, big outline type, color blocks. Keep text readable. A busy background is allowed. Generic purple gradient blobs are not.

Do not default to Inter or Geist, purple-to-blue or cyan-on-dark, cream/beige editorial, or a dark page with neon glow, unless the locked brief names them. Light or dark comes from the use scene, not the category. Use the fewest type families that make the hierarchy unmistakable.

On Operate and Read, ambition is precision and familiar patterns. On Persuade and Experience, commit to the world in every atom (nav, buttons, inputs, links), not only the hero.

License credits: [anti-slop.md](anti-slop.md).
