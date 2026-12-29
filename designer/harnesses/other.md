# Other harnesses

Follow the root workflow using the equivalent tools available in this session. Run bundled scripts with the shell, using absolute paths to the skill directory. Open rendered images with an image-capable tool. If none exists, report that visual review was not done. If a permission blocks a step, use the harness's normal approval flow or a fallback. Do not change permission settings. If Blender, Canva, Jitter, HyperFrames, Figma, or a browser render check is missing, follow the capability matrix in the root `SKILL.md`. Builder agents run the lyric fetch chain themselves via `motion/scripts/align_lyrics.py`. Keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.

## GitHub Copilot

Project skills: `.github/skills/`, `.claude/skills/`, `.agents/skills/`. Personal: `~/.copilot/skills/`, `~/.agents/skills/`. Availability differs by surface. Do not assume a personal local skill exists in Copilot cloud.

## Windsurf / Devin Desktop

Devin Desktop and Devin CLI read `.agents/skills/` and `~/.agents/skills/`. Legacy `.windsurf/skills/` may still exist; prefer the shared path.

## Kiro CLI 3.7.1+

Shared `.agents/skills/` paths are documented for Kiro CLI 3.7.1 or later. Native `.kiro/skills/` wins name conflicts. Older Kiro surfaces may need a link in `~/.kiro/skills/designer`. Custom agents load skills only when listed in `resources`.

## Cloud agents

Commit a real copy of `designer/` to the project's `.agents/skills/designer`. For Claude Code cloud sessions, also add `.claude/skills/designer` as a relative symlink to `../../.agents/skills/designer`. Do not commit an absolute symlink to a home directory. Local `style-profile.md` edits must be copied into that project install if the cloud job should use them.
