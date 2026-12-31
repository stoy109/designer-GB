# Timing editor UX research

This note compares interaction patterns from chart editors, DAWs, subtitle timers, and video editors with the current chart editor. Links are pages opened for this note. Nothing here is inferred beyond those pages.

## What the tools do

[osu! Compose](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Compose) selects or moves objects with left click or drag, removes with right click, and adds objects with Ctrl+click. [osu! shortcuts](https://osu.ppy.sh/wiki/en/Client/Keyboard_shortcuts) use Ctrl+A, Ctrl+C/X/V, Ctrl+D clone, Delete, and J/K to nudge by the snap divisor. Shift while dragging the timeline ignores snap. Alt+wheel zooms.

[Moonscraper](https://raw.githubusercontent.com/FireFox2000000/Moonscraper-Chart-Editor/master/Moonscraper%20Chart%20Editor/Assets/Documentation/Moonscraper%20Chart%20Editor%20Manual.pdf) uses a cursor tool: click selects, drag on empty space group-selects, drag on a selected event moves the selection. Its [shortcut list](https://github.com/FireFox2000000/Moonscraper-Chart-Editor/blob/master/Moonscraper%20Chart%20Editor/Assets/TextAssets/Shortcut%20Menu/ShortcutMenuHeadings.txt) adds Ctrl+click, Shift+click range, Shift-drag to add, Alt-drag to remove, Ctrl+A, and Alt+A select section.

[ArrowVortex](https://arrowvortex.ddrnl.com/guide.html) selects notes by left click and drag of a selection box, then cut, copy, paste, undo, and Delete.

[Rhythm Doctor Level Editor](https://wiki.rhythm.cafe/page/Level_Editor) places events by clicking the timeline, edits them in an event window, and jumps playback from bar numbers or skip buttons.

[Quaver editor keybinds](https://quavergame.com/docs/editor/editor_keybinds) include Ctrl+A, Ctrl+Alt+A select all in the current layer, Ctrl+C/X/V, and Delete for every selected note.

[Etterna practice](https://forums.etternaonline.com/t/etterna-0-67-0-released/912) sets a bookmark or loop on the density graph and jumps back with Backspace. That is a practice loop, not a chart-edit selection.

[REAPER 7.68](https://dlx.reaper.fm/userguide/ReaperUserGuide768.pdf) separates item selection from time selection. Click selects one item, Ctrl+click adds, Shift+click selects a range, and right-drag marquees items. Dragging empty track space makes a time selection. Shift-drag ignores snap. Ctrl-drag copies. Razor edits select areas across tracks, including empty space.

[Ableton Live shortcuts](https://www.ableton.com/en/manual/live-keyboard-shortcuts/) add to a selection with Shift-click or drag. Arrangement nudge uses the arrow keys by the grid. Follow playback is a toggle. Z zooms to the time selection.

[Aegisub timing](https://aegisub.org/docs/latest/timing/) drags line edges, snaps boundaries while Shift is held, and Alt-drag moves every selected line. [Aegisub editing](https://aegisub.org/docs/latest/editing_subtitles/) multi-selects grid lines with Ctrl or Shift, and the edit box applies to the whole selection. Auto-scroll can center the selected line.

[Subtitle Edit waveform](https://subtitleedit.github.io/subtitleedit/features/audio-visualizer.html) drags subtitle edges or the body, Ctrl/Cmd-click toggles multi-selection, Shift-drag marks a new range, and right-click opens a context menu. Shift while dragging overrides snap. The wheel scrolls; Alt+wheel zooms.

[Premiere select clips](https://helpx.adobe.com/premiere/desktop/edit-projects/change-clip-sequence/select-clips.html) uses Shift-click for multiple clips. [Premiere remove clips](https://helpx.adobe.com/premiere/desktop/edit-projects/change-clip-sequence/remove-clips-from-a-sequence.html) also selects by dragging a marquee, and ripple delete closes the gap. [Premiere shortcuts](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html) toggle snap with S and nudge by frames.

[DaVinci Resolve editing basics](https://www.imaster.org/docs/davinci-resolve-21-manual/part-6-edit/ch.-43-editing-basics) select edit points and drag a bounding box in Trim mode. The [Resolve 17 guide](https://documents.blackmagicdesign.com/UserManuals/DaVinci-Resolve-17-Beginners-Guide.pdf) says tapping N disables snapping while trimming.

[Kdenlive editing](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html) snaps clip edges to other clips, the cursor, and markers. Ripple trim shifts following clips. [Kdenlive markers](https://docs.kdenlive.org/en/cutting_and_assembling/guides.html) support Shift range, Ctrl toggle, and Ctrl+A in the marker list, and a marker click jumps the playhead.

## Patterns worth copying

- Selection: click, Shift range, Ctrl/Cmd toggle, marquee on empty space, select all in the active layer or loop.
- Drag: move with snap, a modifier to ignore snap, edge drag to resize, Ctrl-drag to copy.
- Keyboard: nudge by the current divisor, copy/paste at the playhead, duplicate, quantize, one undo step per gesture.
- Feedback: cursor change, hover text, tooltips that name the hotkey, a help overlay, a context menu.
- View: wheel scroll, modified wheel zoom, optional playhead follow, minimap, marker or shot list.

## Gaps against this editor

Ranked by how often a dense chart needs them:

1. No marquee or multi-selection. Every mark is edited alone.
2. No copy, cut, paste, duplicate, or quantize for a selection.
3. Bulk retag, tier, stem, miss, and false positive are missing.
4. Drag snap is always on unless Shift is held; chart editors more often use Alt or a snap toggle.
5. No right-click menu for the common actions.
6. Buttons and lanes do not show hotkeys on hover.
7. Playhead does not follow during playback, and there is no toggle.
8. Cursor does not change over a mark, an edge, or empty lane space.
9. Ripple move, copy-drag, and select-all-in-section are absent.
10. There is no marker list beyond bookmarks and the shot list.

Items 1–3 and 5–8 are the low-risk set for this pass. Ripple, copy-drag, and section-wide select stay deferred because they change timing of marks the user did not select.
