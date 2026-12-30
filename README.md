# designer-GB

A design-partner agent skill plus style preferences.

The skill has one entry point: `designer/SKILL.md`. It loads `style-profile.md` every job, reads only the active harness notes, then opens the domain `guide.md` files the job needs. Nested domain files are guides, not extra skills.

```
designer/
├── SKILL.md                    # sole skill entry: workflow + routing
├── style-profile.md            # the user's taste profile
├── scripts/
│   ├── render_check.sh
│   └── render_check.py
├── harnesses/                  # Codex, Claude Code, Cursor, OpenCode, Antigravity, other
├── references/
│   ├── anti-slop.md            # phase index + license credits
│   ├── anti-slop-spec.md       # spec, before build
│   ├── anti-slop-motion.md     # motion gate, when animating
│   ├── anti-slop-critique.md   # critique and render verify
│   ├── web-checklist.md        # web-code audit
│   ├── catalog.md              # live reference catalog
│   └── style-profile.template.md  # blank starter for a new profile
├── web/
│   ├── guide.md
│   └── references/             # kinetic, tactile, precision, spatial recipes
├── poster/guide.md
├── slides/guide.md
├── android-compose/guide.md
├── motion/
│   ├── guide.md                # cross-medium motion router
│   ├── references/             # web, slides, video, audio, lyrics, stems-backends
│   ├── editor/                 # portable chart + storyboard editor (serve.py, apply_edits.py)
│   └── scripts/                # analyze_audio, osu_charts, align_lyrics, export_cues, qa_sync, optional review helpers
└── 3d/
    ├── guide.md                # 3D router
    ├── references/             # assets, blender, look, animation, web-3d
    ├── scripts/blender_check.py
    └── examples/lowpoly-hero/  # procedural Three.js web hero
```

## Routing

| Job | Guide |
| --- | --- |
| Web pages, landing pages, dashboards, UIs | [designer/web/guide.md](designer/web/guide.md) |
| Posters, flyers, social graphics | [designer/poster/guide.md](designer/poster/guide.md) |
| Slide decks | [designer/slides/guide.md](designer/slides/guide.md) |
| Android Jetpack Compose | [designer/android-compose/guide.md](designer/android-compose/guide.md) |
| Motion: web, slides, video, audio beat/flow, synced lyrics | [designer/motion/guide.md](designer/motion/guide.md) |
| 3D scenes, Blender renders, interactive 3D | [designer/3d/guide.md](designer/3d/guide.md) |

Web work then loads one recipe: `designer/web/references/kinetic.md`, `designer/web/references/tactile.md`, `designer/web/references/precision.md`, or `designer/web/references/spatial.md`.

Mixed jobs keep the primary surface guide loaded and add a supporting module, for example `web` + `3d` or `web` + `motion`.

`designer/motion/` routes one medium at a time. CLI scripts under `designer/motion/scripts/` write compact `audio-map.json` and cue exports; do not paste full JSON into chat. The portable editor lives in `designer/motion/editor/`: `python3 designer/motion/editor/serve.py <project_dir>`.

## Install

Clone the repository and link the skill into the shared skills directory. Claude Code also needs a link in its own skills directory.

```bash
git clone https://github.com/stoy109/designer-GB.git ~/.local/share/designer-GB
mkdir -p ~/.agents/skills ~/.claude/skills
ln -s ~/.local/share/designer-GB/designer ~/.agents/skills/designer
ln -s ../../.agents/skills/designer ~/.claude/skills/designer
```

If either destination already exists, save any changes to its `style-profile.md` and move the old installation aside before linking. `~/.agents/skills/designer` is the shared install. It replaces copies under the deprecated Codex path `~/.codex/skills/designer`. Do not create extra links for Codex, Cursor, OpenCode, Antigravity, Copilot, or Devin by default.

| Harness | Invoke |
| --- | --- |
| Codex | `$designer` |
| Claude Code | `/designer` |
| Cursor | `/designer` |
| OpenCode | `@designer` |
| Antigravity (`agy`) | `/designer` |

GitHub Copilot, Devin (formerly Windsurf), and Kiro CLI 3.7.1+ also read `~/.agents/skills/`. Antigravity App and CLI: [designer/harnesses/antigravity.md](designer/harnesses/antigravity.md).

To use the skill in a cloud agent, commit a copy of `designer/` to the project's `.agents/skills/designer`. For Claude Code cloud sessions, also add `.claude/skills/designer` as a relative symlink to `../../.agents/skills/designer`.

Optional `AGENTS.md` line for projects that should always use the skill for visual tasks: "For visual design tasks, read and follow the designer skill at `~/.agents/skills/designer/SKILL.md`." Claude Code users who already have `CLAUDE.md` can import `@AGENTS.md`.

### Style profile: two install paths

The live taste file is `style-profile.md` next to `SKILL.md`. Pick one path after the skill is installed.

**Option A — Use the included `style-profile.md` (starter taste preset)**

Install or copy `designer/` as-is. The included starter style profile is the repo's curated default taste. Start immediately; the skill reads that file every job and keeps updating it from the user's reactions.

**Option B — Start from scratch (build your own style profile)**

Replace the included starter with the blank template, then kick off a first run so the agent can fill the profile from the user's reactions and references.

```bash
# Shared home install
cp ~/.agents/skills/designer/references/style-profile.template.md ~/.agents/skills/designer/style-profile.md

# Project / cloud install
cp .agents/skills/designer/references/style-profile.template.md .agents/skills/designer/style-profile.md
```

If the home install is a symlink to a clone, that copy writes through to the clone. Copy `designer/` into `~/.agents/skills/designer` instead when the profile should stay private to that install.

First-run prompt, pick one:

```text
Use the designer skill. Here are 2–3 reference sites and moods I like: [paste links or moods]. Fill style-profile.md from my reactions, then show one sample.
```

```text
Use the designer skill. Show 2–3 distinct visual directions for [this job] so I can react. Fill style-profile.md from what I like and reject.
```

Always-loaded files stay small: the router, the active harness file, then the domain guides the job needs. Load `references/anti-slop-spec.md` at spec, `references/anti-slop-motion.md` only when animating, and `references/anti-slop-critique.md` before delivery. `references/anti-slop.md` is the phase index and license notice. `references/web-checklist.md` loads only for web-code critique. Keep the license credits in those two files.

Worked 3D web hero: [designer/3d/examples/lowpoly-hero/](designer/3d/examples/lowpoly-hero/README.md).

Repo checks: `python3 scripts/validate_repo.py`.

`style-profile.md` is the user's taste. Read it every job. Preserve local edits before replacing an old install.

`designer/scripts/render_check.sh` is the local headless render check (1440/390/320 + reduced-motion; `--cards` for story pages).

## How to prompt (give it a story)

A bare ask like "make a landing page for X" gives safe, generic output (split hero, stacked sections). Results get good when the brief carries the story: who it's for, the moment and mood, what the user should feel, and how the experience should unfold while scrolling or interacting.

- Story/concept: what this is, and what moment it lives in
- Mood: time of day, setting, textures, sound
- Hero moment: the one thing that should carry the page
- Flow: what happens as you scroll or click, step by step
- Constraints: platform (desktop and mobile), fonts or palette if any, what to avoid

Before/after, fictional radio-for-the-ride-home site "Frekuensi Pulang":

- Flop: "Make a free design in Figma using the designer skill."
- Better: "It's a radio. Show a photo of the radio in the background behind a rainy car window. As you scroll down, a 3D radio appears in the centre; when you search frequencies, the radio and the matching broadcast archive move together, so the page tells its story by scrolling instead of a static wall of sections. Mood: cozy, chill, retro night commute."

The second version produced a far stronger result: the radio became the hero, and the mood stayed consistent.

Iterate with story-level feedback ("the archive breaks the night mood") rather than only pixel fixes.

## Credits

This template paraphrases and condenses rules from:

- [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) (tasteskill 2.6.0), MIT License, Copyright (c) 2026 Leonxlnx
- [Impeccable](https://impeccable.style) / [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache License 2.0, Copyright 2025 Paul Bakaus. Impeccable started from Anthropic's frontend-design skill. Its iOS and Android references are distilled from ehmo/platform-design-skills (MIT).
- [emilkowalski/skills](https://github.com/emilkowalski/skills), MIT License, Copyright (c) 2026 Emil Kowalski
- [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines), MIT License, Copyright (c) 2025 Vercel Labs. The web checklist uses the snapshot in [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) `skills/web-design-guidelines/references/command.md`.
- [Dionisselami/thinkui](https://github.com/Dionisselami/thinkui) `thinkui-anti-slop` skill, MIT License, Copyright (c) 2026 Dionis S.
- [arjun988/blender-skills](https://github.com/arjun988/blender-skills), MIT License, Copyright (c) 2026 blender-skills contributors. The 3D module paraphrases production checklists from that pack and does not copy its style stubs.

The MIT copyright notices above must be kept when this file is copied. The Apache 2.0 portions are used under that license; see the Impeccable `LICENSE` and `NOTICE.md` for terms. This is a short derived workflow, not a substitute for those projects or their scripts.
