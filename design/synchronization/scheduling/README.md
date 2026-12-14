# Scheduling: when the server runs a client's work

**Status:** design settled (2026-11-23), D1 to D41, not started. One design for
[#251](https://github.com/krpc/krpc/issues/251) (tick control) and the timing side of
[#903](https://github.com/krpc/krpc/issues/903) (reverse streams, fire-and-forget, non-blocking
calls). 1.0 fixes the `KRPC` procedures and the wire additions. Client conveniences follow on each
train after the split. The high level view is in [the parent index](../README.md).

## Background

What each GitHub thread asks for, and where this design answers it:

| Thread | Asks | Answered by |
| --- | --- | --- |
| [#251](https://github.com/krpc/krpc/issues/251), Execute one RPC per frame | One call, or one batch, per tick. Drawing calls updated once a frame | `WaitForPhase` at the head of a batch ([tick-control.md](tick-control.md#one-batch-per-tick)). A reverse stream at the frame phase `BeforeRender` |
| [#249, comment](https://github.com/krpc/krpc/issues/249#issuecomment-209547453) | A loop of reads may read one tick twice, and cannot tell how many ticks passed | Tick numbers |
| [#903](https://github.com/krpc/krpc/issues/903), Reverse stream / non-blocking control | Two control writes cost about 40 ms. A non-blocking write, or a batch. The thread rejects a batch mode on the connection as hard to debug, in favor of a batch object | Reverse streams, `submit` and batches, fire-and-forget |
| [#1245](https://github.com/krpc/krpc/pull/1245), per thruster RCS control | Fly-by-wire with `next_tick` reads the pilot's input a tick late | The `AfterInput` phase ([tick-phases.md](tick-phases.md)) |
| [#1070](https://github.com/krpc/krpc/pull/1070), the tick hold | Merged as the stopgap for #251 | Replaced by `WaitForPhase` |

The #1245 thread links [the synchronization index](../README.md) as the place this design lives.

## Docs

| Doc | Covers | Release |
| --- | --- | --- |
| [tick-phases.md](tick-phases.md) | Where in a tick: the phases, the KSP and KSA maps, the hooks | 1.0 |
| [tick-control.md](tick-control.md) | Which tick: `WaitForPhase`, holds at a phase, tick numbers, #251 | 1.0 |
| [reverse-streams.md](reverse-streams.md) | Client to server streams, latest wins, once per tick | 1.0 server and `KRPC`, client wrappers after |
| [non-blocking-calls.md](non-blocking-calls.md) | `submit` futures and batches. Client APIs only | `submit` 1.0 (D40), batches after the split |
| [fire-and-forget.md](fire-and-forget.md) | `Request.no_response`, negotiated | After the split |
| [operations.md](operations.md) | Procedures that span ticks: `Operation<T>`, steps, plain calls that wait, and overtakeable requests. Replaces `YieldException` | 1.0 |
| [clients/](clients/README.md) | The constructs each client exposes, with examples. Python settled | 1.0 and after the split |
| [service-tests.md](service-tests.md) | The in-game service tests: today's wall-clock waits, and test helpers on ticks, frames and holds | Proposal, steps after PRs 0 to 10 |

## The Model

The server runs four kinds of work for a client. Each runs at a **phase** in the tick or frame:

| Kind | Runs | Phase |
| --- | --- | --- |
| Request | Once, FIFO per client | `BeforeInput`, or the phase a `WaitForPhase` at the head of its batch names |
| Stream, event, function stream | At each of its phases, every tick, or every frame at a frame phase. A stream sends its value when it changes | Its own, one or several, from its add procedure. Default `BeforeInput` |
| Reverse stream | After an update, latest update wins: once at the start of the next of its phases, and again when a hold on the phase ends | Its own, one or several, from its add procedure. Default `BeforeInput` |
| Hold | The game waits at one phase for one client | The phase `WaitForPhase` took it at |

A **tick** is one game step: a KSP fixed update, or a KSA vehicle solver step. Each tick has a
number, counted by the server. A **frame** runs zero or more ticks, then renders, and frames run
while the game is paused.

### Phases

| Phase | KSP | KSA |
| --- | --- | --- |
| `BeforeInput` | `Addon.FixedUpdate`, ahead of the game's scripts. Today's only phase | A postfix on `Universe.ApplyClothSolvers`, before the frame's input is polled |
| `AfterInput` | `FlightInputHandler.OnRawAxisInput`: the pilot's input is read, and no vessel has taken its controls yet | The prefix on `Universe.ExecuteNextVehicleSolvers`, where kRPC runs today: input is applied, and no vehicle has taken it |
| `BeforePhysics` | A second kRPC addon at a positive order, after the game's scripts | A postfix on `Universe.PrepareVehicleWorkers`: vehicles have taken their inputs, and the step is not yet queued |
| `AfterPhysics` | Unity's `WaitForFixedUpdate`, after the physics step | The `ApplyClothSolvers` postfix, before `BeforeInput`: the last step's results are applied |
| `BeforeRender` | `LateUpdate` at a late order: after the camera moves, just before rendering | A prefix on `Program.OnPreRender`, which the drawing service already patches |
| `AfterRender` | A coroutine yielding `WaitForEndOfFrame`: the frame is rendered, not yet shown | `[StarMapAfterOnFrame]`, a postfix on `Program.OnFrame`, after the frame is submitted |
| `Paused` | `Addon.Update` while paused, where the paused server runs today | The `Program.OnPreRender` prefix while paused, before `BeforeRender` |
| `Update` | `Addon.Update` in an editor scene | The `Program.OnPreRender` prefix in the editor. At the main menu, where `OnPreRender` does not run, `[StarMapAfterOnFrame]` |

The tick phases run once in every tick, in the order `BeforeInput`, `AfterInput`, `BeforePhysics`,
`AfterPhysics`. The frame phases, `BeforeRender` then `AfterRender`, run once in every frame, paused
or not, after the frame's ticks. While paused, `Paused` runs once a frame before them. 
Each game maps each phase to a place with the same meaning, so a program sees the same order in
both. KSA runs one solver step a frame: `AfterPhysics` of the last tick and `BeforeInput` of the
next share a hook, before the frame's input is polled. [tick-phases.md](tick-phases.md) has the detail.

### Order Within a Phase

0. **Connections**, at `BeforeInput`, `Paused` and `Update`: new connections, handshakes, the
   approval dialog's answers and disconnects, as `UpdateServers` does today. They run whether or
   not any connection set `CallsWhilePaused`, so a client can connect to a paused game when
   connections need approval.
1. **Inputs.** Reverse streams of the phase that received an update since their last run.
2. **Outputs.** Streams and events of the phase, in the order each client added them, clients in
   the order they connected. Their updates are sent before step 3 runs.
3. **Actions.** Operation steps and continuations parked for the phase, then requests. An
   operation's next step is parked as D33 and D37 give, and a `WaitForPhase` return at its phase.
   A request stopped at a waiting call runs its later calls once the call completes (D32). New requests run at `BeforeInput`, or at `Paused` while paused, under
   the wait policy and the frame budget, as today. At any phase, the requests of a client holding
   it, with no budget. Work a program placed at a phase, by a hold, a batch or a stream, runs with
   no budget (D25).
4. When a hold on the phase ends, the reverse streams updated since step 1, again.
5. Auto-pilots whose `Phase` is the phase compute their output.

So a stream reports the game's state at its phase, before kRPC's calls there. Its update reaches
the client before a `WaitForPhase` at that phase returns, so a lockstep loop reads fresh streams.
At `BeforeInput`, and at `Paused` while paused, a fast client can react to the update while the
phase's calls still run, and the wait policy can wait for it, so a reactive loop completes within
the phase without a hold. At any other phase a reaction is a call with no context, which runs at
the next `BeforeInput`. Reacting within such a phase takes a hold.

The costs, each with a way round:

| Cost | Way round |
| --- | --- |
| A stream does not show a call's write at the same phase | A stream at a later phase, or a read with a call |
| A function stream runs before the phase's calls, so targets set by calls reach it a tick late | Set its targets with a reverse stream, which runs first, or place it at a later phase |
| An event triggered by a call's effect fires at its next evaluation | An event at a later phase |

The wait policy measures a client's turnaround from the last response sent. It also counts a
stream update sent at the phase, so it expects the client's reply.

**Why the order is fixed.** A program that needs an exact order of reads and writes writes it as a
server side function: its body runs in the order written, and a function stream runs it at chosen
phases each tick, branching on `CurrentPhase`. A general per-phase schedule, placing streams, calls
and the auto-pilot in an editable sequence, was rejected (D21). Calls are not registered items, as
they arrive when the client sends them, so a stream placed after a call would wait on a call that
may never come. Several clients would edit one shared order, and a removal would invalidate the
places others refer to. That is a large interface for cases functions already cover.

## Decisions

All settled 2026-11-23. Ids are for reference.

| Id | Decision | Why |
| --- | --- | --- |
| D1 | Six phases, and `Paused` (D23) and `Update` (D28): `BeforeInput`, `AfterInput`, `BeforePhysics` and `AfterPhysics` in each tick, and `BeforeRender` and `AfterRender` each frame (D17) | Each has a use and a cheap hook in KSP, and a place with the same meaning in KSA. Phases are cheap to add, and adding them in 1.0 saves a later client release. A value can never be removed, so each needs a defined meaning in both games and a test |
| D2 | Each game maps each phase to a place with the same meaning. In KSA: `AfterPhysics` and then `BeforeInput` in a postfix on `ApplyClothSolvers`, `AfterInput` in today's prefix on `ExecuteNextVehicleSolvers`, `BeforePhysics` in a postfix on `PrepareVehicleWorkers`, and the frame phases on `OnPreRender` and `[StarMapAfterOnFrame]` | Programs keep one order across games. KSA reads the pilot's input before today's hook, so that hook is `AfterInput`, and `BeforeInput` needs one earlier. See [tick-phases.md](tick-phases.md#ksa) |
| D3 | A call means "run it now": with no context, at `BeforeInput`, at `Paused` while the simulation is paused, or at `Update` in a scene with no simulation. Only a context changes where it runs. In a hold, the holder's calls run at the held phase. A batch can name a phase, which the client sends as a `WaitForPhase` at the head of the request. A batch that names none takes its context's phase, as in a hold | No per-call phase parameter, which would be a hidden parameter on every call. The API has none so far, and stays clean. A held client's calls must not wait for the next `BeforeInput`, which would freeze the client. No request field, so no negotiation |
| D4 | One procedure, `WaitForPhase(phase, hold)`, for which tick and where in it | Covers the hold, consecutive ticks, #251's one batch per tick and moving within a tick |
| D5 | `HoldTick` and `NextTick` are removed in 1.0. `ReleaseTick` stays | `WaitForPhase` covers both. A loop still needs to end its hold. See D19 |
| D6 | A hold needs no stream rule of its own. Streams run before the calls of their phase (D22), so a `WaitForPhase` that takes a hold returns after the holder's streams at that phase have been sent | A lockstep loop reads its inputs from streams, with no round trips |
| D7 | Streams and reverse streams take a phase through `SetStreamPhase`. One id space | A function stream at `AfterInput` is a server side fly-by-wire loop. One procedure serves both kinds |
| D8 | Reverse stream updates travel as a new `Message` case, outside the request queue | An update is not a request. It needs no id, no response and no FIFO slot |
| D9 | Tick numbers: `KRPC.CurrentTick`, the result of `WaitForPhase`, and `StreamUpdate.tick`. Revised by D38: `Response.tick` and `phase` say where a request completed | A program can tell which tick a value is from, which #249 asked for. A response stamp was first left out, as it says when a request finished and a yielding request spanned ticks. A submitted operation's completion is exactly that stamp |
| D10 | No handshake features list in 1.0 | Every 1.0 addition is gated by a procedure the client calls first. A client sends updates only for an id a reverse stream procedure returned, and on an older server that procedure is not found. New stream update fields read as 0, defined as unknown. The list lands with the first change no procedure can gate, as [protocol-version.md](../../protocol/protocol-version.md) planned |
| D11 | The auto-pilot computes at a phase the program sets, `AutoPilot.Phase`, after the calls there. `TickPhase.None` is manual, run by `AutoPilot.Update`. `UpdateMode` and its enum are removed | The auto-pilot is placed as any other work is. A target written at a phase is flown in that tick when the auto-pilot runs there. A program reads the auto-pilot's output for a tick at any later phase, which `BeforeCalls` gave. A target written in a hold is flown as the hold ends. Manual mode stays for a program that reads the output in the same hold, or stops the auto-pilot by no longer driving it. A mode before or after the calls within a phase would be the one exception to the fixed order (D21) |
| D12 | Names: the enum `TickPhase`, the procedure `WaitForPhase`, the phases `BeforeInput` and `AfterInput` | "Stage" is vessel staging in kRPC, and "step" reads as the physics step. `WaitForPhase` reads as a verb, as `AutoPilot.Wait` does. The phase names state the one thing that differs between them, and leave room for later phases such as `AfterPhysics`. `Control` would collide with the `Control` class |
| D13 | Only game ticks count. A server update while the game is paused is not a tick: `WaitForPhase` waits for the game to unpause, and the tick number does not change | A tick number then means the game state advanced. A lockstep loop stops with the game, and a hold at a tick phase can no longer block the pause menu. A client waiting in `WaitForPhase` cannot unpause the game from the same connection, which the docs state |
| D14 | Each occurrence of a phase is held at most once, each hold with its own `TickHoldTimeout`, shared by its holders (D31) | A program can hold `BeforeInput` and then `AfterInput` in one tick, and two clients can hold different phases of one tick. A tick freezes for at most one timeout per held phase. Holding a phase once per tick keeps the reason for today's rule: no client defers a phase by releasing and holding again |
| D15 | A reverse stream updated during a hold on its phase applies again when the hold ends, after the holder's calls and before the phase's streams | A lockstep loop that writes through reverse streams lands its writes in the tick, as setter calls do. A reverse stream applies at most twice in a tick, so latest wins still bounds its cost |
| D16 | A reverse stream of a server side function has a procedure of its own, `AddReverseFunctionStream`, in 1.0 | A client loop sends its inputs as fast as it runs, and the server runs the function once per tick with the latest ones: the main control loop case of reverse streams. A call to `RunFunction` through `AddReverseStream` would resend the function in every update, and is not the documented form |
| D17 | Two frame phases, `BeforeRender` and `AfterRender`, once a frame after the frame's ticks, run while paused, holdable. `BeforeRender` runs in late `LateUpdate`, after the camera moves. `AfterRender` runs at the end of the frame, after rendering. `WaitForPhase` at a frame phase returns every frame, with the tick number unchanged while paused. A hold follows the tick phase rules: once a frame, its own `TickHoldTimeout` | #251 asks for drawing once a frame. Before rendering and after the camera moves, drawing and UI use the frame's final positions, and the camera can be read or set. After rendering, a program can capture the frame or time it. A phase before the game's `Update` scripts has no use the others lack. Frames run while paused, so drawing, camera and UI programs keep working. A hold lets a program update the UI within one frame |
| D18 | Reverse streams and fire-and-forget both stay, as designed | A reverse stream is a stream: the client throws data at the server, and the server acts on the latest, once per tick, with errors reported. A client loop runs faster than the game with no synchronization calls. Fire-and-forget is the plain write, and a client wanting once per tick coalesces itself and paces with `WaitForPhase` |
| D19 | 1.0 may break 0.8 programs at the service level. The tick hold and the auto-pilot's `UpdateMode` are removed, with no deprecation | 1.0 is a clean release. The wire changes stay additive on protocol version 2 |
| D20 | `TickPhase` is a flags enumeration, and a stream can run at several phases. `StreamUpdate.phase` names the phase of each update. `KRPC.CurrentPhase` gives the phase a call or function runs at. `WaitForPhase` and `AutoPilot.Phase` take exactly one phase | A value before and after a physics step, an event checked at several phases, and one function acting at several phases, branching on `CurrentPhase`. `GameScene` and `MapFilterType` are flags already, and server side functions combine and compare flags. One stream per phase would need a stream each, and a function could not keep state across its runs |
| D21 | A fixed order within a phase, as in [Order Within a Phase](#order-within-a-phase). Server side functions give any finer order. No per-phase schedule API | See [Why the order is fixed](#order-within-a-phase). A schedule API would be additive later, if a program needs one |
| D22 | Within a phase: reverse streams, then streams and events, then continuations and calls, then the auto-pilot. Streams run before calls, where today they run after | Reading data is the main use of a stream, and a stream at a phase then reports the game's state there. A lockstep loop gets fresh streams, and at `BeforeInput` a fast client can react within the phase. The costs have ways round, listed under [Order Within a Phase](#order-within-a-phase). 1.0 may break 0.8 (D19) |
| D23 | A seventh phase, `Paused`: once a frame while the game is paused, before the frame phases, A call with no context runs there while paused. | Calls keep working in a paused game, so a program can unpause it, plan or read. `CurrentPhase` says honestly where such a call ran. A stream can run only while the game runs, only while paused, or both. `WaitForPhase (Paused)` waits for a pause, as a tick phase waits for the game to run |
| D28 | A tick is a step that advances game time, so ticks run only in simulation scenes: KSP flight, space center and tracking station, and KSA flight. An eighth phase, `Update`: once a frame in a scene with no simulation, such as an editor, before the frame phases. Calls with no context run there. `Paused` covers only a paused simulation scene | Calls must run in the editors and other non-simulation scenes. KSP runs fixed steps in its editors but no game time passes, and KSA's editor runs a step of no length, so neither is a tick. Both games then behave alike. A stream can tell a paused simulation from a scene with none by its phases |
| D29 | A per-connection `KRPC.CallsWhilePaused`, default false, in place of the server-wide `PauseServerWithGame`. It decides whether the connection's calls with no context run at `Paused` or wait for the game to unpause. Procedures that do not touch the simulation always run, by a flag on the procedure. Calls keep their order | A script unaware of pausing waits out a pause and no longer acts while the player has paused, and a tool that works while paused opts in. Streams, holds and batches already name their phases. The exemptions let a client connect, unpause and manage streams, which a program that pauses the game itself needs |
| D30 | Connection handling, approval included, runs at the start of `BeforeInput`, `Paused` and `Update`, paused or not, whatever `CallsWhilePaused` says | With the approval dialog on, a client could otherwise never connect to a paused game. A paused frame always has `Paused`, so an answer in the dialog is handled within the frame |
| D24 | A stream starts with its settings: every add procedure takes optional `phases` and `rate` parameters, with no settings structure. Streams and function streams also take `changesOnly`, default true: with it off, every evaluation sends an update. Events do not take it. In the clients they are optional parameters after the call. Python takes them keyword-only, and Java in an overload with them first | A stream never sends a value from the wrong phase first. With `changesOnly` off, a value's tick and phase say where the stream last ran, so a loop can check freshness and a stream with no value shows its runs. An event sending every evaluation would fire every tick. A default keeps 0.8 clients working. Two settings need no structure, and a later one is another optional parameter. In Python a procedure parameter named `phases` or `rate` then passes positionally. An escape hatch, such as an options object, can be added if one ever clashes. `SetStreamPhase` and `SetStreamRate` change a running stream |
| D25 | The frame budget and the wait policy apply only where calls with no context run: `BeforeInput`, and `Paused` while paused. Work a program placed at a phase, by a hold, a batch headed by `WaitForPhase` or a stream, runs with no budget | Budgets stop a tight loop of default calls stalling the game. Work placed at a phase is sized by the program: a hold by its length and timeout, a batch by its calls, a stream by its evaluation. Only `BeforeInput` and `Paused` serve new requests, so only there can a wait gain a call |
| D26 | `SpaceCenter.PilotInput`, in 1.0: the pilot's raw input for the active vessel, read at any phase, written only at `AfterInput`, where a write replaces the input for the tick | `AfterInput`'s motivating case, fly-by-wire in #1245, needs this tick's pilot input and a way to replace it. `Control` returns the applied input and adds to the pilot's. The game rereads the bindings each tick, so a write elsewhere would be lost |
| D27 | In 1.0, the clients with streams ship stream settings when adding, stream tick and phase, reverse streams and the reader rule, with conformance tests. A lockstep loop helper, batches and fire-and-forget follow on each train | Without these a client cannot use the 1.0 server's features correctly. The helper is a convenience over `WaitForPhase` and `ReleaseTick` |
| D31 | Holds are shared. Every client waiting to hold a phase holds its next occurrence together, and the game moves on when the last holder does. A holder's `WaitForPhase` releases and registers for the next phase in one step. Holders' calls run round robin. One `TickHoldTimeout` per occurrence ends the hold for all | Two lockstep loops on their own connections, such as attitude and throttle, each run every tick as though the other were not there, at one phase or at different ones. One holder at a time made them take turns, each getting every other tick. A slow holder slows the tick for the others, which lockstep implies. The freeze stays bounded by one timeout per held phase |
| D32 | A request stops at its first call that yields. The later calls run once it returns, in the update and phase where it does. Each call's result stays in its own `ProcedureResult` | Calls run in order, so a read after staging sees the new vessels. `WaitForPhase` at the head of a batch places the rest of the batch, which D3 relies on. A batch then spans updates when a call in it yields, so a latency-sensitive batch leaves yielding calls out |
| D33 | A yielded step of a plain call, one with no batch phase or hold, runs where the connection's next plain call would: `BeforeInput` while the simulation runs, `Paused` while paused if the connection set `CallsWhilePaused`, `Update` in a scene with no simulation. A step of a call placed by a batch phase or a hold runs at the next occurrence of the phase it yielded at, so a tick phase waits out a pause. A procedure that waits for the game to settle counts ticks, through `CurrentTick`, not updates | A yielded call never runs where its connection's calls would not: with `CallsWhilePaused` off, a pause holds its steps as it holds new calls. A plain call that yields across a pause or unpause carries on where the connection's calls run. A placed call keeps its place in the tick, and an act-then-wait procedure settles there. Counting ticks keeps a step run at `Paused` waiting until ticks advance. Today every step resumes at `BeforeInput`, the only phase |
| D34 | Superseded by D36: operations declare themselves by type. As first decided, a procedure that can yield declares it: `Yields` on `KRPCMethod` and `KRPCProcedure`, `GetterYields` and `SetterYields` on `KRPCProperty`, reported as `Procedure.yields`. An undeclared yield is an error. Reverse streams, function streams, events and functions refuse a declared procedure when added or built. A procedure stream resumes the call, and a yield in a hold ends the caller's share | The docs and stubs mark which calls take several ticks. Tests catch a missing flag, as a static check would need a call graph over helpers shared by several procedures. Since undeclared yields fail, the refusal at add time is complete. A stream of a readout the game computes over several ticks is the one stream use of a yield. Third-party services that yield add the flag, which 1.0 may require (D19) |
| D35 | `Services.RunInUpdate` is superseded by `Step.Update` (D37). A procedure whose meaning depends on the phase declares the phases it supports: `Phases` on `KRPCMethod` and `KRPCProcedure`, `GetterPhases` and `SetterPhases` on `KRPCProperty`, default every phase, reported as `Procedure.phases`. A call elsewhere fails with an unsupported phase error, checked beside the scene check. A stream or reverse stream whose phases include an unsupported one is refused when added. A game action that must run at a place no phase gives, such as Unity's `Update`, is deferred by its service through `Services.RunInUpdate`, one core queue run from `Addon.Update`, and yields until done. Restrictions are added only on evidence, from an in-game sweep of the act-then-wait procedures at every phase | `PilotInput` writes mean something only at `AfterInput` (D26). Scene loads and EVA spawns misbehave from the physics step (#1117), so their services already defer them to `Update` with their own queues, which the core queue replaces. Deferral keeps such a call usable at any phase, so a placed batch does not fail on it. The program sets a stream's phases, so a mismatch is reported at once, where an unavailable scene holds a stream |
| D36 | Procedures that span ticks are operations: a method returning `Operation<T>` built from an iterator of `Step`, or, for a setter, a `KRPCPropertySetter` method returning `Operation`. A getter cannot be one. `Procedure.operation` in the definitions. `YieldException` is removed ([operations.md](operations.md)) | The type is a static declaration, so no undeclared yield can exist. The compiler builds the state machine each procedure builds by hand today. Disposing runs `finally`, so cleanup and cancellation come free. Iterators compile for net472 and run on KSP's Mono |
| D37 | Steps place themselves: `Next`, `Ticks`, `Until` with a timeout, `Phase`, `Update`, `Return`. The place is D33's | Waits count ticks by construction. Deferral to the game's frame update is one step, not a queue per service |
| D38 | A plain call to an operation waits, as a yielding call does today. A request marked `overtakeable` lets the client's later requests run past it while it waits, with its response sent when it completes. `Response.tick` and `phase` say where a request completed. `Cancel { id }` disposes the operation an overtakeable request waits on | Scripts stay sequential and every program keeps working. A program that must not block, such as a lockstep loop or a warp beside other calls, submits the operation. A response out of order is one message, sent as soon as the request completes, and clients already match by id. A stream handle would arrive a phase late, cost two messages, and need streams |
| D39 | A value the game has not computed yet throws `NotReadyException`. A plain call retries it at its place each tick, up to its limit, and a stream holds | Readouts stay properties and streams. No stream runs an operation, so a stream never repeats an action |
| D40 | One non-blocking call in the clients, `submit`, in 1.0. It marks every request overtakeable, for plain calls and operations alike, with one future type. Blocking calls send unmarked requests | One form needs no knowledge of which procedures are operations. A plain call never waits, so the mark changes nothing for it, and it gains a completion tick |
| D41 | `RunFunction` may start an operation with `Expression.Start (call)`, in 1.0. The action runs in place, and the request completes once the function and every operation it started have, with the first error if any. Function streams, events and reverse function streams refuse `Start` | A function stages, undocks or warps and carries on in the same tick, which the deferred call was for. Tying the operations to the request gives the client their errors and lets `Cancel` and disconnect stop them, the deferred call's open problems. A stream would start the operation on every evaluation |
| D42 | Clients send every dirty reverse stream in one update message, latest arguments only. During a hold they keep updates and send them in one message before the next request, in 1.0 | Superseded updates cost nothing on the wire, and a loop writing several streams sends one message per tick. A hold ends only at a request of the holder or a timeout, so keeping them changes nothing in the game |
| D43 | A reverse stream batch sends a group of updates in one message, so they apply in the same tick, after the split. An update inside a call batch is allowed and stays outside it. Batches of either kind do not nest | Same-tick writes without a server side function, which the clients with only the expression API need. Updates apply at the start of their phase before its requests, wherever they are written, so a rule on their place gains nothing. A nested batch has no defined message |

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
| `AutoPilot.UpdateMode`, `AutoPilotUpdateMode` removed | SpaceCenter members | No | A program that uses them gets "procedure not found" |
| `StreamUpdate.tick`, `StreamUpdate.phase` | Fields | No, a client ignores them | Unaffected |
| `AddReverseStream`, `AddReverseFunctionStream` | `KRPC` procedures | No, `GetServices` lists them | Unaffected, never calls them |
| `Message.reverse_stream_update` | Client to server message | No, sent only to an id a reverse stream procedure returned | Unaffected, never sends it |
| `Procedure.operation`, `Procedure.phases` | Fields | No, a client ignores them | Unaffected |
| `Request.overtakeable`, `Response.tick`, `Response.phase` | Fields | No. A 0.8 server runs the request in line | Unaffected |
| `Message.cancel` | Client to server message | No. A 0.8 server skips it | Unaffected, never sends it |
| `YieldException` removed | Service API | No | Unaffected. Third-party services that yield move to operations |
| `Request.no_response`, after the split | Field | Decided with fire-and-forget | Unaffected, never sets it |

No item needs a protocol version bump. 0.9 is on version 3, for inheritance (#1459), so 1.0 adds to
version 3, and the clients it leaves unaffected are the 0.9 ones.

## Work

Each PR is mergeable on its own, in this order. 1.0 may break 0.8 (D19), so behavior changes need
no deprecation.

| PR | Work | Needs |
| --- | --- | --- |
| 0 | Operations (D36, D37, D39): `Operation<T>`, `Step`, the core runner, plain calls waiting, `NotReadyException`, the scanner. Every yielding procedure moved to an operation, each with a test that waits, `ScanSat.Map` cleanup in `finally`. `YieldException` removed. A tick is an unpaused server update until PR 1. Built 2026-12-05 ([operations.md](operations.md#as-built-in-pr-0)) | — |
| 1 | Tick numbers and the enum: `TickPhase`, the tick counter from game start, `CurrentTick`, `CurrentPhase`, `StreamUpdate.tick` and `.phase` | — |
| 2 | Phases in core and KSP: the scheduler run per phase, a request stopping at a waiting call (D32), operation steps placed as D33 and D37 give, the KSP hooks, ticks only in simulation scenes, `Paused` and `Update`, the order within a phase (streams before calls), budgets and waits only at `BeforeInput` and `Paused`, connection handling at the start, `CallsWhilePaused` and the exemption flag, `PauseServerWithGame` removed | 1 |
| 3 | Phases in KSA: the new hooks on `ApplyClothSolvers` and `PrepareVehicleWorkers`, `Update` for the editor and menu | 2 |
| 3b | Procedure phases (D35): the `Phases` flags, `Procedure.phases`, the unsupported phase error, streams and reverse streams refusing a mismatch, docgen and clientgen notes, `PilotInput` declared. The in-game sweep of the act-then-wait procedures at every phase, on KSP and KSA, with a restriction or a deferral for each failure | 2, 3 |
| 4 | Stream settings: `phases` and `rate` on the add procedures, `SetStreamPhase`, streams at several phases | 2 |
| 5 | `Procedure.operation`, with docgen and clientgen notes. `WaitForPhase` and holds at a phase. `HoldTick` and `NextTick` removed, their docs, examples and tests moved. Overtakeable requests, `Response.tick` and `phase`, `Cancel` for an overtakeable request, `ServerStatistics.Operations` (D38) | 0, 2 |
| 6 | SpaceCenter: `AutoPilot.Phase` in place of `UpdateMode`, and `PilotInput` | 2 |
| 7 | Reverse streams on the server: the message, `AddReverseStream`, `AddReverseFunctionStream`, `ServerStatistics.ReverseStreams`, refusing operations | 0, 4 |
| 8 | Clients with streams (Python, C#, Java, JavaScript, C++): stream settings as D24 gives them, `tick` and `phase` beside each value, and the reader rule. Conformance tests | 1, 4 |
| 9 | Clients: reverse streams of a call and of a function, with `update`, `remove` and the error raised on the next update. Conformance tests | 7, 8 |
| 10 | Clients with streams: `submit` and its future, every request overtakeable (D40), with result, `cancel` through `Cancel`, a done callback and `sample()`. Conformance tests | 5, 8 |
| 11 | Functions starting operations (D41): `Expression.Start`, `RunFunction` completing with its operations, the refusal in streams and events, Python `krpc.start`, C# `Function.Start` | 5 |
| Later | Each train after the split: a lockstep loop helper, batches, a batch at a phase, fire-and-forget, asyncio | — |

The `KRPC` and SpaceCenter additions reach every client, Lua and C-nano included, through clientgen,
with no PR of their own. PRs 2 and 3 are the large ones: 2 changes when every call and stream runs.
