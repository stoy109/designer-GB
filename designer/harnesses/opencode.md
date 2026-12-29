# OpenCode

- Load this skill with the `skill` tool using ID `designer`, or mention `@designer`. Read supporting files explicitly; their contents are not included automatically. Name exact relative paths.
- Use `websearch` and `webfetch` for references. Download binary assets with the shell when permitted; `webfetch` retrieves text only.
- Run `scripts/render_check.sh` with `shell`. Use `read` to inspect images; if the active model cannot view images, report that visual review was not done.
- Run dev servers in the background and stop them when verification finishes. Foreground `shell` has a short default timeout.
- MCP tools depend on the user's configuration. Check availability before using Figma, Canva, Jitter, HyperFrames, Blender, Slides, or other design tools. If a required tool is missing, follow the capability matrix in the root `SKILL.md`.
- Subagents run in the background in OpenCode v2. Wait for their results before continuing.
- Respect the active agent's permissions. If the Plan agent is active and the user wants implementation, ask the user to switch to Build.
- Builder agents run the lyric fetch chain themselves via `motion/scripts/align_lyrics.py`. Keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.
