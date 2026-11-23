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
| Stream, event, function stream | Every tick, or every frame at `BeforeRender`. A stream sends its value when it changes | Its own, from `SetStreamPhase`. Default `BeforeInput` |
| Reverse stream | After a push, latest push wins: once at the start of its point, and again when a hold on the point ends | Its own, from `SetStreamPhase`. Default `BeforeInput` |
| Hold | The game waits at one point for one client | The point `WaitForPhase` took it at |

A **tick** is one game step: a KSP fixed update, or a KSA vehicle solver step. Each tick has a
number, counted by the server. A **frame** runs zero or more ticks, then renders, and frames run
while the game is paused.

### Points

| Point | KSP | KSA |
| --- | --- | --- |
| `BeforeInput` | `Addon.FixedUpdate`, ahead of the game's scripts. Today's only point | The prefix on `Universe.ExecuteNextVehicleSolvers`. Today's only point |
| `AfterInput` | `FlightInputHandler.OnRawAxisInput`: the pilot's input is read, and no vessel has taken its controls yet | Straight after `BeforeInput`, in the same hook |
| `BeforeRender` | `Addon.Update`: once a frame, after the frame's ticks | Straight after `AfterInput` in a frame that steps. While paused, the after-frame hook |

`BeforeInput` and `AfterInput` run once in every tick, in this order. `BeforeRender` runs once in
every frame, paused or not, after the frame's ticks. A game with no separate place for a point runs
it straight after the point before it, so a program sees the same order in both games.
[tick-points.md](tick-points.md) has the detail.

### Order Within a Point

1. Reverse streams of the point that received a push since their last run.
2. Continuations parked for the point: yielded calls, and `WaitForPhase` returns. A `WaitForPhase` that
   takes a hold first sends the holder's streams of the point.
3. Requests. At `BeforeInput`, under the wait policy and the frame budget, between `OnBeforeCalls` and
   `OnAfterCalls`, as today. At any point, the requests of a client holding it.
4. When a hold on the point ends, the reverse streams pushed since step 1, again.
5. Streams of the point.

## Decisions

Proposed, for review, unless marked settled. Ids are for reference while iterating.

| Id | Decision | Why |
| --- | --- | --- |
| D1 | Two tick points, `BeforeInput` and `AfterInput`, and the frame point of D17. No point after physics | `AfterInput` is the one place a write lands with the pilot's input. A read after physics sees what the next `BeforeInput` sees |
| D2 | A point a game lacks runs straight after the point before it | Programs keep one order across games. The enum can grow, as a new value is additive |
| D3 | A request runs at `BeforeInput` unless a `WaitForPhase` heads its batch | Defaults untouched. No request field, so no negotiation, and no hidden connection mode |
| D4 | One procedure, `WaitForPhase(phase, hold)`, for which tick and where in it | Covers the hold, consecutive ticks, #251's one batch per tick and moving within a tick |
| D5 | `HoldTick` and `NextTick` are deprecated. `ReleaseTick` stays | `WaitForPhase` covers both. A loop still needs to end its hold |
| D6 | A hold returns with the holder's streams already updated | A lockstep loop reads streams in place of calls. Today streams are a tick stale inside a hold |
| D7 | Streams and reverse streams take a point through `SetStreamPhase`. One id space | A function stream at `AfterInput` is a server side fly-by-wire loop. One procedure serves both kinds |
| D8 | Reverse stream pushes travel as a new `Message` case, outside the request queue | A push is not a request. It needs no id, no response and no FIFO slot |
| D9 | Tick numbers: `KRPC.CurrentTick`, the result of `WaitForPhase`, and `StreamUpdate.tick` | A program can tell which tick a value is from, which #249 asked for |
| D10 | `ConnectionRequest` and `ConnectionResponse` gain `features` with reverse streams | The first feature that needs negotiation, as [protocol-version.md](../../protocol/protocol-version.md) planned |
| D11 | The auto-pilot's `UpdateMode` is unchanged, and its modes stay relative to the calls at `BeforeInput` | `Manual` mode reaches `AfterInput` through a hold. No program has asked for more |
| D12 | Settled 2026-11-23. Names: the enum `TickPhase`, the procedure `WaitForPhase`, the points `BeforeInput` and `AfterInput` | "Stage" is vessel staging in kRPC, and "step" reads as the physics step. `WaitForPhase` reads as a verb, as `AutoPilot.Wait` does. The point names state the one thing that differs between them, and leave room for later points such as `AfterPhysics`. `Control` would collide with the `Control` class |
| D13 | Settled 2026-11-23. Only game ticks count. A server update while the game is paused is not a tick: `WaitForPhase` waits for the game to unpause, and the tick number does not change | A tick number then means the game state advanced. A lockstep loop stops with the game, and a hold at a tick point can no longer block the pause menu. A client waiting in `WaitForPhase` cannot unpause the game from the same connection, which the docs state |
| D14 | Settled 2026-11-23. Each point of a tick is held at most once, each hold with its own `TickHoldTimeout` | A program can hold `BeforeInput` and then `AfterInput` in one tick, and two clients can hold different points of one tick. A tick freezes for at most two timeouts. Holding a point once per tick keeps the reason for today's rule: no client defers a point by releasing and holding again |
| D15 | Settled 2026-11-23. A reverse stream pushed during a hold on its point applies again when the hold ends, after the holder's calls and before the point's streams | A lockstep loop that writes through reverse streams lands its writes in the tick, as setter calls do. A reverse stream applies at most twice in a tick, so latest wins still bounds its cost |
| D16 | Settled 2026-11-23, revised the same day. A reverse stream of a server side function has a procedure of its own, `AddReverseFunctionStream`, in 1.0 | A client loop pushes its inputs as fast as it runs, and the server runs the function once per tick with the latest ones: the main control loop case of reverse streams. A call to `RunFunction` through `AddReverseStream` would resend the function in every push, and is not the documented form |
| D17 | Settled 2026-11-23 that 1.0 has a frame point, and that it can be held. Proposed: it is `BeforeRender`, once a frame after the frame's ticks, run while paused. `WaitForPhase (BeforeRender, _)` returns every frame, with the tick number unchanged while paused. A hold there follows the tick point rules: once a frame, its own `TickHoldTimeout` | #251 asks for drawing once a frame, and a reverse stream at `BeforeRender` gives it. Frames run while paused, so a drawing, camera or UI program keeps working. A hold lets a program read, compute and update the UI within one frame, so no frame shows a partial update. While paused it is the only point a program can hold, and it blocks the pause menu for the hold's length, which the docs state |
| D18 | Settled 2026-11-23. Reverse streams and fire-and-forget both stay, as designed | A reverse stream is a stream: the client throws data at the server, and the server acts on the latest, once per tick, with errors reported. A client loop runs faster than the game with no synchronization calls. Fire-and-forget is the plain write, and a client wanting once per tick coalesces itself and paces with `WaitForPhase` |

## Open Questions

None at present. Proposed decisions are open to review.

## Protocol Version 2

Each addition follows the rules in [protocol-version.md](../../protocol/protocol-version.md) under
"Additive changes", so a 0.8 client keeps working against a 1.0 server.

| Addition | Kind | Negotiated | 0.8 client |
| --- | --- | --- | --- |
| `features` on the handshake | Fields | Absent is none | Unaffected |
| `TickPhase`, `WaitForPhase`, `CurrentTick`, `SetStreamPhase` | `KRPC` procedures | No, `GetServices` lists them | Unaffected |
| `HoldTick`, `NextTick` deprecated | `KRPC` procedures | No | Unaffected, still served |
| `StreamUpdate.tick` | Field | No, a client ignores it | Unaffected |
| `AddReverseStream`, `AddReverseFunctionStream` | `KRPC` procedures | `reverse_streams` | Unaffected, never calls them |
| `Message.reverse_stream_update` | Client to server message | `reverse_streams` | Unaffected, never sends it |
| `Request.no_response`, after the split | Field | `no_response` | Unaffected, never sets it |

No item needs protocol version 3.

## Work

| Step | Release | Work |
| --- | --- | --- |
| 1 | 1.0 | Tick numbers: the counter, `CurrentTick`, `StreamUpdate.tick` |
| 2 | 1.0 | Points: the `AfterInput` hook in KSP, `BeforeRender`, the KSA mapping, the scheduler run per point, `SetStreamPhase` |
| 3 | 1.0 | `WaitForPhase` and holds at a point. `HoldTick` and `NextTick` deprecated, their docs and tests moved to `WaitForPhase` |
| 4 | 1.0 | Reverse streams on the server: the handshake features, the message, `AddReverseStream`, `AddReverseFunctionStream` |
| 5 | Each train | Client wrappers: reverse streams, a tick loop helper, stream points |
| 6 | After the split | `submit` and batches, a batch at a point, fire-and-forget, asyncio |

Step 1 comes first, as the tests of every later step read tick numbers.
