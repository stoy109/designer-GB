# Codex

- Invoke explicitly with `$designer` when the task is visual. Starting with Codex CLI 0.176.0, the initial skill list contains only names and locations by default, so a natural-language request may miss the skill unless the user names it or `AGENTS.md` points at it.
- Optional project or global `AGENTS.md` line: "For visual design tasks, read and follow the designer skill at `~/.agents/skills/designer/SKILL.md`."
- Install at `~/.agents/skills/designer`. That path replaces the deprecated `~/.codex/skills/` location. After preserving local `style-profile.md` edits, remove stale duplicates from the legacy directory.
- Research with the available web search tool. Local search is cached by default; live search requires the user to launch with `--search` or set `web_search = "live"`. Do not change the user's configuration.
- Open attached images and rendered screenshots with `view_image`. The CLI and IDE have no built-in browser; use `scripts/render_check.sh`. For music-video work, inspect chapter preview stills and motion-pair frames the same way before the full encode, including lyric clipping, orphan wraps, mirrored text, lyric-keyword beats, hold duration, camera-move mix, split-word hook punches sampled at each punch timestamp, and high-density stem events sampled at those timestamps. If supplied analysis omits any stem file in the folder, analyze the missing stems before designing. Do not trust partial analysis.
- `codex exec` is read-only by default. Writing requires `--sandbox workspace-write`. Command network access is off in `workspace-write` unless `sandbox_workspace_write.network_access = true`. `--full-auto` is not supported.
- The installed skill directory, including project `.agents/`, may be read-only. Write renders and deliverables to the project. If a style-profile update is approved but blocked, return the proposed rule to the user.
- Use Figma, Canva, Jitter, HyperFrames, Blender, Slides, or other design tools only if their MCP or plugin tools are available in this session. If a required tool is missing, follow the capability matrix in the root `SKILL.md`.
- If a command is blocked, request approval through the normal permission flow when available; otherwise use a fallback and report the limitation.
- Delegate only when the shared workflow calls for it. State the split, the expected return, and wait for all results.
