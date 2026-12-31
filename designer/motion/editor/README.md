# Chart and storyboard editor

Portable local editor for music charts and the shot list. Auto detection stays; this tool layers human fixes on top.

## Copy it elsewhere

Copy the whole `editor/` folder. It does not import files from outside itself. Fonts and licenses travel with it.

```bash
cp -R editor /path/to/anywhere/editor
```

## Run with the server

Python 3 stdlib only. No npm, no build step, no network.

```bash
python3 serve.py /path/to/project --port 5178
```

If you omit the project folder, the server shows a picker. Open `http://127.0.0.1:5178/`.

The project folder should contain `audio-map.json` and a master audio file (`master.wav` or another audio file). Optional: `stems/`, `storyboard.json`, `cues.json` / `remotion.json`, a preview `.mp4`.

The server reads and writes only inside that project folder. Writes are limited to `edits.json`, `charts.json`, `handoff.json`, `handoff-prompt.txt`, and `scene-notes.json`.

## No-server fallback

Open `index.html` in the browser (Firefox / Zen is fine). Drop the project folder or use the folder picker. File System Access API is not used. Save downloads `edits.json`. Export downloads `handoff.json`.

## Merge edits

```bash
python3 apply_edits.py /path/to/project
```

This writes `audio-map.merged.json`, `storyboard.merged.json`, `merge-report.json`, and `scene-notes.json`. It never overwrites `audio-map.json` or `storyboard.json`. Human edits win; conflicts are listed in the report.

`apply_edits.py` also accepts `handoff.json`. Charts are the source of truth for hits. Old event ops in `edits.json` are migrated onto chart notes once, then `merged.events` is rebuilt from the charts so the builder still sees `type`, `tags`, `chart_id`, `chart_tags`, and `lane_tag`. User deletions stay deleted.

## Music step

1. Open a project, or choose **New manual project** / **New auto project**.
2. A manual project keeps lyrics and one timing point (BPM and offset). It starts with no charts and no auto sections. An auto project loads detected charts, sections, and lyrics. Fills, gaps, and bursts stay as their own charts.
3. The Music tab is one horizontal timeline. Waveform and spectrum stay pinned at the top. Sections, lyrics, and bookmarks are reference rows. Each chart is a track. Each lane is a row inside that track.
4. Click a lane to place a note at the clicked time. Drag a note to move it. Shift-drag the end to make a hold. Drag empty lane space to marquee-select.
5. Switch to **Record**, play, and hit the lane keys shown on each row. Space stays play/pause. Stop, then quantize the take.
6. Fold a chart to a one-row summary. Hide, mute, solo, or delete a chart from the track header. Delete is undoable. With no charts, the empty-state card is the only chart chrome.
7. The inspector shows only the current selection: note fields, chart fields and lanes, or the project summary.
8. Use the Timing tab for timing points, tap BPM, the metronome, and bookmarks. Bar lines on the ruler come from those points.
9. Save writes `edits.json` and `charts.json`. Export JSON opens a checklist with one row per chart plus Sections, Lyrics, and Bookmarks.

## Scene

**Scene**: shots on the same timeline, inspector for intent / camera / effects, notes for the builder, optional synced preview.

## Handoff

**Export JSON** and **Copy prompt** open a layer checklist. The last choice is remembered. `handoff.json` records `export_layers` and `export_scope` (`edited` or `all`) and only includes the selected layers.

**Copy prompt** fills an editable prompt and saves `handoff-prompt.txt`. Paste that into a builder agent.

The user can also export the active chart as osu!mania `.osu`.

## Shortcuts

The Timing tab lists timing points: time, BPM, meter, and a note. Add a point at the playhead, edit it, nudge the offset by 1 ms, tap BPM, and check with the metronome. BPM changes are marked on the ruler. Bookmarks can be added, renamed, jumped to, and deleted in the same tab. Snap and the grid come from these timing points. Detected BPM and offset are prefilled and stay editable.

Space play/pause. Arrows seek. `Ctrl+B` bookmark. `Ctrl+Left/Right` jump bookmarks. `Ctrl+Up/Down` rate. Wheel scrolls tracks. `Alt+wheel` pans the timeline. `Ctrl+wheel` or pinch zooms. `Shift+1..5` snap. `A` or Enter places a note on the armed lane at the playhead. `I` / `O` set loop in and out on the beat. `L` toggles the loop. Drag the ruler to set a beat-snapped loop. Delete. `Ctrl+Z` / `Ctrl+Y`. `Ctrl+S` save. `1` Music, `2` Timing, `3` Scene.

Copy, cut, and paste keep relative timing. Chart notes keep lane and hold length. Paste into another chart maps lanes by tag, otherwise by index, and warns when key counts differ. `Shift+Ctrl+V` asks for a lane shift. `Ctrl+D` duplicates just after the selection.

Drag empty lane space to marquee-select notes on the rows the rectangle covers. Shift-drag adds, Ctrl-drag toggles. `Ctrl+A` selects notes in the focused chart, or the loop when a loop is on. `Ctrl+C` / `Ctrl+X` / `Ctrl+V` copy, cut, and paste at the snapped playhead. `Ctrl+D` duplicates. `Shift+Q` quantizes the selection. Right-click opens the same actions. Follow keeps the playhead in view during playback.

Interaction notes from other editors are in `UX-RESEARCH.md`.
