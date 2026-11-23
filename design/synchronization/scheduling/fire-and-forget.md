# Fire-and-forget requests (issue #903)

**Status:** proposal, design agreed (2026-07-03), not started. Planned for after the 1.0 split. Revised
2026-10-21 for the 0.8 single connection, and 2026-11-23 for a client that tolerates a response. The second of
the three #903 designs, see the [index](README.md).

## Context

* **Responses are written at one place**, `client.Stream.Write(response)` in
  `Core.ExecuteContinuation`, which is the seam for a no-response flag.
* **The gain is smaller since [non-blocking calls](non-blocking-calls.md).** A submitted call whose
  future is never read already costs the caller nothing. The flag saves the response bytes and the
  reader's work, which matters most on SerialIO.

## Design

**Schema**: `bool no_response = 3` on `Request`, beside `calls = 1` and `id = 2`. Request-level,
not per-call, since mixed batches would need partial responses.

**Server**: thread the flag through `Messages.Request` → `RequestContinuation`;
`ExecuteContinuation` skips `client.Stream.Write (response)` when set.
Errors from no-response requests are logged at info level and otherwise dropped.
Execution is unchanged — same FIFO ordering, same tick budget, same per-client queue
(a burst of pipelined fire-and-forget requests drains within ticks).

**The fence idiom** (document): because execution is FIFO per client, a subsequent
*normal* RPC's response confirms that all prior fire-and-forget requests have executed —
a free flush/barrier. A call marked for out-of-order completion
([request-ids.md](../../protocol/request-ids.md) phase 3) is not covered by the fence.

**Version skew**: an older server ignores the unknown field and sends a response. The client
keeps the request's slot and discards that response. This costs only the response bytes on an
older server, and needs no handshake feature, as 1.0 has no features list (D10 in the
[scheduling index](README.md#decisions)). Old client and new server works unchanged.

**Client APIs**: an option on a batch (`batch.send(no_response=True)`, `b.Send(noResponse: true)`),
and on a single `submit` ([Python](clients/python.md#9-fire-and-forget)).

## Documentation

`doc/src/communication-protocols/messages.rst`: `no_response` semantics, the fence idiom and the
handshake feature. Client docs: the batch send option.

## Tests

- **Fire-and-forget**: no-response setter observed applied via a subsequent read (the
  fence); ordering across a mix of no-response and normal requests; gating against a
  server that grants no features.

## Implementation order

1. Schema, server, handshake feature.
2. The client batch option and the "server too old" error.
3. Docs, then `CHANGELOG.md` entries as the final pre-merge commit.
