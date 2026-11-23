# Synchronization design docs

How a client program's work lines up with the game's ticks: which tick it runs in, where in the
tick, and how it gets there. The `krpc` docs are the source of truth for shipped behavior, mainly
`user-guide/control-loops.rst` and `user-guide/server-performance.rst`.

The work for 1.0 and after is in [scheduling/](scheduling/README.md). It answers
[#251](https://github.com/krpc/krpc/issues/251), [#903](https://github.com/krpc/krpc/issues/903)
and the fly-by-wire lag found in [#1245](https://github.com/krpc/krpc/pull/1245), as listed under
[Background](scheduling/README.md#background). The other docs here are records of finished work.

## A. Today

As of 0.8, on `main`.

**When the server runs.** Once per tick, at one point, `BeforeInput`:

| Game | Tick | The server runs |
| --- | --- | --- |
| KSP | A fixed step, zero or more per frame | In `Addon.FixedUpdate`, ordered -100, ahead of the game's scripts. While paused with `PauseServerWithGame` off, from `Update` too |
| KSA | A vehicle solver step, one per frame | In a prefix on `Universe.ExecuteNextVehicleSolvers`, after the last step's results are applied |

**What an update does, in order:**

1. Accept connections and move them through their handshakes.
2. `OnBeforeCalls`: the auto-pilot loops in `BeforeCalls` mode.
3. Calls. First the continuations yielded in the last update, then requests, FIFO per client and
   round robin across clients. The server waits for a client whose next call it expects soon, up to
   `MaxCallWait`, within the frame's budget ([update-loop.md](update-loop.md)).
4. `OnAfterCalls`: the auto-pilot loops in `AfterCalls` mode, the default.
5. Streams, events and function streams. Each is evaluated, and sent when it changed and its rate
   allows.

**What a program can rely on:**

* All the calls in one `Request` run in one update. Clients expose no batch API, so only raw
  requests and `KRPC.RunFunction` use this.
* A response means every earlier call from the client has run. A yielding call holds up the
  client's later calls.
* The server reads up to 16 requests ahead per client, so a client that pipelines pays no wait.
* In KSP a write lands in the tick it is made in, and a read of the pilot's input sees the previous
  tick. `ModuleRCS` takes its input a tick late, as it latches it in `Update`. In KSA a write feeds
  the next solver step.
* **The tick hold**: `HoldTick`, `ReleaseTick` and `NextTick` keep the game on a tick for one client,
  at `BeforeInput`, bounded by `TickHoldTimeout` ([tick-hold.md](tick-hold.md)).
* **Server side functions**: `RunFunction` reads, computes and writes in one call. A function stream
  does it every update, side effects included.
* **The auto-pilot's `UpdateMode`** places its loop before or after the calls, or under the
  program's control ([update-timing.md](update-timing.md)).

**What is missing:** no point after the game reads the pilot's input, no once-a-frame point, streams a tick stale inside a
hold, no tick number on anything, no write without a round trip, and no client batch API.

## B. Mechanisms for Programs

What a program gets, by mechanism. Python stands for every client. Each is built on the parts in
C.

| Mechanism | Sketch | Gives | Release |
| --- | --- | --- | --- |
| Non-blocking calls | `f = conn.submit(getattr, flight, "pitch")` | A future, no wait for the round trip | After the split |
| Batches | `batch = conn.batch(); batch.submit(...); batch.send()` | Several calls in one tick, one round trip | After the split |
| asyncio | `await asyncio.wrap_future(conn.submit(...))` | `submit` in async code | After the split |
| Fire-and-forget | `batch.send(no_response=True)` | Writes with no response bytes | After the split |
| Reverse streams | `rs = conn.add_reverse_stream(control, "pitch"); rs.push(0.5)` | Writes with no round trip, once per tick, latest wins | 1.0 server, client wrappers per train |
| Lockstep loop | `conn.krpc.wait_for_phase(TickPhase.after_input, hold=True)` in a loop | Read, compute and write in one tick, every tick, the game waiting | 1.0 |
| A batch at a point | `conn.batch(phase=TickPhase.after_input)` | One batch per tick, at a chosen point, the game not waiting. #251 | 1.0 procedure, client API after the split |
| A stream at a point | `stream.phase = TickPhase.after_input` | A stream, event or reverse stream evaluated at a chosen point | 1.0 |
| Once a frame | A reverse stream or stream at `TickPhase.before_render` | Drawing or camera updates once per frame, also while paused. #251 | 1.0 |
| Server side control loop | A function stream at `AfterInput` | Fly-by-wire on the server, every tick, the game not waiting | 1.0 |
| Tick numbers | `conn.krpc.current_tick`, `stream.tick` | Which tick a value is from | 1.0 |

## C. What 1.0 Fixes

The protocol and `KRPC` service parts behind B. Each is additive on protocol version 2. The 1.0
work settles them, as the `KRPC` service is built into every client and cannot change per train.
Detail and the open questions: [scheduling/README.md](scheduling/README.md).

**Points in a tick** ([tick-points.md](scheduling/tick-points.md)):

* `KRPC.TickPhase`: `BeforeInput`, today's point, and `AfterInput`, after the game reads the pilot's input
  and before any vessel takes it. In KSP that is the stock `FlightInputHandler.OnRawAxisInput`. A
  game with no place for a point runs it straight after the point before it.
* `BeforeRender`, the frame point: once a frame after the frame's ticks, paused or not. A hold
  there lets a program update the UI within one frame.

**Procedures** ([tick-control.md](scheduling/tick-control.md),
[reverse-streams.md](scheduling/reverse-streams.md)):

| Procedure | Does |
| --- | --- |
| `WaitForPhase (phase, hold) -> ulong` | Yields to the next occurrence of a point, optionally holding it, and returns the tick number. At the head of a batch it places the batch |
| `ReleaseTick ()` | Kept. Ends a hold |
| `HoldTick ()`, `NextTick ()` | Deprecated, replaced by `WaitForPhase` |
| `CurrentTick -> ulong` | The tick number |
| `SetStreamPhase (id, phase)` | The point a stream, event or reverse stream runs at |
| `AddReverseStream (call) -> Stream` | Registers a reverse stream. `RemoveStream` removes it |

**Wire** (`krpc.proto`):

| Change | Negotiated |
| --- | --- |
| `features` on `ConnectionRequest` and `ConnectionResponse` | Lands with the first feature |
| `StreamUpdate.tick` | No, a client ignores it |
| `Message.reverse_stream_update`, client to server | `reverse_streams` |
| `Request.no_response`, after the split | `no_response` |

## Index

| Doc | Status | Covers |
| --- | --- | --- |
| [scheduling/](scheduling/README.md) | Proposal, design open | The 1.0 design: points, `WaitForPhase`, tick numbers, reverse streams, and the #903 client APIs |
| [tick-hold.md](tick-hold.md) | Done, [#1070](https://github.com/krpc/krpc/pull/1070) | `HoldTick`, `ReleaseTick` and `NextTick`. A stopgap |
| [update-timing.md](update-timing.md) | Done, [#1070](https://github.com/krpc/krpc/pull/1070) | `AutoPilot.UpdateMode`, and the server pinned ahead of the game's scripts |
| [update-loop.md](update-loop.md) | Done, [#1376](https://github.com/krpc/krpc/pull/1376) | The 0.8 update loop: transport threads, the wait policy, the frame budget, read-ahead |
| [recv-timeout-cliff.md](recv-timeout-cliff.md) | Investigation, done | Why a slow client got one call per tick, superseded by the wait policy |

## Related Docs Elsewhere

| Doc | Covers |
| --- | --- |
| [server-side-functions.md](../server-side-functions/server-side-functions.md) | `RunFunction` runs read, compute and write within one tick. A function stream does it every tick |
| [yielding-procedures.md](../server-side-functions/yielding-procedures.md) | Functions that call procedures taking several ticks |
| [request-ids.md](../protocol/request-ids.md) | Pipelining and out-of-order completion. Keeps the one-update guarantee of a multi-call `Request` |
| [stream-freezing-removal.md](../protocol/stream-freezing-removal.md) | Reads from one tick: function streams in place of freezing |
| [protocol-compatibility.md](../protocol-compatibility.md) | The rules each 1.0 item follows |
| [deferred-state-rpc-audit.md](../services/deferred-state-rpc-audit.md) | Setters the game only acts on in a later update, which no point in the tick fixes |
