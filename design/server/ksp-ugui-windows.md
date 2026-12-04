# KSP windows on uGUI

**Status:** done, merged as [#1456](https://github.com/krpc/krpc/pull/1456) (2026-12-03). KSP only. All four phases checked in game: the info, server, settings and problems windows match their IMGUI screenshots, sit under the pause menu and the editor's craft browser, and hide with F2. Prompts sit on the dialog canvas, over the pause menu. The auto-pilot info window keeps its look. The IMGUI window base, `IWindow` and `GUILayoutExtensions` are deleted. The disconnect button lost its red hover, at the user's request.

The kRPC windows in KSP are IMGUI (`server/src/UI/`). Unity draws IMGUI after every uGUI
screen overlay canvas, so the windows draw over the pause menu, its settings screen and the
game's dialogs. No sort order changes that between the two systems. KSP's own interface is uGUI,
so the windows move to uGUI and take their place among the game's canvases.

The aim is the same windows after the rewrite: the look and behavior settled in
[server-window-polish.md](server-window-polish.md), drawn by a different toolkit.

## Decisions

| # | Decision | Choice | Why |
| --- | --- | --- | --- |
| 1 | Toolkit | Plain `UnityEngine.UI` objects built in code | KSP's `PopupDialog`/`DialogGUI` rebuilds a dialog on each change and draws the stock skin. The windows change every frame (status lights, client counts, validation) |
| 2 | Canvas for windows | `UIMasterController.appCanvas`, the canvas of the stock app windows | The pause menu, its settings and `PopupDialog`s sit on the dialog canvas above it. F2 and the loading screen hide it with the rest of the HUD |
| 3 | Canvas for prompts | The dialog canvas, through `PopupDialogController.PopupDialogCanvas` | A prompt waits on an answer, as the game's own dialogs do |
| 4 | Scale | The canvas's own `CanvasScaler`, which applies `UI_SCALE` | Sizes are in reference pixels. The per-style font and width scaling goes |
| 5 | Look | Sprites made from the textures the windows use today: the IMGUI skin's button, field, toggle and scrollbar textures, 9-sliced by their `border`, and the generated window background | The same pixels as today, with no new art |
| 6 | Text | `UnityEngine.UI.Text` in the IMGUI skin's font, at 14 px | The same glyphs and sizes as today. TextMeshPro would change both |
| 7 | Models | Unchanged. `ServerWindow`, `SettingsForm`, `ProblemsModel`, `ServerEdit` and the prompts stay in `core` | Each view reads its model once a frame, sets only what changed, and rebuilds its rows when their number or order changes |
| 8 | Widget code | A small widget layer in `server/src/UI/`, internal to the server | The UI service builds client UI with the stock skin through its own `Widgets`. Sharing it is a later step, once both settle |

## Behavior to keep

| Behavior | Today (IMGUI) | uGUI |
| --- | --- | --- |
| Default placement, beside the windows open, then clamped on screen | `Window.Place` | Same rules, on the window's `RectTransform` |
| Saved position and visibility | `Addon` persistence | Unchanged |
| Height fits the content, width in em | Layout pass, `shrink` | `ContentSizeFitter` vertical, fixed width |
| Drag by the title, close button | `GUI.DragWindow`, `GUI.Button` | `IDragHandler` on the title bar, a `Button` |
| Camera locked while the mouse is over a window | `CAMERACONTROLS` lock | The same lock, set from the pointer over the window |
| Keyboard locked while a field has focus | No lock. Not checked whether a typed key reaches the game | `KEYBOARDINPUT` lock while an `InputField` is selected |
| Hover highlights | Mouse position read each frame | uGUI's own sprite states |
| Drag to reorder servers | Mouse handling in `MainWindow` | `IBeginDragHandler`, `IDragHandler`, `IEndDragHandler` on the header |
| Dropdowns | Own popup window | A list panel opened under the field, on top of the window |
| Problems list | Scroll view, wheel captured | `ScrollRect`, up to half the screen high |
| Prompts in front | `GUI.BringWindowToFront` | The dialog canvas |
| Digits-only number fields | `DigitsOnly` | `InputField.ContentType.IntegerNumber` |

## Phases

Each phase builds and runs on its own. The IMGUI window of a view stays until its uGUI view replaces
it.

| Phase | Scope |
| --- | --- |
| 1 | Widget layer, `Window` base on `appCanvas` (placement, drag, close, persistence, camera lock), the info window |
| 2 | Main window: servers, lights, expand, buttons, drag to reorder. Server edit form: fields, dropdowns, errors |
| 3 | Settings window, problems window, prompts |
| 4 | Auto-pilot info window (SpaceCenter). Delete the IMGUI code: `Skin`, `GUILayoutExtensions`, `FormWidths` and the IMGUI `Window` |

## Testing

In game, against screenshots of the IMGUI windows taken before phase 1:

 * Each window at `UI_SCALE` 0.8, 1.0 and 1.5, and at two resolutions.
 * The pause menu, its settings screen and a stock dialog open over the windows.
 * F2 hides the windows. The camera does not zoom while scrolling the problems list. A key typed
   in a field does not reach the game.

## Findings

 * The craft browser and `PopupDialog`s sit on the dialog canvas, over `appCanvas`.
 * A click, or opening a window, brings it in front of the other windows on `appCanvas`. The
   pointer-down event goes to the control clicked, so the window asks the event system what is
   under the mouse.
 * The stub `Button` has no public constructor, so a control's per-state text color is a
   separate component.
