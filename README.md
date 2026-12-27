# designer-GB

A design-partner agent skill plus style preferences.

The main skill is a lean router. It loads `style-profile.md` every job, then opens **one** domain folder. Each domain `SKILL.md` carries the implementation steps for that surface, so unused recipes stay out of context.

```
designer/
├── SKILL.md                    # router: workflow + which domain to load
├── style-profile.md            # the user's taste profile
├── references/
│   ├── anti-slop.md            # spec, motion gate, critique
│   ├── web-checklist.md        # web-code audit
│   └── catalog.md              # live reference catalog
├── web/
│   ├── SKILL.md
│   └── references/             # kinetic, tactile, precision, spatial recipes
├── poster/SKILL.md
├── slides/SKILL.md
├── android-compose/SKILL.md
├── motion/
│   ├── SKILL.md                # cross-medium motion router
│   ├── references/             # web, slides, video, audio, lyrics
│   └── scripts/                # analyze_audio, align_lyrics, export_cues
└── codex/
    ├── SKILL.md                # Codex router to the same domain skills
    └── scripts/                # render_check.sh / render_check.py
```

## Routing

| Job | Skill |
| --- | --- |
| Web pages, landing pages, dashboards, UIs | [designer/web/SKILL.md](designer/web/SKILL.md) |
| Posters, flyers, social graphics | [designer/poster/SKILL.md](designer/poster/SKILL.md) |
| Slide decks | [designer/slides/SKILL.md](designer/slides/SKILL.md) |
| Android Jetpack Compose | [designer/android-compose/SKILL.md](designer/android-compose/SKILL.md) |
| Motion: web, slides, video, audio beat/flow, synced lyrics | [designer/motion/SKILL.md](designer/motion/SKILL.md) |

Web work then loads one recipe: `designer/web/references/kinetic.md`, `designer/web/references/tactile.md`, `designer/web/references/precision.md`, or `designer/web/references/spatial.md`.

`designer/motion/` routes one medium at a time (web, slides, video, audio analysis, lyric sync). CLI scripts under `designer/motion/scripts/` write compact `audio-map.json` and cue exports; do not paste full JSON into chat.

If you are Codex, follow `designer/codex/SKILL.md`. It uses the same domain folders, style profile, and references.

## Install

Copy the whole `designer/` folder into the harness skills directory:

- Agents / generic: `~/.agents/skills/designer`
- Codex: `~/.codex/skills/designer`
- Claude: `~/.claude/skills/designer`
- OpenCode: `~/.config/opencode/skills/designer`

Or reference `designer/SKILL.md` from `AGENTS.md`.

Always-loaded files stay small: the router, then one domain skill. `references/anti-slop.md` loads at spec, motion, and critique. `references/web-checklist.md` loads only for web-code critique. Keep the license credits in those two files.

`style-profile.md` is the user's taste. Read it every job and keep updating it.

`codex/scripts/render_check.sh` is the local headless render check (1440/390/320 + reduced-motion; `--cards` for story pages).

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

The MIT copyright notices above must be kept when this file is copied. The Apache 2.0 portions are used under that license; see the Impeccable `LICENSE` and `NOTICE.md` for terms. This is a short derived workflow, not a substitute for those projects or their scripts.
