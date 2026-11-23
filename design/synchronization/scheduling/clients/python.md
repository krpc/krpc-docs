# Python

**Status:** settled 2026-11-23. Sections and shared rules in the [index](README.md).

Today's API, which this extends: `conn.add_stream(func, *args)` returns a `Stream`, called for its
latest value, with `rate`, `wait`, `condition`, `add_callback(value)` and `remove`.
`conn.add_event(function)` returns an `Event`. `conn.compile` turns a Python function into a
server side function, and `conn.run` runs one.

## 1. Points and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a `[Flags]` enumeration, which clientgen already
emits as a `RemoteFlags` subclass of `enum.Flag`, so `|` combines points:

```python
TickPhase = conn.krpc.TickPhase
points = TickPhase.before_physics | TickPhase.after_physics

tick = conn.krpc.current_tick        # int, 0 if no tick is known
```

`conn.krpc.current_phase` is useful only inside a server side function, where it gives the point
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
alt = conn.add_stream(getattr, flight, "mean_altitude")
```

To start a stream with other settings, pass them as keywords:

```python
alt = conn.add_stream(getattr, flight, "mean_altitude",
                      phases=TickPhase.after_input, rate=10)
landed = conn.add_event(lambda: vessel.situation == Situation.landed,
                        phases=TickPhase.after_input)
```

* `changes_only=False` sends an update every evaluation, not only when the value changes
  (section 3). `add_event` does not take it.
* `phases`, `rate` and `changes_only` are keyword-only, and are taken out before the other keywords go to the
  procedure. A procedure with a parameter of one of these names takes that argument positionally.
* `add_reverse_stream` takes `phases` the same way (section 5).

The points can change while the stream runs, like `rate`:

```python
alt.phases = TickPhase.before_input | TickPhase.paused
print(alt.phases)
```

The setter calls `SetStreamPhase`. `Event` gains the same property, as it has `rate` through its
stream.

## 3. The Tick and Point of a Value

Calling a stream returns its value, as today. `stream.sample()` returns the value with the tick and
point of its update, as one consistent record. By default that is where the value last changed.
With `changes_only=False` it is where the stream last ran:

```python
s = alt.sample()
print(s.value, s.tick, s.phase)
```

* `Sample` is a named tuple `(value, tick, phase)`, so `value, tick, phase = alt.sample()` works.
* `tick` is 0 and `phase` is `None` from an older server, which sends neither.
* `sample()` blocks for the first value, as calling the stream does, and raises the stream's error.
* There are no `stream.tick` or `stream.phase` properties, so a value's point is never a typo away
  from the `phases` setter.

A stream at several points, with `changes_only=False`, reports each point's value in turn. To
keep the value from one point, read it in a callback:

```python
alt = conn.add_stream(getattr, flight, "mean_altitude", changes_only=False,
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

**Event callbacks** take no arguments today. `event.stream.sample()` inside the callback gives the
tick the condition became true in.

## 4. A Lockstep Loop

In 1.0 the loop calls the generated procedures directly:

```python
TickPhase = conn.krpc.TickPhase
pitch = conn.add_stream(getattr, flight, "pitch",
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

Streams run before the calls of their point, so `pitch` holds this tick's value when
`wait_for_phase` returns. With `changes_only=False` the stream's tick confirms it, even when the
pitch has not changed.

**Later: a loop helper** wraps the hold, the release and the tick check:

```python
for tick in conn.ticks(TickPhase.after_input, hold=True):
    vessel.control.pitch = control_law(pitch())
```

* `conn.ticks(phase, hold=False)` is a generator yielding each tick number from `wait_for_phase`.
* With `hold`, leaving the loop, by `break`, an exception or closing the generator, calls
  `release_tick`.
* A gap in the tick numbers logs a warning through `logging`, with the number of ticks missed.
  `on_missed` takes a callback in its place, called with that number. A strict loop passes one
  that raises, and a loop that does not care passes `lambda n: None`.

## 5. Reverse Streams

**Of a procedure.** The arguments mirror `add_stream` and `submit`: the procedure, then the
arguments fixed at registration. Each update gives the remaining arguments:

```python
pitch = conn.add_reverse_stream(setattr, vessel.control, "pitch")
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
* There is no form taking the full list on every update. A repeated value goes in the fixed
  arguments, and a more involved mapping in a server side function.
* The setter form needs `setattr` support in `get_call`, which `submit` adds too.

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
| `phases` | The points it applies at, settable, as on a stream |
| `ended`, `error` | Whether it has ended, and the error that ended it |
| `add_end_callback(cb)` | Called with the error once, on the stream thread |
| `remove()` | Calls `RemoveStream`. Also on leaving a `with` block |

## 6. Calls While Paused, and the Auto-pilot at a Point

All generated, set like any property:

```python
conn.krpc.calls_while_paused = True
vessel.auto_pilot.phase = TickPhase.after_input

pilot = conn.space_center.pilot_input
pilot.pitch = filter(pilot.pitch)       # inside a hold at AfterInput
```

## 7. `submit` and Futures

After the split. Designed in [non-blocking-calls.md](../non-blocking-calls.md#submit):

```python
f = conn.submit(getattr, flight, "mean_altitude")
conn.submit(setattr, vessel.control, "pitch", 0.1)
alt = f.result()
```

`submit` returns a `concurrent.futures.Future`. It is the one construct a server side function also
goes through: `conn.submit(steer, 0.1, -0.2)` runs it once, as `conn.run` does, without waiting.

## 8. Batches

After the split. A batch sends its calls in one request:

```python
with conn.batch(phase=TickPhase.after_input) as batch:
    alt = batch.submit(getattr, flight, "mean_altitude")
    batch.submit(setattr, vessel.control, "pitch", 0.1)
print(alt.result())
```

* `phase` puts `WaitForPhase(phase, False)` at the head of the request, so the batch runs at the
  next occurrence of that point. Without it the batch runs where its context does: at the held
  point inside a hold, otherwise at `BeforeInput`.
* `phase` takes one point. `hold` is not offered: a batch that holds is the lockstep loop.

## 9. Fire-and-forget

After the split:

```python
batch.send(no_response=True)
```

The batch's futures are then never completed. `submit` gets no such option: a single call with no
response is a batch of one.

## 10. asyncio

After the split. No async service classes. A future wraps:

```python
alt = await asyncio.wrap_future(conn.submit(getattr, flight, "mean_altitude"))
```

A thin `conn.submit_async` returning an `asyncio.Future` can follow
([python-asyncio-client.md](../../../../issues/python-asyncio-client.md)). An async form of
`ticks`, `async for tick in conn.ticks_async(...)`, is left until there is demand.

## Settled

2026-11-23: `phases=` on the add methods and `stream.phases` to change them, `stream()`
for the value, and `stream.sample()` for the value with its tick and point.
`add_sample_callback` passes a callback each update's `Sample`. A reverse stream's arguments
given when adding are fixed, by position or keyword, and each `update` gives the rest. A gap in
`conn.ticks` logs a warning unless `on_missed` handles it.

