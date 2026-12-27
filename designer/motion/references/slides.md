# Slides motion

Load from `../SKILL.md`. Deck construction still lives in [../../slides/SKILL.md](../../slides/SKILL.md). This file covers transitions and object motion only.

## One family per deck

Pick **one** transition family: cut/fade, or Morph / Magic Move for spatial continuity across related slides. Unrelated chapters: plain cut or short fade.

- Preserve anchor positions. Move **1–3** meaningful objects.
- Transitions `250–500ms`. Grouped reveals `200–350ms`.
- Ban decorative Spin, Bounce, Swivel, and letter-by-letter fly-ins.
- Worship / lyric decks: instant readability. Simple cuts or fades. No Morph theatrics on lyric lines.

## PowerPoint

1. Duplicate the slide.
2. Name matching objects `!!Name` (unique per slide, same name on both slides).
3. Apply Morph to the **destination** slide.

## python-pptx

No high-level transition API. Set `shape.name = "!!Title"` on matching shapes. Insert transition XML on the destination slide, after `p:clrMapOvr`:

```xml
<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">
  <mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">
    <p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                  xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"
                  spd="med" p14:dur="400">
      <p159:morph option="byObject"/>
    </p:transition>
  </mc:Choice>
  <mc:Fallback>
    <p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="med">
      <p:fade/>
    </p:transition>
  </mc:Fallback>
</mc:AlternateContent>
```

`p14:dur` is milliseconds. Verify in PowerPoint. PDF and static PNG renders do not prove animation.

## Keynote

Duplicate the slide, reposition objects, apply Magic Move.

## Google Slides

View → Motion, or Slide → Transition. Use Dissolve/Fade or one consistent directional transition. Animate grouped objects. The Slides API has no transition/animation request — finish in the UI.

## HTML decks

Reuse WAAPI / View Transitions from [web.md](web.md). Handle rapid and reverse navigation (ArrowLeft during an in-flight transition). Honor `prefers-reduced-motion`. Provide print/static mode: all slides readable, no animation required.
