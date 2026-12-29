# Claude Code

- Invoke with `/designer`. Personal skills live in `~/.claude/skills/designer`. A relative symlink to `~/.agents/skills/designer` is enough.
- Use `WebSearch` and `WebFetch` for references, `Bash` to run bundled scripts, and `Read` to inspect rendered images. Check individual screenshots if a downscaled image hides detail.
- Run scripts by the absolute path of this skill's directory.
- Use Figma, Canva, Jitter, HyperFrames, Blender, Slides, or other design tools through MCP only if they are connected. If a required tool is missing, follow the capability matrix in the root `SKILL.md`.
- Keep the design workflow in the main conversation. If delegating, give the subagent the brief, the locked spec, and absolute paths to the files it needs.
- If the conversation was compacted and details are missing, re-read the root skill and the active domain `guide.md` before continuing.
- Cloud sessions and Cowork do not read local `~/.claude/skills/`. Commit the skill into the project or sync it through the account.
- If `CLAUDE.md` already exists, import shared project notes with `@AGENTS.md` rather than duplicating the skill body.
- Builder agents run the lyric fetch chain themselves via `motion/scripts/align_lyrics.py`. Keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.
