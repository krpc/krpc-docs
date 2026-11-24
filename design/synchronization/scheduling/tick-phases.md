# Phases in a tick

**Status:** design settled (2026-11-23), not started. Where in a tick the server runs work, part of
[scheduling](README.md). The KSP facts below are read from the `Assembly-CSharp` IL of KSP 1.12.5,
and the hook order is confirmed in game, under [Measured](#measured).

## Problem

The server runs at one phase, ahead of the game's scripts. A fly-by-wire program reads the pilot's
input, computes and writes. At that phase it reads the previous tick's input, as the game reads the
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

## Phases

| Phase | KSP hook | A write lands | A read sees |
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
* **Reading and replacing the pilot's input** is `SpaceCenter.PilotInput`, over
  `FlightInputHandler.state`. The `Control` getters return the input applied to the vessel, last
  tick's `ctrlState`, and the `Control` setters add to the pilot's input. A `PilotInput` write at
  `AfterInput` replaces the input before `SetControlState` copies it to the active vessel. A write
  elsewhere throws: the game rereads the bindings into `FlightInputHandler.state` every tick, so a
  write at `BeforeInput` would be lost. KSA needs its own equivalent, after finding where it reads
  the pilot's input.
* **Part modules and `FlightInputHandler` share the default order.** Which of them takes
  `ctrlState` in the tick it is set is the game's property. A write at `AfterInput` lands with the
  pilot's input either way.
* **`BeforePhysics` comes after the scripts at the default order.** A mod at a higher order, or in a
  late `TimingManager` stage, can still run after it.
* **`AfterPhysics` differs from the next `BeforeInput`** when a frame ends between them. `Update`,
  `LateUpdate`, input sampling and rendering run there. Its tick number is the tick just simulated.

### The Frame Phases

| Phase | KSP hook | Use |
| --- | --- | --- |
| `BeforeRender` | A kRPC `LateUpdate` at a late order, after `FlightCamera.LateUpdate` | Drawing and UI from the frame's final positions, and the camera read or set after the game moves it. #251's drawing once a frame |
| `AfterRender` | A coroutine yielding `WaitForEndOfFrame` | Capturing the rendered frame, such as a screenshot or a camera image, and timing the frame |

* **They run while paused.** Unity runs `LateUpdate` and the
  end of frame whether or not the game is paused. A frame with no fixed step still runs them.
* **A hold** at `BeforeRender` keeps the frame from rendering until it ends, so a program can make
  dependent UI calls with no frame showing a partial update. A hold at `AfterRender` delays the
  frame being shown. Each is taken once a frame, bounded by `TickHoldTimeout`. While paused a hold
  blocks the pause menu for its length.
* **No phase before the game's `Update` scripts.** Its only distinct effect is on input that
  `ModuleRCS` latches in `Update`, which a write at `BeforeInput` reaches too.

### The Paused Phase

`Paused` runs once a frame while a simulation scene is paused, from `Addon.Update`, where the
server runs while paused today. It comes before the frame phases.

* **Calls with no context run there** for a connection that set `KRPC.CallsWhilePaused`, which
  replaces the server-wide `PauseServerWithGame`. Other connections' calls wait for the game to
  unpause, apart from procedures that do not touch the simulation.
* **Streams opt in.** A stream at `BeforeInput | Paused` updates whether or not the game runs, and
  one at `Paused` only while it is paused.
* **A hold** there blocks the pause menu for its length.

### Not proposed

| Phase | Why not |
| --- | --- |
| Before the pilot's input, apart from the start of the tick | `FlightInputHandler` and the part modules share the default order, so a hook just before it sits at an arbitrary place among the part modules. `BeforeInput` serves as both |
| After each vessel's control state is assembled, after stock SAS and `OnFlyByWire` | Reads are well defined, but a write reaches only the part modules that have not run yet, which Unity does not fix |
| A `TimingManager` stage | Places kRPC only among mods that use it |

### The Update Phase

`Update` runs once a frame in a scene with no simulation, before the frame phases, and calls with
no context run there. A tick is a step that advances game time. KSP runs fixed steps in its editors,
but no game time passes, so the tick phases do not run there. The space center and tracking station
advance game time, and run ticks. In KSP `Update` runs from `Addon.Update`, where the server runs in
an editor today.

## KSA

Read from the decompiled `KSA.dll` of the current release (2026-11-23). One frame runs one solver
step. `Program.PrepareFrame` runs, in order:

1. Waits for the last solver step, then `Universe.ApplyOrbitSolvers`, `ApplyVehicleSolvers` and
   `ApplyClothSolvers`: the last step's results are applied.
2. `Glfw.PollEvents`, `KfsIntegration.BeforeInputEvents` and `InputEvents.ApplyInputEvents`: the
   pilot's input. Key events set the controlled vehicle's held keys.
3. `Universe.ExecuteNextVehicleSolvers`, which kRPC patches with a prefix. Inside it,
   `PrepareVehicleWorkers` calls `Vehicle.PrepareWorker` on each vehicle, which turns the held keys
   into its control inputs and copies them into the solver's state. The step is then queued.

`Program.OnFrame` then draws the UI, runs `OnPreRender`, renders, and submits the frame in
`PostRender`. StarMap's `[StarMapAfterOnFrame]` is a postfix on `Program.OnFrame`, so it comes
after the frame is rendered.

So kRPC's hook comes after the pilot's input, not before it. Each phase gets a hook with the same
meaning as in KSP:

| Phase | KSA hook |
| --- | --- |
| `AfterPhysics` of the last tick | A postfix on `Universe.ApplyClothSolvers`, the last result applied. New |
| `BeforeInput` | The same postfix, after `AfterPhysics`, before `Glfw.PollEvents` |
| `AfterInput` | The prefix on `Universe.ExecuteNextVehicleSolvers`. Exists |
| `BeforePhysics` | A postfix on `Universe.PrepareVehicleWorkers`: the vehicles have taken their inputs, and the step is not yet queued. New |
| `BeforeRender` | A prefix on `Program.OnPreRender`, which the drawing service already patches |
| `AfterRender` | `[StarMapAfterOnFrame]`, which the server already uses |

* **A pause is a simulation speed of 0**, `Universe.IsPaused`. The solver prefix still runs each
  frame, with a step of no length. Those frames run no tick phase, and `Paused` runs in the
  `Program.OnPreRender` prefix before `BeforeRender`.
* **The editor sets the simulation speed to 0**, and has no simulation, so it runs `Update`, not
  `Paused`. The server tells it apart by `Program.Editor`, not by `Universe.IsPaused`.
* **With no system loaded**, such as at the main menu, the frame runs no solver step, and
  `Program.OnFrame` returns before `OnPreRender`. `Update` runs from `[StarMapAfterOnFrame]`, where
  the server runs then today, and the frame phases do not run.
* **A `PilotInput` equivalent** would read and replace the held keys and control inputs between
  `ApplyInputEvents` and `PrepareWorker`, at the existing prefix.

## Measured

2026-11-23, KSP 1.12.5 on Linux, with a probe stamping `Time.frameCount` at each candidate hook:
in flight on the pad, while paused, and on EVA. The probe stamped three frames in every 250.

| Frames | Order of stamps |
| --- | --- |
| 385 running | `TimingManager` `ObscenelyEarly`, kRPC -100 (`BeforeInput`), `OnRawAxisInput` (`AfterInput`), the active vessel's feed, a script at order 0, `TimingManager` `BetterLateThanNever`, kRPC +10000 (`BeforePhysics`), `WaitForFixedUpdate` (`AfterPhysics`), kRPC `Update` -100, `LateUpdate` at order 0, `TimingManager` late update `BetterLateThanNever`, kRPC `LateUpdate` +10000 (`BeforeRender`), `WaitForEndOfFrame` (`AfterRender`) |
| 74 running | No fixed step: from `Update` on only |
| 1 running | Two fixed steps, each in the full order, then `Update` on |
| 297 paused | No fixed step: `Update`, `LateUpdate`, `BeforeRender`, `AfterRender` |
| 6 on EVA | As running, with no `OnRawAxisInput` |

The order never varied. What it settles:

* **Every hook fires once per fixed step or frame, in the designed order**, including frames with no
  fixed step or with two.
* **`TimingManager`'s earliest stage runs before kRPC's -100 addon.** A mod in an early stage acts
  before `BeforeInput`. Its last stages, in fixed and late update, run before the +10000 hooks, so
  `BeforePhysics` and `BeforeRender` come after every `TimingManager` stage.
* **`OnRawAxisInput` is not raised on EVA**, so the fallback that runs `AfterInput` straight after
  `BeforeInput` is needed.
* **While paused the frame hooks run** and the fixed step hooks do not, as `Paused`, `BeforeRender`
  and `AfterRender` require.

The test install has `pauseServerWithGame = True`, the opposite of the default: there a client
that sets `KRPC.Paused` cannot unpause the game, the lockout D29's exemptions prevent.

2026-11-24, a second probe on the `Basic` craft in an ascent at up to 230 m/s, sampling one tick and
one frame in every 25:

| Check | Result |
| --- | --- |
| `OnRawAxisInput` sets `mainThrottle` to a value alternating per tick. `ModuleEngines.requestedThrottle` is read at `BeforePhysics` | 43 of 43 ticks: `requestedThrottle` equals that tick's `ctrlState.mainThrottle` |
| The camera position at `Update`, `BeforeRender` and `AfterRender` | 80 of 80 frames: it moves between `Update` and `BeforeRender`, and never between `BeforeRender` and `AfterRender` |

* **Part modules run after `FlightInputHandler.FixedUpdate`.** `ModuleEngines.FixedUpdate` reads
  the control state fed that tick, so a write at `AfterInput` reaches the engines in the same tick.
* **The camera has moved by `BeforeRender`**, so a position read there is the rendered one.

`ctrlState.mainThrottle` differed from the value set in `OnRawAxisInput`, as the feed's later
stages adjust the throttle. It still alternated with that value every tick.

### KSA

2026-11-24, KSA v2026.11.16.5901 on Linux, with a Harmony probe on each hook: the `krpctest` save
in a burn at up to 7.6 km/s, then paused. It sampled one frame in every 50, and wrote the throttle
at `AfterInput`, alternating per frame.

| Check | Result |
| --- | --- |
| Hook order, 61 frames running and paused | Always `OnFrame` start, `ApplyClothSolvers` (`AfterPhysics`, `BeforeInput`), `ApplyInputEvents`, the `ExecuteNextVehicleSolvers` prefix (`AfterInput`), the controlled vehicle's `PrepareWorker`, the `PrepareVehicleWorkers` postfix (`BeforePhysics`), the `OnPreRender` prefix (`BeforeRender`), `OnFrame` end (`AfterRender`) |
| The solver state's `EngineThrottle` at `BeforePhysics` | 40 of 40 frames: the value written at `AfterInput` that frame |
| The camera's position and rotation | Running, it moves between the frame start and `BeforeRender`. In 40 of 40 frames, running and paused, it never moves between `BeforeRender` and `AfterRender` |

* **The hooks run in the designed order**, and while paused the solver hooks still run, with a
  step of no length.
* **A write at `AfterInput` reaches that frame's solver step**, through `PrepareWorker`.
* **The camera has moved by `BeforeRender`**, in `OnFrameViewports`.

Not measured: a frame with no system loaded, such as the main menu.

## Next Steps

1. Done, see [Measured](#measured).
2. Done, see [KSA](#ksa).
