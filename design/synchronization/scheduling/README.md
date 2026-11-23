# Scheduling: when the server runs a client's work

**Status:** design settled (2026-11-23), D1 to D30, not started. One design for
[#251](https://github.com/krpc/krpc/issues/251) (tick control) and the timing side of
[#903](https://github.com/krpc/krpc/issues/903) (reverse streams, fire-and-forget, non-blocking
calls). 1.0 fixes the `KRPC` procedures and the wire additions. Client conveniences follow on each
train after the split. The high level view is in [the parent index](../README.md).

## Background

What each GitHub thread asks for, and where this design answers it:

| Thread | Asks | Answered by |
| --- | --- | --- |
| [#251](https://github.com/krpc/krpc/issues/251), Execute one RPC per frame | One call, or one batch, per tick. Drawing calls updated once a frame | `WaitForPhase` at the head of a batch ([tick-control.md](tick-control.md#one-batch-per-tick)). A reverse stream at the frame point `BeforeRender` |
| [#249, comment](https://github.com/krpc/krpc/issues/249#issuecomment-209547453) | A loop of reads may read one tick twice, and cannot tell how many ticks passed | Tick numbers |
| [#903](https://github.com/krpc/krpc/issues/903), Reverse stream / non-blocking control | Two control writes cost about 40 ms. A non-blocking write, or a batch. The thread rejects a batch mode on the connection as hard to debug, in favor of a batch object | Reverse streams, `submit` and batches, fire-and-forget |
| [#1245](https://github.com/krpc/krpc/pull/1245), per thruster RCS control | Fly-by-wire with `next_tick` reads the pilot's input a tick late | The `AfterInput` point ([tick-points.md](tick-points.md)) |
| [#1070](https://github.com/krpc/krpc/pull/1070), the tick hold | Merged as the stopgap for #251 | Replaced by `WaitForPhase` |

The #1245 thread links [the synchronization index](../README.md) as the place this design lives.

## Docs

| Doc | Covers | Release |
| --- | --- | --- |
| [tick-points.md](tick-points.md) | Where in a tick: the points, the KSP and KSA maps, the hooks | 1.0 |
| [tick-control.md](tick-control.md) | Which tick: `WaitForPhase`, holds at a point, tick numbers, #251 | 1.0 |
| [reverse-streams.md](reverse-streams.md) | Client to server streams, latest wins, once per tick | 1.0 server and `KRPC`, client wrappers after |
| [non-blocking-calls.md](non-blocking-calls.md) | `submit` futures and batches. Client APIs only | After the split |
| [fire-and-forget.md](fire-and-forget.md) | `Request.no_response`, negotiated | After the split |
| [clients/](clients/README.md) | The constructs each client exposes, with examples. Python settled | 1.0 and after the split |

## The Model

The server runs four kinds of work for a client. Each runs at a **point** in the tick or frame:

| Kind | Runs | Point |
| --- | --- | --- |
| Request | Once, FIFO per client | `BeforeInput`, or the point a `WaitForPhase` at the head of its batch names |
| Stream, event, function stream | At each of its points, every tick, or every frame at a frame point. A stream sends its value when it changes | Its own, one or several, from its add procedure. Default `BeforeInput` |
| Reverse stream | After an update, latest update wins: once at the start of the next of its points, and again when a hold on the point ends | Its own, one or several, from its add procedure. Default `BeforeInput` |
| Hold | The game waits at one point for one client | The point `WaitForPhase` took it at |

A **tick** is one game step: a KSP fixed update, or a KSA vehicle solver step. Each tick has a
number, counted by the server. A **frame** runs zero or more ticks, then renders, and frames run
while the game is paused.

### Points

| Point | KSP | KSA |
| --- | --- | --- |
| `BeforeInput` | `Addon.FixedUpdate`, ahead of the game's scripts. Today's only point | A postfix on `Universe.ApplyClothSolvers`, before the frame's input is polled |
| `AfterInput` | `FlightInputHandler.OnRawAxisInput`: the pilot's input is read, and no vessel has taken its controls yet | The prefix on `Universe.ExecuteNextVehicleSolvers`, where kRPC runs today: input is applied, and no vehicle has taken it |
| `BeforePhysics` | A second kRPC addon at a positive order, after the game's scripts | A postfix on `Universe.PrepareVehicleWorkers`: vehicles have taken their inputs, and the step is not yet queued |
| `AfterPhysics` | Unity's `WaitForFixedUpdate`, after the physics step | The `ApplyClothSolvers` postfix, before `BeforeInput`: the last step's results are applied |
| `BeforeRender` | `LateUpdate` at a late order: after the camera moves, just before rendering | A prefix on `Program.OnPreRender`, which the drawing service already patches |
| `AfterRender` | A coroutine yielding `WaitForEndOfFrame`: the frame is rendered, not yet shown | `[StarMapAfterOnFrame]`, a postfix on `Program.OnFrame`, after the frame is submitted |
| `Paused` | `Addon.Update` while paused, where the paused server runs today | The `Program.OnPreRender` prefix while paused, before `BeforeRender` |
| `Update` | `Addon.Update` in an editor scene | The `Program.OnPreRender` prefix in the editor. At the main menu, where `OnPreRender` does not run, `[StarMapAfterOnFrame]` |

The tick points run once in every tick, in the order `BeforeInput`, `AfterInput`, `BeforePhysics`,
`AfterPhysics`. The frame points, `BeforeRender` then `AfterRender`, run once in every frame, paused
or not, after the frame's ticks. While paused, `Paused` runs once a frame before them. 
Each game maps each point to a place with the same meaning, so a program sees the same order in
both. KSA runs one solver step a frame: `AfterPhysics` of the last tick and `BeforeInput` of the
next share a hook, before the frame's input is polled. [tick-points.md](tick-points.md) has the detail.

### Order Within a Point

0. **Connections**, at `BeforeInput`, `Paused` and `Update`: new connections, handshakes, the
   approval dialog's answers and disconnects, as `UpdateServers` does today. They run whether or
   not any connection set `CallsWhilePaused`, so a client can connect to a paused game when
   connections need approval.
1. **Inputs.** Reverse streams of the point that received an update since their last run.
2. **Outputs.** Streams and events of the point, in the order each client added them, clients in
   the order they connected. Their updates are sent before step 3 runs.
3. **Actions.** Continuations parked for the point, yielded calls and `WaitForPhase` returns
   included, then requests. New requests run at `BeforeInput`, or at `Paused` while paused, under
   the wait policy and the frame budget, as today. At any point, the requests of a client holding
   it, with no budget. Work a program placed at a point, by a hold, a batch or a stream, runs with
   no budget (D25).
4. When a hold on the point ends, the reverse streams updated since step 1, again.
5. Auto-pilots whose `Phase` is the point compute their output.

So a stream reports the game's state at its point, before kRPC's calls there. Its update reaches
the client before a `WaitForPhase` at that point returns, so a lockstep loop reads fresh streams.
At `BeforeInput`, and at `Paused` while paused, a fast client can react to the update while the
point's calls still run, and the wait policy can wait for it, so a reactive loop completes within
the point without a hold. At any other point a reaction is a call with no context, which runs at
the next `BeforeInput`. Reacting within such a point takes a hold.

The costs, each with a way round:

| Cost | Way round |
| --- | --- |
| A stream does not show a call's write at the same point | A stream at a later point, or a read with a call |
| A function stream runs before the point's calls, so targets set by calls reach it a tick late | Set its targets with a reverse stream, which runs first, or place it at a later point |
| An event triggered by a call's effect fires at its next evaluation | An event at a later point |

The wait policy measures a client's turnaround from the last response sent. It also counts a
stream update sent at the point, so it expects the client's reply.

**Why the order is fixed.** A program that needs an exact order of reads and writes writes it as a
server side function: its body runs in the order written, and a function stream runs it at chosen
points each tick, branching on `CurrentPhase`. A general per-point schedule, placing streams, calls
and the auto-pilot in an editable sequence, was rejected (D21). Calls are not registered items, as
they arrive when the client sends them, so a stream placed after a call would wait on a call that
may never come. Several clients would edit one shared order, and a removal would invalidate the
places others refer to. That is a large interface for cases functions already cover.

## Decisions

All settled 2026-11-23. Ids are for reference.

| Id | Decision | Why |
| --- | --- | --- |
| D1 | Six points, and `Paused` (D23) and `Update` (D28): `BeforeInput`, `AfterInput`, `BeforePhysics` and `AfterPhysics` in each tick, and `BeforeRender` and `AfterRender` each frame (D17) | Each has a use and a cheap hook in KSP, and a place with the same meaning in KSA. Points are cheap to add, and adding them in 1.0 saves a later client release. A value can never be removed, so each needs a defined meaning in both games and a test |
| D2 | Each game maps each point to a place with the same meaning. In KSA: `AfterPhysics` and then `BeforeInput` in a postfix on `ApplyClothSolvers`, `AfterInput` in today's prefix on `ExecuteNextVehicleSolvers`, `BeforePhysics` in a postfix on `PrepareVehicleWorkers`, and the frame points on `OnPreRender` and `[StarMapAfterOnFrame]` | Programs keep one order across games. KSA reads the pilot's input before today's hook, so that hook is `AfterInput`, and `BeforeInput` needs one earlier. See [tick-points.md](tick-points.md#ksa) |
| D3 | A call means "run it now": with no context, at `BeforeInput`, at `Paused` while the simulation is paused, or at `Update` in a scene with no simulation. Only a context changes where it runs. In a hold, the holder's calls run at the held point. A batch can name a point, which the client sends as a `WaitForPhase` at the head of the request. A batch that names none takes its context's point, as in a hold | No per-call phase parameter, which would be a hidden parameter on every call. The API has none so far, and stays clean. A held client's calls must not wait for the next `BeforeInput`, which would freeze the client. No request field, so no negotiation |
| D4 | One procedure, `WaitForPhase(phase, hold)`, for which tick and where in it | Covers the hold, consecutive ticks, #251's one batch per tick and moving within a tick |
| D5 | `HoldTick` and `NextTick` are removed in 1.0. `ReleaseTick` stays | `WaitForPhase` covers both. A loop still needs to end its hold. See D19 |
| D6 | A hold needs no stream rule of its own. Streams run before the calls of their point (D22), so a `WaitForPhase` that takes a hold returns after the holder's streams at that point have been sent | A lockstep loop reads its inputs from streams, with no round trips |
| D7 | Streams and reverse streams take a point through `SetStreamPhase`. One id space | A function stream at `AfterInput` is a server side fly-by-wire loop. One procedure serves both kinds |
| D8 | Reverse stream updates travel as a new `Message` case, outside the request queue | An update is not a request. It needs no id, no response and no FIFO slot |
| D9 | Tick numbers: `KRPC.CurrentTick`, the result of `WaitForPhase`, and `StreamUpdate.tick`. No `Response.tick` | A program can tell which tick a value is from, which #249 asked for. A call that needs its tick asks for it with `CurrentTick` in its batch. A response stamp would say when a request finished, and a yielding request spans ticks |
| D10 | No handshake features list in 1.0 | Every 1.0 addition is gated by a procedure the client calls first. A client sends updates only for an id a reverse stream procedure returned, and on an older server that procedure is not found. New stream update fields read as 0, defined as unknown. The list lands with the first change no procedure can gate, as [protocol-version.md](../../protocol/protocol-version.md) planned |
| D11 | The auto-pilot computes at a point the program sets, `AutoPilot.Phase`, after the calls there. `UpdateMode`, its enum and `AutoPilot.Update` are removed | The auto-pilot is placed as any other work is. A target written at a point is flown in that tick when the auto-pilot runs there. A program reads the auto-pilot's output for a tick at any later point, which `BeforeCalls` gave. A target written in a hold is flown as the hold ends, which `Manual` gave |
| D12 | Names: the enum `TickPhase`, the procedure `WaitForPhase`, the points `BeforeInput` and `AfterInput` | "Stage" is vessel staging in kRPC, and "step" reads as the physics step. `WaitForPhase` reads as a verb, as `AutoPilot.Wait` does. The point names state the one thing that differs between them, and leave room for later points such as `AfterPhysics`. `Control` would collide with the `Control` class |
| D13 | Only game ticks count. A server update while the game is paused is not a tick: `WaitForPhase` waits for the game to unpause, and the tick number does not change | A tick number then means the game state advanced. A lockstep loop stops with the game, and a hold at a tick point can no longer block the pause menu. A client waiting in `WaitForPhase` cannot unpause the game from the same connection, which the docs state |
| D14 | Each point of a tick is held at most once, each hold with its own `TickHoldTimeout` | A program can hold `BeforeInput` and then `AfterInput` in one tick, and two clients can hold different points of one tick. A tick freezes for at most two timeouts. Holding a point once per tick keeps the reason for today's rule: no client defers a point by releasing and holding again |
| D15 | A reverse stream updated during a hold on its point applies again when the hold ends, after the holder's calls and before the point's streams | A lockstep loop that writes through reverse streams lands its writes in the tick, as setter calls do. A reverse stream applies at most twice in a tick, so latest wins still bounds its cost |
| D16 | A reverse stream of a server side function has a procedure of its own, `AddReverseFunctionStream`, in 1.0 | A client loop sends its inputs as fast as it runs, and the server runs the function once per tick with the latest ones: the main control loop case of reverse streams. A call to `RunFunction` through `AddReverseStream` would resend the function in every update, and is not the documented form |
| D17 | Two frame points, `BeforeRender` and `AfterRender`, once a frame after the frame's ticks, run while paused, holdable. `BeforeRender` runs in late `LateUpdate`, after the camera moves. `AfterRender` runs at the end of the frame, after rendering. `WaitForPhase` at a frame point returns every frame, with the tick number unchanged while paused. A hold follows the tick point rules: once a frame, its own `TickHoldTimeout` | #251 asks for drawing once a frame. Before rendering and after the camera moves, drawing and UI use the frame's final positions, and the camera can be read or set. After rendering, a program can capture the frame or time it. A point before the game's `Update` scripts has no use the others lack. Frames run while paused, so drawing, camera and UI programs keep working. A hold lets a program update the UI within one frame |
| D18 | Reverse streams and fire-and-forget both stay, as designed | A reverse stream is a stream: the client throws data at the server, and the server acts on the latest, once per tick, with errors reported. A client loop runs faster than the game with no synchronization calls. Fire-and-forget is the plain write, and a client wanting once per tick coalesces itself and paces with `WaitForPhase` |
| D19 | 1.0 may break 0.8 programs at the service level. The tick hold and the auto-pilot's `UpdateMode` are removed, with no deprecation | 1.0 is a clean release. The wire changes stay additive on protocol version 2 |
| D20 | `TickPhase` is a flags enumeration, and a stream can run at several points. `StreamUpdate.phase` names the point of each update. `KRPC.CurrentPhase` gives the point a call or function runs at. `WaitForPhase` and `AutoPilot.Phase` take exactly one point | A value before and after a physics step, an event checked at several points, and one function acting at several points, branching on `CurrentPhase`. `GameScene` and `MapFilterType` are flags already, and server side functions combine and compare flags. One stream per point would need a stream each, and a function could not keep state across its runs |
| D21 | A fixed order within a point, as in [Order Within a Point](#order-within-a-point). Server side functions give any finer order. No per-point schedule API | See [Why the order is fixed](#order-within-a-point). A schedule API would be additive later, if a program needs one |
| D22 | Within a point: reverse streams, then streams and events, then continuations and calls, then the auto-pilot. Streams run before calls, where today they run after | Reading data is the main use of a stream, and a stream at a point then reports the game's state there. A lockstep loop gets fresh streams, and at `BeforeInput` a fast client can react within the point. The costs have ways round, listed under [Order Within a Point](#order-within-a-point). 1.0 may break 0.8 (D19) |
| D23 | A seventh point, `Paused`: once a frame while the game is paused, before the frame points, A call with no context runs there while paused. | Calls keep working in a paused game, so a program can unpause it, plan or read. `CurrentPhase` says honestly where such a call ran. A stream can run only while the game runs, only while paused, or both. `WaitForPhase (Paused)` waits for a pause, as a tick point waits for the game to run |
| D28 | A tick is a step that advances game time, so ticks run only in simulation scenes: KSP flight, space center and tracking station, and KSA flight. An eighth point, `Update`: once a frame in a scene with no simulation, such as an editor, before the frame points. Calls with no context run there. `Paused` covers only a paused simulation scene | Calls must run in the editors and other non-simulation scenes. KSP runs fixed steps in its editors but no game time passes, and KSA's editor runs a step of no length, so neither is a tick. Both games then behave alike. A stream can tell a paused simulation from a scene with none by its points |
| D29 | A per-connection `KRPC.CallsWhilePaused`, default false, in place of the server-wide `PauseServerWithGame`. It decides whether the connection's calls with no context run at `Paused` or wait for the game to unpause. Procedures that do not touch the simulation always run, by a flag on the procedure. Calls keep their order | A script unaware of pausing waits out a pause and no longer acts while the player has paused, and a tool that works while paused opts in. Streams, holds and batches already name their points. The exemptions let a client connect, unpause and manage streams, which a program that pauses the game itself needs |
| D30 | Connection handling, approval included, runs at the start of `BeforeInput`, `Paused` and `Update`, paused or not, whatever `CallsWhilePaused` says | With the approval dialog on, a client could otherwise never connect to a paused game. A paused frame always has `Paused`, so an answer in the dialog is handled within the frame |
| D24 | A stream starts with its settings: every add procedure takes optional `phases` and `rate` parameters, with no settings structure. Streams and function streams also take `changesOnly`, default true: with it off, every evaluation sends an update. Events do not take it. In the clients they are optional parameters after the call. Python takes them keyword-only, and Java in an overload with them first | A stream never sends a value from the wrong point first. With `changesOnly` off, a value's tick and point say where the stream last ran, so a loop can check freshness and a stream with no value shows its runs. An event sending every evaluation would fire every tick. A default keeps 0.8 clients working. Two settings need no structure, and a later one is another optional parameter. In Python a procedure parameter named `phases` or `rate` then passes positionally. An escape hatch, such as an options object, can be added if one ever clashes. `SetStreamPhase` and `SetStreamRate` change a running stream |
| D25 | The frame budget and the wait policy apply only where calls with no context run: `BeforeInput`, and `Paused` while paused. Work a program placed at a point, by a hold, a batch headed by `WaitForPhase` or a stream, runs with no budget | Budgets stop a tight loop of default calls stalling the game. Work placed at a point is sized by the program: a hold by its length and timeout, a batch by its calls, a stream by its evaluation. Only `BeforeInput` and `Paused` serve new requests, so only there can a wait gain a call |
| D26 | `SpaceCenter.PilotInput`, in 1.0: the pilot's raw input for the active vessel, read at any point, written only at `AfterInput`, where a write replaces the input for the tick | `AfterInput`'s motivating case, fly-by-wire in #1245, needs this tick's pilot input and a way to replace it. `Control` returns the applied input and adds to the pilot's. The game rereads the bindings each tick, so a write elsewhere would be lost |
| D27 | In 1.0, the clients with streams ship stream settings when adding, stream tick and phase, reverse streams and the reader rule, with conformance tests. A lockstep loop helper, batches and fire-and-forget follow on each train | Without these a client cannot use the 1.0 server's features correctly. The helper is a convenience over `WaitForPhase` and `ReleaseTick` |

## Open Questions

None at present.

## Protocol Version 2

Each wire addition follows the rules in [protocol-version.md](../../protocol/protocol-version.md)
under "Additive changes", so a 0.8 client still connects to a 1.0 server. A 0.8 program that uses a
removed procedure gets "procedure not found" (D19).

| Addition | Kind | Negotiated | 0.8 client |
| --- | --- | --- | --- |
| `TickPhase`, `WaitForPhase`, `CurrentTick`, `CurrentPhase`, `SetStreamPhase` | `KRPC` procedures | No, `GetServices` lists them | Unaffected |
| `HoldTick`, `NextTick` removed | `KRPC` procedures | No | A program that uses them gets "procedure not found" |
| `AutoPilot.UpdateMode`, `AutoPilotUpdateMode`, `AutoPilot.Update` removed | SpaceCenter members | No | A program that uses them gets "procedure not found" |
| `StreamUpdate.tick`, `StreamUpdate.phase` | Fields | No, a client ignores them | Unaffected |
| `AddReverseStream`, `AddReverseFunctionStream` | `KRPC` procedures | No, `GetServices` lists them | Unaffected, never calls them |
| `Message.reverse_stream_update` | Client to server message | No, sent only to an id a reverse stream procedure returned | Unaffected, never sends it |
| `Request.no_response`, after the split | Field | Decided with fire-and-forget | Unaffected, never sets it |

No item needs protocol version 3.

## Work

Each PR is mergeable on its own, in this order. 1.0 may break 0.8 (D19), so behavior changes need
no deprecation.

| PR | Work | Needs |
| --- | --- | --- |
| 1 | Tick numbers and the enum: `TickPhase`, the tick counter from game start, `CurrentTick`, `CurrentPhase`, `StreamUpdate.tick` and `.phase` | — |
| 2 | Points in core and KSP: the scheduler run per point, the KSP hooks, ticks only in simulation scenes, `Paused` and `Update`, the order within a point (streams before calls), budgets and waits only at `BeforeInput` and `Paused`, connection handling at the start, `CallsWhilePaused` and the exemption flag, `PauseServerWithGame` removed | 1 |
| 3 | Points in KSA: the new hooks on `ApplyClothSolvers` and `PrepareVehicleWorkers`, `Update` for the editor and menu | 2 |
| 4 | Stream settings: `phases` and `rate` on the add procedures, `SetStreamPhase`, streams at several points | 2 |
| 5 | `WaitForPhase` and holds at a point. `HoldTick` and `NextTick` removed, their docs, examples and tests moved | 2 |
| 6 | SpaceCenter: `AutoPilot.Phase` in place of `UpdateMode`, and `PilotInput` | 2 |
| 7 | Reverse streams on the server: the message, `AddReverseStream`, `AddReverseFunctionStream`, `ServerStatistics.ReverseStreams` | 4 |
| 8 | Clients with streams (Python, C#, Java, JavaScript, C++): stream settings as D24 gives them, `tick` and `phase` beside each value, and the reader rule. Conformance tests | 1, 4 |
| 9 | Clients: reverse streams of a call and of a function, with `update`, `remove` and the error raised on the next update. Conformance tests | 7, 8 |
| Later | Each train after the split: a lockstep loop helper, `submit` and batches, a batch at a point, fire-and-forget, asyncio | — |

The `KRPC` and SpaceCenter additions reach every client, Lua and C-nano included, through clientgen,
with no PR of their own. PRs 2 and 3 are the large ones: 2 changes when every call and stream runs.
