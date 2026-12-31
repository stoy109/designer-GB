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

The server reads and writes only inside that project folder. Writes are limited to `edits.json`, `charts.json`, `handoff.json`, `handoff-prompt.txt`, and `scene-notes.json`.

## No-server fallback

Open `index.html` in the browser (Firefox / Zen is fine). Drop the project folder or use the folder picker. File System Access API is not used. Save downloads `edits.json`. Export downloads `handoff.json`.

## Merge edits

```bash
python3 apply_edits.py /path/to/project
```

This writes `audio-map.merged.json`, `storyboard.merged.json`, `merge-report.json`, and `scene-notes.json`. It never overwrites `audio-map.json` or `storyboard.json`. Human edits win; conflicts are listed in the report.

`apply_edits.py` also accepts `handoff.json`.

## Tabs

- **Music**: one-row top bar. File menu holds New / Open / Save / Export. Loop presets sit in the Loop split button. The left sidebar is the chart list. Chart keys, tags, quantize, offset, and count-in live in the inspector. Waveform, stems, and spectrum stay pinned at the top. Choose **New manual project**, **New auto project**, or **Open**. A manual project starts with no charts and no auto sections. It keeps lyrics and one editable timing point from the detected BPM and first-beat offset. The snap grid and bar lines come from BPM, offset, and meter. Bar lines are grid lines, not events. Fills, gaps, bursts, and releases are tags the user adds. An auto chart can be added to a manual project only with **Add auto chart**. Charts are mania-style lanes. A project can hold several charts in `charts.json`. Auto charts are generated from detection; manual charts start empty. Compose places notes, holds, and selections. Record drops notes from lane keys while the song plays. Beats, sections, and lyrics stay timing layers. Layer tabs below show one layer large: All, Beats, Sections, Lyrics, Drums, Fills, Gaps, Chart, Chops, Marks. Each layer has its own add palette. The active tab is remembered per project. Click a mark on the spectrum to select it. Alt+click the spectrum to add a snapped event.
- **Scene**: shots on the same timeline, inspector for intent / camera / effects, notes for the builder, optional synced preview.

## Handoff

**Export JSON** and **Copy prompt** open a layer checklist. The last choice is remembered. `handoff.json` records `export_layers` and `export_scope` (`edited` or `all`) and only includes the selected layers.

**Copy prompt** fills an editable prompt and saves `handoff-prompt.txt`. Paste that into a builder agent.

## Shortcuts

The Timing tab lists timing points: time, BPM, meter, and a note. Add a point at the playhead, edit it, nudge the offset by 1 ms, tap BPM, and check with the metronome. BPM changes are marked on the ruler. Bookmarks can be added, renamed, jumped to, and deleted in the same tab. Snap and the grid come from these timing points. Detected BPM and offset are prefilled and stay editable.

Space play/pause. Arrows seek. `Ctrl+B` bookmark. `Ctrl+Left/Right` jump bookmarks. `Ctrl+Up/Down` rate. Wheel scrolls lanes. `Alt+wheel` pans the timeline. `Ctrl+wheel` or pinch zooms. `Shift+1..5` snap. `A` drops a snapped event at the playhead, including while playing. `I` / `O` set loop in and out on the beat. `L` toggles the loop. Drag the ruler to set a beat-snapped loop. `J`/`K` nudge. `M` note. Delete. `Ctrl+Z` / `Ctrl+Y`. `Ctrl+S` save. `1` Music, `2` Scene. `Alt+1`..`Alt+9` switch layer tabs, `Alt+0` shows All. Palette keys are listed on the buttons. `A` adds the selected palette type at the playhead.

Add event, bookmark, note, and shot use the current playhead, snapped.

Copy, cut, and paste keep relative timing. Chart notes keep lane and hold length. Paste into another chart maps lanes by tag, otherwise by index, and warns when key counts differ. `Shift+Ctrl+V` asks for a lane shift. `Ctrl+D` duplicates just after the selection. Paste also covers beats, sections, lyric lines, and shots. The clipboard stays for the session and is written as JSON text when the browser allows it.

Drag empty lane space to marquee-select marks on the rows the rectangle covers. Shift-drag adds, Ctrl-drag toggles, and a click on empty space clears the selection. `Ctrl+A` selects the active layer, or the loop when a loop is on. `Ctrl+C` / `Ctrl+X` / `Ctrl+V` copy, cut, and paste at the snapped playhead. `Ctrl+D` duplicates. `Shift+Q` quantizes the selection. Right-click opens the same actions. Follow keeps the playhead in view during playback.

Interaction notes from other editors are in `UX-RESEARCH.md`.
