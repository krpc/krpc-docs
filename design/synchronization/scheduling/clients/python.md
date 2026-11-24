# Python

**Status:** settled 2026-11-23. Sections and shared rules in the [index](README.md).

Today's API, which this extends: `conn.add_stream(func, *args)` returns a `Stream`, called for its
latest value, with `rate`, `wait`, `condition`, `add_callback(value)` and `remove`.
`conn.add_event(function)` returns an `Event`. `conn.compile` turns a Python function into a
server side function, and `conn.run` runs one.

**Getters and setters.** Every construct that takes a call, `add_stream`, `add_event`, `get_call`,
`submit`, `batch.submit` and `add_reverse_stream`, accepts the same forms
([getter-setter-forms.md](../../../../issues/getter-setter-forms.md)):

| | Preferred, and used in the docs | Also accepted |
| --- | --- | --- |
| Getter | `lambda: flight.mean_altitude` | `getattr, flight, "mean_altitude"` |
| Setter | A `def` of one assignment | `setattr, vessel.control, "pitch"` |

Both columns send the same procedure call.

## 1. Phases and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a `[Flags]` enumeration, which clientgen already
emits as a `RemoteFlags` subclass of `enum.Flag`, so `|` combines phases:

```python
TickPhase = conn.krpc.TickPhase
phases = TickPhase.before_physics | TickPhase.after_physics

tick = conn.krpc.current_tick        # int, None before the first tick
```

`conn.krpc.current_phase` is useful only inside a server side function, where it gives the phase
the evaluation runs at:

```python
@conn.compile
def check(limit: float) -> bool:
    if conn.krpc.current_phase == TickPhase.after_input:
        ...
```

## 2. Streams and Events with Settings

A stream starts at `BeforeInput` with no rate limit, as today:

```python
alt = conn.add_stream(lambda: flight.mean_altitude)
```

To start a stream with other settings, pass them as keywords:

```python
alt = conn.add_stream(lambda: flight.mean_altitude,
                      phases=TickPhase.after_input, rate=10)
landed = conn.add_event(lambda: vessel.situation == Situation.landed,
                        phases=TickPhase.after_input)
```

* `changes_only=False` sends an update every evaluation, not only when the value changes
  (section 3). `add_event` does not take it.
* `phases`, `rate` and `changes_only` are keyword-only, and are taken out before the other keywords go to the
  procedure. A procedure with a parameter of one of these names takes that argument positionally.
* `add_reverse_stream` takes `phases` the same way (section 5).

The phases can change while the stream runs, like `rate`:

```python
alt.phases = TickPhase.before_input | TickPhase.paused
print(alt.phases)
```

The setter calls `SetStreamPhase`. `Event` gains the same property, as it has `rate` through its
stream.

## 3. The Tick and Phase of a Value

Calling a stream returns its value, as today. `stream.sample()` returns the value with the tick and
phase of its update, as one consistent record. By default that is where the value last changed.
With `changes_only=False` it is where the stream last ran:

```python
s = alt.sample()
print(s.value, s.tick, s.phase)
```

* `Sample` is a named tuple `(value, tick, phase)`, so `value, tick, phase = alt.sample()` works.
* `tick` and `phase` are `None` when unknown: from an older server, which sends neither, and
  before the game's first tick. The client maps the wire's 0 to `None`.
* `sample()` blocks for the first value, as calling the stream does, and raises the stream's error.
* There are no `stream.tick` or `stream.phase` properties, so a value's phase is never a typo away
  from the `phases` setter.

A stream at several phases, with `changes_only=False`, reports each phase's value in turn. To
keep the value from one phase, read it in a callback:

```python
alt = conn.add_stream(lambda: flight.mean_altitude, changes_only=False,
                      phases=TickPhase.before_physics | TickPhase.after_physics)
before = {}

def on_sample(s):
    if s.phase == TickPhase.before_physics:
        before[s.tick] = s.value

alt.add_sample_callback(on_sample)
```

`add_callback` keeps passing the value alone. `add_sample_callback` passes the `Sample`. Both run
on the stream thread, for each update.

`remove_sample_callback` removes one. A callback that calls `stream.sample()` itself can get a
later update than the one it was called for, or the error of a stream that ended since. A
separate method, in place of a flag on `add_callback`, keeps each callback's type exact.

**Event callbacks** take no arguments, and get no tick or phase. Calling `event.stream.sample()`
inside one has the problems above. An `add_sample_callback` on `Event` can be added later if a
program needs the tick an event fired in.

## 4. A Lockstep Loop

In 1.0 the loop calls the generated procedures directly:

```python
TickPhase = conn.krpc.TickPhase
pitch = conn.add_stream(lambda: flight.pitch,
                        phases=TickPhase.after_input, changes_only=False)

last = None
try:
    while True:
        tick = conn.krpc.wait_for_phase(TickPhase.after_input, hold=True)
        if last is not None and tick != last + 1:
            print(f"missed {tick - last - 1} ticks")
        last = tick
        value, value_tick, _ = pitch.sample()
        assert value_tick == tick
        vessel.control.pitch = control_law(value)
finally:
    conn.krpc.release_tick()
```

Streams run before the calls of their phase, so `pitch` holds this tick's value when
`wait_for_phase` returns. With `changes_only=False` the stream's tick confirms it, even when the
pitch has not changed.

**Later: a loop helper** wraps the hold, the release and the tick check:

```python
for tick in conn.ticks(TickPhase.after_input, hold=True):
    vessel.control.pitch = control_law(pitch())
```

* `conn.ticks(phase, hold=False)` is a generator yielding each tick number from `wait_for_phase`.
* Without a hold the game does not wait, and the body's calls run at `BeforeInput` of a later
  tick. The loop still starts once per tick, with that tick's streams, which suits recording:

  ```python
  for tick in conn.ticks(TickPhase.after_physics):
      log.append((tick, alt(), speed()))
  ```

* With a hold the body's calls run in the held phase, so its writes land in the tick it read.
* With `hold`, leaving the loop, by `break`, an exception or closing the generator, calls
  `release_tick`.
* A gap in the tick numbers logs a warning through `logging`, with the number of ticks missed.
  `on_missed` takes a callback in its place, called with that number. A strict loop passes one
  that raises, and a loop that does not care passes `lambda n: None`.

## 5. Reverse Streams

**Of a procedure.** The arguments mirror `add_stream` and `submit`: the procedure, then the
arguments fixed at registration. Each update gives the remaining arguments:

```python
def set_pitch(value):
    vessel.control.pitch = value

pitch = conn.add_reverse_stream(set_pitch)
pitch.update(0.5)                    # returns at once, latest wins

group = conn.add_reverse_stream(vessel.control.set_action_group, 5)
group.update(True)
```

* Arguments fixed when adding may be positional or keyword. `update`'s positional arguments fill
  the parameters not fixed, in order, and its keywords name them:

  ```python
  gear = conn.add_reverse_stream(vessel.control.set_action_group, group=5)
  gear.update(True)
  ```

* `update` merges its arguments with the fixed ones and sends the full list. It writes without
  waiting for a reply. It raises `TypeError` for an argument that does not encode, or for a
  parameter given twice or not at all.
* With no arguments fixed, each update gives them all:
  `conn.add_reverse_stream(vessel.control.set_action_group)`, then `update(5, True)`. A bound
  method's instance is always fixed.
* A `def` whose body is one assignment of its parameter is a setter call, recognized on the client
  ([getter-setter-forms.md](../../../../issues/getter-setter-forms.md)). The `setattr` form works
  too, as in every construct.

**Sending.** The client sends every dirty stream in one message, latest arguments only, and
during a hold sends them in one message before its next request (D42).

**Later: a reverse stream batch** sends a group of updates in one message, so they apply in the
same tick (D43):

```python
with conn.reverse_stream_batch():
    pitch.update(0.1)
    yaw.update(0.0)
```

The block sends on a normal exit, and drops its updates on an exception, as a call batch does.

**Of a function.** A compiled function, or a Python function `add_reverse_stream` compiles, with
typed parameters. Each update gives all of them:

```python
@conn.compile
def steer(pitch: float, yaw: float) -> None:
    vessel.control.pitch = pitch
    vessel.control.yaw = yaw

rs = conn.add_reverse_stream(steer, phases=TickPhase.after_input)
rs.update(0.1, -0.2)
```

* A function, as opposed to a procedure, is told apart as `add_stream` does today.
* No fixed arguments for a function: a value fixed at registration is a constant in its body.

**The `ReverseStream` object:**

| Member | Does |
| --- | --- |
| `update(*args)` | Sends the latest arguments. Raises the error that ended the stream |
| `phases` | The phases it applies at, settable, as on a stream |
| `add_end_callback(cb)` | Called with the error once, on the stream thread, as on a stream |
| `remove()` | Calls `RemoveStream`. Also on leaving a `with` block |

## 6. Calls While Paused, and the Auto-pilot at a Phase

All generated, set like any property:

```python
conn.krpc.calls_while_paused = True
vessel.auto_pilot.phase = TickPhase.after_input

pilot = conn.space_center.pilot_input
pilot.pitch = filter(pilot.pitch)       # inside a hold at AfterInput
```

A manual auto-pilot computes when the loop tells it to, so the loop reads its output in the same
tick:

```python
ap = vessel.auto_pilot
ap.phase = TickPhase.none
for tick in conn.ticks(TickPhase.after_input, hold=True):
    ap.target_pitch = law(pitch())
    ap.update()
    out = vessel.control.pitch
```

## 7. `submit` and Futures

1.0 (D40). Designed in [non-blocking-calls.md](../non-blocking-calls.md#submit):

```python
def level():
    vessel.control.pitch = 0.1

f = conn.submit(lambda: flight.mean_altitude)
conn.submit(level)
alt = f.result()
```

`submit` of an operation starts it ([operations.md](../operations.md)), so a lockstep loop can
stage and keep its tick:

```python
staged = conn.submit(vessel.control.activate_next_stage)
for tick in conn.ticks(TickPhase.after_input, hold=True):
    steer()
    if staged.done():
        new_vessels = staged.result()
        break
```

* The future is the same for both. `cancel()` stops an operation, and returns `False` for a plain
  call. `sample()` gives the value with the tick and phase where the call completed, or `None`
  for both from an older server.
* A blocking call to an operation, `vessel.control.activate_next_stage()`, waits as in 0.8.

`submit` returns a `concurrent.futures.Future`. It is the one construct a server side function also
goes through: `conn.submit(steer, 0.1, -0.2)` runs it once, as `conn.run` does, without waiting.

## 8. Batches

After the split. A batch sends its calls in one request:

```python
with conn.batch(phase=TickPhase.after_input) as batch:
    alt = batch.submit(lambda: flight.mean_altitude)
    batch.submit(level)
print(alt.result())
```

* `phase` puts `WaitForPhase(phase, False)` at the head of the request, so the batch runs at the
  next occurrence of that phase. Without it the batch runs where its context does: at the held
  phase inside a hold, otherwise at `BeforeInput`.
* `phase` takes one phase. `hold` is not offered: a batch that holds is the lockstep loop.
* A call to an operation, such as `activate_next_stage`, stops the batch until it completes. The calls
  after it run later, so they see its effect (D32).

A loop of batches at a phase needs pacing. `send` returns at once, so the loop waits on a future
before building the next batch, or batches queue faster than the server runs them:

```python
while True:
    with conn.batch(phase=TickPhase.after_input) as batch:
        alt = batch.submit(lambda: flight.mean_altitude)
        batch.submit(set_pitch, law(last_alt))
    last_alt = alt.result()
```

The writes land at the phase, and the game does not wait. They are computed from the previous
batch's reads, a tick old at best, as Python computes only between batches:

| Loop | The body's calls run | Its writes use | The game waits |
| --- | --- | --- | --- |
| `ticks(p)` | At `BeforeInput` of a later tick | Streams from this tick | No |
| A batch at `p` | At `p`, in the next occurrence | The previous batch's results | No |
| `ticks(p, hold=True)` | At `p`, in this tick | Streams from this tick | Yes |

To read, compute and write in one tick without stalling the game, use a server side function at
the phase, or a reverse stream of one.

A reverse stream `update` inside a batch is allowed, and is not part of the batch. It applies at
the start of its phase, before that phase's requests, a batch's included. A batch opened inside
another batch, of either kind, raises (D43).

## 9. Fire-and-forget

After the split. A call sent with no response returns at once, and the server sends nothing back:

```python
conn.submit(level, no_response=True)
```

`submit` then returns `None`. `no_response` is keyword-only and taken out before the other
keywords go to the procedure, as `phases` is on `add_stream`.

Most programs need no option: a future that is never read has its response decoded and dropped.
`no_response` saves the response bytes, which matters on a slow link such as a serial port.

A batch takes it too, with `set_yaw` written as `set_pitch` is:

```python
batch = conn.batch()
batch.submit(set_pitch, 0.1)
batch.submit(set_yaw, -0.2)
batch.send(no_response=True)
```

The `with` form takes it when the batch is made, as the batch sends on leaving the block:

```python
with conn.batch(no_response=True) as batch:
    batch.submit(level)
```

* The futures `batch.submit` returns are never completed, and an error is logged by the server
  only.
* It combines with `phase`: `conn.batch(phase=TickPhase.after_input, no_response=True)`.
* The batch's own `submit` takes no `no_response`. The batch decides for all its calls.

## 10. asyncio

After the split, in a design of its own
([python-asyncio-client.md](../../../../issues/python-asyncio-client.md)). This section checks
that the design above gives an asyncio client every piece it needs, so that work is client code
only, with no protocol or server change.

A call already bridges, as `submit` returns a `concurrent.futures.Future`:

```python
alt = await asyncio.wrap_future(conn.submit(lambda: flight.mean_altitude))
```

| An asyncio program needs | Built from | Gap |
| --- | --- | --- |
| A call that does not block the event loop | `submit` and `wrap_future` | None |
| Many calls in flight from one loop | `submit`, over request ids (#1175) | None |
| A write with no reply | Reverse stream `update`, `submit(..., no_response=True)` | None |
| Awaiting a stream's next value | `add_sample_callback`, completing an `asyncio` future through `call_soon_threadsafe` | No helper yet |
| Awaiting an event | `Event.add_callback`, the same way | No helper yet |
| A lockstep loop | `wait_for_phase` through `submit`, `release_tick` in a `finally` | No `async for`, as `conn.ticks` is a blocking generator |
| A stream or reverse stream ending | `add_end_callback` | None |
| Reading a property | Only through `submit` | A property read on a service object blocks the loop. The lambda form ([getter-setter-forms.md](../../../../issues/getter-setter-forms.md)) makes `submit(lambda: flight.mean_altitude)` the readable spelling |
| Cancelling a call | Nothing | Cancelling the awaiting task leaves the call to run on the server ([call-cancellation-and-deadlines.md](../../../../issues/call-cancellation-and-deadlines.md)) |
| Connecting | `krpc.connect`, which blocks | `loop.run_in_executor` works, or an async `connect` |

Every gap is a client helper, apart from cancellation, which is a protocol feature in its own
right and optional for asyncio. The async design decides the helpers: `submit_async`, an async
iterator over a stream's samples, `async for` over ticks, and async `connect`.

## Settled

2026-11-23: `phases=` on the add methods and `stream.phases` to change them, `stream()`
for the value, and `stream.sample()` for the value with its tick and phase.
`add_sample_callback` passes a callback each update's `Sample`. A reverse stream's arguments
given when adding are fixed, by position or keyword, and each `update` gives the rest. A gap in
`conn.ticks` logs a warning unless `on_missed` handles it.

