# Points in a tick

**Status:** proposal (2026-11-23). Where in a tick the server runs work, part of
[scheduling](README.md). The KSP facts below are read from the `Assembly-CSharp` IL of KSP 1.12.5,
and are still to be confirmed in game.

## Problem

The server runs at one point, ahead of the game's scripts. A fly-by-wire program reads the pilot's
input, computes and writes. At that point it reads the previous tick's input, as the game reads the
pilot's axes after the server has run.

This came up in [#1245](https://github.com/krpc/krpc/pull/1245), per thruster RCS control through
IndividualRCS, with `next_tick`. The write side is already in the tick: IndividualRCS reads
`ThrusterLevels` in its patch on `ModuleRCS.FixedUpdate`, which runs after the server. So the loop
from the pilot's input to the thrusters is one tick behind the input. Stock RCS has the same lag
for a different reason, as `ModuleRCS` latches its input in `Update`.

## The KSP Tick

One frame runs zero or more fixed steps, then `Update`.

| Place | What runs | Order fixed by |
| --- | --- | --- |
| Frame start | Unity samples keyboard and joystick input for the frame | Unity |
| Fixed step, first | kRPC `Addon.FixedUpdate`: the calls, the auto-pilot step, then stream updates | `[DefaultExecutionOrder (-100)]` |
| Fixed step | `FlightInputHandler.FixedUpdate`, see below | Default order |
| Fixed step | Part module `FixedUpdate`s. `ModuleRCS` fires from input it latched in `Update`. `ModuleGimbal` runs its adjuster here | Default order |
| Fixed step, end | Physics step | Unity |
| `Update` | `FlightInputHandler.Update` handles toggles only. `ModuleRCS.Update` reads `ctrlState` and latches its input | Default order |

`FlightInputHandler.FixedUpdate` returns at once outside flight, or before `FlightGlobals.ready`.
Otherwise:

1. **Pilot input.** With the game not paused and the active vessel not a kerbal on EVA, it reads
   the axis and key bindings into the static `FlightInputHandler.state`. It then raises the static
   callback `FlightInputHandler.OnRawAxisInput (state)`. When paused or on EVA, it zeroes the axes
   in `state` instead, and raises nothing.
2. **The feed.** For each loaded, unpacked vessel, indexed by count on every pass: the active
   vessel takes `state` through `SetControlState`, and any other has its axes zeroed. Then
   `Vessel.FeedInputFeed` raises `OnPreAutopilotUpdate`, `OnAutopilotUpdate`,
   `OnPostAutopilotUpdate` and `OnFlyByWire`, and sets `Vessel.ctrlState`.

kRPC's control inputs are added to `ctrlState` in `OnFlyByWire`, during the feed. The throttle is
written to `FlightInputHandler.state`.

**`TimingManager` places nothing here.** Its stages, `ObscenelyEarly` to `BetterLateThanNever`,
order only the handlers added to it. Stock KSP adds no fixed update handler, and only two late
update ones. So the stages cannot place kRPC relative to `FlightInputHandler` or the part modules.

## Points

| Point | KSP hook | A write lands | A read sees |
| --- | --- | --- | --- |
| `BeforeInput` | `Addon.FixedUpdate`, order -100. Exists | In this tick | The pilot's input of the previous tick |
| `AfterInput` | `OnRawAxisInput`. Without it, straight after `BeforeInput` | In this tick, with the pilot's input | The pilot's input of this tick, in `FlightInputHandler.state` |

* **`OnRawAxisInput` is a stock callback**, raised once per fixed step, with no Harmony patch. It
  comes before the feed loop, so a call that adds or removes a vessel during a hold there changes
  the list before the loop reads it.
* **Whether `OnRawAxisInput` will be raised is known at `BeforeInput`.** Its conditions are the scene,
  `FlightGlobals.ready`, the pause and the active vessel. When it will not be raised, `AfterInput`
  runs straight after `BeforeInput`.
* **Reading the pilot's input** needs a getter for it. The `Control` getters return the input
  applied to the vessel, which is last tick's `ctrlState`. A pilot input getter is a SpaceCenter
  question, apart from this design.
* **Part modules and `FlightInputHandler` share the default order.** Which of them takes
  `ctrlState` in the tick it is set is the game's property. A write at `AfterInput` lands with the
  pilot's input either way.

### The Frame Point

`BeforeRender` runs once a frame, from `Addon.Update`, after the frame's fixed steps and before
rendering. It answers #251's drawing once a frame.

* **It runs while paused.** `Addon.Update` already runs the server while paused with
  `PauseServerWithGame` off. A frame with no fixed step still runs it.
* **A hold** keeps the frame from rendering until it ends, so a program can make dependent UI
  calls with no frame showing a partial update. It is taken once a frame, bounded by
  `TickHoldTimeout`. While paused it blocks the pause menu for its length.
* **Order in the frame.** At order -100 it comes before the game's `Update` scripts, so before
  `ModuleRCS` latches its input and before the camera's `LateUpdate`. A write to an input that
  `ModuleRCS` latches therefore fires in the next fixed step.

### Not proposed

| Point | Why not |
| --- | --- |
| After the game's scripts, before physics | Reads see positions from before physics and forces from after the part modules. A second addon at a positive order would give it. Nothing asks for it |
| After physics | Unity's `WaitForFixedUpdate`. A read there sees what the next `BeforeInput` sees. Only `Update` runs between them, at the end of a frame |
| A `TimingManager` stage | Places kRPC only among mods that use it |

## KSA

The server runs from a prefix on `Universe.ExecuteNextVehicleSolvers`
([../../ksa/server.md](../../ksa/server.md)). Vehicle state is settled there, and writes feed the
next solver step. There is one hook, so `AfterInput` runs straight after `BeforeInput` in it. KSA
runs one solver step a frame, so `BeforeRender` runs straight after `AfterInput` too. While paused
no solver step runs, and `BeforeRender` runs from the `[StarMapAfterOnFrame]` hook the server
already uses then.

Where KSA reads the pilot's input relative to that hook is not yet known. If the game reads it
after the hook, `AfterInput` needs a second hook to mean the same as in KSP.

## Next Steps

1. In game, stamp `Time.fixedTime` in `Addon.FixedUpdate`, `OnRawAxisInput`, the first
   `FeedInputFeed` and a part module, to confirm once per fixed step and the order above.
   Repeat on EVA and while paused.
2. In KSA, find where the pilot's input is read in the frame, and where rendering falls relative
   to the server's hooks.
