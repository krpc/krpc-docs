# Reverse streams (issue #903)

**Status:** proposal, design agreed (2026-07-03), not started. Planned for 1.0. Revised
2026-10-21 for the 0.8 single connection, request ids and protocol version, 2026-11-13 for the
code as it now stands, and 2026-11-23 for [scheduling](README.md): the push message, the point in
the tick and `RemoveStream`.

Register a call once, then push latest-wins argument updates that the server applies **once per
tick**, or twice when its point is held. Errors invalidate the reverse stream and arrive as a `StreamUpdate` using the
#877 error convention. Use is gated by `AddReverseStream` itself: on an older server it is not
found, so no push is sent (D10 in the [scheduling index](README.md#decisions)). Schema additions are plain proto3 fields and messages
(Unity protobuf 3.10.1, protobuf-lua).

## Context

* **Execution is FIFO per client**, round-robin across clients. Phase 2 of
  [request ids](../../protocol/request-ids.md) replaces the server's one-in-flight guard with a
  per-client FIFO queue.
* **One connection carries both directions.** From 0.8 each client has a single connection
  ([single-connection.md](../../protocol/single-connection.md)), framed as `Message` in both directions on every
  transport, SerialIO included. Pushes travel client to server on it, and invalidation errors come
  back on it as a `StreamUpdate`.
* **Prior art.** Latest-wins-per-tick evaluation is the forward stream loop
  (`Core.UpdateStreams`). Server-side call storage is `Expression.Call`.
* **A stream in either direction means latest wins.** One side sends data as fast as it likes, and
  the other acts on the latest value. A forward stream evaluates once per tick and sends when the
  value changes. A reverse stream runs its call once per tick with the latest push. The semantics
  differ, and both are streams.
* **Why not [fire-and-forget](fire-and-forget.md) alone.** A burst of fire-and-forget writes each
  executes, in the request queue. A reverse stream coalesces them, runs at a standing point in the
  tick, skips the request queue, and reports an error. A client loop can then run faster than the
  game and push, with no synchronization calls, and the server runs the call once per tick with the
  latest values. Fire-and-forget gives the same effect when the client coalesces itself, with
  `WaitForPhase` to send once per tick (D18 in the [scheduling index](README.md#decisions)).

## Design

**Schema.** Pushes travel client to server as a `Message` case of their own:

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
  uint64 id = 1;
  repeated Argument arguments = 2;   // full replacement argument list
}
```

A push is not a request. It has no request id and no response, and takes no place in the
client's request queue. On `Request` it would share a message with calls and need
`no_response`. A 0.8 server skips a `Message` case it does not know, so a push to it would be lost
without an error. A client pushes only to an id `AddReverseStream` returned, which a 0.8 server
never does.

**New KRPC-service RPCs** (`core/src/Service/KRPC/KRPC.cs`):

- `AddReverseStream(ProcedureCall call) → Stream` — validates the procedure and the arguments
  it gives, which may be partial, registers without running the call, returns an id **allocated from the same `nextStreamId` counter
  as forward streams** (shared id space, so the `StreamUpdate` error channel is
  unambiguous). No dedup or refcounting: each add is a fresh id (unlike forward
  streams there is no bandwidth reason to share, and #902-style sharing surprises are
  avoided by construction).
- No remove procedure of its own. `RemoveStream (id)` removes either kind, as the id space is
  shared, and is idempotent.
- Its [points](tick-points.md) come from the optional `StreamSettings` it is added with, and
  `SetStreamPhase (id, phases)` changes them, one or several,
  as for a forward stream. A push applies at the next of them. Default `BeforeInput`.

**Server registry + executor** (`core/src/Core.cs`):

- Per RPC client: `Dictionary<ulong, ReverseStream>` where `ReverseStream` holds the
  procedure signature, the latest decoded argument list, and a dirty flag.
- The game thread applies a push when it drains the connection's inbox: argument decode,
  latest-wins replacement, dirty mark. An unknown id is ignored, as it races with removal.
- At the start of its point in each tick, before the point's continuations and requests
  ([order](README.md#order-within-a-point)): execute every dirty reverse stream once with its
  latest arguments, clear dirty, counted against the same time budget. **Latest-wins**:
  superseded pushes cost only parsing, never execution. This makes a high-rate control loop
  backpressure-proof, the property fire-and-forget alone lacks.
- When a hold on its point ends, a reverse stream pushed since the start of the point applies
  again, after the holder's calls and before the point's streams (D15 in the
  [scheduling index](README.md#decisions)). A lockstep loop's pushes therefore land in their tick.
- **Errors invalidate**: an exception from the stored call (via
  `Services.HandleException`), or a `YieldException` (reverse-stream calls must not
  yield — control setters never do), removes the reverse stream and sends a
  `StreamResult { id, result.error }` in a **`StreamUpdate` exactly once** —
  reusing the [#877 invalidation convention](../../protocol/stream-invalidation.md) verbatim; client
  stream managers route errors for reverse ids to the reverse-stream wrapper. A client
  that never registers a reverse stream never receives one of these errors.
- Client disconnect tears down its reverse streams, beside the forward-stream cleanup.
- A push applies whatever requests the client has in flight, a yielding one included. A
  target written by both a call and a push has no defined order between the two.

**Client APIs** (Python first, others mirror):

```python
rs = conn.add_reverse_stream(vessel.control, "pitch")   # property-setter form
rs.push(0.5)                                            # non-blocking, latest-wins
rs.remove()
```

plus a generic form for arbitrary procedures,
`conn.add_reverse_stream_call(func, *initial_args)` with `rs.push(*args)` replacing the
full argument list (instance handle included — a few bytes). Static clients: a
`ReverseStream<T>` built from a getter expression (deriving `X_set_Y` from `X_get_Y`,
as in the batch `Set` helper) with `.Set(value)`, plus a raw-`ProcedureCall` escape
hatch. Wrappers hold the id, mark themselves invalid on an error routed from the
stream manager, and re-raise the stored error on subsequent `push` — mirroring #877
wrapper semantics.

**GetStatus**: add a `reverse_streams` count beside the existing stream stats
(optional, cheap, aids debugging).

## Documentation

`doc/src/communication-protocols/messages.rst`: `ReverseStreamUpdate` and the new RPCs,
latest-wins and once-per-tick execution, the error and invalidation convention (cross-referencing
the #877 section). Client docs: the reverse-stream API, added to the
"fast control loops" section.

## Tests

- **Reverse streams**: register + push + read-back next tick; latest-wins (burst of
  pushes → final value only; TestService gains a counter that increments per *applied*
  set, proving superseded pushes never execute); invalidation via a TestService
  throwing setter → error arrives in one `StreamUpdate`, wrapper re-raises,
  removal idempotent; remove-then-push ignored; disconnect cleanup; per-tick
  application cadence (headless-KSP giant-timestep caveat: assert on counts, not
  wall-clock timing).
- **Reverse streams of a function**: a function with two parameters, pushed faster than the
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
- **#843 nullable**: pushes carry `Argument` messages and inherit `is_null` semantics
  for nullable parameters unchanged.
- **Holds**: a held point runs its poll loop many times, so the two applications per tick have to
  be enforced, not assumed. See [tick-control.md](tick-control.md).

## Open questions

1. Whether `AddReverseStream` should accept an initial `rate` (Hz cap on application,
   like forward-stream rates). Deferred: once per tick is the natural cap, and control
   loops want every tick.
2. A function form, whose parameters the pushes set. Settled 2026-11-23 (D16 in the
   [scheduling index](README.md#decisions)): `AddReverseFunctionStream`, in 1.0, defined in the
   [API reference](../README.md#addreversefunctionstream).

Settled 2026-11-23 by [scheduling](README.md): pushes travel as their own `Message` case, outside
the request queue, and apply at the start of the point `SetStreamPhase` gives.
