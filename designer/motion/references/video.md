# Video / mograph

Load from `../guide.md`. Storyboard before rendering. Lock cuts and accents to `audio-map.json` and `lyrics.json` via `../scripts/export_cues.py`. Do not invent timings. If the video uses Blender cameras or 3D objects, also load [../../3d/guide.md](../../3d/guide.md).

## Timeline conversion

```
timeline = offset + (source_time - trim_start) / playback_rate
frame    = floor(timeline * fps + 0.5)
```

Convert each absolute boundary independently. Never accumulate rounded durations. Support fractional fps such as `30000/1001`.

## Pacing by section

| Section | Motion |
| --- | --- |
| Intro / calm verse | Hold 2–4 bars. Slow drift. Reveal whole lyric lines. |
| Buildup / pre-chorus | Shorten holds (2 bars → 1 bar → 2 beats). Build tension. |
| Drop / chorus | Main cuts on downbeats. Accent selected beats. Higher contrast. Short word pops. |
| Bridge / breakdown | Reset composition. Reduce density and motion. |
| Outro | Lengthen holds. Settle to a readable final frame. |

Photosensitivity: never flash on every beat. Full-screen flashes stay under 3 per second.

## HyperFrames

```html
<div id="stage" data-composition-id="lyric" data-start="0" data-width="1920" data-height="1080">
  <audio data-start="0" data-duration="45" data-track-index="0" src="track.wav"></audio>
  <h1 id="line" class="clip" data-start="4.2" data-duration="3.1" data-track-index="1">first lyric line</h1>
</div>
```

- `data-start`, `data-duration`, `data-media-start`, `data-track-index` (Studio lane only). Stack with CSS `z-index`.
- Snap cuts within 70–100ms tolerance of the cue.
- Re-read saved HTML before editing so GUI timing survives.

```bash
npx hyperframes preview
npx hyperframes render -o lyric-cut.mp4
```

## Jitter / Lottie

Export `cues.csv` (cue ID, label, seconds, 30fps frame, 60fps frame). Lottie: `fr`, `ip`, `op` (`op` exclusive), `markers: [{"tm": frame, "cm": label, "dr": 0}]`.

Short mograph: lock boards, animate in Jitter MCP (`https://mcp.jitter.video`) or Lottie Creator MCP (`https://creator.mcp.lottiefiles.com/mcp`). Deliver a file the user can reopen. If the connector is missing, deliver HTML/CSS or Lottie JSON and name the skipped GUI step.

## Kdenlive

Inspect the connected MCP server: `D-Ogi/mcp-kdenlive` vs `mhbxyz/kdenlive-mcp`. Clip markers for beats. Timeline guides for sections. Export sections and downbeats by default, not every onset. Preserve the user's markers. Deduplicate same-frame markers.

Save and close the project before AI writes. Re-open, watch the cut, then render.

## Remotion

Use frame markers from `export_cues.py --format remotion --fps <n>`.

Check sync at the first line, a mid chorus, and the last line.
