# Chart and storyboard editor

Portable local editor for music events and the shot list. Auto detection stays; this tool layers human fixes on top.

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

The server reads and writes only inside that project folder. Writes are limited to `edits.json`, `handoff.json`, `handoff-prompt.txt`, and `scene-notes.json`.

## No-server fallback

Open `index.html` in the browser (Firefox / Zen is fine). Drop the project folder or use the folder picker. File System Access API is not used. Save downloads `edits.json`. Export downloads `handoff.json`.

## Merge edits

```bash
python3 apply_edits.py /path/to/project
```

This writes `audio-map.merged.json`, `storyboard.merged.json`, `merge-report.json`, and `scene-notes.json`. It never overwrites `audio-map.json` or `storyboard.json`. Human edits win; conflicts are listed in the report.

`apply_edits.py` also accepts `handoff.json`.

## Tabs

- **Music**: waveform, stems, and spectrum stay pinned at the top. Layer tabs below show one layer large: All, Beats, Sections, Lyrics, Drums, Fills, Gaps, Chart, Chops, Marks. Each layer has its own add palette. The active tab is remembered per project. Click a mark on the spectrum to select it. Alt+click the spectrum to add a snapped event.
- **Scene**: shots on the same timeline, inspector for intent / camera / effects, notes for the builder, optional synced preview.

## Handoff

**Export JSON** and **Copy prompt** open a layer checklist. The last choice is remembered. `handoff.json` records `export_layers` and `export_scope` (`edited` or `all`) and only includes the selected layers.

**Copy prompt** fills an editable prompt and saves `handoff-prompt.txt`. Paste that into a builder agent.

## Shortcuts

Space play/pause. Arrows seek. `Ctrl+B` bookmark. `Ctrl+Left/Right` jump bookmarks. `Ctrl+Up/Down` rate. Wheel scrolls lanes. `Alt+wheel` pans the timeline. `Ctrl+wheel` or pinch zooms. `Shift+1..5` snap. `A` drops a snapped event at the playhead, including while playing. `I` / `O` set loop in and out on the beat. `L` toggles the loop. Drag the ruler to set a beat-snapped loop. `J`/`K` nudge. `M` note. Delete. `Ctrl+Z` / `Ctrl+Y`. `Ctrl+S` save. `1` Music, `2` Scene. `Alt+1`..`Alt+9` switch layer tabs, `Alt+0` shows All. Palette keys are listed on the buttons. `A` adds the selected palette type at the playhead.

Add event, bookmark, note, and shot use the current playhead, snapped.

Drag empty lane space to marquee-select marks on the rows the rectangle covers. Shift-drag adds, Ctrl-drag toggles, and a click on empty space clears the selection. `Ctrl+A` selects the active layer, or the loop when a loop is on. `Ctrl+C` / `Ctrl+X` / `Ctrl+V` copy, cut, and paste at the snapped playhead. `Ctrl+D` duplicates. `Shift+Q` quantizes the selection. Right-click opens the same actions. Follow keeps the playhead in view during playback.

Interaction notes from other editors are in `UX-RESEARCH.md`.
