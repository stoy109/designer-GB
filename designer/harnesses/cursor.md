# Cursor

- Invoke with `/designer`. Cursor discovers `~/.agents/skills/` and project `.agents/skills/`. Nested `SKILL.md` files would be picked up as extra skills; this repo keeps a single root `SKILL.md`.
- Use the built-in browser for interactive checks, console errors, and accessibility. Use `scripts/render_check.sh` for consistent 1440 / 390 / 320 and reduced-motion captures, and open the resulting images.
- Use Figma, Canva, Jitter, HyperFrames, Blender, Slides, or other design tools only if they are available in this session. If a required tool is missing, follow the capability matrix in the root `SKILL.md`.
- In a Cloud Agent, local files and personal tools from the user's computer are unavailable. Use repository files and tools configured for the cloud, and attach screenshots or recordings to the result. `~/.agents/skills/` is not copied into the VM; commit the skill into the project for reliable cloud use.
- Work sequentially by default. Parallel subagents share the checkout unless isolated; do not let them edit the same files.
- Builder agents run the lyric fetch chain themselves via `motion/scripts/align_lyrics.py`. Keep looking for a TTML source for the video id before accepting a plain `lyrics.txt`.
