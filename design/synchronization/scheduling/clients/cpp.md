# C++

**Status:** settled 2026-11-24. Sections and shared rules in the [index](README.md).

Today's API, which this extends: each procedure is a generated member function, with a `_call`
form returning a `krpc::Call<T>`, typed by the procedure's return type. Its `stream()` adds a
stream, and it converts to the `ProcedureCall`. A static
`_call_template` names the procedure with no arguments. `Stream<T>` has `operator()`, `rate()`,
`set_rate()`, `wait()`, `add_callback`, `add_end_callback` and `remove()`. `krpc::run`,
`krpc::compile`, `krpc::add_stream` and `krpc::add_event` take a server side function built with
`KRPC::Expression`. The client targets C++17.

**Getters and setters.** A property is a pair of member functions, `pitch()` and
`set_pitch(value)`, each with its generated `_call` and `_call_template` forms. Every construct
here is a function written once in the client, taking one of those forms:

```cpp
auto pitch = krpc::add_reverse_stream<float>(
    Control::set_pitch_call_template(), control);
pitch.update(0.5f);
```

The scheduling work adds no generated functions. A generated form per construct, such as
`_submit` or `_reverse_stream`, would add a function to every procedure, and no other client
generates one in 1.0. C++ has no reflection on a lambda's body, so no construct reads one.

## 1. Phases and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a flags `enum class` with `|` and `&`, as other
generated flags have:

```cpp
using krpc::services::KRPC;
KRPC krpc(conn);
auto phases = KRPC::TickPhase::before_physics |
              KRPC::TickPhase::after_physics;

std::optional<uint64_t> tick = krpc.current_tick();  // empty before the first tick
```

`current_phase()` is useful only inside a server side function.

## 2. Streams and Events with Settings

A stream starts at `before_input` with no rate limit, as today:

```cpp
auto alt = flight.mean_altitude_call().stream();
```

To start a stream with other settings, pass a `krpc::StreamSettings` and the `_call` form to
`krpc::add_stream`:

```cpp
auto settings = krpc::StreamSettings()
                    .phases(KRPC::TickPhase::after_input)
                    .rate(10);
auto alt = krpc::add_stream(settings, flight.mean_altitude_call());
auto landed = krpc::add_event(settings, is_landed);
```

* `StreamSettings` holds `phases`, `rate` and `changes_only`, each optional, set by chained
  setters. C++17 has no designated initializers.
* `Call<T>::stream()` takes no settings. `add_stream`, `add_event` and `add_reverse_stream` take
  the settings first.
* `add_stream` takes the type from the `Call<T>`. A `_call_template` carries no type,
  so `add_reverse_stream` takes the update types as template arguments, checked against the
  procedure's when the stream is added.
* `add_event` ignores `changes_only`. `changes_only(false)` sends an update every evaluation
  (section 3).

The phases can change while the stream runs, like the rate:

```cpp
alt.set_phases(KRPC::TickPhase::before_input | KRPC::TickPhase::paused);
```

`set_phases` calls `SetStreamPhase`, and `phases()` reads them. `Event` gains both.

## 3. The Tick and Phase of a Value

`operator()` returns the value, as today. `sample()` returns the value with the tick and phase of
its update, as one consistent struct:

```cpp
auto [value, tick, phase] = alt.sample();
```

* `krpc::Sample<T>` is an aggregate with `value`, `tick` and `phase`, so structured bindings
  unpack it. A `Stream<void>` gives a `Sample<void>` with `tick` and `phase` only.
* `tick` is a `std::optional<uint64_t>` and `phase` a `std::optional<KRPC::TickPhase>`. Both are
  empty from an older server and before the game's first tick.
* `sample()` blocks for the first value, as `operator()` does, and throws the stream's error.

A stream at several phases reports each phase's value in turn. To keep the value from one phase,
read it in a callback:

```cpp
std::map<uint64_t, double> before;  // guarded by a mutex in real code
alt.add_sample_callback([&](const krpc::Sample<double>& s) {
  if (s.phase == KRPC::TickPhase::before_physics)
    before[*s.tick] = s.value;
});
```

`add_callback` keeps passing the value alone, and `add_sample_callback` passes the sample. Both run
on the connection's callback thread and return a tag, as today.

## 4. A Lockstep Loop

In 1.0 the loop calls the generated procedures directly:

```cpp
auto pitch = krpc::add_stream(
    krpc::StreamSettings()
        .phases(KRPC::TickPhase::after_input)
        .changes_only(false),
    flight.pitch_call());
try {
  while (true) {
    auto tick = krpc.wait_for_phase(KRPC::TickPhase::after_input, true);
    auto s = pitch.sample();
    assert(s.tick == tick);
    control.set_pitch(control_law(s.value));
  }
} catch (...) {
  krpc.release_tick();
  throw;
}
```

**Later: a loop helper.** A range over the ticks, whose destructor releases the hold:

```cpp
for (uint64_t tick : krpc::ticks(conn, KRPC::TickPhase::after_input,
                                 krpc::hold))
  control.set_pitch(control_law(pitch()));
```

* The range object lives to the end of the `for` statement, so its destructor calls
  `ReleaseTick` on `break`, `return` and an exception alike. A destructor cannot throw, so a
  failed release is logged and dropped.
* A gap in the tick numbers writes a warning to `std::cerr`. An `on_missed` argument takes a
  `std::function<void(uint64_t)>` in its place, called with the number of ticks missed.

## 5. Reverse Streams

**Of a procedure.** `krpc::add_reverse_stream` takes the call template and the arguments fixed
at registration. Each update gives the rest:

```cpp
auto pitch = krpc::add_reverse_stream<float>(
    Control::set_pitch_call_template(), control);
pitch.update(0.5f);                  // returns at once, latest wins

auto group = krpc::add_reverse_stream<bool>(
    Control::set_action_group_call_template(), control, 5);
group.update(true);

auto groups = krpc::add_reverse_stream<uint32_t, bool>(
    Control::set_action_group_call_template(), control);
groups.update(5, true);
```

* The template arguments are the update types, so `update` is typed: a
  `krpc::ReverseStream<Args...>`. The fixed values fill the leading parameters, the instance
  first for a method, and the updates fill the rest.
* The fixed values and the update types are checked against the procedure's parameters when the
  stream is added. A mismatch throws there, before any update.
* The settings lead, as for a stream:
  `krpc::add_reverse_stream<float>(settings, Control::set_pitch_call_template(), control)`.

**Of a function.** A compiled function with parameters. Each update gives all of them:

```cpp
auto rs = krpc::add_reverse_stream<float, float>(settings, steer);
rs.update(0.1f, -0.2f);
```

The template arguments are checked against the function's parameter types when it is added. A
`block` of several `call_with_arguments` writes several properties in one tick.

**The `ReverseStream` object:**

| Member | Does |
| --- | --- |
| `update(...)` | Sends the latest arguments. Throws the error that ended the stream |
| `phases()`, `set_phases()` | The phases it applies at, as on a stream |
| `add_end_callback(cb)` | Called with the error once, on the callback thread, as on a stream |
| `remove()` | Calls `RemoveStream`. The last copy's destructor leaves the stream running, as a `Stream`'s does |

**Sending, and reverse stream batches.** As in [Python](python.md#5-reverse-streams) (D42, D43).
A reverse stream batch is an object with an explicit send, as a call batch is:

```cpp
krpc::ReverseStreamBatch updates(conn);
updates.update(pitch, 0.1f);
updates.update(yaw, 0.0f);
updates.send();
```

A batch destroyed unsent drops its updates. A destructor cannot tell a normal exit from an
exception, hence the explicit send.

## 6. Calls While Paused, and the Auto-pilot at a Phase

All generated, set like any property:

```cpp
krpc.set_calls_while_paused(true);
vessel.auto_pilot().set_phase(KRPC::TickPhase::after_input);
```

A manual auto-pilot, `set_phase(KRPC::TickPhase::none)`, computes when the loop calls `update()`.

## 7. `submit` and Futures

1.0 (D40). `Call<T>::submit()` sends a call without waiting, as `stream()` adds a stream:

```cpp
krpc::Future<double> alt = flight.mean_altitude_call().submit();
control.set_pitch_call(0.1f).submit();
std::cout << alt.get() << std::endl;
```

`submit` of an operation starts it ([operations.md](../operations.md)):

```cpp
auto staged = control.activate_next_stage_call().submit();
for (uint64_t tick : krpc::ticks(conn, KRPC::TickPhase::after_input,
                                 krpc::hold)) {
  steer();
  if (staged.ready()) break;
}
auto new_vessels = staged.get();
```

* `krpc::Future<T>` has `get()`, `wait()`, `wait_for()`, `ready()`, `cancel()` and `sample()`.
  `std::future` cannot be cancelled or completed by the client's receive thread with a sample, so
  `Future` is the client's own. `future()` gives a `std::shared_future<T>` for code that takes one.
* `cancel()` stops an operation, and returns false for a plain call, as the server has no cancel
  for one. `sample()` gives the value with the tick and phase where the call completed.
* `Call<T>` is the call before it is sent, and `Future<T>` the call in flight. A `Call<T>` can be
  copied and reused, and each `submit()` sends it again, so the two are separate types.
* `krpc::submit<T>(function, args...)` runs a compiled function once, as `run` does, without
  waiting.
* A `Future` destroyed before it completes leaves the call running.

## 8. Batches

After the split. A batch sends its calls in one request:

```cpp
krpc::Batch batch(conn, KRPC::TickPhase::after_input);
auto alt = batch.submit(flight.mean_altitude_call());
batch.submit(control.set_pitch_call(0.1f));
batch.send();
std::cout << alt.get() << std::endl;
```

* `batch.submit` takes the `_call` form, and returns a `Future<T>` of the call's type.
* `phase`, operations in a batch and pacing a loop of batches are as in
  [Python](python.md#8-batches). `send()` is explicit, as for a reverse stream batch. A batch
  destroyed unsent is never run, and its futures throw.

An update inside a batch, and the rule against nesting, are as in [Python](python.md#8-batches).

## 9. Fire-and-forget

After the split. A tag leads, as the settings do:

```cpp
control.set_pitch_call(0.1f).submit(krpc::no_response);
batch.send(krpc::no_response);
```

`krpc::no_response` is a `constexpr` tag, so the overload returns `void` and no `Future` is built.
The futures of a batch sent that way never complete. The rest is as in
[Python](python.md#9-fire-and-forget).

## 10. Async Integration

C++ has no standard event loop, so the client gives blocking calls and futures, and an event loop
adapts them:

| An async program needs | Built from | Gap |
| --- | --- | --- |
| A call that does not block | `Call<T>::submit` | None |
| A write with no reply | Reverse stream `update`, `no_response` | None |
| Awaiting a stream's next value | `add_sample_callback` | No future-returning helper |
| Awaiting an event | `Event::wait()` blocks. `add_callback` | No future-returning helper |
| A lockstep loop | `wait_for_phase_call(...).submit()` | None |
| Cancelling | `Future::cancel` | Plain calls run on |
| Connecting | `krpc::connect`, which blocks | `std::async` works |
| Coroutines | `Future<T>` | No awaiter. C++20 coroutines need a runtime the client does not pick |

`Future<T>` gains a completion callback, `then(cb)`, run on the callback thread. An event loop such
as Asio's posts from it to its own executor.

## Settled

2026-11-24: no generated forms for the scheduling constructs. `submit`, `add_stream` with
settings and `add_reverse_stream` take a `_call` or `_call_template` form, typed by template
arguments checked when the call or stream is added. A destroyed handle leaves its stream or call
running, revisited in [cpp-handle-destruction.md](../../../../issues/cpp-handle-destruction.md).

2026-12-05: the `_call` form returns a typed `krpc::Call<T>`
([cpp-stream-on-call.md](../../../../issues/cpp-stream-on-call.md)). `add_stream` and
`batch.submit` take the type from it. `Call<T>::submit()` sends a call and returns a
`krpc::Future<T>`, a separate type from the unsent call, as in Rust.
