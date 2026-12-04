# Server window polish

**Status:** superseded by [#1456](https://github.com/krpc/krpc/pull/1456) (2026-12-03). The KSP
windows moved to uGUI ([ksp-ugui-windows.md](ksp-ugui-windows.md)), drawn with the game's styles,
and took the KSA layout: advanced settings, info and problems open their own windows. Item 4,
right aligned number fields, is not done.

The KSP server window looks dated next to MechJeb's overhauled UI (dev build 2160). This doc
lists the changes we take from it, grouped into three PRs that each stand alone.

MechJeb moved to uGUI with its own toolkit. We stay on IMGUI (`server/src/UI/`) and borrow only
the look. MechJeb is GPL, so no code is copied.

## Changes

| # | Area | Today | Change |
| --- | --- | --- | --- |
| 1 | Windows | Square corners, one 1x1 background texture (`Skin.WindowBackground`) | Rounded corners |
| 2 | Close button | Skin button with the X icon, no hover color | Hovers red, smaller X |
| 3 | Dropdowns | Look like a button. The option list is a black box that is not aligned with the button | Look like a text field. The option list keeps its black look, aligned with the field |
| 4 | Number fields | Text left aligned, so a gap opens between the value and its unit | Right aligned when a unit follows |
| 5 | Expand arrow | Drawn with the skin's button background, sits off center from the light and name | Plain arrow with a hover tint, centered in the row |
| 6 | Server list | Servers are hard to tell apart | A tinted header row per server |
| 7 | Advanced settings | A "Show advanced settings" toggle expands the main window | An "Advanced settings" button opens its own window |
| 8 | Info and problems | "Show info" and "Show problems" toggles | Buttons that open their windows |

## Styling (PR 1)

### Rounded windows

 * Generate a rounded box texture in code, as `Skin.WindowBackground` is generated today. It has
   a fill, a 1 px edge and a corner radius of about 6 px. It is 9-sliced through
   `GUIStyle.border`, so only the corners keep their shape and the edges stretch.
 * One helper, `Skin.RoundedBox (radius, fill, edge)`, makes these textures. Items 2, 3 and 6
   reuse it.
 * Apply it to every `Window` subclass through the shared `Style` in `Window.OnGUI`, and to the
   dropdown's option list.
 * The radius stays in texture pixels. `UI_SCALE` changes the font and widths but not the
   textures, as for the other icons.

### Close button

 * The style gets a transparent `normal` background and a red rounded box on `hover`, with a
   darker red for `active`.
 * The X shrinks to about 10 px inside the 16 px button, through padding in the style. The
   button's hit area stays 16 px. If the padded icon blurs, redraw `button-close-window.png`
   with a smaller glyph.
 * Every closable window gets the change, as `Window.DrawWindow` draws the button.

### Dropdowns

`GUILayoutExtensions.ComboBox` draws the closed dropdown with `buttonStyle`. The change:

 * A `comboStyle` derived from `skin.textField`, so the closed dropdown matches the text fields
   beside it: dark fill, left aligned text.
 * A down chevron at the right edge, drawn as an icon inside the field. This shows the field
   opens a list, which the text field look alone does not.
 * The option list opens directly below the field, at the same left edge and width. Each
   option's text starts at the same inset as the field's text. Today the window's padding and
   border shift the list.
 * The hover highlight spans the full width of the list.
 * The list keeps its black fill, now as a rounded box.

All three dropdowns take it: the protocol and address in `EditServer`, and the preset.

### Number fields

`MainWindow.DrawNumberField` draws a label, a fixed width field and a unit. The change:

 * A field followed by a unit gets `TextAnchor.MiddleRight`, so the value sits against the unit.
 * Fields with no unit stay left aligned, such as the port fields in `EditServer`.

## Server list (PR 2)

### Expand arrow

 * The arrow is drawn with a style that has no background in any state. Hover tints the arrow
   lighter, as the header row is the click target.
 * Every element of the header row (arrow, light, name, client count) gets the same fixed height,
   `Style.lineHeight`, with centered alignment. This replaces the `GUILayout.Space` that tries to
   center the arrow today and does not.

### Telling servers apart

Options, each costing at most a pixel or two of height:

| Option | Height | Notes |
| --- | --- | --- |
| A. Tinted header row: the expand arrow, light and name sit on a subtle band | 0 | **Recommended.** Each server starts with a visible bar, which reads like the rows of a list. The band brightens on hover, since the row is clickable |
| B. A box around each server, as MechJeb's `Box` style (3% white fill, faint edge) | About 4 px per server | Clearest grouping, but costs height |
| C. A hover background over the whole server | 0 | Shows only one server at a time, so the list still blends when the mouse is elsewhere |
| D. A stronger rule between servers | 0 | The 2 px separator already exists, and a stronger one still reads as a divider within the window |

Option A keeps the separators between servers, as they also divide the other sections. Whether to
drop them once the bands are in is a call to make in game.

## Separate windows (PR 3)

The bottom of the main window becomes a row of buttons:

```
[ Advanced settings ] [ Info ] [ Problems ]
```

 * "Problems" shows only while there are problems, as today.
 * Each button opens its window, or closes it when open. While its window is open, the button
   shows its `on` state.
 * The labels lose "Show", as a button opens a window.

### Advanced settings window

 * A new `Window` subclass, `SettingsWindow`, takes `DrawAdvancedServerOptions` from
   `MainWindow`, with its fields and their validation state. It is closable.
 * Its visibility and position persist like the info window's: new
   `settingsWindowVisible` and `settingsWindowPosition` keys in `ConfigurationFile`.
 * With the settings out of the main window, `showAdvancedServerOptions` and the indent before
   each row go. The main window keeps only the servers and the buttons, so its height changes
   only when a server expands.
 * The rows keep their order: the toggles, debug logging, the tick hold timeout, then the preset
   and the settings it sets.
 * `Addon` creates the window and wires it the way it wires `InfoWindow`.

## Docs and changelog

| PR | Pages |
| --- | --- |
| 1, 2 | The screenshots in `doc/src/images/getting-started/`: `server-window.png` and `server-window-advanced.png` |
| 3 | `getting-started.rst` ("Show advanced settings" reveals these settings), `user-guide/server-performance.rst` (the advanced settings figure, and "Show info") |

 * The changelog entries go under `## server`. PRs 1 and 2 share one entry, "Restyle the server
   window", and PR 3 gets "Move the advanced settings to their own window".

## Testing

Visual checks in game at `UI_SCALE` 1.0 and 1.5:

 * The corners, the close hover and each dropdown's list position, with the window near each
   screen edge.
 * The header row alignment, with 1 and 3 servers, collapsed and expanded, with and without a
   client count.
 * The settings window keeps its visibility and position across a scene change and a restart.

## KSA

The KSA server window is ImGui, in `experimental/ksa/server/src/UI/MainWindow.cs`. Its
widgets come from ImGui, so items 1 to 5 do not carry over directly. Items 6 to 8 do, and
are a follow-up once the KSP side lands.
