# Antigravity

- Invoke with `/designer` in the Antigravity App and Antigravity CLI (`agy`). The skill also auto-loads when the prompt matches, unless `disable-slash-command: true`.
- Workspace discovery prefers `.agents/skills/designer/SKILL.md` (`.agent/skills/` still works). Personal / cross-tool: `~/.agents/skills/designer/SKILL.md` and `~/.gemini/config/skills/designer/SKILL.md`. The CLI also scans `~/.gemini/antigravity-cli/skills/`.
- Remote sessions only see skills committed under `.agents/skills/` or personal skills uploaded in Customizations → Skills. Local-only machine installs are invisible there. Commit a copy of `designer/` to the project's `.agents/skills/designer` for remote work.
- Rules: workspace `.agents/rules/*.md`, `AGENTS.md`, and `GEMINI.md`; personal `~/.gemini/config/rules/*.md`, `~/.gemini/AGENTS.md`, and `~/.gemini/GEMINI.md`. MCP servers live in `mcp_config.json`.
- Open rendered images with an image-capable tool. Run `scripts/render_check.sh` for 1440 / 390 / 320 and reduced-motion captures. The installed skill directory may be read-only; write renders to the project. For music-video work, inspect chapter preview stills and motion-pair frames before the full encode, including lyric clipping, orphan wraps, and mirrored text.
- Use Figma, Canva, Jitter, HyperFrames, Blender, Slides, or other design tools only if their MCP tools are available in this session. If a required tool is missing, follow the capability matrix in the root `SKILL.md`.
