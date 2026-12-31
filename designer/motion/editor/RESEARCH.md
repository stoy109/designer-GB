# Chart and storyboard editor research

Auto detection still misses hits. The editor keeps auto output and lets a person fix timing, then hand the result back to the builder.

## What existing tools do

[osu! beatmap editor](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor) splits work into Compose, Design (storyboard), Timing, and Song setup. The [Compose tab](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Compose) keeps a zoomable hit-object timeline, beat-snap divisor, song timeline, and playback at 25/50/75/100%. Bookmarks are blue ticks: `Ctrl+B` add, `Ctrl+Shift+B` remove nearest, `Ctrl+Left/Right` jump. [Beat snap divisor](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Beat_snap_divisor) is 1/1 through 1/16; 1/3 is the triplet case. [Timing](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Timing) uses a metronome and tap-to-BPM. [Timelines](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Timelines) colour-code the playhead, bookmarks, and timing points. [Shortcuts](https://osu.ppy.sh/wiki/en/Client/Keyboard_shortcuts): Space pause, arrows seek, `Ctrl+Up/Down` rate by 25%, `Alt+wheel` zoom, `Shift+1..` snap, `J`/`K` nudge by one divisor. Taiko and catch share that compose timeline; mania uses a vertical playfield with the same snap and timing tools.

[Moonscraper](https://raw.githubusercontent.com/FireFox2000000/Moonscraper-Chart-Editor/master/Moonscraper%20Chart%20Editor/Assets/Documentation/Moonscraper%20Chart%20Editor%20Manual.pdf) shows a waveform, section markers that jump the chart, Space play, metronome on `M`, and arrow-key step by snap. [ArrowVortex](https://arrowvortex.ddrnl.com/guide.html) uses Space, Left/Right snap, Up/Down cursor, waveform, beat tick, and note tick. [Quaver](https://quavergame.com/docs/editor/editor_keybinds) uses Space, `Ctrl+B` bookmarks ([v1.2 notes](https://store.steampowered.com/news/app/980610/view/3655285941429745092)), `Ctrl+Plus/Minus` rate, PageUp/Down zoom. Etterna practice sets a bookmark or loop on the density graph ([0.67 notes](https://forums.etternaonline.com/t/etterna-0-67-0-released/912)).

[Rhythm Doctor Level Editor](https://wiki.rhythm.cafe/page/Level_Editor) is bar/beat based: the timeline is clicked to place events, bar numbers jump playback, and the preview refreshes when playback starts again. [Set Crotchets Per Bar](https://wiki.rhythm.cafe/page/Set_Crotchets_Per_Bar) sets how many beats make a bar. [Set Play Style](https://wiki.rhythm.cafe/page/Set_Play_Style) can loop the current bar until another event overrides it. osu! [Compose](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Compose) keeps beat snap on the timeline. This editor copies that: loop in/out snap to beats, bar presets use downbeats, and the loop is drawn on the ruler and the minimap.

[Aegisub timing](https://aegisub.org/docs/latest/timing/) drags line edges on a waveform; `S` plays the selection. [Subtitle Edit](https://subtitleedit.github.io/subtitleedit/features/audio-visualizer.html) overlays cue bars, drags start/end edges, Alt+wheel zooms.

[REAPER](https://dlx.reaper.fm/userguide/ReaperUserGuide786c.pdf) markers (`M`) and regions (`Shift+R`) are named, coloured, and jumped with `[` / `]`. Item notes sit on the clip.

[Storyboarder](https://wonderunit.com/storyboarder/faq/) timeline mode resizes boards against a waveform. [Remotion Studio markers](https://www.remotion.dev/docs/studio/markers) drop a note with `M`; range markers have two edges. Studio timeline: drag to retime, Delete removes.

## Must-have here

- Waveform, optional stem lanes, beat/downbeat grid, snap 1/1 1/2 1/4 1/8 and triplets
- Filterable lanes: sections, lyrics (drag edges), drums, fills/bursts/gaps/releases, chart, chops
- Bookmarks and free-text notes; miss / false-positive flags
- Play, seek, rate 0.25–1x, hit-sound ticks, beat-snapped loop region
- Scene tab: shot intent, camera, effects, notes for the builder, synced preview
- Layered `edits.json`; never overwrite auto files

## Shortcuts to copy

Space play/pause. Arrows seek. `Ctrl+B` bookmark. `Ctrl+Left/Right` jump bookmarks. `Ctrl+Up/Down` rate. `Alt+wheel` zoom. `Shift+1..5` snap. `J`/`K` nudge. `M` note. `[` `]` prev/next mark. Delete. `Ctrl+Z` / `Ctrl+Y`. `Ctrl+S` save. `1`/`2` Music/Scene.
