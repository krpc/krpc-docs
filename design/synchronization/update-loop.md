# The server update loop

**Status:** proposal, not started. Planned for 0.8, apart from pipelining in the clients, which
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

Per client, the scheduler keeps the last few turnarounds, for example 16:

* **Wait for a client** while the 75th percentile of its turnarounds fits in both the remaining
  budget and `MaxCallWait`. The wait lasts that long plus a margin.
* **A client that calls once a tick** has every turnaround near a tick. The percentile then
  exceeds `MaxCallWait`, and the server does not wait for it. This is the case where waiting
  buys nothing, per the bottom row of the cliff doc's table.
* **A client in bursts**, such as four calls a tick, has three short turnarounds and one long
  one. The percentile is the short turnaround, so the server waits within the burst and not
  between bursts.
* **A connected, idle client** has no recent turnarounds, and costs nothing.
* **With several clients**, the server waits until the earliest expected arrival among the
  clients worth waiting for, and wakes at once for any arrival.
* **A new client** starts as if its turnarounds were 1 ms, today's default.

So the cliff becomes a slope that ends at `MaxCallWait`, with no idle cost. The percentile, the
window and the margin are starting points, and phase 2 sets them by measurement. The policy may
also take a turnaround's payoff into account, if measurement shows the percentile rule waits too
eagerly.

A client cannot set its own patience. The per-client patience procedure, proposed as option 3
of the cliff doc, would be a client-side guess at what the server now measures. If measurement
shows the estimate missing a real program shape, a per-client override is a later addition with
no protocol change.

### Budget Controller

The budget is time per **frame**, not per update. A frame runs zero, one or several fixed
steps, and the player sees frames. kRPC's game-thread time in a frame is everything it does in
the frame's updates: calls, waits and streams.

* **Measurement.** The server marks frame boundaries from `Addon.Update` in KSP. In KSA the
  server updates once a frame already. It measures the frame period, and its own time in the
  frame.
* **Spending.** Each update may use what is left of the frame's budget. Every update gets at
  least a floor of 1 ms, so calls progress on every tick, even in a slow game.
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
* **Noise.** A garbage collection spike in one frame should not shrink the budget, so a shrink
  needs the overshoot in two frames running. Phase 3 sets the step and the smoothing by
  measurement.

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
| `MaxCallWait` | `BlockingRecv`, `RecvTimeout` | 5 ms | The longest turnaround the server waits for. 0 never waits |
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
| Game first | Playing while a script watches: dashboards, telemetry, recording | Off | - | 1 ms | 0 |
| Balanced (default) | Most scripts | On | 60 fps | 10 ms | 5 ms |
| Calls first | Throughput over frame rate: data collection, training, batch jobs | Off | - | 100 ms | 100 ms |

**Calls first** is for the user who wants the most calls a second from a synchronous client.
While the client calls, it gets up to 100 ms of every frame, so the game runs at about 10 fps or
less. An idle client costs nothing.

KSP slows game time when a frame passes `PHYSICS_FRAME_DT_LIMIT` (0.04 s by default), so with
100 ms frames game time runs at under half speed. A user who wants more raises
`MaxTimePerFrame` toward 1 s.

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

The defaults keep today's loop, so the existing client numbers stay comparable.

**Update loop suite**, `//tools/benchmarks:update-loop`. It runs against the modeled game loop,
and sweeps the client's work between calls over 0, 0.5, 1, 2, 5, 10, 20 and 40 ms. Each point
reports calls a second, frame rate, kRPC's time per frame split as in
[Statistics](#statistics), and the server's CPU. The client shapes:

| Shape | What it checks |
| --- | --- |
| Synchronous loop | The cliff, and the slope that replaces it |
| Burst of k calls per tick, then idle | The wait policy waits within a burst, not between bursts |
| One call per tick | Waiting buys nothing, so costs nothing |
| Connected and idle | Zero cost while idle |
| Two clients, one fast, one slow | Fairness, and waiting for several clients |
| Pipelined, k requests ahead | The read-ahead path, with a raw protocol client |
| A client that stops reading streams | The writer's bound, and no stall of the game |

The suite runs each shape under the three presets, under a light game (2 ms of frame work) and
under a heavy one (14 ms of tick work).

**In game.** The in-game suite gets the synchronous loop shape against a real procedure, with
the frame rate read from `ServerStatistics`. TestServer's model is checked against it once.

**Client suites.** Paced runs of the client benchmarks stop showing the cliff, as the wait
policy waits for a client whose turnaround is known. The unpaced mode stays, as it measures the
client alone. `doc/src/krpc-development/benchmarks.rst` changes to match.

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
| 0, instruments | TestServer game-loop model, the update loop suite, a baseline of today's loop, and the in-game case. Measures: game-thread time per call spent on I/O, block versus spin wake latency on Linux and Windows, and adaptive rate control at a 50 Hz fixed step | None |
| 1, transport threads | Readers, writers, inboxes, outboxes and the wake event. The loop keeps today's policy, as a blocking wait with `RecvTimeout` as its deadline | Lower CPU. A client that stops reading no longer stalls the game |
| 2, wait policy | Arrival and send stamps, per-client turnarounds, waiting by the percentile rule. `MaxCallWait` replaces `BlockingRecv` and `RecvTimeout` | The cliff becomes a slope |
| 3, budget controller | Per-frame budget, the new adaptive controller, `TargetFrameRate`, `MaxTimePerFrame`, presets, statistics, the server window, the docs rewrite | Settings change, breaking |
| 4, read-ahead | Inbox depth past one request, FIFO across queued requests, the pipelining tests | Concurrent calls from one client run back to back |
| 5, placement | The value flag on `TypeSpec`. Decoding and encoding moved to the reader and writer where the [placement](#decoding-and-encoding) measurements show a gain, with their tests | Lower game-thread time per call, if any placement pays |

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

1. **Read-ahead without negotiation.** This doc proposes a fixed depth for 0.8, with phase 2 of
   request ids reduced to client APIs. The alternative keeps a depth of one until phase 2
   negotiates it.
2. **The presets' values,** and whether "Calls first" keeps adaptive rate control on with a low
   target in place of a fixed budget. A fixed budget is easier to explain. A target adapts to the
   machine.
3. **The floor of 1 ms per update,** and whether it should be a share of the frame.
4. **The percentile rule** against a rule that weighs a wait's cost against its payoff. Phase 2
   decides from the suite's burst and two-client shapes.
