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
| `BeforePhysics` | A second kRPC addon, at a positive order | In this physics step, for state physics reads, such as forces. Overrides what part modules set this tick | Forces and thrust the part modules computed for this step |
| `AfterPhysics` | A coroutine yielding `WaitForFixedUpdate` | In the next tick | The tick's result, before anything of the next frame |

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
* **`BeforePhysics` comes after the scripts at the default order.** A mod at a higher order, or in a
  late `TimingManager` stage, can still run after it.
* **`AfterPhysics` differs from the next `BeforeInput`** when a frame ends between them. `Update`,
  `LateUpdate`, input sampling and rendering run there. Its tick number is the tick just simulated.

### The Frame Points

| Point | KSP hook | Use |
| --- | --- | --- |
| `BeforeRender` | A kRPC `LateUpdate` at a late order, after `FlightCamera.LateUpdate` | Drawing and UI from the frame's final positions, and the camera read or set after the game moves it. #251's drawing once a frame |
| `AfterRender` | A coroutine yielding `WaitForEndOfFrame` | Capturing the rendered frame, such as a screenshot or a camera image, and timing the frame |

* **They run while paused**, unless `PauseServerWithGame` is on. Unity runs `LateUpdate` and the
  end of frame whether or not the game is paused. A frame with no fixed step still runs them.
* **A hold** at `BeforeRender` keeps the frame from rendering until it ends, so a program can make
  dependent UI calls with no frame showing a partial update. A hold at `AfterRender` delays the
  frame being shown. Each is taken once a frame, bounded by `TickHoldTimeout`. While paused a hold
  blocks the pause menu for its length.
* **No point before the game's `Update` scripts.** Its only distinct effect is on input that
  `ModuleRCS` latches in `Update`, which a write at `BeforeInput` reaches too.

### The Paused Point

`Paused` runs once a frame while the game is paused, from `Addon.Update`, where the server runs
while paused today. It comes before the frame points. It runs only with `PauseServerWithGame` off,
the default. With the setting on, no point runs while paused, as today.

* **Calls with no context run there**, as no tick point comes while paused. A program can unpause
  the game, plan a maneuver or read the state.
* **Streams opt in.** A stream at `BeforeInput | Paused` updates whether or not the game runs, and
  one at `Paused` only while it is paused.
* **A hold** there blocks the pause menu for its length.

### Not proposed

| Point | Why not |
| --- | --- |
| Before the pilot's input, apart from the start of the tick | `FlightInputHandler` and the part modules share the default order, so a hook just before it sits at an arbitrary place among the part modules. `BeforeInput` serves as both |
| After each vessel's control state is assembled, after stock SAS and `OnFlyByWire` | Reads are well defined, but a write reaches only the part modules that have not run yet, which Unity does not fix |
| A `TimingManager` stage | Places kRPC only among mods that use it |

## KSA

The server runs from a prefix on `Universe.ExecuteNextVehicleSolvers`
([../../ksa/server.md](../../ksa/server.md)). Vehicle state is settled there, and writes feed the
next solver step. KSA runs one solver step a frame, so the one hook serves every point, in this
order:

1. `AfterPhysics` of the last tick, as the last step's results have just been applied.
2. `BeforeInput`, `AfterInput` and `BeforePhysics` of the next tick, before its step is queued.

The frame points have hooks of their own. `BeforeRender` is a prefix on `Program.OnPreRender`,
which the drawing service already patches. `AfterRender` is the `[StarMapAfterOnFrame]` hook the
server uses while paused, if it comes after rendering. Both run while paused. `Paused` runs in
the `Program.OnPreRender` prefix while paused, before `BeforeRender`, so a paused frame has the
same order as in KSP.

Where KSA reads the pilot's input relative to that hook is not yet known. If the game reads it
after the hook, `AfterInput` needs a second hook to mean the same as in KSP.

## Next Steps

1. In game, stamp `Time.fixedTime` in `Addon.FixedUpdate`, `OnRawAxisInput`, the first
   `FeedInputFeed`, a part module, the `BeforePhysics` addon and the `WaitForFixedUpdate`
   coroutine, to confirm once per fixed step and the order above. Repeat on EVA and while paused.
2. In KSA, find where the pilot's input is read in the frame, and whether `[StarMapAfterOnFrame]`
   comes after rendering.
