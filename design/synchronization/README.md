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

**When the server runs.** Once per tick, at one phase, `BeforeInput`:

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

**What is missing:** no phase after the game reads the pilot's input, no once-a-frame phase, no tick number on anything, no write without a round trip, and no client batch API.

## B. Mechanisms for Programs

What a program gets, by mechanism. Python stands for every client. Each is built on the API in C.

| Mechanism | Sketch | Gives | Release |
| --- | --- | --- | --- |
| Non-blocking calls | `f = conn.submit(getattr, flight, "pitch")` | A future, no wait for the round trip | After the split |
| Batches | `batch = conn.batch(); batch.submit(...); batch.send()` | Several calls in one tick, one round trip | After the split |
| asyncio | `await asyncio.wrap_future(conn.submit(...))` | `submit` in async code | After the split |
| Fire-and-forget | `batch.send(no_response=True)` | Writes with no response bytes | After the split |
| Reverse streams | `rs = conn.add_reverse_stream(control, "pitch"); rs.update(0.5)` | Writes with no round trip, once per tick, latest wins | 1.0 server, client wrappers per train |
| Reverse streams of a function | `rs = conn.add_reverse_stream(steer); rs.update(target, gain)` | A server side function run once per tick with the latest updated inputs, driving several writes | 1.0 server, client wrappers per train |
| Lockstep loop | `conn.krpc.wait_for_phase(TickPhase.after_input, hold=True)` in a loop, reading inputs from streams | Read, compute and write in one tick, every tick, the game waiting | 1.0 |
| A batch at a phase | `conn.batch(phase=TickPhase.after_input)` | One batch per tick, at a chosen phase, the game not waiting. #251 | 1.0 procedure, client API after the split |
| A stream at a phase | `conn.add_stream(..., phases=TickPhase.after_input)`, or `stream.phases = ...` later | A stream, event or reverse stream evaluated at a chosen phase | 1.0 |
| A stream at several phases | `stream.phase = TickPhase.before_physics \| TickPhase.after_physics` | A value before and after each physics step, or a function that acts at several phases and branches on `current_phase` | 1.0 |
| Once a frame | A reverse stream or stream at `TickPhase.before_render` | Drawing or camera updates once per frame, also while paused. #251 | 1.0 |
| While paused | `stream.phase = TickPhase.before_input \| TickPhase.paused` | A stream that updates whether or not the game runs, or only while paused | 1.0 |
| Server side control loop | A function stream at `AfterInput` | Fly-by-wire on the server, every tick, the game not waiting | 1.0 |
| Tick numbers | `conn.krpc.current_tick`, `stream.tick` | Which tick a value is from | 1.0 |
| Auto-pilot at a phase | `vessel.auto_pilot.phase = TickPhase.after_input` | A target written at that phase is flown in the tick | 1.0 |
| Fly-by-wire | In a hold at `AfterInput`: `pilot.pitch = filter(pilot.pitch)` with `pilot = conn.space_center.pilot_input` | Read the pilot's input of this tick and replace it before the vessel takes it. #1245 | 1.0 |

## C. Protocol and `KRPC` API

The protocol and `KRPC` service parts behind B. The wire changes are additive on protocol version
2. 1.0 may break 0.8 programs at the service level, and removes the tick hold and the auto-pilot's
`UpdateMode`, so 1.0 is a clean release. 1.0 settles every item marked 1.0, as the `KRPC` service
is built into every client and cannot change per train. Design detail is in
[scheduling/](scheduling/README.md), [tick-phases.md](scheduling/tick-phases.md),
[tick-control.md](scheduling/tick-control.md) and [reverse-streams.md](scheduling/reverse-streams.md).

| Item | Kind | Release | Status |
| --- | --- | --- | --- |
| [`TickPhase`](#tickphase) | `KRPC` enum | 1.0 | New |
| [`WaitForPhase`](#waitforphase) | `KRPC` procedure | 1.0 | New |
| [`ReleaseTick`](#releasetick) | `KRPC` procedure | Existing | Kept, now ends a hold at any phase |
| [`HoldTick`, `NextTick`](#holdtick-and-nexttick) | `KRPC` procedures | Existing | Removed in 1.0 |
| [`CurrentTick`](#currenttick) | `KRPC` property | 1.0 | New |
| [`CurrentPhase`](#currentphase) | `KRPC` property | 1.0 | New |
| [`CallsWhilePaused`](#callswhilepaused) | `KRPC` property, per connection | 1.0 | New, replaces the `PauseServerWithGame` setting |
| [`AddStream`, `AddFunctionStream`, `AddEvent`](#addstream-addfunctionstream-and-addevent) | `KRPC` procedures, internal | Existing | Gain optional `phases` and `rate` |
| [`SetStreamPhase`](#setstreamphase) | `KRPC` procedure, internal | 1.0 | New |
| [`AddReverseStream`](#addreversestream) | `KRPC` procedure, internal | 1.0 | New |
| [`RemoveStream`](#removestream) | `KRPC` procedure, internal | Existing | Now also removes reverse streams |
| [`ServerStatistics.ReverseStreams`](#serverstatisticsreversestreams) | `KRPC` structure field | 1.0 | New |
| [Operations, `Procedure.operation`, overtakeable requests](#operations) | Service type, message fields, `Cancel` message | 1.0 | New, replaces `YieldException` |
| [Procedure phases, `Procedure.phases`](#procedure-phases) | Service attribute, definition field | 1.0 | New |
| [`AutoPilot.Phase`](#autopilotphase) | SpaceCenter property | 1.0 | New, replaces `UpdateMode` |
| [`PilotInput`](#pilotinput) | SpaceCenter class | 1.0 | New |
| [`AutoPilot.Update`](#autopilotupdate) | SpaceCenter procedure | Existing | Kept, for `Phase` `None` |
| [`AutoPilot.UpdateMode`](#autopilotupdatemode) | SpaceCenter property | Existing | Removed in 1.0 |
| [`AddReverseFunctionStream`](#addreversefunctionstream) | `KRPC` procedure, internal | 1.0 | New |
| [`StreamUpdate.tick`, `StreamUpdate.phase`](#streamupdatetick-and-streamupdatephase) | Message fields | 1.0 | New |
| [`Message.reverse_stream_update`](#messagereverse_stream_update) | Message case, client to server | 1.0 | New |
| [`Request.no_response`](#requestno_response) | Message field | After the split | Planned |

An internal procedure is one the client libraries call to build their own API, as for the stream
procedures today. Programs use the library's wrapper.

### `TickPhase`

A flags enumeration of the phases in the game's tick or frame at which the server runs work, as
`GameScene` is. A value names one phase, or several combined.

| Value | Number | Runs |
| --- | --- | --- |
| `None` | 0 | No phase. `AutoPilot.Phase` set to it runs the auto-pilot only on `AutoPilot.Update` |
| `BeforeInput` | 1 | At the start of each tick, before the game reads the pilot's input. Today's only phase, and the default for calls, streams and the auto-pilot |
| `AfterInput` | 2 | In each tick, after the game reads the pilot's input and before any vessel takes it. A write there lands with the pilot's input |
| `BeforePhysics` | 4 | In each tick, after the game's scripts and part modules, before the physics step. Reads see the forces computed for this step |
| `AfterPhysics` | 8 | In each tick, after the physics step. Reads see the tick's result |
| `BeforeRender` | 16 | Once a frame, after the frame's ticks and after the camera moves, just before the frame renders. Also while the game is paused |
| `AfterRender` | 32 | Once a frame, after the frame renders and before it is shown. Also while the game is paused |
| `Paused` | 64 | Once a frame while a simulation scene is paused, before the frame phases. Calls with no context run here then |
| `Update` | 128 | Once a frame in a scene with no simulation, such as an editor, before the frame phases. Calls with no context run here then |

* Every phase can be held.
* A tick is a step that advances game time. Ticks run in the simulation scenes: KSP's flight,
  space center and tracking station, and KSA's flight. A scene with no simulation, such as KSP's
  editors or KSA's editor, runs no ticks, though KSP still runs fixed steps there.
* In a frame with no tick, `Paused` or `Update` comes once, then `BeforeRender` and `AfterRender`.
* A call with no context runs at `BeforeInput` in a running simulation, at `Paused` while it is
  paused if its connection set `CallsWhilePaused`, and at `Update` in a scene with no simulation. A stream at `BeforeInput | Paused` updates
  whether or not the simulation runs, and one at `Paused` only while it is paused.
* Within a tick the phases come in the order above. The frame phases, `BeforeRender` then
  `AfterRender`, come after the last tick of their frame.
* Each game maps each phase to a place with the same meaning. KSA runs one solver step a frame,
  and `AfterPhysics` of one tick and `BeforeInput` of the next share a hook.
* Streams take several phases. `WaitForPhase` and `CurrentPhase` take or give exactly one, and
  `AutoPilot.Phase` one or `None`. Elsewhere `None` throws an exception, as it names no phase.
* New values are additive.

### `WaitForPhase`

```
ulong? KRPC.WaitForPhase (TickPhase phase, bool hold = false)
```

Waits until the game next reaches `phase`, and returns the number of the tick at that phase, or
`null` at a frame phase before the game's first tick.

| Parameter | Meaning |
| --- | --- |
| `phase` | The phase to wait for. Exactly one |
| `hold` | Whether the game then waits at that phase for this client |

**Waiting.**

* The next occurrence is the first one after the phase the call runs at. From `BeforeInput`,
  `AfterInput` and `AfterPhysics` are in the same tick, and `BeforeInput` in the next tick.
* The call yields, and the request stops there until it returns (D32). The calls after it in the
  same request run at `phase`, so a request headed by
  `WaitForPhase` runs at that phase. The client's later requests wait behind it, in FIFO order.
* While the game is paused, the tick phases do not come, and the call waits for the game to
  unpause. `Paused` comes only while it is paused, so `WaitForPhase (Paused)` waits for a pause. The
  frame phases come every frame, paused or not.

**Holding**, with `hold` set:

* The game waits at `phase` until the client calls `WaitForPhase` again or `ReleaseTick`. A
  `WaitForPhase` during a hold ends it and waits for the next phase, holding that one if asked.
* Streams run before the calls of their phase, so the client's streams at `phase` have been sent
  when the call returns. Inside the hold they hold the values from the start of the phase.
* While held, the client's requests run at the held phase, with no time budget. Without a hold,
  the calls after `WaitForPhase` in its request also run with no budget, as the program sized them.
* Holds are shared. Every client waiting to hold a phase holds its next occurrence together, and
  the game waits there until every holder has moved on. Each lockstep client gets every tick, as
  though it were the only one.
* A holder's `WaitForPhase` releases its part of the hold and registers for the next phase in one
  step, so the game cannot advance past a lockstep client between the two.
* While held, each holder's requests run at the held phase, round robin across the holders. Writes
  by two holders to one target have no defined order.
* Each occurrence of a phase is held at most once. A client that releases a phase and holds it
  again waits for its next occurrence.
* One `TickHoldTimeout` per held occurrence, from the start of the phase. When it fires, the hold
  ends for every holder still in it. A hold also ends for a client on disconnect, and when it makes
  a plain call to an operation, such as staging. An overtakeable request keeps the hold. That client's share ends, and the other holders keep
  theirs. A hold that ends early is not reported.
* `WaitForPhase` keeps the hold, as it moves the hold.
* A program that needs every tick checks that each returned tick number is one more than the last.
  This catches a hold lost to the timeout, and a `ReleaseTick` followed by a late `WaitForPhase`.
* Reverse streams of the phase that received an update during the hold apply when the last holder
  has moved on.

Throws an exception if `phase` is not exactly one phase, or if called from a stream or an event.

### `ReleaseTick`

```
void KRPC.ReleaseTick ()
```

Ends the caller's hold, at any phase. Does nothing if the caller holds nothing, which is the case
once a hold has timed out. Safe to call from a `finally`.

### `HoldTick` and `NextTick`

Removed in 1.0, with no deprecation. `NextTick` is `WaitForPhase (BeforeInput, true)`. `HoldTick`
held the tick in progress if it could, which `WaitForPhase` never does, as it waits for the next
occurrence.

### `CurrentTick`

```
ulong? KRPC.CurrentTick { get; }
```

The number of the tick in progress, or of the last tick when called at a frame phase or while the
game is paused. The server counts each KSP fixed step and each KSA solver step from the start of
the game, while the server is stopped too. The first tick is 1, and the number never goes back,
through server restarts, save loads and scene changes. `null` before the game's first tick, such
as in an editor before any flight. Each client gives its own empty value, through clientgen.

### `CurrentPhase`

```
TickPhase KRPC.CurrentPhase { get; }
```

The phase the call is running at, as one value. In a server side function, the phase its
evaluation runs at. A function stream at several phases branches on it, for example to write at
`AfterInput` and check at `BeforePhysics`.

### `CallsWhilePaused`

```
bool KRPC.CallsWhilePaused { get; set; }   // per connection, default false
```

Whether the connection's calls with no context run while a simulation scene is paused. With it
set, they run at `Paused`. Without it, they wait in the client's queue until the game unpauses,
then run at `BeforeInput`. It replaces the server-wide `PauseServerWithGame` setting, which 1.0
removes.

* It governs only calls with no context. A stream, a hold or a batch at `Paused` or a frame phase
  runs as its phases say.
* **Procedures that do not touch the simulation always run**, so a client can connect to a paused
  game, unpause it, and manage its streams: `GetClientID`, `GetClientName`, `GetStatus`,
  `GetServices`, `Clients`, `Paused`, `CallsWhilePaused`, the `GameScene` getter, the stream
  procedures (`AddStream`, `AddFunctionStream`, `AddEvent`, `AddReverseStream`,
  `AddReverseFunctionStream`, `RemoveStream`, `SetStreamRate`, `SetStreamPhase`), `WaitForPhase`,
  `ReleaseTick`, `CurrentTick` and `CurrentPhase`. A flag on the procedure marks them.
* Calls keep their order. An exempt call behind a call that is waiting for the game to unpause
  waits too. A program that does other work while paused sets `CallsWhilePaused`.
* The server accepts connections while paused, approval dialog included, whatever any connection's
  `CallsWhilePaused` says.

### `AddStream`, `AddFunctionStream` and `AddEvent`

```
Stream KRPC.AddStream (ProcedureCall call, TickPhase phases = BeforeInput, float rate = 0,
                       bool changesOnly = true)                                         // internal
Stream KRPC.AddFunctionStream (Expression function, TickPhase phases = BeforeInput, float rate = 0,
                               bool changesOnly = true)
Event KRPC.AddEvent (Expression function, TickPhase phases = BeforeInput, float rate = 0)
```

Each gains optional settings, so a stream starts with them and never sends a value from other
phases first. A 0.8 client sends only the call, and gets today's behavior. A later setting is one
more optional parameter.

| Parameter | Meaning |
| --- | --- |
| `phases` | The phases the stream is evaluated at, one or several |
| `rate` | Updates per second at most, 0 for no limit |
| `changesOnly` | Whether an update is sent only when the value changed. With it off, every evaluation sends an update, so the update's `tick` and `phase` say where the stream last ran |

* With `changesOnly` set, `tick` and `phase` say where the value last changed. A stable value then
  keeps an old tick.
* With it off, a lockstep loop can check a value is from this tick, a stream at several phases
  reports each phase, and a stream of a function with no value shows each run.
* An event has no `changesOnly`. It sends only when its condition becomes true, and sending every
  evaluation would fire its callbacks every tick while the condition holds.
* `changesOnly` is fixed for the stream's life, as nothing needs to change it while it runs.
* A stream of an operation is refused, as each evaluation would repeat its action. A readout the
  game computes over several ticks throws `NotReadyException`, which holds the stream at its last
  value (D39). `AddEvent` and `AddFunctionStream` refuse a function that calls an operation.

**In the clients.** The settings are optional parameters after the call. Python and Java take a
procedure and its arguments in one list, so their settings are keyword-only or lead the list:

| Client | Form |
| --- | --- |
| C# | `conn.AddStream (() => flight.MeanAltitude, phases: ..., rate: 10)` |
| JavaScript | `conn.addStream(() => flight.getMeanAltitude(), phases, rate)` |
| C++ | `krpc::Stream<double>(conn, flight.mean_altitude_call(), phases, rate)`. The generated `_stream` methods keep the defaults |
| Python | `conn.add_stream(getattr, flight, "mean_altitude", phases=..., rate=10)`, with `phases` and `rate` keyword-only. The same on `add_event` and `add_reverse_stream` |
| Java | `connection.addStream(phases, rate, flight, "getMeanAltitude")`, an overload with the settings first |

Lua and C-nano have no streams.

### `SetStreamPhase`

```
void KRPC.SetStreamPhase (ulong id, TickPhase phases)   // internal
```

Changes the phases a stream, event, function stream or reverse stream of the caller runs at, while
it runs. A stream's first phases come from its add procedure.

* A stream is evaluated at each of its phases, each tick, or each frame for a frame phase. It
  sends its value when it changed since the value last sent. A rate limits its updates across all
  its phases.
* A reverse stream runs at the next of its phases after an update.
* Takes effect from the stream's next evaluation, so values already sent came from the old phases.

Throws an exception if the caller has no stream with this id, or if `phases` names no phase.

### `AddReverseStream`

```
Stream KRPC.AddReverseStream (ProcedureCall call, TickPhase phases = BeforeInput)   // internal
```

Registers a reverse stream of a procedure call, and returns it. The client then sets the call's
arguments with updates, in [`Message.reverse_stream_update`](#messagereverse_stream_update).

* The id comes from the same counter as stream ids, so one id names one stream of either kind.
  Each call registers a new reverse stream, with no sharing.
* Registering runs nothing. The call may leave arguments out, as a setter registered with only its
  instance does. The arguments it gives are checked. Each update gives the full argument list, which
  is checked as a call's arguments are.
* After an update, the call runs once, at the start of the next of its phases, with the latest
  arguments. An update that arrives during a hold of one of its phases also runs when the hold ends.
* An exception from the call ends the reverse stream. The server sends the error once, in a
  `StreamResult` of a `StreamUpdate`, as it does for a stream.
* Registering an operation throws, such as the `ActiveVessel` setter. Control inputs are never
  operations.
* It is removed by `RemoveStream`, and when the client disconnects.

Throws an exception if the procedure does not exist, or if a given argument does not decode.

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

The phase in each tick at which the auto-pilot computes its output, after the calls there. The
default is `BeforeInput`, which is where it computes today. The output is applied when the game
feeds the vessel its controls, after `AfterInput`.

* A target written at the auto-pilot's phase, or earlier in the tick, is flown in that tick.
* A program reads the output the auto-pilot computed for a tick at any later phase of that tick.
* A target written in a hold of the auto-pilot's phase is flown as the hold ends.
* `None` is manual: the auto-pilot computes only when a program calls `AutoPilot.Update`.
* Per vessel, as one loop serves the vessel for every client.

Throws an exception if set to other than `None` or exactly one phase, or to a frame phase, `Paused`
or `Update`, as the loop runs once per tick.

### `AutoPilot.Update`

```
void SpaceCenter.AutoPilot.Update ()   // existing
```

Computes the auto-pilot's output now, while `Phase` is `None`. A program calls it in a lockstep
loop, after writing its target, and reads the output in the same hold. A server side function can
call it at any place in its body.

* It runs the loop at most once per tick. A second call in a tick does nothing.
* After a tick with no call, the vessel keeps the last output for 0.1 seconds, then gets none, so
  a program that stops driving it leaves no deflection latched.
* `Wait` throws while `Phase` is `None`, as it takes ticks the program has to drive.

Unchanged from 0.8 except for how manual mode is chosen. Throws an exception if `Phase` is not
`None`.

### `PilotInput`

```
PilotInput SpaceCenter.PilotInput { get; }
float PilotInput.Pitch { get; set; }    // and Yaw, Roll, Forward, Right, Up,
                                        // WheelSteer, WheelThrottle
```

The pilot's own control input for the active vessel, from the keyboard and joystick, before SAS,
kRPC's control inputs or the auto-pilot are added. Each value is between -1 and 1.

* At `AfterInput`, a read gives this tick's input. At other phases it gives the input of the last
  tick that read one.
* A write at `AfterInput` replaces the pilot's input for this tick, before the vessel takes it. A
  program reads the input, filters it and writes it back, which is fly-by-wire (#1245). `Control`
  adds to the pilot's input in place of replacing it.
* On EVA and while paused the game reads no input, and the values are 0.

Throws an exception if there is no active vessel, on a write at a phase other than `AfterInput`
(declared as `SetterPhases`, D35), where the game rereads the input from the bindings later in the tick, and on a write while the
active vessel is a kerbal on EVA, where the game zeroes the input.

### `AutoPilot.UpdateMode`

Removed in 1.0, with the `AutoPilotUpdateMode` enum. `Phase` covers each mode:

| Mode | With `Phase` |
| --- | --- |
| `AfterCalls`, the default | `Phase` at the phase the program writes its target |
| `BeforeCalls` | `Phase` at a phase before the one the program reads at |
| `Manual` | `Phase` set to `None`, with `Update` as before |

A mode within a phase, before or after its calls, is not offered. A phase before the reader's gives
`BeforeCalls`, and `Update` places the computation exactly (D21).

### `AddReverseFunctionStream`

```
Stream KRPC.AddReverseFunctionStream (Expression function, TickPhase phases = BeforeInput)   // internal
```

Registers a reverse stream of a server side function, and returns it. Each update gives the
function's arguments, and the server runs the function once per tick with the latest ones. A
client loop can send its inputs as fast as it runs, and one update drives every write the function
makes, computed on the server in one tick.

* Each update gives every argument, as `ReverseStreamArguments.arguments`. An argument's `position` is
  the index of the function's parameter, and its value is encoded as that parameter's type, as for
  `RunFunction`.
* Registering checks and compiles the function, and runs nothing. The function runs only after a
  update.
* It runs as a reverse stream of a call does: once at the start of the next of its phases after a
  update, again when a hold on the phase ends, latest update wins, and its phases set by
  `SetStreamPhase`.
* The function's value is discarded.
* An exception from the function, or an update that does not decode, ends the reverse stream, with
  the error sent once. Registering a function that calls an operation throws.
* It is removed by `RemoveStream`, and when the client disconnects. Removing it leaves the function
  itself alone, as removing a function stream does.

Throws an exception if the function fails its check.

### `StreamUpdate.tick` and `StreamUpdate.phase`

```proto
message StreamUpdate {
  repeated StreamResult results = 1;
  uint64 tick = 2;     // the tick the results were evaluated in
  uint32 phase = 3;    // the phase, one TickPhase value
}
```

The server sends one update per client per phase, so both fields hold for every result in it.

* `tick` is the number of the tick the values come from, as `CurrentTick` gives it. For a stream
  with `changesOnly` set, the value's tick is the one it last changed in. An older server
  sends none, which reads as 0. Ticks start at 1, so 0 on the wire means no tick is known, and
  a client gives its empty value for it.
* `phase` is the phase the values were evaluated at, as `CurrentPhase` gives it. A client keeps it
  beside each value, with the tick. An older server sends none, which reads as 0,
  no phase.
* An older client ignores both.

### `Message.reverse_stream_update`

```proto
message Message {
  oneof content {
    ...                                              // 1 to 6 as today
    ReverseStreamUpdate reverse_stream_update = 7;   // client to server
  }
}

message ReverseStreamUpdate {
  repeated ReverseStreamArguments streams = 1;
}

message ReverseStreamArguments {
  uint64 id = 1;                     // the reverse stream
  repeated Argument arguments = 2;   // replaces every argument of the call
}
```

Updates from the client to the server, for reverse streams it has registered. An update is not a
request: it has no request id, no response and no place in the request queue. An update applies
whatever requests the client has in flight.

* A later update to the same id replaces an earlier one before it runs. Only the latest runs.
* An update to an unknown id is ignored, as it races with removal.
* An update whose arguments do not decode ends the reverse stream with the error, as an exception does.
* One message may carry updates to several reverse streams.

A client sends updates only for an id that `AddReverseStream` or `AddReverseFunctionStream` returned. On a
0.8 server those procedures do not exist, so the client never sends an update that server would skip.
No handshake feature is needed (D10).

### Operations

A procedure that spans several ticks is an operation, written as an iterator of steps (D36 to D39,
designed in [operations.md](scheduling/operations.md)):

```csharp
[KRPCMethod]
public Operation<IList<Vessel>> ActivateNextStage ()
```

```proto
message Procedure {
  ...
  bool operation = 11;
}
```

```proto
message Request  { ... bool overtakeable = 4; }
message Response { ... uint64 tick = 4; TickPhase phase = 5; }
message Cancel   { uint64 id = 1; }    // a new Message case
```

* A plain call to an operation waits for it, as a yielding call does today.
* An `overtakeable` request that waits lets the client's later requests run past it. Its response
  is sent when it completes, and clients match it by id. `submit` marks every request.
* `Response.tick` and `phase` say where a request completed, 0 when unknown (D9, revised).
* `Cancel { id }` disposes the operation an overtakeable request waits on, and ends the request with
  a cancelled error.
* Cancelling or disconnecting disposes the operation, which runs its `finally` blocks.
* A value the game has not computed yet throws `NotReadyException`. A plain call retries it, and a
  stream holds.

| Context | Behavior |
| --- | --- |
| A plain call | Waits. The request stops there, and its later calls run once it completes (D32) |
| An operation's steps | At the call's phase if placed, or where the connection's plain calls run (D33). A step may move it, such as `Step.Phase` or `Step.Update` |
| A plain call in a hold | Ends the caller's share of the hold. `WaitForPhase` keeps it |
| An overtakeable request | Stops at the operation, and later requests run past it. The hold is kept |
| A stream, a reverse stream, an event | Refused when added |
| A function | A plain call to one is refused when built. `RunFunction` may start one with `Expression.Start`, and completes with it (D41) |

The survey behind these rules is [analysis/yielding-calls.md](../../analysis/yielding-calls.md).

### Procedure Phases

A procedure whose meaning depends on the phase declares the phases it supports, as it declares its
game scenes (D35):

```csharp
// PilotInput.Pitch, Yaw, Roll, ...
[KRPCProperty (SetterPhases = TickPhase.AfterInput)]
public float Pitch { get; set; }
```

```proto
message Procedure {
  ...
  uint32 phases = 12;    // TickPhase flags, 0 for every phase
}
```

* The default is every phase. A call at another phase throws an unsupported phase exception,
  checked beside the scene check, in a function too.
* `AddStream` and `AddReverseStream` throw if the stream's phases include one the procedure does
  not support, as do `SetStreamPhase` and the function stream procedures.
* `GetServices` reports the phases. The docs list them beside the game scenes.
* A game action that must run at a place no phase gives is deferred by its service instead, and
  the call works at every phase. The operation takes a `Step.Update`, which runs its next step in
  the game's frame update, where the game's own buttons act (D37). Scene
  loads and EVA spawns use it.
* Phases are restricted only on evidence. An in-game sweep runs each act-then-wait procedure at
  every phase, on KSP and KSA.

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
  phase, and the game does not wait. Forgetting the argument never stalls the game.
* Holds are shared (D31). Several lockstep clients, such as an attitude loop and a throttle loop on
  their own connections, each run every tick. `HoldTick` throws for a second client.
* The first tick is 1. No known tick is `null` from the procedures, and 0 in `StreamUpdate.tick`,
  the value proto3 gives from an older server, which clients map to their empty value. Ticks count from the start of the game, so a server restart never resets
  the number, and the difference of two numbers is the ticks between them.
* `AddReverseStream` runs nothing until the first update, and may leave arguments out. A setter
  wrapper then registers with no value, so no invented value is written.
* An update whose arguments do not decode ends the reverse stream, with the error sent once as for an
  exception from the call. An update has no response, so a dropped update would go unseen.
* `ServerStatistics.ReverseStreams` lands in 1.0 with reverse streams, so reading it needs no later
  client release.
* Procedures that depend on the phase declare their phases, and other game actions defer to
  `Update` in their service (D35).
* Procedures that span ticks are operations (D36). A plain call waits for one, and an overtakeable
  request lets later requests past while it waits (D38). A request stops at a waiting call (D32), and an operation's steps run
  where its call was placed, or where the connection's plain calls run (D33).

## Index

| Doc | Status | Covers |
| --- | --- | --- |
| [scheduling/](scheduling/README.md) | Design settled, not started | The 1.0 design: phases, `WaitForPhase`, tick numbers, reverse streams, and the #903 client APIs |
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
| [deferred-state-rpc-audit.md](../services/deferred-state-rpc-audit.md) | Setters the game only acts on in a later update, which no phase in the tick fixes |
