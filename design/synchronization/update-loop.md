# The server update loop

**Status:** in progress. Phases 0 to 4 built, with [results](#baseline) against today's loop, not yet
submitted. Planned for 0.8, apart from pipelining in the clients, which
stays with [request-ids.md](../protocol/request-ids.md) phase 2. Supersedes the issues
"Raise the default receive timeout" and "Per-client receive patience", both from
[recv-timeout-cliff.md](recv-timeout-cliff.md).

## Problem

`Core.UpdateRPCs` was designed for synchronous, ordered call and response. Since then the server
has gained streams, events, request ids, batches in one `Request`, the tick hold and yielding
calls, and [tick-control.md](tick-control.md) plans more. The loop keeps four goals, and they
still hold:

| Goal | Today |
| --- | --- |
| Calls run on the game thread | Yes, from `Addon.FixedUpdate` in KSP and a Harmony prefix in KSA |
| Bounded frame time | `MaxTimePerUpdate`, and `RecvTimeout` per wait |
| Adaptive throughput | `AdaptiveRateControl` steps `MaxTimePerUpdate` by 100 us an update |
| Knobs for the user | Four settings, in microseconds, whose effect depends on how they interact |

What has gone wrong:

* **The receive timeout cliff.** A client slower than `RecvTimeout` between calls falls from
  hundreds of calls a second to one per update. [recv-timeout-cliff.md](recv-timeout-cliff.md)
  measured it, and tried two adaptive fixes that failed.
* **The server cannot see when a request arrives.** Both failed fixes failed for this reason.
  The server only sees a request when it polls, so a client it stopped waiting for looks 16 ms
  slow, whatever it took.
* **The wait is a spin.** `PollRequests` loops on `DataAvailable`. A client with a turnaround
  under the timeout costs about 0.7 of a core in waiting alone.
* **I/O runs on the game thread.** Socket reads, message framing and writes all run there.
  `TCPStream.Write` is a blocking `NetworkStream.Write`, so a client that stops reading while
  streams flow can stall the game once the socket buffers fill.
* **Adaptive rate control reads the wrong signal.** It targets a 59 Hz interval between
  `Core.Update` calls, but KSP's fixed step is 50 Hz. Unity also runs a frame's fixed steps back
  to back, so the interval between them is not the frame time. And a game slow for its own
  reasons winds kRPC down to its 1 ms floor.
* **The settings do not map to what a user wants.** A user who wants the most calls a second
  and does not care about frame rate has no setting that says so. They have to know to turn
  adaptive rate control off, raise `MaxTimePerUpdate` and raise `RecvTimeout`, and the last one
  still leaves the cliff.
* **One request in flight per client.** `pollRequestsCurrentClients` reads no second request
  while one is pending. Pipelining needs a per-client queue
  ([request-ids.md](../protocol/request-ids.md) phase 2).

## Fixed Points

* **Calls run on the game thread.** Game state is not thread safe, and a call with side effects
  has to land at a known point in the tick. So do object handles and result encoding, as
  [Decoding and Encoding](#decoding-and-encoding) explains.
* **A synchronous client gets more than one call per tick only while the game thread waits for
  it.** [recv-timeout-cliff.md](recv-timeout-cliff.md) showed this, and no design changes it.
  The design makes the wait cheap, waits only when the wait pays, and leaves room for clients
  to avoid round trips.
* **Execution order is unchanged.** Calls run FIFO per client and round robin across clients.
  All calls in one `Request` run in one update. A yielded call holds up the client's later
  calls.
* **The tick hold is unchanged** in what a client sees.

## Design

Three parts, each replaceable on its own: transport threads, a scheduler on the game thread, and
a budget controller.

```
reader thread (one per connection)        game thread, each update
  read bytes, frame, parse                  connection state machine
  stamp arrival time                        drain inboxes (round robin)
  push to the connection's inbox     -->    decode arguments (1)
  signal the server's wake event            execute calls, encode results (1)
                                            wait for the next call (wait policy)
                                            stop at the budget (budget controller)
writer thread (one per connection)   <--    evaluate streams, encode updates
  serialize envelopes, send
  stamp send time

(1) phase 5 may move part of this to the reader and writer, by measurement

```

### Transport Threads

Each connection gets a reader and a writer thread.

* **The reader** reads bytes, and frames and parses messages. It stamps each request with its arrival time
  from `Stopwatch.GetTimestamp`, pushes it to the connection's inbox and signals the server's
  wake event.
* **The inbox is bounded.** A full inbox stops the reader, and TCP backpressure holds the
  client. The bound is the server's flood defense, and is the queue depth of
  [pipelining](#pipelining).
* **A malformed message is queued as a disconnect.** The requests ahead of it still run and get
  their responses, then the connection ends with `MalformedMessage`. This keeps today's result
  for a client that sends one request at a time. A stalled partial message and a peer that
  closes are queued the same way.
* **The writer** serializes the envelope of each queued message, sends it, and stamps the send
  time of each response. A client whose outbox passes its bound is disconnected, so a client
  that stops reading can no longer stall the game.
* **The connection state machine stays on the game thread.** Clients rarely connect, so it is
  off the hot path, and approval and the connection events have to run there anyway. The seam
  is in `Message.Connection`: the subclasses' framing (`Read`, `Discard`, `PartialMessage`)
  moves to the reader, and the base class's states consume parsed messages from the inbox in
  place of `ReadAvailable`. The handshake timeout uses the arrival stamps.
* **Every transport is covered.** TCP/IP, local sockets and WebSockets read with a blocking
  read on the reader thread. The WebSockets upgrade is part of its framing, so it runs on the
  reader, and its HTTP response goes through the writer. SerialIO already reads on a thread in
  `BufferedPort`, which becomes its reader.
* **Events cross to the game thread.** `OnClientActivity`, connection and disconnection events
  are raised by the game thread when it drains the inbox. The I/O threads touch no Unity API,
  and log only through `Logger`.

A thread per connection is simple, and kRPC has a handful of clients. The listener threads in
`TCPServer` and `LocalSocketServer` are the precedent. The KSA gRPC server already queues calls
from Kestrel's threads for the game thread the same way ([../ksa/grpc.md](../ksa/grpc.md)).

The threads run under the OS culture, not the en-US the game sets on its main thread. The
culture analyzers already cover kRPC's own threads.

**Phase 1 as built** differs from the plan above:

| Plan | As built | Why |
| --- | --- | --- |
| The reader frames and parses messages | The reader queues bytes. Framing and parsing stay on the game thread, in `Message.Connection`, unchanged | The smallest change that takes the socket off the game thread. Moving framing is a placement question, for phase 5 with decoding |
| An inbox of messages, bounded | A queue of bytes per connection, unbounded | Nothing reads ahead past the one request in flight until phase 4, which adds the bound |
| Arrival stamps | None yet | Phase 2 adds them, where the wait policy uses them |
| A writer thread sends everything | The game thread sends a write of up to 4 KB itself when nothing is queued and the socket polls writable. Larger writes, and writes behind queued bytes, go to the writer thread | A writer for every response added a thread wake to each round trip, and cost a synchronous client a third of its calls |
| A reader and writer per connection, in a new layer | In `SocketStream`, renamed from `TCPStream`, which carries TCP/IP, WebSockets and local sockets. `TCPClient.Connected` and `LocalSocketClient.Connected` read the stream's state: open until the peer closes and its bytes are read | One class covers every socket transport. SerialIO keeps `BufferedPort`'s threads, which now signal the wake event too |
| The outbox bound disconnects | A write past 16 MB queued fails, and the connection closes with no `disconnect` message | The client is not reading, so a message would not reach it |

The wake event is a `ManualResetEventSlim` with no spinning, for the Mono result in the
[baseline](#baseline). A wait blocks only for a deadline more than 2 ms away, 16 ms on Windows,
and spins on the event's flag for the rest. At the default 1 ms `RecvTimeout`, every wait spins,
so the CPU cost is unchanged until phase 2 waits longer.

The core tests' scripted client stands for elapsed time by counting polls. It now signals the
wake event on each poll, as a client whose bytes are still arriving, so that the loop polls
again in place of blocking.

### Decoding and Encoding

Today the game thread does all of it. `PollRequests` calls `Stream.Read`, which decodes every
argument through `Encoder.Decode`. `Connection.Write` encodes every result through
`Encoder.Encode`.

**Phases 1 to 3 keep it there.** The new loop is built and measured first, with only I/O, framing
and envelope parsing moved. Phase 5 then measures moving decoding and encoding against the
finished loop, so the numbers come from the algorithm that ships. This section sets the rule
for what may move.

The rule for what may move is **values, not references**:

* **A value is safe off the game thread:** a scalar, a string, an enumeration, and a tuple or a
  C# value-type struct made only of values. Nothing else holds it, so nothing can change it
  while another thread encodes or decodes it.
* **A reference is not:** a class, a collection, `bytes`, and anything holding one.
  * A class goes through `ObjectStore`, which is not thread safe. Order matters too: an earlier
    call in the queue can remove an object, and a later call passing its handle must fail as it
    does today, so a handle resolves when its call runs.
  * A collection a procedure returns may be one the game changes in place. `Stream.Encode`'s
    comment records this, and it is why streams compare encodings.

Phase 5 gives each `TypeSpec` a value flag, computed once at the scan. Service definitions are
fixed after the scan, which runs once at game load, so the reader can also look up procedures.

The direction differs for arguments. The decoder builds new collections that nothing else
shares, so a collection argument is safe to decode on the reader. Only a class, or a type
holding one, has to wait for the game thread.

Candidate placements for phase 5:

| Step | Candidate thread |
| --- | --- |
| Framing, envelope parse, procedure lookup | Reader |
| Arguments with no class in their type | Reader |
| Arguments with a class anywhere in their type | Game thread, just before the call |
| Results that are values | Writer |
| Results that are references | Game thread |
| Stream values | Game thread, as a stream encodes each tick to find a change |
| Envelope serialization, send | Writer |

**Phase 5 decides each candidate by measurement.** It splits the game-thread time per call into
decoding, execution and encoding, per type kind, on the dispatch and update-loop suites, and
measures each placement against keeping the step on the game thread. A step moves when the
numbers show a gain. Scalars encode in nanoseconds, so a split for value
results may buy less than a thread handoff costs. The large costs are collections, which stay on
the game thread as results.

**A decoding error on the reader is attached to the request, not raised there.** The game thread
answers with it when the request's turn comes, so errors keep their order, and their
`RequestDecodeException` id. `KRPC.RunFunction`'s expression decoding stays where it is, in the
call.

### Scheduler

Each update on the game thread:

1. Drain each client's inbox in round robin, one `Request` per client per pass.
2. Execute the calls and queue the responses for the writers.
3. With no request queued, apply the [wait policy](#wait-policy): block on the wake event
   until a request arrives or the wait deadline passes.
4. Stop when the budget for the frame is spent, or the wait policy gives up.
5. Evaluate streams and queue their updates.

The wait is a block on the wake event, not a spin. A signal wakes the thread in tens of
microseconds. Kernel timeouts are coarse, as low as 15.6 ms on Windows at the default timer
resolution, so a deadline under a few milliseconds blocks to the last whole millisecond and spins
the rest. Phase 0 measures both.

**The tick hold becomes one rule in the scheduler.** While a client holds the tick, the
scheduler waits for the holder with no budget, until the hold ends or `TickHoldTimeout` passes.
Other clients are served while it waits, as today.

### Wait Policy

The arrival stamps give the server each client's true **turnaround**: the time from sending a
response to receiving the client's next request. The server knows it even for a request that
arrived while the server was not waiting. This removes the measurement error that sank the
turnaround estimate in [recv-timeout-cliff.md](recv-timeout-cliff.md#negative-results).

Per client, the scheduler keeps the last 16 turnarounds. Of those, the ones that fit in both
the remaining budget and `MaxCallWait` are **in reach**:

* `f` is the share of the window in reach. `w`, the wait, is the longest turnaround in reach,
  plus a quarter of it and 100 us, and at least 1 ms. A wait ends on arrival, so a long one
  costs only when the call misses it.
* A wait ends on arrival, so it costs `f × mean(in reach) + (1 - f) × w` of frame time, and
  gains `f` calls this tick in place of next tick.
* **Wait for a client** while the cost per call gained is at most `MaxCallWait`. `w` is also
  capped at `MaxCallWait`.

So `MaxCallWait` is the most frame time the server spends to gain a call, and the longest wait
for a synchronous client. With `MaxCallWait` at 5 ms:

| Shape | Cost per call gained | Waits |
| --- | --- | --- |
| Synchronous, 0.5 ms or 4 ms gap | 0.5 or 4 ms | Yes |
| Synchronous, 8 ms gap | None in reach | No |
| Bursts of 2, 0.5 ms or 2 ms gap | 1.5 or 4.6 ms | Yes |
| Bursts of 3, 2 ms gap | 3.2 ms | Yes |
| One call a tick | None in reach | No |
| One call a tick, every 16th followed by a quick one | 15.5 ms | No |
| Connected and idle | No turnarounds | No |

* **With several clients**, the server waits until the earliest expected arrival among the
  clients worth waiting for, and wakes at once for any arrival.
* **A new client** starts as if its turnarounds were 1 ms, today's default.
* **The end of a burst** costs a fruitless wait of `w` each tick. Learning a client's calls per
  tick would remove it, and is added only if measurement shows it matters.

So the cliff becomes a slope that ends at `MaxCallWait`, with no idle cost. Each wait is
decided once per response, as of the time since the response, and ends at its deadline. A wait
of the 90th percentile plus 10% lost a tick to each hiccup of a fast client, and cost a
synchronous client at a 0 ms gap a quarter of its calls. A margin of half the turnaround put
bursts of 2 at a 2 ms gap just over `MaxCallWait`.

A percentile rule, waiting while the 75th percentile turnaround fits, was the first proposal.
It never waits within bursts of 2 or 3 calls a tick, as most of their turnarounds are the gap to
the next tick, and so serves a common control loop worse than today. Bursts of 4 sit on its
boundary.

A client cannot set its own patience. The per-client patience procedure, proposed as option 3
of the cliff doc, would be a client-side guess at what the server now measures. If measurement
shows the estimate missing a real program shape, a per-client override is a later addition with
no protocol change.

### Budget Controller

The budget is time per **frame**, not per update. A frame runs zero, one or several fixed
steps, and the player sees frames. kRPC's game-thread time in a frame is everything it does in
the frame's updates: calls, waits and streams.

* **Measurement.** The server marks frame boundaries from `Addon.Update` in KSP, and counts
  its own time in the frame. The frame's length is Unity's `Time.unscaledDeltaTime`, from the
  start of one frame to the next. KSP runs a frame's fixed updates before `Update`, so the time
  between `Update` calls moves with their work, kRPC's included. In KSA the server updates once
  a frame already.
* **Spending.** Each update may use what is left of the frame's budget. Every update gets at
  least a floor of 1 ms, or `MaxTimePerFrame` if lower, so calls progress on every tick, even in
  a slow game. A fixed floor is simpler than a share of the frame, and held in the heavy game.
* **Streams are not limited by the budget,** but their time counts toward it, so heavy streams
  leave less time for calls.

With adaptive rate control on, the controller holds the frame rate at `TargetFrameRate`:

* **A frame over the target,** while kRPC used more than the floor, shrinks the budget by the
  overshoot: the budget becomes kRPC's time minus the frame's excess over the target period.
  This converges in a frame when kRPC caused the overshoot.
* **A frame within the target,** where the budget was what stopped kRPC, grows the budget by a
  step, up to `MaxTimePerFrame`. A frame limiter or vsync hides slack in the frame time, so
  the controller probes for it.
* **A frame where kRPC stopped short of the budget** does not grow it. That frame shows nothing
  about whether the budget is too small. This replaces today's reset to 10 ms when idle, which
  existed to stop drift.
* **A held tick** is skipped, as today.
* **Noise.** KSP has periodic hitches, from garbage collection and its own periodic tasks, so
  the controller looks at the last 16 frames, and meets the target by the average period of the
  fastest 12. Under KSP's frame limiter, frames run 15 to 18 ms about a 16.7 ms target, so a
  single frame or a percentile of them sits on the threshold, and their average holds the
  target. Spikes in fewer than a quarter of frames do not move it. A load in bursts that slows
  one frame in three does. The shrink sets the budget to kRPC's average time less the excess,
  at most once in 8 frames and only once the window is full, so a cut does not compound and
  a load's long frames leave the budget. A grow step is an eighth of the budget plus 0.1 ms,
  and an average within 2% of the target period meets it.

With adaptive rate control off, the budget is `MaxTimePerFrame`.

### Pipelining

The inbox is the per-client FIFO queue that [request-ids.md](../protocol/request-ids.md)
phase 2 asks for. The scheduler executes a client's next queued request as soon as its previous
one completes, so a client with requests queued needs no wait.

For 0.8, the server reads ahead to a fixed depth, such as 16 requests, with no negotiation.
Execution order is unchanged, so a 0.8 client sees only lower latency. A client that writes
from several threads at once already sends requests ahead of their responses, as phase 1 of
request ids allows. Today TCP holds those requests, and the server reads them one per poll.

No 0.8 client pipelines from one thread. The server path gets tests that send several requests
back to back over a real connection, as in [Testing](#testing). Phase 2 keeps its client APIs,
and negotiates a depth only if a client turns out to need one.

On disconnect, queued requests are dropped unexecuted. This answers one of request-ids' open
questions. A deep queue cannot starve other clients, as the scheduler takes one request per
client per pass.

## Settings

Five settings, as today, with a preset in the server window. `ServerSettings` and
`ServerStatistics` in `KRPC.GetStatus` are new in 0.8, so they change shape with no deprecation.

| Setting | Replaces | Default | Meaning |
| --- | --- | --- | --- |
| `AdaptiveRateControl` | Same name, new behavior | On | Hold the frame rate at `TargetFrameRate` |
| `TargetFrameRate` | The fixed 59 Hz target | 60 | The lowest frame rate kRPC's work pushes the game to |
| `MaxTimePerFrame` | `MaxTimePerUpdate` | 10 ms | The most kRPC spends per frame. The budget when adaptive rate control is off, and the ceiling when it is on |
| `MaxCallWait` | `BlockingRecv`, `RecvTimeout` | 5 ms | The most frame time the server spends to gain a call, and the longest wait. 0 never waits |
| `TickHoldTimeout` | Unchanged | 1 s | How long a client may hold a tick |

The defaults are starting points, and phase 3 sets them by measurement. `MaxTimePerFrame` goes
up to 1 s, the same bound as the tick hold.

`settings.cfg` drops `maxTimePerUpdate`, `blockingRecv` and `recvTimeout`. A saved
`maxTimePerUpdate` is ignored, not carried over, as a per-update and a per-frame value mean
different things. The changelog marks this **Breaking**, like the removal of
"One RPC per update" in #1349.

### Presets

The advanced section of the server window opens with a preset. Choosing a preset sets the
four values, and editing a value shows "Custom".

| Preset | For | Adaptive | Target | Max time per frame | Max call wait |
| --- | --- | --- | --- | --- | --- |
| Game first | Playing while a script watches: dashboards, telemetry, recording | Off | - | 1 ms | 1 ms |
| Balanced (default) | Most scripts | On | 60 fps | 10 ms | 5 ms |
| Calls first | Calls over frame rate: data collection, training, batch jobs | Off | - | 20 ms | 20 ms |

**Game first** waits up to 1 ms, so a fast client is not pegged at one call a tick. Its 1 ms
budget bounds the cost.

**Calls first** puts calls ahead of the frame rate, and ahead of other mods, but keeps the game
playable. While a client calls, it gets a fixed 20 ms of every frame, whatever the frame rate.
A fixed budget is easier to explain than an adaptive one with a low target. KSP slows game time
when a frame passes `PHYSICS_FRAME_DT_LIMIT` (0.04 s by default), and 20 ms keeps a light game
below it. A user who wants more raises `MaxTimePerFrame` toward 1 s. An idle client costs
nothing.

What a synchronous client gets, roughly:

```
calls per second ~= B / (B + G) / (t_client + t_server)
```

`B` is kRPC's time per frame, `G` the game's own frame time, `t_client` the client's turnaround
and `t_server` the server's time per call. The server performance guide uses this to explain
the presets.

### Statistics

`ServerStatistics` reports, per frame:

* The frame rate.
* kRPC's time, split into executing, waiting and streams.
* The working budget.

It also reports the median turnaround over all clients. `PollTimePerRpcUpdate` becomes the wait
time, and `DeferredCalls` stays. The server window's info pane shows the same values, and the
benchmarks read them.

## Benchmarks

The suites in `tools/benchmarks/` ([../build-tools/benchmarks.md](../build-tools/benchmarks.md))
measure a call's cost and a client's round trip. None measures the update loop. The cliff
investigation patched `Core.cs` behind an environment variable and read `/proc` by hand. Phase 0
makes that a suite, and every later phase is an A/B against `main` with `compare`.

**`TestServer` game-loop model.** TestServer calls `core.Update ()` 60 times a second, or as
fast as it can with `--no-frame-pacing`. New flags model a game frame:

| Flag | Models |
| --- | --- |
| `--fixed-rate 50` | Fixed steps on an accumulator, zero or more per frame |
| `--tick-work-us N` | The game's own work in each fixed step: physics and part modules |
| `--frame-work-us N` | The game's own work per frame: `Update`, rendering |
| `--frame-limit 60` | A frame limiter, which sleeps out the rest of the frame |

The defaults keep today's loop, so the existing client numbers stay comparable. A fixed step
adds at most 40 ms a frame to the accumulator, KSP's default `PHYSICS_FRAME_DT_LIMIT`.

**Counters.** The suite reads running totals through `Benchmark.LoopCounters`, at the ends of
each window. `Core` keeps the updates, and the stopwatch ticks spent in updates, polling,
executing and streams, as internal fields. The host counts frames by calling
`Benchmark.GameLoop.FrameEnded` once a frame: TestServer's loop, and in game a TestingTools
addon's `Update`. `ServerStatistics` is left for phase 3.

**Update loop suite**, `//tools/benchmarks:update-loop`. It runs against the modeled game loop,
and sweeps the client's work between calls over 0, 0.5, 1, 2, 5, 10, 20 and 40 ms. Each point
reports calls a second, frame rate, kRPC's time per frame and the part of it spent waiting, the
longest frame, `MaxTimePerUpdate` and the server's CPU. Each client runs in its own process and
counts its own calls, so a busy-waiting client holds no lock another client needs. Every client
calls `KRPC.GetClientName`, which exists in TestServer and in game. The client shapes:

| Shape | What it checks |
| --- | --- |
| Synchronous loop | The cliff, and the slope that replaces it |
| Burst of k calls per tick, then idle | The wait policy waits within a burst, not between bursts |
| One call per tick | Waiting buys nothing, so costs nothing |
| Connected and idle | Zero cost while idle |
| Two clients, one fast, one slow | Fairness, and waiting for several clients |
| Pipelined, k requests ahead | The read-ahead path, with a raw protocol client |
| A client that stops reading streams | The writer's bound, and no stall of the game. A raw client streams a 256 KB value that changes every tick, and reads nothing for 5 s |

Each point runs on a fresh TestServer, so adaptive rate control carries no state from one point
to the next. The suite runs each shape under a light game (1 ms of work per step, 2 ms per
frame) and a heavy one (8 ms per step, 6 ms per frame). From phase 3 it runs each preset too.

**Waits.** `Benchmark.Wait` times the ways the game thread could wait, server side, on the
server's runtime: an event or semaphore signaled from another thread, a 1 ms timed wait, and
sleeps. The suite reports the minimum, median, 99th percentile and maximum.

**In game.** `tools/benchmarks/server/test_update_loop.py` runs every shape but the stalled
stream, and the waits, against the reference craft in orbit. The waits there are KSP's Mono.

**Client suites.** Paced runs of the client benchmarks stop showing the cliff, as the wait
policy waits for a client whose turnaround is known. The unpaced mode stays, as it measures the
client alone. `doc/src/krpc-development/benchmarks.rst` changes to match.

## Baseline

Today's loop on `main`, against TestServer on Linux, .NET 10. Default settings: adaptive rate
control on, `RecvTimeout` 1000 us. Each point ran on a fresh server, and the figures are
medians of five 0.5 s windows. Calls a second for the synchronous sweep:

| Client gap | Light game | Heavy game |
| --- | --- | --- |
| 0 ms | 31223, 60 fps | 23504, 30 fps |
| 0.5 ms | 979, 60 fps | 905, 24 fps |
| 1 ms | 52 | 52 |
| 2, 5, 10 ms | 50 | 50 |
| 20 ms | 30 | 30 |
| 40 ms | 20 | 20 |

Other shapes, light game:

| Shape | Calls a second | kRPC per frame | Longest frame |
| --- | --- | --- | --- |
| Idle, connected | - | 0.88 ms, 0.84 of it waiting | 16.7 ms |
| Bursts of 4 per tick, 0 and 0.5 ms gaps | 120 | 1.0 and 1.8 ms | 16.7 ms |
| Bursts of 4 per tick, 1 ms gap and over | 40 | 0.9 ms | 16.7 ms |
| One call per tick | 30 | 0.93 ms | 16.7 ms |
| Two clients, 0.1 ms and 2 ms gaps | 4158 and 250 | 8.3 ms | 16.7 ms |
| Pipelined, depth 1, 4, 16 | 38102, 65006, 68878 | 9.5 ms | 17 ms |
| Not reading a stream | - | 238 ms | 4667 ms |

In game, KSP 1.12.5 on Linux, the reference craft in orbit. The table holds the fastest of five
windows:

| Shape | Calls a second | kRPC per frame | Longest frame |
| --- | --- | --- | --- |
| Synchronous, 0 ms gap | 23287 | 7.2 ms | 30 ms |
| Synchronous, 0.5 ms gap | 956 | 8.3 ms | 29 ms |
| Synchronous, 1 ms gap | 54 | 0.94 ms | 20 ms |
| Synchronous, 2 to 10 ms gaps | 50 | 0.91 ms | 20 ms |
| Bursts of 4 per tick, 0 and 0.5 ms gaps | 124 and 120 | 0.93 and 1.6 ms | 20 ms |
| Idle, connected | - | 0.85 ms | 20 ms |
| Two clients, 0.1 ms and 2 ms gaps | 4847 and 302 | 9.7 ms | 31 ms |
| Pipelined, depth 1, 4, 16 | 25423, 26483, 27242 | 9.6 ms | 30 ms |

The game held 60 fps throughout. The model matches the game on the cliff, the idle cost and
the bursts. Pipelining gains little in game, as the game's calls cost more than TestServer's and
the update's time limit binds first.

Waits, in microseconds, from the median, 99th percentile and maximum of 200:

| Wait | Linux, .NET 10 | Linux, KSP's Mono | Windows 11, .NET Framework 4.8 |
| --- | --- | --- | --- |
| Event signaled from another thread | 4.5, 18, 40 | **157, 170, 415** | 8.5, 58, 117 |
| The same, no spinning | 4.5, 17, 17 | 4.8, 9.1, 126 | 8.8, 49, 165 |
| Semaphore | 4.5, 20, 64 | 6.0, 28, 42 | 7.1, 50, 104 |
| Timed wait, 1 ms | 1066, 1075, 1118 | 1547, 1633, 1715 | **15645, 18308, 30843** |
| Sleep 1 ms | 1054, 1057, 1083 | 1053, 1056, 1070 | **15615, 16759, 16802** |

The Windows figures are from a standalone copy of the timing code in Windows PowerShell 5.1, not
the game, on a Ryzen 7 7840U laptop. Unity may raise the timer resolution in KSP.

What it shows:

* **The cliff**, at the same place in both games: 979 calls a second at a 0.5 ms gap, then one
  call per fixed step, 50 a second, from 1 ms. Bursts show the same step.
* **Idle costs 0.85 ms a frame,** all of it waiting out `RecvTimeout` with nothing to wait for.
* **Adaptive rate control does not hold the frame rate in the heavy game.** A busy synchronous
  client takes it to 24 to 30 fps, with `MaxTimePerUpdate` still at 8.1 to 9.9 ms. Where it
  settles depends on the load's shape: a pipelined client at depth 1 settles at 8.2 ms and
  29 fps, and at depth 4 at 2.9 ms and 59 fps. This answers the phase 0 question about its
  signal.
* **A client that stops reading stalls the game.** The longest frame was 4.66 s of the 5 s the
  client did not read.
* **A slow client beside a fast one gets five times its solo rate,** 250 against 50 calls a
  second, as the fast client keeps the loop polling. Service depends on who else is connected.
* **Pipelining pays already.** TCP holds the requests sent ahead, and the server reads each one
  as it finishes the last. Depth 4 gives 1.7 times depth 1 in the light game, and depth 16 little
  more.
* **A blocking wait wakes in 5 to 9 us**, so it costs about the latency of a spin, on every
  runtime measured. The exception is `ManualResetEventSlim` with its default spinning on KSP's
  Mono, at 157 us. Phase 1 uses an event with no spinning, or a `SemaphoreSlim`.
* **Kernel timeouts are coarse.** On Windows, at the default timer resolution, a 1 ms timed
  wait or sleep takes 15.6 ms. On KSP's Mono a 1 ms timed wait takes 1.55 ms. Phase 1 keeps
  deadlines with `Stopwatch`, blocks only for a deadline whole milliseconds away, and spins the
  rest. The game on Windows is still to measure.

### Phase 1

Against the same baseline. The figures move by up to 10% between runs of one build, so the
synchronous and pipelined rows are the range over three runs.

| Shape | Baseline | Phase 1 |
| --- | --- | --- |
| Synchronous, 0 ms gap, light game | 31223 calls/s | 27961 to 31254 calls/s |
| Synchronous, 0.5 ms gap, light game | 979 | 969 |
| Pipelined, depth 1, 4, 16, light game | 38102, 65006, 68878 | 33470 to 35936, 49781 to 62226, 78723 to 82688 |
| Not reading a stream, light game | 3.98 fps, longest frame 4667 ms | 60 fps, longest frame 16.7 ms |
| Not reading a stream, heavy game | 3.76 fps, longest frame 4660 ms | 59.8 fps, longest frame 31 ms |
| Idle | 0.88 ms a frame, 0.32 cores | Unchanged |

Every other point is unchanged. Before the direct writes, the synchronous client got 21143 calls
a second.

### Phase 2

Against phase 1, in calls a second, with the server's time per frame where it moved. Light game:

| Shape | Phase 1 | Percentile rule | Phase 2 |
| --- | --- | --- | --- |
| Synchronous, 0 ms gap | 27871 | 15952 | 26957 |
| Synchronous, 1 ms gap | 50 | 500 | 499, 7.8 ms a frame |
| Synchronous, 2 ms gap | 50 | 248 | 250, 6.9 ms a frame |
| Synchronous, 5 ms gap and over | 50 | 50 | 50 |
| Bursts of 2, 0.5 and 2 ms gaps | 60 and 40 | 41 and 41 | 60 and 60 |
| Bursts of 3, 0.5 and 2 ms gaps | 90 and 40 | 41 and 39 | 90 and 90 |
| Bursts of 4, 1 and 2 ms gaps | 40 | 120 | 120 |
| One call a tick, with or without a rare second | 30 to 32 | 30 | 30 |
| Varying gap, 0 to 4 ms | 58 | 170 | 282 |
| Idle, per frame | 0.87 ms | 0.01 ms | 0.04 ms |
| Pipelined, depth 1, 4, 16 | 28766, 45658, 48910 | 34344, 28499, 45951 | 32173, 55210, 62449 |

* **The percentile rule** never waits within bursts of 2 or 3, and loses a third of the
  synchronous client at a 0 ms gap to its short waits.
* **The heavy game** gets the same calls, but a client the server now waits for takes the frame
  rate to 25 to 31 fps, as it did at a 0 ms gap before. Holding the frame rate is phase 3's
  budget controller.
* **The heavy game's pipelined points** move by up to two times between runs, with adaptive rate
  control settling at a different limit each time.
* **In game,** the reference craft in orbit at 60 fps, every point matches the model: 500 and
  250 calls a second at 1 and 2 ms gaps, bursts of 4 at 112 to 120, and 0.01 ms a frame idle.
  Pipelining at depth 16 fell from 28369 to 12474 calls a second, with the server stopping at
  4.25 ms of a frame. A request sent ahead of its previous response measures a turnaround of 0,
  so each batch leaves one sample to decide on. Left for phase 4, as no 0.8 client pipelines.

### Phase 3

The budget per frame and its controller, against phase 2, in calls a second and frames a
second. The light game is unchanged, within run to run spread. Heavy game, Balanced:

| Shape | Phase 2 | Phase 3 |
| --- | --- | --- |
| Synchronous, 0 ms gap | 18677 at 31 fps | 7307 at 58 fps |
| Synchronous, 1 and 2 ms gaps | 483 and 249 at 26 and 31 fps | 174 and 119 at 59 and 58 fps |
| Bursts of 3, 2 ms gap | 75 at 54 fps | 63 at 59 fps |
| Bursts of 4, 2 ms gap | 101 at 51 fps | 71 at 59 fps |
| Varying gap, 0 to 4 ms | 262 at 25 fps | 106 at 59 fps |
| Two clients | 4059 at 25 fps | 1376 at 58 fps |
| Pipelined, depth 1 | 21867 at 32 fps | 8532 at 58 fps |

* **The controller holds the target** in every heavy shape, at 58 to 60 fps, with the budget
  settling at 2 to 5 ms.
* **The time between `Update` calls is not the frame's length in KSP.** In game, the first
  controller drove the budget to the 1 ms floor at 60 fps: a synchronous client got 2193 calls a
  second against 22987 in phase 2. Rules on averages and on the 75th percentile did no better,
  at 10033 and 1601. The frames were measured between `Update` calls, which move with the
  frame's fixed updates, so a frame where kRPC worked measured long. TestServer's frames end at
  a fixed point, so it never showed this. With Unity's `unscaledDeltaTime`, the budget stays at
  10 ms in game, and every point matches phase 2 at 60 fps: 500 and 250 calls a second at 1 and
  2 ms gaps, and 282 at a varying gap. A synchronous client at a 0 ms gap gets 18470, as 10 ms
  is now a frame's budget, and an update comes in 5 of 6 frames.
* **The presets**, synchronous client at a 0 ms gap, light and heavy game:

  | Preset | Calls a second | Frames a second |
  | --- | --- | --- |
  | Game first | 1525 and 1732 | 60 and 60 |
  | Balanced | 25472 and 7307 | 60 and 58 |
  | Calls first | 44943 and 25147 | 43 and 23 |

  Calls first gives 1.8 times Balanced's calls in the light game and 3 to 4 times in the heavy
  game. As first proposed, Game first never waited, and served 50 calls a second at any gap.
  Calls first spent 100 ms a frame, for 51k and 44k calls a second at 10 and 8 fps.
* **A client that calls rarely** after a quick burst still gets waits while its window holds the
  burst's turnarounds. With a 100 ms max call wait, the suite's own counters connection, two
  calls a second, cost 1 ms a frame this way. With 5 or 20 ms, it costs 0.05 ms.

* **The 75th percentile rule cut on frame-limiter jitter in game.** A same-session A/B against
  `main` found a synchronous client at a 0 ms gap getting 17k calls a second in one run, with
  the budget averaging 5.7 ms at 60 fps. A log of every frame showed 37 cuts in 6415 frames:
  16% of KSP's frames run over 17 ms with no help from kRPC, so the 75th percentile sat at the
  threshold, and the cuts also blocked growth. The rule now averages the fastest 12 of the 16
  frames, and waits for a full window: 1 cut in 6455 frames, during scene setup, and the budget
  held at 10 ms through the suite. The heavy game holds 57 to 58 fps where it held 58 to 59,
  for 5 to 25% more calls.
* **Against main, the remaining gap at a 0 ms gap is budget, not cost per call.** `main`'s
  adaptive rate control raised its limit to 10.8 ms an update, about 9.1 ms a frame, for 22759
  calls a second. The branch caps kRPC at 10 ms a frame, about 7.7 ms on average as one frame in
  six has no fixed step, for 19.8k. Calls per millisecond of kRPC's time are the same, 41.5
  and 42.8. A request waits about 3 us between its bytes arriving and the game thread taking it.

### Phase 4

The connection parses up to 16 requests ahead into an inbox, and holds a message of another kind,
or a malformed one, until the requests before it have run. Past the inbox it reads at most 64 KB
ahead, and the socket reader stops at 1 MB unread, so TCP holds a client that sends faster than
the server runs its calls. Before, the server read every byte a client sent, with no bound.

A request sent ahead of the previous response is no longer counted as a turnaround. In game,
pipelining at depth 16 went from 13592 to 22004 calls a second, with kRPC back at 8.3 ms a frame.
Depths 1 and 4 got 20548 and 21973. Every other point, in game and in TestServer, is unchanged.

### Phase 5

`//tools/benchmarks:testserver -- --steps`, and `test_steps.py` in game, time each step of a call
on its own. In game, per call:

| Case | Parse | Decode | Call | Encode | Serialize |
| --- | --- | --- | --- | --- | --- |
| `part.mass` | 0.61 us | 0.41 us | 1.82 us | 0.34 us | 0.10 us |
| `part.name` | 0.59 us | 0.43 us | 0.43 us | 0.36 us | 0.10 us |
| Three scalars | 0.81 us | 0.66 us | 0.74 us | 0.33 us | 0.10 us |
| List of 100 ints, in and out | 0.73 us | 20.8 us | 0.42 us | 12.8 us | 0.12 us |
| `vessel.parts.all` | 0.61 us | 0.43 us | 2.71 us | 9.6 us | 0.12 us |

Mono is 2 to 3 times slower than .NET 10. In TestServer the send dominates: about 5 us a
response, 4.4 us of it the write call.

The placements that were built:

* **Parse and decode on the reader.** On a socket or a serial port, the reader frames and parses the session's requests as
  their bytes arrive, looks up the procedures and decodes each argument that holds only values,
  under a lock it shares with the game thread. An argument holding an object is decoded as its
  request is taken to run. A call that fails to decode on the reader is decoded again on the game
  thread, so its error is unchanged. The game thread takes requests from a concurrent queue with
  no lock: holding the lock there cost 0.6 us a call in waits while the reader parsed.
* **Encoding stays on the game thread.** A synchronous client needs the game thread's direct
  send, so its result is encoded there. A single value encodes in about 0.35 us in game, less
  than handing the response to the writer costs.
* **One write per WebSockets message.** The header and payload went out in two writes. The game
  thread's time per response fell from 11.6 to 5.6 us in TestServer.

Results, against the previous build in the same session: in game, pipelining at depths 4 and 16
went from 22613 and 24230 calls a second to 24867 and 26672. A synchronous client is unchanged,
at 20.4k, as its round trip is the limit. In TestServer the game thread's time polling for a call
fell from 1.2-1.4 us to 0.4-0.65 us.

* **Serial ports read as bytes arrive.** The read thread checked the port every 10 ms, so a
  synchronous client's turnaround passed the max call wait and it got one call per update. It
  now waits in the read: with a timeout on Mono and Windows, where a timed-out read takes
  nothing, and with none on .NET's Unix stream, where a timeout cancels a queued read. Over socat
  in game on Linux, a synchronous client went from 51 to 11.8k calls a second, and one 4 requests
  ahead from 203 to 20.9k. In TestServer, whose .NET serial stream adds latency of its own, they
  went to 490 and 1100.
* **Responses coalesced.** While a client has more requests queued, its response is held back
  and goes out with the ones after it in one send: once the queue is empty, once 64 KB is held,
  and at the end of each update. In TestServer, depth 16 went from 63k to 77k calls a second,
  and depth 4 from 46k to 54k. A synchronous client is unchanged.

## Testing

* **Core unit tests.** `ScriptedClient` counts polls to stand in for time, and polls go away.
  The scheduler, wait policy and budget controller take an injected clock and inbox, so tests
  script arrival times and frame periods directly. Affected: `CoreTest`, `TickHoldTest`,
  `UpdateEventsTest`, `StreamUpdateTest` and `PinnedUpdateTime`.
* **Transport tests.** The reader and writer threads over each transport:
  * A disconnect while blocked in a read.
  * Server stop with threads running.
  * A malformed message behind valid requests.
  * The inbox and outbox bounds.
  * The WebSockets upgrade on the reader.
  * A connection approval raised on the game thread.
* **Decoding and encoding, phase 5.** Each type kind decodes and encodes on the thread its
  placement names. A decoding error is answered in order. A request that removes an object, then a
  queued request that passes it, fails the second call as today.
* **Pipelining.** Tests in `core/test/Server` send several requests back to back on one
  connection with no client library, and check FIFO execution, responses matched by id, one
  update for one `Request`, a yielding call holding up the rest, and queued requests dropped on
  disconnect.
* **Conformance.** No new requirement for 0.8 clients. `test_concurrency.py` runs unchanged,
  as concurrent calls from threads of one client now take the read-ahead path.
* **In game.** The tick hold, control loop and stream tests, plus the in-game benchmark.

## Docs

The server performance guide (`doc/src/user-guide/server-performance.rst`) is rewritten:

| Section | Holds |
| --- | --- |
| How Calls Are Scheduled | Calls run on the game thread in each physics tick. The budget is time per frame. The server waits for a client whose next call it expects. A diagram |
| Choosing a Preset | The three presets, by what the user is doing, and the throughput formula |
| Settings | The four settings and the tick hold timeout, a short paragraph each |
| Reading the Statistics | The `GetStatus` statistics and the info window, and what a low call rate means |
| Getting More Calls per Tick | Fewer round trips: server side functions, streams. Batching once clients have it |
| Holding a Tick | Kept as it is |

Other pages:

| Page | Change |
| --- | --- |
| `user-guide/control-loops.rst` | "The Receive Timeout" becomes the wait policy, a loop slower than `MaxCallWait` between calls, and when to hold the tick |
| `user-guide/streams-and-events.rst` | Stream time counts toward the frame budget |
| `getting-started.rst` | The advanced settings screenshot, with the preset |
| `krpc-development/benchmarks.rst` | The update loop suite, and the paced runs |
| `communication-protocols/` | Requests may be sent ahead of responses, and run in order |

## Phases

Each phase is one PR on milestone `ksp-v0.8.0`, measured against `main` with the update loop
suite.

| Phase | Work | Behavior change |
| --- | --- | --- |
| 0, instruments | TestServer game-loop model, the update loop suite, a baseline of today's loop, and the in-game case. Measures: block versus spin wake latency, and adaptive rate control at a 50 Hz fixed step. The I/O cost per call shows in phase 1's A/B instead. Built, with the [baseline](#baseline) on Linux, in game and the Windows waits | None |
| 1, transport threads | Readers, writers, inboxes, outboxes and the wake event. The loop keeps today's policy, as a blocking wait with `RecvTimeout` as its deadline. Built, as [above](#transport-threads) | A client that stops reading no longer stalls the game. CPU unchanged at the default `RecvTimeout` |
| 1b, cleanup | A review of the server code before the behavior changes, as a run of commits: a fix for the KSP plugin's shutdown handlers, dead code removed, `IStream` split into `IByteStream` and `IMessageStream` with clients and servers generic in the stream type, one `SocketServer` and `SocketClient` for TCP/IP and local sockets, connection approval only at the message level (`IMessageServer`), the length-prefixed framing moved from `ProtocolBuffers` to `Delimited`, the HTTP handshake types moved into `WebSockets`, the non-generic `IServer` dropped, clients polled from a list, and duplication removed from the KSP plugin | Clients are polled in the order they connected, not newest first |
| 2, wait policy | Arrival and send stamps, per-client turnarounds, waiting by the cost per call gained. `MaxCallWait` replaces `BlockingRecv` and `RecvTimeout`. Built, with the [results](#phase-2) | The cliff becomes a slope, with no idle cost |
| 3, budget controller | Per-frame budget, the new adaptive controller, `TargetFrameRate`, `MaxTimePerFrame`, presets, statistics, the server window, the docs rewrite. Built, with the [results](#phase-3) | Settings change, breaking |
| 4, read-ahead | Inbox depth past one request, FIFO across queued requests, the pipelining tests. Built, with the [results](#phase-4) | Concurrent calls from one client run back to back. A client that floods is held by TCP, not buffered |
| 5, placement | The value flag on `TypeSpec`. Decoding and encoding moved to the reader and writer where the [placement](#decoding-and-encoding) measurements show a gain, with their tests. Built: parsing and value decoding on the reader, coalesced responses, and one write per WebSockets message, with the [results](#phase-5) | Lower game-thread time per call |

Phases 1 to 3 are the basic new loop, with decoding and encoding on the game thread. Phases 2
and 3 can swap. Phase 4 needs only phase 1. Phase 5 follows phases 1 to 3, and may find nothing
worth moving. The changelog fragment of each phase is
written against 0.7, so phases 2 and 3 share one entry for the settings, rewritten by the later
phase.

The KSA server follows when it moves to a 0.8 core. Its `settings.toml`, server window and info
window still carry the 0.7 settings, including "One RPC per update".

## Alternatives

| Alternative | Why not |
| --- | --- |
| Execute calls off the game thread | Game state is not thread safe, and calls must land at known points in the tick |
| `Socket.Select` on the game thread in place of reader threads | A cheap blocking wait, but it gives no arrival time for a request that comes in while the server is not looking, so the wait policy has nothing to measure. SerialIO and the WebSockets layering do not fit it either |
| Encode every result on the writer | Races with the game on a collection changed in place, and needs `ObjectStore` off the game thread |
| A procedure attribute promising a fresh collection, so its result encodes on the writer | Complicates the service API. A wrong flag races with the game, and the corrupt result is hard to trace back to the flag |
| The connection state machine on the reader | Approval and the connection events have to cross to the game thread anyway, and clients rarely connect, so it saves nothing |
| Decode object handles on the reader, with a lock on `ObjectStore` | Resolves a handle before an earlier queued call can remove the object, so the handle succeeds where today it fails |
| Async socket callbacks on the thread pool | Same result as reader threads, with less control over Mono's pool inside Unity. A handful of connections does not need it |
| Poll to the update budget | A negative result in [recv-timeout-cliff.md](recv-timeout-cliff.md): the whole frame, every frame, for no gain on a once-per-tick client |
| Raise the default `RecvTimeout` | Moves the cliff and charges its width to every idle update. Superseded by the wait policy |
| A per-client patience procedure | The client guesses what the server can now measure. Kept as a possible override |
| Execute calls in `Update` or at the end of the frame as well | More turns a frame for a synchronous client, but a write there lands in the next tick, and `ModuleRCS` latches input in `Update`. A choice of phase in a tick, so it belongs to [tick-control.md](tick-control.md) |
| A share of the frame in place of a target frame rate | A slow game would hand kRPC more time, the opposite of what a player wants |

## Open Questions

None. Read-ahead has a fixed depth for 0.8, with no negotiation: the server already read ahead
with no bound, so a bound of 16 requests changes nothing for a client.
