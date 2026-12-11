# Reverse streams (issue #903)

**Status:** design settled (2026-11-23), not started. First agreed 2026-07-03. Planned for 1.0. Revised
2026-10-21 for the 0.8 single connection, request ids and protocol version, 2026-11-13 for the
code as it now stands, and 2026-11-23 for [scheduling](README.md): the update message, the phase in
the tick and `RemoveStream`.

Register a call once, then send latest-wins argument updates that the server applies **once per
tick**, or twice when its phase is held. Errors invalidate the reverse stream and arrive as a `StreamUpdate` using the
#877 error convention. Use is gated by `AddReverseStream` itself: on an older server it is not
found, so no update is sent (D10 in the [scheduling index](README.md#decisions)). Schema additions are plain proto3 fields and messages
(Unity protobuf 3.10.1, protobuf-lua).

## Context

* **Execution is FIFO per client**, round-robin across clients. Phase 2 of
  [request ids](../../protocol/request-ids.md) replaces the server's one-in-flight guard with a
  per-client FIFO queue.
* **One connection carries both directions.** From 0.8 each client has a single connection
  ([single-connection.md](../../protocol/single-connection.md)), framed as `Message` in both directions on every
  transport, SerialIO included. Updates travel client to server on it, and invalidation errors come
  back on it as a `StreamUpdate`.
* **Prior art.** Latest-wins-per-tick evaluation is the forward stream loop
  (`Core.UpdateStreams`). Server-side call storage is `Expression.Call`.
* **A stream in either direction means latest wins.** One side sends data as fast as it likes, and
  the other acts on the latest value. A forward stream evaluates once per tick and sends when the
  value changes. A reverse stream runs its call once per tick with the latest update. The semantics
  differ, and both are streams.
* **Why not [fire-and-forget](fire-and-forget.md) alone.** A burst of fire-and-forget writes each
  executes, in the request queue. A reverse stream coalesces them, runs at a standing phase in the
  tick, skips the request queue, and reports an error. A client loop can then run faster than the
  game and update, with no synchronization calls, and the server runs the call once per tick with the
  latest values. Fire-and-forget gives the same effect when the client coalesces itself, with
  `WaitForPhase` to send once per tick (D18 in the [scheduling index](README.md#decisions)).

## Design

**Schema.** Updates travel client to server as a `Message` case of their own:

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
  uint64 id = 1;
  repeated Argument arguments = 2;   // full replacement argument list
}
```

An update is not a request. It has no request id and no response, and takes no place in the
client's request queue. On `Request` it would share a message with calls and need
`no_response`. A 0.8 server skips a `Message` case it does not know, so an update to it would be lost
without an error. A client sends updates only for an id `AddReverseStream` returned, which a 0.8 server
never does.

**New KRPC-service RPCs** (`core/src/Service/KRPC/KRPC.cs`):

- `AddReverseStream(Call call) → ulong` — validates the procedure and the arguments
  it gives, which may be partial, registers without running the call, returns an id **allocated from the same `nextStreamId` counter
  as forward streams** (shared id space, so the `StreamUpdate` error channel is
  unambiguous). No dedup or refcounting: each add is a fresh id (unlike forward
  streams there is no bandwidth reason to share, and #902-style sharing surprises are
  avoided by construction).
- No remove procedure of its own. `RemoveStream (id)` removes either kind, as the id space is
  shared, and is idempotent.
- Its [phases](tick-phases.md) come from the optional `phases` it is added with, and
  `SetStreamPhase (id, phases)` changes them, one or several,
  as for a forward stream. An update applies at the next of them. Default `BeforeInput`.

**Server registry + executor** (`core/src/Core.Streams.cs`):

- Per RPC client, in its `ClientState`: `Dictionary<ulong, ReverseStream>` where `ReverseStream` holds the
  procedure signature, the latest decoded argument list, and a dirty flag.
- The game thread applies an update when it drains the connection's inbox: argument decode,
  latest-wins replacement, dirty mark. An unknown id is ignored, as it races with removal.
- At the start of its phase in each tick, before the phase's continuations and requests
  ([order](README.md#order-within-a-phase)): execute every dirty reverse stream once with its
  latest arguments, clear dirty, counted against the same time budget. **Latest-wins**:
  superseded updates cost only parsing, never execution. This makes a high-rate control loop
  backpressure-proof, the property fire-and-forget alone lacks.
- When a hold on its phase ends, a reverse stream updated since the start of the phase applies
  again, after the holder's calls and before the phase's streams (D15 in the
  [scheduling index](README.md#decisions)). A lockstep loop's updates therefore land in their tick.
- **Operations are refused** when the reverse stream is added (D36). Control setters are never
  operations.
- **`KRPCNotStreamable` procedures are refused** too. One attribute covers both directions: a
  forward stream repeats a call, and a reverse stream drops superseded calls, so both are safe
  for the same procedures ([public-not-streamable.md](../../../issues/public-not-streamable.md)).
- **Errors invalidate**: an exception from the stored call (via
  `Services.HandleException`) removes the reverse stream and sends a
  `StreamResult { id, result.error }` in a **`StreamUpdate` exactly once** —
  reusing the [#877 invalidation convention](../../protocol/stream-invalidation.md) verbatim; client
  stream managers route errors for reverse ids to the reverse-stream wrapper. A client
  that never registers a reverse stream never receives one of these errors.
- Client disconnect tears down its reverse streams, beside the forward-stream cleanup.
- An update applies whatever requests the client has in flight, a waiting one included. A
  target written by both a call and an update has no defined order between the two.

**Client sending** (D42):

- `update` stores the latest arguments and marks the stream dirty. The client's writer sends every
  dirty stream in one `ReverseStreamUpdate`, so superseded updates never reach the wire.
- While the client holds a tick, it keeps the updates and sends them in one message just before
  its next request, such as the `ReleaseTick` or the next `WaitForPhase`. A hold ends only at a
  request of the holder or at `TickHoldTimeout`, so no kept update could have applied sooner. A
  loop that makes no other calls sends one message per tick, one entry per stream.
- The client holds from a `WaitForPhase` with `hold` true until it releases. After a
  `TickHoldTimeout`, the kept updates go out with the client's next request, a phase late.

**Reverse stream batches** (D43, after the split). A group of updates sent in one message, so
they apply in the same tick:

```python
with conn.reverse_stream_batch():
    pitch.update(0.1)
    yaw.update(0.0)
```

- A client with only the expression API writes several properties in one tick this way, in place
  of a block of setter templates.
- An update inside a call batch is allowed, and is not part of the batch. Updates apply at the
  start of their phase, before the requests of that phase, a batch's included. Where the update
  is written does not change that.
- Batches do not nest. A reverse stream batch or a call batch opened inside another batch of
  either kind raises.

**Client APIs** (Python first, others mirror):

```python
def set_pitch(value):
    vessel.control.pitch = value

rs = conn.add_reverse_stream(set_pitch)
rs.update(0.5)                 # non-blocking, latest wins
rs.remove()
```

Arguments given when adding are fixed, by position or keyword, and each update gives the rest
([Python](clients/python.md#5-reverse-streams)). Static clients: a
`ReverseStream<T>` built from a getter expression (deriving `X_set_Y` from `X_get_Y`,
as in the batch `Set` helper) with `.Update(value)`, plus a raw-`ProcedureCall` escape
hatch. Wrappers hold the id, mark themselves invalid on an error routed from the
stream manager, and re-raise the stored error on subsequent `update` — mirroring #877
wrapper semantics.

**GetStatus**: add a `reverse_streams` count beside the existing stream stats
(optional, cheap, aids debugging).

## Documentation

`doc/src/communication-protocols/messages.rst`: `ReverseStreamUpdate` and the new RPCs,
latest-wins and once-per-tick execution, the error and invalidation convention (cross-referencing
the #877 section). Client docs: the reverse-stream API, added to the
"fast control loops" section.

## Tests

- **Reverse streams**: register + update + read-back next tick; latest-wins (burst of
  updates → final value only; TestService gains a counter that increments per *applied*
  set, proving superseded updates never execute); invalidation via a TestService
  throwing setter → error arrives in one `StreamUpdate`, wrapper re-raises,
  removal idempotent; remove-then-update ignored; disconnect cleanup; per-tick
  application cadence (headless-KSP giant-timestep caveat: assert on counts, not
  wall-clock timing).
- **Reverse streams of a function**: a function with two parameters, updated faster than the
  ticks, runs once per tick with the latest pair; its value is discarded; a throwing function ends
  the reverse stream.
- **Core unit tests** for the registry (apply/dirty/latest-wins) where testable
  without `Core.Instance`.

## Implementation order

1. Server: schema additions, RPCs, registry, executor, error channel.
2. Client APIs, Python first, then the remaining clients.
3. `CHANGELOG.md` entries per component as the final pre-merge commit.

## Interactions

- **#877 invalidation**: the reverse-stream error channel *is* the #877 convention, which
  shipped in #1122.
- **#902 refcounting**: deliberately not applied to reverse streams (each add is a
  fresh id); the shared id counter is unaffected.
- **#843 nullable**: updates carry `Argument` messages and inherit `is_null` semantics
  for nullable parameters unchanged.
- **Holds**: a held phase runs its poll loop many times, so the two applications per tick have to
  be enforced, not assumed. See [tick-control.md](tick-control.md).

## Later

* An optional `rate` on `AddReverseStream`, a cap in Hz on how often updates apply, like the rate
  of a stream. Once per tick is the natural cap, and control loops want every tick.
