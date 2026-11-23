# Tick control

**Status:** proposal (2026-11-23), design open. Which tick a program's work runs in, part of
[scheduling](README.md). Replaces [the tick hold](../tick-hold.md) under
[#251](https://github.com/krpc/krpc/issues/251). Planned for 1.0.

## Problem

| Question | Today |
| --- | --- |
| Which tick do my calls run in? | `HoldTick` and `NextTick`, the 0.7 stopgap |
| Where in the tick? | `BeforeInput` only. See [tick-points.md](tick-points.md) |
| One call or batch per tick? | No. #251 asks for it, so that each read of a loop comes from a new tick ([#249](https://github.com/krpc/krpc/issues/249#issuecomment-209547453)) |
| Which tick is a value from? | Not reported |


## `WaitForPhase`

```
ulong KRPC.WaitForPhase (TickPhase phase, bool hold)
```

Waits for the next time the game reaches `phase`, and returns the number of that tick. With `hold`
set, the game then stays at that point until the client's next `WaitForPhase` or `ReleaseTick`.

* **One point.** `phase` names exactly one point, though `TickPhase` is a flags enumeration.
* **Next means after the caller's place.** From `BeforeInput`, `WaitForPhase (AfterInput)` returns in the same
  tick, and `WaitForPhase (BeforeInput)` in the next one.
* **It yields.** The request's continuation parks for the point, as a yielding call does today. The
  calls after it in the same request run at that point. A client's later requests wait behind it,
  as FIFO order already requires.
* **Called while holding, it moves the hold.** The current hold ends, and the hold at the next
  point is taken by the same yield. `WaitForPhase (BeforeInput, true)` in a loop is today's `NextTick`.
* **`BeforeRender` is the frame point.** It comes once a frame, after the frame's ticks, and also
  while paused, when the tick number it returns stays the same. It is held as a tick point is, at
  most once a frame. While paused it is the one point that can be held.
* **Each point of a tick is held at most once.** A tick can therefore be held twice, once at each
  point, each hold with its own `TickHoldTimeout`. A hold taken at a point that has already been
  held and released in this tick waits for the next tick, as `HoldTick` does today.
* **A point another client holds is not refused.** The call waits for the next occurrence nobody
  holds, where `HoldTick` throws. A program that needs every tick checks the tick numbers.
* **Every other rule of the tick hold carries over:** one holder at a time, the end of the hold on
  a call that needs another tick, the end on disconnect, and no hold from a stream or an event.
* **A yield that returns a value** is new to the core. `NextTick` is void because
  `CheckReturnValue` rejects the null a `YieldException<Action>` resumes with, so the continuation
  has to carry the result.

### A Lockstep Loop

```python
def read_inputs():
    return (flight.pitch, flight.heading)

try:
    while True:
        conn.krpc.wait_for_phase(TickPhase.after_input, hold=True)
        pitch, heading = conn.run(read_inputs)   # one call, run on the server
        vessel.control.pitch = control_law(pitch, heading)
finally:
    conn.krpc.release_tick()
```

Each iteration takes the next tick, at `AfterInput`, and reads every input in one call. A stream
read inside the hold holds the value from its last evaluation, as streams run after the calls of
their point (D6). Clients can wrap the loop, as in `for tick in conn.ticks(...)`.

### One Batch per Tick

A batch headed by `WaitForPhase` runs in the next tick, and the game does not wait for the client:

```python
batch = conn.batch()
batch.submit(conn.krpc.wait_for_phase, TickPhase.before_input, False)
alt = batch.submit(getattr, flight, "mean_altitude")
batch.send()
```

A loop of such batches reads each value from a new tick, and skips the ticks it is too slow for.
The tick number tells it which ones. This answers #251 without a connection mode. Batches are
client API work, after the split ([non-blocking-calls.md](non-blocking-calls.md)). Until then a
client can send the batch as a raw multi-call request.

## Streams in a Held Tick

A hold changes no stream. Streams run at the end of their point, after the calls, the holder's
included. Inside a hold a stream holds the value from its last evaluation, and the update after the
hold shows the holder's writes. A loop that needs this tick's inputs reads them with calls, best as
one server side function (D6 and D21 in the [scheduling index](README.md#decisions)).

## Tick Numbers

* **The server counts ticks:** each KSP fixed step, each KSA solver step, from the start of the
  game, while the server is stopped too. The first tick is 1, and 0 means no tick is known. The
  number never goes back.
* **A paused game runs no ticks.** The server updates a paused game with `PauseServerWithGame`
  off, and those updates keep the tick number. `WaitForPhase` waits for the game to unpause, so a
  client waiting in it cannot unpause the game from the same connection.
* `KRPC.CurrentTick` reads it. `WaitForPhase` returns it.
* `StreamUpdate.tick` carries the tick the update's values are from. A client keeps it beside each
  stream's value.

## Removals

1.0 may break 0.8 programs at the service level (D19 in the [scheduling index](README.md#decisions)),
so the stopgap goes with no deprecation:

| Procedure | Replacement | Difference |
| --- | --- | --- |
| `HoldTick` | `WaitForPhase (BeforeInput, true)` | Takes the next `BeforeInput`, and never the tick in progress |
| `NextTick` | `WaitForPhase (BeforeInput, true)` | None |
| `ReleaseTick` | Stays | Ends a hold from any point |

Their docs, examples and tests move to `WaitForPhase`.

## Alternatives

| Alternative | Why not |
| --- | --- |
| A `phase` field on `Request` | A field that changes how a request runs is negotiated. `WaitForPhase` at the head of a batch does the same, and works from 0.8 clients |
| A point per connection | A hidden mode, which #903 rejected as hard to debug |
| A server-sent message per tick, as in a lockstep simulator | The `WaitForPhase` response and the stream update before it carry the same thing |
| `TimingManager` stages | Stock KSP runs nothing through them. See [tick-points.md](tick-points.md) |
| Keep `HoldTick` and add a point argument | A changed signature breaks 0.8 clients. A new procedure name is needed anyway |

## Open Questions

In [the scheduling index](README.md#open-questions).

## Tests

* **Core.** `core/test/TickHoldTest.cs` moves to `WaitForPhase`, with the scripted client. New: a hold
  moved from `BeforeInput` to `AfterInput` in one tick, a batch headed by `WaitForPhase`, tick numbers
  in order.
* **In game.** `test_tick_hold.py` moves to `WaitForPhase`. New: a write at `AfterInput` acts in the tick
  it is made in, and a read at `AfterInput` sees the input of the same tick.
