# Java

**Status:** settled 2026-11-24. Sections and shared rules in
the [index](README.md).

Today's API, which this extends: `connection.addStream(flight, "getMeanAltitude")` returns a
`Stream<T>`, with `get()`, `getRate()`, `setRate()`, `waitForUpdate()`, `getCondition()`,
`addCallback` and `remove()`. `addEvent` takes a compiled `KRPC.Expression` and returns an
`Event`. `getCall` builds a `ProcedureCall` from the same arguments as `addStream`.

**Getters and setters.** A call is an object or class, a method name and its arguments, as today.
A property's getter is `get<Name>` and its setter `set<Name>`, as `getCallTemplate` already names
them:

```java
connection.submit(vessel.getControl(), "setPitch", 0.1f);
ReverseStream<Float> pitch =
    connection.addReverseStream(vessel.getControl(), "setPitch");
pitch.update(0.5f);
```

Java has no expression trees, so a lambda's body cannot be read. Method references, such as
`control::setPitch`, come later, as in
[getter-setter-forms.md](../../../../issues/getter-setter-forms.md#java-method-references-later).

## 1. Phases and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a flags class extending `RemoteFlags`, so `or`
combines phases:

```java
KRPC krpc = KRPC.newInstance(connection);
TickPhase phases = TickPhase.BEFORE_PHYSICS.or(TickPhase.AFTER_PHYSICS);

Long tick = krpc.getCurrentTick();   // null before the first tick
```

`Long` holds the unsigned tick bit for bit, as the client holds other unsigned values.
`getCurrentPhase()` is useful only inside a server side function.

## 2. Streams and Events with Settings

A stream starts at `BEFORE_INPUT` with no rate limit, as today:

```java
Stream<Double> alt = connection.addStream(flight, "getMeanAltitude");
```

To start a stream with other settings, pass them first, in an overload (D24):

```java
Stream<Double> alt = connection.addStream(
    TickPhase.AFTER_INPUT, 10f, flight, "getMeanAltitude");
Event landed = connection.addEvent(TickPhase.AFTER_INPUT, isLanded);
```

* The overloads are `(phases, ...)`, `(phases, rate, ...)` and `(phases, rate, changesOnly, ...)`,
  for both the `RemoteObject` and the `Class<?>` forms. `TickPhase.NONE` and a rate of 0 keep a
  default where a later setting is given.
* Every construct that takes a call has all three: `addStream`, `addEvent` (without
  `changesOnly`) and `addReverseStream`, for each call form.
* The settings lead because the procedure's arguments are varargs, so they never clash.
* `changesOnly` false sends an update every evaluation (section 3). `addEvent` does not take it.

The phases can change while the stream runs, like the rate:

```java
alt.setPhases(TickPhase.BEFORE_INPUT.or(TickPhase.PAUSED));
```

`setPhases` calls `SetStreamPhase`. `Event` gains `getPhases` and `setPhases` through its stream.

## 3. The Tick and Phase of a Value

`get()` returns the value, as today. `sample()` returns the value with the tick and phase of its
update, as one consistent record:

```java
Sample<Double> s = alt.sample();
System.out.println(s.value() + " " + s.tick() + " " + s.phase());
```

* `Sample<T>` is a `record` with `value`, `tick` and `phase`. The client requires Java 17, which
  has records. A stream with no value gives a `Sample<Void>` with a null `value`.
* `tick` is a `Long` and `phase` a `TickPhase`. Both are null from an older server and before the
  game's first tick.
* `sample()` blocks for the first value, as `get()` does, and throws the stream's error.

A stream at several phases reports each phase's value in turn. To keep the value from one phase,
read it in a callback:

```java
Map<Long, Double> before = new ConcurrentHashMap<>();
alt.addSampleCallback(s -> {
  if (TickPhase.BEFORE_PHYSICS.equals(s.phase()))
    before.put(s.tick(), s.value());
});
```

`addCallback` keeps passing the value alone, and `addSampleCallback` passes the `Sample<T>`. Both
run on the dispatcher thread and return a tag for `removeCallback`. Event callbacks stay
`Runnable`.

## 4. A Lockstep Loop

In 1.0 the loop calls the generated procedures directly:

```java
Stream<Double> pitch = connection.addStream(
    TickPhase.AFTER_INPUT, 0f, false, flight, "getPitch");
try {
  while (true) {
    long tick = krpc.waitForPhase(TickPhase.AFTER_INPUT, true);
    Sample<Double> s = pitch.sample();
    assert s.tick() == tick;
    control.setPitch(controlLaw(s.value()));
  }
} finally {
  krpc.releaseTick();
}
```

**Later: a loop helper.** A `for` loop never closes its iterator, so the hold is released by
try-with-resources:

```java
try (Ticks ticks = connection.ticks(TickPhase.AFTER_INPUT, true)) {
  for (long tick : ticks)
    control.setPitch(controlLaw(pitch.get()));
}
```

* `Ticks` is an `Iterable<Long>` and `AutoCloseable`. `close()` calls `ReleaseTick` on `break`,
  `return` and an exception alike.
* A gap in the tick numbers writes a warning to `System.err`. `ticks(phase, hold, onMissed)`
  takes a `LongConsumer` in its place, called with the number of ticks missed.

## 5. Reverse Streams

**Of a property.** The setter's name:

```java
ReverseStream<Float> pitch =
    connection.addReverseStream(control, "setPitch");
pitch.update(0.5f);                  // returns at once, latest wins
```

**Of a method.** Each update gives the trailing arguments. Leading arguments are fixed at
registration:

```java
ReverseStream<Boolean> group =
    connection.addReverseStream(control, "setActionGroup", 5);
group.update(true);
```

* The fixed arguments fill the method's first parameters, and `update` fills the rest. A method
  is matched by name and by the count of its parameters, as `getCallTemplate` names a member.
* `ReverseStream<T>` takes one update argument, typed. A method with several goes through
  `update(Object...)`, checked as `run` checks a function's arguments. Method references
  give typed reverse streams of two arguments later.
* The settings lead, as for a stream: `addReverseStream(TickPhase.AFTER_INPUT, control, "setPitch")`.

**Of a function.** A compiled function with parameters. Each update gives all of them:

```java
KRPC.Expression steer = connection.compile(...);
ReverseStream<Float> rs =
    connection.addReverseStream(TickPhase.AFTER_INPUT, steer);
rs.update(10f);
```

A function that writes several properties in one tick is built with the expression API, as every
Java server side function is: a block of `callWithArguments` on setter templates.

**The `ReverseStream` object:**

| Member | Does |
| --- | --- |
| `update(...)` | Sends the latest arguments. Throws the error that ended the stream |
| `getPhases()`, `setPhases()` | The phases it applies at, as on a stream |
| `addEndCallback(cb)` | Called with the error once, on the dispatcher, as on a stream |
| `remove()` | Calls `RemoveStream`. Also `close()`, for try-with-resources |

**Sending, and reverse stream batches.** As in [Python](python.md#5-reverse-streams) (D42,
D43). A reverse stream batch is an object with an explicit send, as a call batch is:

```java
ReverseStreamBatch updates = connection.newReverseStreamBatch();
updates.update(pitch, 0.1f);
updates.update(yaw, 0f);
updates.send();
```

## 6. Calls While Paused, and the Auto-pilot at a Phase

All generated, set like any property:

```java
krpc.setCallsWhilePaused(true);
vessel.getAutoPilot().setPhase(TickPhase.AFTER_INPUT);
```

A manual auto-pilot, `setPhase(TickPhase.NONE)`, computes when the loop calls `update()`.

## 7. `submit` and Futures

1.0 (D40). Designed in [non-blocking-calls.md](../non-blocking-calls.md#submit), with the same
arguments as `addStream`:

```java
Future<Double> alt = connection.submit(flight, "getMeanAltitude");
connection.submit(control, "setPitch", 0.1f);
System.out.println(alt.join());
```

`submit` of an operation starts it ([operations.md](../operations.md)):

```java
Future<List<Vessel>> staged =
    connection.submit(control, "activateNextStage");
try (Ticks ticks = connection.ticks(TickPhase.AFTER_INPUT, true)) {
  for (long tick : ticks) {
    steer();
    if (staged.isDone())
      break;
  }
}
```

* `Future<T>` extends `CompletableFuture<T>`, so `thenApply`, `allOf` and `join` work as usual. A
  method with no value gives a `Future<Void>`. It shares its simple name with
  `java.util.concurrent.Future`, so a program that uses both writes one in full.
* `cancel(boolean)` is overridden to stop an operation, and returns `false` for a plain call, as
  the server has no cancel for one. `getSample()` gives the value with the tick and phase where
  the call completed.
* Futures complete on the dispatcher thread. A `thenApply` without `Async` runs there too, as for
  any `CompletableFuture`, so long work takes `thenApplyAsync`.
* `submit(function, args...)` runs a compiled function once, as `run` does, without waiting.
* Later, as Python's asyncio and C#'s `Async` twins: a generated async view on each class, as
  gRPC's future stubs and Lettuce's `async()` have. `flight.async().getMeanAltitude()` and
  `control.async().activateNextStage()` go through `submit` and return the same `Future<T>`, typed
  and with the stub's method names.
* The views cover a subset of `submit`: the common call, checked at compile time. Batches,
  compiled functions and fire-and-forget stay on `submit`.

## 8. Batches

After the split. A batch sends its calls in one request:

```java
Batch batch = connection.newBatch(TickPhase.AFTER_INPUT);
Future<Double> alt = batch.submit(flight, "getMeanAltitude");
batch.submit(control, "setPitch", 0.1f);
batch.send();
System.out.println(alt.join());
```

`phase`, operations in a batch and pacing a loop of batches are as in
[Python](python.md#8-batches). Try-with-resources cannot tell a normal exit from an exception, so
`send()` is explicit, as in C#. A batch never sent is never run.

An update inside a batch, and the rule against nesting, are as in [Python](python.md#8-batches).

## 9. Fire-and-forget

After the split. Java has no named parameters, and a trailing flag would read as a procedure
argument, so fire-and-forget is its own method:

```java
connection.submitNoResponse(control, "setPitch", 0.1f);
batch.sendNoResponse();
```

`submitNoResponse` returns nothing. The futures of a batch sent that way are never completed. The
rest is as in [Python](python.md#9-fire-and-forget).

## 10. Async Integration

`Future<T>` is a `CompletableFuture<T>`, so asynchronous Java needs no further design:

```java
connection.submit(flight, "getMeanAltitude")
    .thenAccept(alt -> System.out.println(alt));
```

| An async program needs | Built from | Gap |
| --- | --- | --- |
| A call that does not block | `submit` | None |
| A write with no reply | Reverse stream `update`, `submitNoResponse` | None |
| Awaiting a stream's next value | `addSampleCallback`, completing a `CompletableFuture` | No helper yet |
| Awaiting an event | `Event.waitFor()` blocks. `addCallback` completes a `CompletableFuture` | No helper yet |
| A lockstep loop | `waitForPhase` through `submit`, `releaseTick` in a `finally` | None |
| Cancelling | `Future.cancel` | Plain calls run on |
| Connecting | `Connection.newInstance`, which blocks | `supplyAsync` works |
| A typed call by method | `submit(obj, "name", ...)` | Generated `async()` views, later (section 7) |
| Virtual threads | The blocking API on a virtual thread | None, on Java 21. The client targets 17 |

## Settled

2026-11-24: calls are named by strings, and method references come later. Every settings
overload, for each construct and call form. `update(Object...)` for a
reverse stream with several update arguments. Generated `async()` views over
`submit` later.
