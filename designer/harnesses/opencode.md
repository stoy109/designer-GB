# OpenCode

- Load this skill with the `skill` tool using ID `designer`, or mention `@designer`. Read supporting files explicitly; their contents are not included automatically. Name exact relative paths.
- Use `websearch` and `webfetch` for references. Download binary assets with the shell when permitted; `webfetch` retrieves text only.
- Run `scripts/render_check.sh` with `shell`. Use `read` to inspect images; if the active model cannot view images, report that visual review was not done.
- Run dev servers in the background and stop them when verification finishes. Foreground `shell` has a short default timeout.
- MCP tools depend on the user's configuration. Check availability before using Figma, Canva, Jitter, Slides, or other design tools.
- Subagents run in the background in OpenCode v2. Wait for their results before continuing.
- Respect the active agent's permissions. If the Plan agent is active and the user wants implementation, ask the user to switch to Build.
