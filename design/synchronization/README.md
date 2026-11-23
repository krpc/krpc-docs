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

**What is missing:** no point after the game reads the pilot's input, no once-a-frame point, no tick number on anything, no write without a round trip, and no client batch API.

## B. Mechanisms for Programs

What a program gets, by mechanism. Python stands for every client. Each is built on the API in C.

| Mechanism | Sketch | Gives | Release |
| --- | --- | --- | --- |
| Non-blocking calls | `f = conn.submit(getattr, flight, "pitch")` | A future, no wait for the round trip | After the split |
| Batches | `batch = conn.batch(); batch.submit(...); batch.send()` | Several calls in one tick, one round trip | After the split |
| asyncio | `await asyncio.wrap_future(conn.submit(...))` | `submit` in async code | After the split |
| Fire-and-forget | `batch.send(no_response=True)` | Writes with no response bytes | After the split |
| Reverse streams | `rs = conn.add_reverse_stream(control, "pitch"); rs.push(0.5)` | Writes with no round trip, once per tick, latest wins | 1.0 server, client wrappers per train |
| Reverse streams of a function | `rs = conn.add_reverse_stream(steer); rs.push(target, gain)` | A server side function run once per tick with the latest pushed inputs, driving several writes | 1.0 server, client wrappers per train |
| Lockstep loop | `conn.krpc.wait_for_phase(TickPhase.after_input, hold=True)` in a loop, reading inputs with one function call | Read, compute and write in one tick, every tick, the game waiting | 1.0 |
| A batch at a point | `conn.batch(phase=TickPhase.after_input)` | One batch per tick, at a chosen point, the game not waiting. #251 | 1.0 procedure, client API after the split |
| A stream at a point | `stream.phase = TickPhase.after_input` | A stream, event or reverse stream evaluated at a chosen point | 1.0 |
| A stream at several points | `stream.phase = TickPhase.before_physics \| TickPhase.after_physics` | A value before and after each physics step, or a function that acts at several points and branches on `current_phase` | 1.0 |
| Once a frame | A reverse stream or stream at `TickPhase.before_render` | Drawing or camera updates once per frame, also while paused. #251 | 1.0 |
| Server side control loop | A function stream at `AfterInput` | Fly-by-wire on the server, every tick, the game not waiting | 1.0 |
| Tick numbers | `conn.krpc.current_tick`, `stream.tick` | Which tick a value is from | 1.0 |
| Auto-pilot at a point | `vessel.auto_pilot.phase = TickPhase.after_input` | A target written at that point is flown in the tick | 1.0 |

## C. Protocol and `KRPC` API

The protocol and `KRPC` service parts behind B. The wire changes are additive on protocol version
2. 1.0 may break 0.8 programs at the service level, and removes the tick hold and the auto-pilot's
`UpdateMode`, so 1.0 is a clean release. 1.0 settles every item marked 1.0, as the `KRPC` service
is built into every client and cannot change per train. Design detail is in
[scheduling/](scheduling/README.md), [tick-points.md](scheduling/tick-points.md),
[tick-control.md](scheduling/tick-control.md) and [reverse-streams.md](scheduling/reverse-streams.md).

| Item | Kind | Release | Status |
| --- | --- | --- | --- |
| [`TickPhase`](#tickphase) | `KRPC` enum | 1.0 | New |
| [`WaitForPhase`](#waitforphase) | `KRPC` procedure | 1.0 | New |
| [`ReleaseTick`](#releasetick) | `KRPC` procedure | Existing | Kept, now ends a hold at any point |
| [`HoldTick`, `NextTick`](#holdtick-and-nexttick) | `KRPC` procedures | Existing | Removed in 1.0 |
| [`CurrentTick`](#currenttick) | `KRPC` property | 1.0 | New |
| [`CurrentPhase`](#currentphase) | `KRPC` property | 1.0 | New |
| [`SetStreamPhase`](#setstreamphase) | `KRPC` procedure, internal | 1.0 | New |
| [`AddReverseStream`](#addreversestream) | `KRPC` procedure, internal | 1.0 | New |
| [`RemoveStream`](#removestream) | `KRPC` procedure, internal | Existing | Now also removes reverse streams |
| [`ServerStatistics.ReverseStreams`](#serverstatisticsreversestreams) | `KRPC` structure field | 1.0 | New |
| [`AutoPilot.Phase`](#autopilotphase) | SpaceCenter property | 1.0 | New, replaces `UpdateMode` |
| [`AutoPilot.UpdateMode`, `AutoPilot.Update`](#autopilotupdatemode-and-autopilotupdate) | SpaceCenter members | Existing | Removed in 1.0 |
| [`AddReverseFunctionStream`](#addreversefunctionstream) | `KRPC` procedure, internal | 1.0 | New |
| [`features`](#handshake-features) | Handshake fields | 1.0 | New |
| [`StreamUpdate.tick`, `StreamUpdate.phase`](#streamupdatetick-and-streamupdatephase) | Message fields | 1.0 | New |
| [`Message.reverse_stream_update`](#messagereverse_stream_update) | Message case, client to server | 1.0 | New, feature `reverse_streams` |
| [`Request.no_response`](#requestno_response) | Message field | After the split | Planned, feature `no_response` |

An internal procedure is one the client libraries call to build their own API, as for the stream
procedures today. Programs use the library's wrapper.

### `TickPhase`

A flags enumeration of the points in the game's tick or frame at which the server runs work, as
`GameScene` is. A value names one point, or several combined.

| Value | Number | Runs |
| --- | --- | --- |
| `BeforeInput` | 1 | At the start of each tick, before the game reads the pilot's input. Today's only point, and the default for requests, streams and the auto-pilot |
| `AfterInput` | 2 | In each tick, after the game reads the pilot's input and before any vessel takes it. A write there lands with the pilot's input |
| `BeforePhysics` | 4 | In each tick, after the game's scripts and part modules, before the physics step. Reads see the forces computed for this step |
| `AfterPhysics` | 8 | In each tick, after the physics step. Reads see the tick's result |
| `BeforeRender` | 16 | Once a frame, after the frame's ticks and before it renders. Also while the game is paused |

* Every point can be held.
* Within a tick the points come in the order above. `BeforeRender` comes after the last tick of its
  frame.
* Each game maps each point to a place with the same meaning. KSA has one hook per frame, which runs
  `AfterPhysics` of the last tick, then `BeforeInput`, `AfterInput` and `BeforePhysics` of the next,
  then `BeforeRender`.
* Streams take several points. `WaitForPhase`, `AutoPilot.Phase` and `CurrentPhase` take or give
  exactly one.
* New values are additive.

### `WaitForPhase`

```
ulong KRPC.WaitForPhase (TickPhase phase, bool hold = false)
```

Waits until the game next reaches `phase`, and returns the number of the tick at that point.

| Parameter | Meaning |
| --- | --- |
| `phase` | The point to wait for. Exactly one |
| `hold` | Whether the game then waits at that point for this client |

**Waiting.**

* The next occurrence is the first one after the point the call runs at. From `BeforeInput`,
  `AfterInput` and `AfterPhysics` are in the same tick, and `BeforeInput` in the next tick.
* The call yields. The calls after it in the same request run at `phase`, so a request headed by
  `WaitForPhase` runs at that point. The client's later requests wait behind it, in FIFO order.
* While the game is paused, the tick points do not come, and the call waits for the game to
  unpause. `BeforeRender` comes every frame, paused or not.

**Holding**, with `hold` set:

* The game waits at `phase` until the client calls `WaitForPhase` again or `ReleaseTick`. A
  `WaitForPhase` during a hold ends it and waits for the next point, holding that one if asked.
* Streams keep the order within a point, after the calls. Inside a hold a stream holds the value
  from its last evaluation. A loop that needs this tick's inputs reads them with one `RunFunction`
  call that returns them all.
* While held, the client's requests run at the held point, with no time budget.
* At most one client holds at a time. Each point of a tick, and `BeforeRender` in each frame, is
  held at most once. A hold of a point already held, or held by another client, waits for the next
  occurrence nobody holds. When several clients wait for one point, the first in round robin order
  takes it.
* A hold ends after `TickHoldTimeout`, on disconnect, and when the client calls a procedure that
  takes more than one tick, such as staging. A hold that ends early is not reported.
* A program that needs every tick checks that each returned tick number is one more than the last.
  This catches a tick lost to another client's hold, and a hold lost to the timeout.
* Reverse streams of the point that received a push during the hold apply when it ends.

Throws an exception if `phase` is not exactly one point, or if called from a stream or an event.

### `ReleaseTick`

```
void KRPC.ReleaseTick ()
```

Ends the caller's hold, at any point. Does nothing if the caller holds nothing, which is the case
once a hold has timed out. Safe to call from a `finally`.

### `HoldTick` and `NextTick`

Removed in 1.0, with no deprecation. `NextTick` is `WaitForPhase (BeforeInput, true)`. `HoldTick`
held the tick in progress if it could, which `WaitForPhase` never does, as it waits for the next
occurrence.

### `CurrentTick`

```
ulong KRPC.CurrentTick { get; }
```

The number of the tick in progress, or of the last tick when called at `BeforeRender` or while the
game is paused. The server counts each KSP fixed step and each KSA solver step from the start of
the game, while the server is stopped too. The first tick is 1, and the number never goes back,
through server restarts, save loads and scene changes. 0 means no tick is known.

### `CurrentPhase`

```
TickPhase KRPC.CurrentPhase { get; }
```

The point the call is running at, as one value. In a server side function, the point its
evaluation runs at. A function stream at several points branches on it, for example to write at
`AfterInput` and check at `BeforePhysics`.

### `SetStreamPhase`

```
void KRPC.SetStreamPhase (ulong id, TickPhase phases)   // internal
```

Sets the points a stream, event, function stream or reverse stream of the caller runs at. The
default is `BeforeInput`.

* A stream is evaluated at each of its points, each tick, or each frame for `BeforeRender`. It
  sends its value when it changed since the value last sent. A rate limits its updates across all
  its points.
* A reverse stream runs at the next of its points after a push.
* Takes effect from the stream's next evaluation, so values already sent came from the old points.

Throws an exception if the caller has no stream with this id, or if `phases` names no point.

### `AddReverseStream`

```
Stream KRPC.AddReverseStream (ProcedureCall call)   // internal
```

Registers a reverse stream of a procedure call, and returns it. The client then sets the call's
arguments with pushes, in [`Message.reverse_stream_update`](#messagereverse_stream_update).

* The id comes from the same counter as stream ids, so one id names one stream of either kind.
  Each call registers a new reverse stream, with no sharing.
* Registering runs nothing. The call may leave arguments out, as a setter registered with only its
  instance does. The arguments it gives are checked. Each push gives the full argument list, which
  is checked as a call's arguments are.
* After a push, the call runs once, at the start of the next of its points, with the latest
  arguments. A push that arrives during a hold of one of its points also runs when the hold ends.
* An exception from the call ends the reverse stream. The server sends the error once, in a
  `StreamResult` of a `StreamUpdate`, as it does for a stream. A call that yields ends it the same
  way.
* It is removed by `RemoveStream`, and when the client disconnects.

Throws an exception if the connection was not granted `reverse_streams`, if the procedure does not
exist, or if a given argument does not decode.

### `RemoveStream`

```
void KRPC.RemoveStream (ulong id)   // internal, existing
```

Unchanged, and now also removes a reverse stream. Does nothing for an id the caller does not have.

### `ServerStatistics.ReverseStreams`

```
uint ServerStatistics.ReverseStreams { get; }
```

The number of reverse streams registered, beside `Streams`, in `KRPC.GetStatus`.

### `AutoPilot.Phase`

```
TickPhase SpaceCenter.AutoPilot.Phase { get; set; }
```

The point in each tick at which the auto-pilot computes its output, after the calls there. The
default is `BeforeInput`, which is where it computes today. The output is applied when the game
feeds the vessel its controls, after `AfterInput`.

* A target written at the auto-pilot's point, or earlier in the tick, is flown in that tick.
* A program reads the output the auto-pilot computed for a tick at any later point of that tick.
* A target written in a hold of the auto-pilot's point is flown as the hold ends.
* Per vessel, as one loop serves the vessel for every client.

Throws an exception if set to other than exactly one point, or to `BeforeRender`, as the loop runs
once per tick.

### `AutoPilot.UpdateMode` and `AutoPilot.Update`

Removed in 1.0, with the `AutoPilotUpdateMode` enum. `Phase` covers each mode:

| Mode | With `Phase` |
| --- | --- |
| `AfterCalls`, the default | `Phase` at the point the program writes its target |
| `BeforeCalls` | `Phase` at a point before the one the program reads at |
| `Manual`, with `Update` | `Phase` at the held point: the auto-pilot computes as the hold ends |

### `AddReverseFunctionStream`

```
Stream KRPC.AddReverseFunctionStream (Expression function)   // internal
```

Registers a reverse stream of a server side function, and returns it. Each push gives the
function's arguments, and the server runs the function once per tick with the latest ones. A
client loop can push its inputs as fast as it runs, and one push drives every write the function
makes, computed on the server in one tick.

* Each push gives every argument, as `ReverseStreamPush.arguments`. An argument's `position` is
  the index of the function's parameter, and its value is encoded as that parameter's type, as for
  `RunFunction`.
* Registering checks and compiles the function, and runs nothing. The function runs only after a
  push.
* It runs as a reverse stream of a call does: once at the start of the next of its points after a
  push, again when a hold on the point ends, latest push wins, and its points set by
  `SetStreamPhase`.
* The function's value is discarded.
* An exception from the function, a function that yields, or a push that does not decode ends the
  reverse stream, with the error sent once.
* It is removed by `RemoveStream`, and when the client disconnects. Removing it leaves the function
  itself alone, as removing a function stream does.

Throws an exception if the connection was not granted `reverse_streams`, or if the function fails
its check.

### Handshake Features

```proto
message ConnectionRequest {
  ...
  repeated string features = 5;    // the features the client asks for
}

message ConnectionResponse {
  ...
  repeated string features = 5;    // the features the server granted
}
```

The client lists the features it wants, and the server lists the ones it grants. Absent means none,
so an older server grants nothing. A client uses a feature only once it is granted, and raises a
clear error otherwise.

| Feature | Release | Grants |
| --- | --- | --- |
| `reverse_streams` | 1.0 | `AddReverseStream`, `AddReverseFunctionStream`, and `Message.reverse_stream_update` from the client |
| `no_response` | After the split | `Request.no_response` |

### `StreamUpdate.tick` and `StreamUpdate.phase`

```proto
message StreamUpdate {
  repeated StreamResult results = 1;
  uint64 tick = 2;     // the tick the results were evaluated in
  uint32 phase = 3;    // the point, one TickPhase value
}
```

The server sends one update per client per point, so both fields hold for every result in it.

* `tick` is the number of the tick the values come from, as `CurrentTick` gives it. An older server
  sends none, which reads as 0, the number for no known tick.
* `phase` is the point the values were evaluated at, as `CurrentPhase` gives it. A client keeps it
  beside each value of a stream with several points. An older server sends none, which reads as 0,
  no point.
* An older client ignores both, so they need no feature.

### `Message.reverse_stream_update`

```proto
message Message {
  oneof content {
    ...                                              // 1 to 6 as today
    ReverseStreamUpdate reverse_stream_update = 7;   // client to server
  }
}

message ReverseStreamUpdate {
  repeated ReverseStreamPush pushes = 1;
}

message ReverseStreamPush {
  uint64 id = 1;                     // the reverse stream
  repeated Argument arguments = 2;   // replaces every argument of the call
}
```

Pushes from the client to the server, sent only once `reverse_streams` is granted. A push is not a
request: it has no request id, no response and no place in the request queue. A push applies
whatever requests the client has in flight.

* A later push to the same id replaces an earlier one before it runs. Only the latest runs.
* A push to an unknown id is ignored, as it races with removal.
* A push whose arguments do not decode ends the reverse stream with the error, as an exception does.
* One message may carry pushes to several reverse streams.

A 0.8 server skips a `Message` case it does not know, without an error. This is why the feature has
to be granted first.

### `Request.no_response`

```proto
message Request {
  ...
  bool no_response = 3;    // after the split
}
```

Planned. The server runs the request and sends no `Response`. Errors are logged and dropped. See
[fire-and-forget.md](scheduling/fire-and-forget.md).

### Settled in This Reference

Choices this reference made that the design docs had left open, all settled 2026-11-23:

* `hold` defaults to `false`. Without a hold, a request headed by `WaitForPhase` still runs at the
  point, and the game does not wait. Forgetting the argument never stalls the game.
* `WaitForPhase` with `hold` set waits for the next occurrence nobody holds, in place of throwing
  as `HoldTick` does. Throwing is a tick number check on top of waiting, and a program that needs
  every tick makes that check anyway, for the timeout. Waiting on top of throwing is a retry loop
  that races the other client.
* The first tick is 1, so 0 means no tick is known, the value proto3 gives for `StreamUpdate.tick`
  from an older server. Ticks count from the start of the game, so a server restart never resets
  the number, and the difference of two numbers is the ticks between them.
* `AddReverseStream` runs nothing until the first push, and may leave arguments out. A setter
  wrapper then registers with no value, so no invented value is written.
* A push whose arguments do not decode ends the reverse stream, with the error sent once as for an
  exception from the call. A push has no response, so a dropped push would go unseen.
* `ServerStatistics.ReverseStreams` lands in 1.0 with reverse streams, so reading it needs no later
  client release.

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
