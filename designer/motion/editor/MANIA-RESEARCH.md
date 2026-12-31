# Mania chart editor research

Notes from pages opened for this change. Links are real. The chart editor keeps its own `charts.json`; these formats are references for layout, recording, and playtest export.

## osu!mania editor

The [Compose tab](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Compose) has a mania layout. Select (`1`) moves a note in time and lane. Circle (`2`) places a note. Hold (`3`) places a hold and the drag sets its length. Right click removes a note. Ctrl+click selects several notes. The playfield sits on beat-snap lines. A thick white line is a full measure, a white line is a beat, and green is the current timestamp. Unselected notes use white, pink, and yellow. Keysounds can be attached per note.

[Beat snap divisor](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Beat_snap_divisor) splits a beat into 1/1 through 1/16. Tick colour follows the divisor: white for 1/1, red for 1/2, blue for 1/4, purple for 1/3.

[Timing](https://osu.ppy.sh/wiki/en/Client/Beatmap_editor/Timing) uses uninherited points for BPM and offset, and inherited points for hitsound volume and kiai. The metronome flashes the downbeat.

[Hold notes](https://osu.ppy.sh/wiki/en/Gameplay/Hit_object/Hold_note) have a head, a body, and a tail. The tail release is judged.

The [.osu format](https://osu.ppy.sh/wiki/en/Client/File_formats/osu_%28file_format%29) sets mania with `Mode: 3`. `CircleSize` is the key count. A hit object is `x,y,time,type,hitSound`. Column is `floor(x * columnCount / 512)`, clamped to the last column. A hold uses type bit 7 and `endTime:hitSample`. `y` is unused. Hit circles become notes. Sliders and spinners are not used in mania.

Taiko mapping on that same page: whistle or clap becomes a kat, other circles become dons, sliders become drum rolls. Catch uses the x axis. Those rules are the basis for mapping std, taiko, and catch objects onto mania lanes when a matched chart is present.

## Quaver

[Quaver editor keybinds](https://quavergame.com/docs/editor/editor_keybinds) include Ctrl+H to mirror selected notes, Ctrl+Alt+A to select the current layer, Shift+H to hide a layer, and number keys to place or remove a note in a lane.

The [.qua shape](https://pkg.go.dev/github.com/Quaver/api2@v0.0.0-20261125173209-31acbb847d5d/qua) stores `EditorLayers` with name, colour, and hidden, and hit objects with `StartTime`, `Lane`, `EndTime`, and `EditorLayer`. [Live mapping](https://github.com/Quaver/Quaver/issues/4220) places notes from keys while the song plays. A later change allowed long notes while live mapping. [Snap during live mapping](https://github.com/Quaver/Quaver/issues/4034) was requested because unsnapped live notes had to be fixed by hand, along with an offset setting.

## StepMania and Etterna

The [StepMania `.sm` wiki](https://github.com/stepmania/stepmania/wiki/sm) stores shared timing in `#BPMS` and `#OFFSET`. Each chart is a `#NOTES` block: chart type, description, difficulty, meter, radar, then measure rows. `1` is a tap, `2` a hold head, `3` a hold tail, `4` a roll head. StepMania 5 writes `.ssc` and still reads `.sm`. [ArrowVortex](https://arrowvortex.ddrnl.com/guide.html) edits those files and can save osu!mania `.osu`.

Etterna practice looping is documented in the earlier UX note. It is a playtest loop, not a chart format.

## Rhythm Doctor and Moonscraper

[Rhythm Doctor Level Editor](https://wiki.rhythm.cafe/page/Level_Editor) places events on a bar timeline and previews from a bar number. It is not a live-record editor.

[Moonscraper](https://raw.githubusercontent.com/FireFox2000000/Moonscraper-Chart-Editor/master/Moonscraper%20Chart%20Editor/Assets/Documentation/Moonscraper%20Chart%20Editor%20Manual.pdf) places notes with a note tool and auditions with a note tick. Live recording is not described in that manual.

## Patterns to copy

- Lane columns with per-lane tags, key counts from 1 to 10, and a vertical playfield by default.
- Hold notes drawn from head to tail, with the tail draggable.
- Note colour by snap divisor, matching the osu! tick colours.
- Live record from lane keys, optional snap after the take, and an input offset.
- Hit-sound preview per chart, with mute and solo.
- Layers or charts that can be shown, hidden, and overlaid.
- Export mania `.osu` so the user can playtest in osu!lazer.
- Keep beats, sections, and lyrics as timing layers, not as mania charts.
