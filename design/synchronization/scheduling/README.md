# Scheduling: when the server runs a client's work

**Status:** proposal (2026-11-23), design open and being iterated. One design for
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

## The Model

The server runs four kinds of work for a client. Each runs at a **point** in the tick or frame:

| Kind | Runs | Point |
| --- | --- | --- |
| Request | Once, FIFO per client | `BeforeInput`, or the point a `WaitForPhase` at the head of its batch names |
| Stream, event, function stream | At each of its points, every tick, or every frame at `BeforeRender`. A stream sends its value when it changes | Its own, one or several, from `SetStreamPhase`. Default `BeforeInput` |
| Reverse stream | After a push, latest push wins: once at the start of the next of its points, and again when a hold on the point ends | Its own, one or several, from `SetStreamPhase`. Default `BeforeInput` |
| Hold | The game waits at one point for one client | The point `WaitForPhase` took it at |

A **tick** is one game step: a KSP fixed update, or a KSA vehicle solver step. Each tick has a
number, counted by the server. A **frame** runs zero or more ticks, then renders, and frames run
while the game is paused.

### Points

| Point | KSP | KSA |
| --- | --- | --- |
| `BeforeInput` | `Addon.FixedUpdate`, ahead of the game's scripts. Today's only point | The prefix on `Universe.ExecuteNextVehicleSolvers`. Today's only point |
| `AfterInput` | `FlightInputHandler.OnRawAxisInput`: the pilot's input is read, and no vessel has taken its controls yet | The same hook, after `BeforeInput` |
| `BeforePhysics` | A second kRPC addon at a positive order, after the game's scripts | The same hook, after `AfterInput`, before the solver step is queued |
| `AfterPhysics` | Unity's `WaitForFixedUpdate`, after the physics step | The same hook, first: the last step's results are applied there |
| `BeforeRender` | `Addon.Update`: once a frame, after the frame's ticks | The same hook, last. While paused, the after-frame hook |

The tick points run once in every tick, in the order `BeforeInput`, `AfterInput`, `BeforePhysics`,
`AfterPhysics`. `BeforeRender` runs once in every frame, paused or not, after the frame's ticks.
Each game maps each point to a place with the same meaning, so a program sees the same order in
both. In KSA the one hook runs `AfterPhysics` of the last tick, then the first three points of the
next. [tick-points.md](tick-points.md) has the detail.

### Order Within a Point

1. Reverse streams of the point that received a push since their last run.
2. Continuations parked for the point: yielded calls, and `WaitForPhase` returns.
3. Requests. At `BeforeInput`, under the wait policy and the frame budget, as today. At any point,
   the requests of a client holding it.
4. When a hold on the point ends, the reverse streams pushed since step 1, again.
5. Auto-pilots whose `Phase` is the point compute their output.
6. Streams of the point, in the order each client added them, clients in the order they connected.

So a point reads its inputs, acts, then reports: streams show the point's writes, and a function
stream controlling the vessel sees the targets calls set at the point. A program that wants the
state before a point's calls streams at the point before it, such as `AfterPhysics`.

**Why the order is fixed.** A program that needs an exact order of reads and writes writes it as a
server side function: its body runs in the order written, and a function stream runs it at chosen
points each tick, branching on `CurrentPhase`. A general per-point schedule, placing streams, calls
and the auto-pilot in an editable sequence, was rejected (D21). Calls are not registered items, as
they arrive when the client sends them, so a stream placed after a call would wait on a call that
may never come. Several clients would edit one shared order, and a removal would invalidate the
places others refer to. That is a large interface for cases functions already cover.

## Decisions

Proposed, for review, unless marked settled. Ids are for reference while iterating.

| Id | Decision | Why |
| --- | --- | --- |
| D1 | Settled 2026-11-23. Five points: `BeforeInput`, `AfterInput`, `BeforePhysics` and `AfterPhysics` in each tick, and `BeforeRender` each frame (D17) | Each has a use and a cheap hook in KSP, and a place with the same meaning in KSA. Points are cheap to add, and adding them in 1.0 saves a later client release. A value can never be removed, so each needs a defined meaning in both games and a test |
| D2 | Settled 2026-11-23. Each game maps each point to a place with the same meaning. KSA's one hook runs `AfterPhysics` of the last tick, then the next tick's first three points, then `BeforeRender` | Programs keep one order across games. A rule of "straight after the point before" would run `AfterPhysics` in KSA before the physics it reports |
| D3 | Settled 2026-11-23. A call means "run it now": with no context, at `BeforeInput`. Only a context changes where it runs. In a hold, the holder's calls run at the held point. A batch can name a point, which the client sends as a `WaitForPhase` at the head of the request. A batch that names none takes its context's point, as in a hold | No per-call phase parameter, which would be a hidden parameter on every call. The API has none so far, and stays clean. A held client's calls must not wait for the next `BeforeInput`, which would freeze the client. No request field, so no negotiation |
| D4 | Settled 2026-11-23. One procedure, `WaitForPhase(phase, hold)`, for which tick and where in it | Covers the hold, consecutive ticks, #251's one batch per tick and moving within a tick |
| D5 | Settled 2026-11-23. `HoldTick` and `NextTick` are removed in 1.0. `ReleaseTick` stays | `WaitForPhase` covers both. A loop still needs to end its hold. See D19 |
| D6 | Settled 2026-11-23. A hold sends no stream snapshot. Streams keep the fixed order: they run at the end of the point, after the holder's calls, so inside a hold a stream holds the value from its last evaluation | A programmer reading the documented order expects that value. A lockstep loop that needs this tick's inputs reads them with one `RunFunction` call returning them all, one round trip per tick, as D21 has functions give any finer order |
| D7 | Settled 2026-11-23. Streams and reverse streams take a point through `SetStreamPhase`. One id space | A function stream at `AfterInput` is a server side fly-by-wire loop. One procedure serves both kinds |
| D8 | Settled 2026-11-23. Reverse stream pushes travel as a new `Message` case, outside the request queue | A push is not a request. It needs no id, no response and no FIFO slot |
| D9 | Settled 2026-11-23. Tick numbers: `KRPC.CurrentTick`, the result of `WaitForPhase`, and `StreamUpdate.tick`. No `Response.tick` | A program can tell which tick a value is from, which #249 asked for. A call that needs its tick asks for it with `CurrentTick` in its batch. A response stamp would say when a request finished, and a yielding request spans ticks |
| D10 | `ConnectionRequest` and `ConnectionResponse` gain `features` with reverse streams | The first feature that needs negotiation, as [protocol-version.md](../../protocol/protocol-version.md) planned |
| D11 | Settled 2026-11-23. The auto-pilot computes at a point the program sets, `AutoPilot.Phase`, after the calls there. `UpdateMode`, its enum and `AutoPilot.Update` are removed | The auto-pilot is placed as any other work is. A target written at a point is flown in that tick when the auto-pilot runs there. A program reads the auto-pilot's output for a tick at any later point, which `BeforeCalls` gave. A target written in a hold is flown as the hold ends, which `Manual` gave |
| D12 | Settled 2026-11-23. Names: the enum `TickPhase`, the procedure `WaitForPhase`, the points `BeforeInput` and `AfterInput` | "Stage" is vessel staging in kRPC, and "step" reads as the physics step. `WaitForPhase` reads as a verb, as `AutoPilot.Wait` does. The point names state the one thing that differs between them, and leave room for later points such as `AfterPhysics`. `Control` would collide with the `Control` class |
| D13 | Settled 2026-11-23. Only game ticks count. A server update while the game is paused is not a tick: `WaitForPhase` waits for the game to unpause, and the tick number does not change | A tick number then means the game state advanced. A lockstep loop stops with the game, and a hold at a tick point can no longer block the pause menu. A client waiting in `WaitForPhase` cannot unpause the game from the same connection, which the docs state |
| D14 | Settled 2026-11-23. Each point of a tick is held at most once, each hold with its own `TickHoldTimeout` | A program can hold `BeforeInput` and then `AfterInput` in one tick, and two clients can hold different points of one tick. A tick freezes for at most two timeouts. Holding a point once per tick keeps the reason for today's rule: no client defers a point by releasing and holding again |
| D15 | Settled 2026-11-23. A reverse stream pushed during a hold on its point applies again when the hold ends, after the holder's calls and before the point's streams | A lockstep loop that writes through reverse streams lands its writes in the tick, as setter calls do. A reverse stream applies at most twice in a tick, so latest wins still bounds its cost |
| D16 | Settled 2026-11-23, revised the same day. A reverse stream of a server side function has a procedure of its own, `AddReverseFunctionStream`, in 1.0 | A client loop pushes its inputs as fast as it runs, and the server runs the function once per tick with the latest ones: the main control loop case of reverse streams. A call to `RunFunction` through `AddReverseStream` would resend the function in every push, and is not the documented form |
| D17 | Settled 2026-11-23 that 1.0 has a frame point, and that it can be held. Proposed: it is `BeforeRender`, once a frame after the frame's ticks, run while paused. `WaitForPhase (BeforeRender, _)` returns every frame, with the tick number unchanged while paused. A hold there follows the tick point rules: once a frame, its own `TickHoldTimeout` | #251 asks for drawing once a frame, and a reverse stream at `BeforeRender` gives it. Frames run while paused, so a drawing, camera or UI program keeps working. A hold lets a program read, compute and update the UI within one frame, so no frame shows a partial update. While paused it is the only point a program can hold, and it blocks the pause menu for the hold's length, which the docs state |
| D18 | Settled 2026-11-23. Reverse streams and fire-and-forget both stay, as designed | A reverse stream is a stream: the client throws data at the server, and the server acts on the latest, once per tick, with errors reported. A client loop runs faster than the game with no synchronization calls. Fire-and-forget is the plain write, and a client wanting once per tick coalesces itself and paces with `WaitForPhase` |
| D19 | Settled 2026-11-23. 1.0 may break 0.8 programs at the service level. The tick hold and the auto-pilot's `UpdateMode` are removed, with no deprecation | 1.0 is a clean release. The wire changes stay additive on protocol version 2 |
| D20 | Settled 2026-11-23. `TickPhase` is a flags enumeration, and a stream can run at several points. `StreamUpdate.phase` names the point of each update. `KRPC.CurrentPhase` gives the point a call or function runs at. `WaitForPhase` and `AutoPilot.Phase` take exactly one point | A value before and after a physics step, an event checked at several points, and one function acting at several points, branching on `CurrentPhase`. `GameScene` and `MapFilterType` are flags already, and server side functions combine and compare flags. One stream per point would need a stream each, and a function could not keep state across its runs |
| D21 | Settled 2026-11-23. A fixed order within a point: reverse streams, continuations and calls, the auto-pilot, then streams in the order added. Server side functions give any finer order. No per-point schedule API | See [Why the order is fixed](#order-within-a-point). A schedule API would be additive later, if a program needs one |

## Open Questions

None at present. Proposed decisions are open to review.

## Protocol Version 2

Each wire addition follows the rules in [protocol-version.md](../../protocol/protocol-version.md)
under "Additive changes", so a 0.8 client still connects to a 1.0 server. A 0.8 program that uses a
removed procedure gets "procedure not found" (D19).

| Addition | Kind | Negotiated | 0.8 client |
| --- | --- | --- | --- |
| `features` on the handshake | Fields | Absent is none | Unaffected |
| `TickPhase`, `WaitForPhase`, `CurrentTick`, `CurrentPhase`, `SetStreamPhase` | `KRPC` procedures | No, `GetServices` lists them | Unaffected |
| `HoldTick`, `NextTick` removed | `KRPC` procedures | No | A program that uses them gets "procedure not found" |
| `AutoPilot.UpdateMode`, `AutoPilotUpdateMode`, `AutoPilot.Update` removed | SpaceCenter members | No | A program that uses them gets "procedure not found" |
| `StreamUpdate.tick`, `StreamUpdate.phase` | Fields | No, a client ignores them | Unaffected |
| `AddReverseStream`, `AddReverseFunctionStream` | `KRPC` procedures | `reverse_streams` | Unaffected, never calls them |
| `Message.reverse_stream_update` | Client to server message | `reverse_streams` | Unaffected, never sends it |
| `Request.no_response`, after the split | Field | `no_response` | Unaffected, never sets it |

No item needs protocol version 3.

## Work

| Step | Release | Work |
| --- | --- | --- |
| 1 | 1.0 | Tick numbers: the counter, `CurrentTick`, `StreamUpdate.tick` |
| 2 | 1.0 | Points: the KSP hooks for `AfterInput`, `BeforePhysics`, `AfterPhysics` and `BeforeRender`, the KSA mapping, the scheduler run per point, `SetStreamPhase`, `AutoPilot.Phase` in place of `UpdateMode` |
| 3 | 1.0 | `WaitForPhase` and holds at a point. `HoldTick` and `NextTick` removed, their docs and tests moved to `WaitForPhase` |
| 4 | 1.0 | Reverse streams on the server: the handshake features, the message, `AddReverseStream`, `AddReverseFunctionStream` |
| 5 | Each train | Client wrappers: reverse streams, a tick loop helper, stream points |
| 6 | After the split | `submit` and batches, a batch at a point, fire-and-forget, asyncio |

Step 1 comes first, as the tests of every later step read tick numbers.
