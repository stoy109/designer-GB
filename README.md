# designer-GB

A design-partner agent skill plus style preferences.

Copy the `designer/` folder into `~/.claude/skills/` or the harness's skills dir, or reference `designer/SKILL.md` from `AGENTS.md`.

- `SKILL.md`: the workflow + token budget (always loaded, ~1k tokens). If you are Codex (OpenAI Codex CLI), follow `codex/SKILL.md` instead.
- `style-profile.md`: the user's taste profile (read every job, keep updating it)
- `references/anti-slop.md`: spec template, motion rules, critique list, render checks (loaded only when needed). Keep its license credits.
- `references/web-checklist.md`: a11y, forms, type, images, and chrome checks for web code (loaded only at critique / web-code audit). Keep its license credits.
- `codex/SKILL.md`: Codex-tuned instructions that reuse the same style profile and references. Not a separate skill (no frontmatter).
- `codex/scripts/render_check.sh`: local headless render check (1440/390/320 + reduced-motion; `--cards` for story pages).

## Credits

This template paraphrases and condenses rules from:

- [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) (tasteskill 2.5.1), MIT License, Copyright (c) 2026 Leonxlnx
- [Impeccable](https://impeccable.style) / [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache License 2.0, Copyright 2025 Paul Bakaus. Impeccable started from Anthropic's frontend-design skill. Its iOS and Android references are distilled from ehmo/platform-design-skills (MIT).
- [emilkowalski/skills](https://github.com/emilkowalski/skills), MIT License, Copyright (c) 2026 Emil Kowalski
- [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines), MIT License, Copyright (c) 2025 Vercel Labs. The web checklist uses the snapshot in [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) `skills/web-design-guidelines/references/command.md`.
- [Dionisselami/thinkui](https://github.com/Dionisselami/thinkui) `thinkui-anti-slop` skill, MIT License, Copyright (c) 2026 Dionis S.

The MIT copyright notices above must be kept when this file is copied. The Apache 2.0 portions are used under that license; see the Impeccable `LICENSE` and `NOTICE.md` for terms. This is a short derived workflow, not a substitute for those projects or their scripts.
