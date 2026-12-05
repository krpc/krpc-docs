# C#

**Status:** settled 2026-11-24. Sections and shared rules in the
[index](README.md).

Today's API, which this extends: `conn.AddStream (() => flight.MeanAltitude)` returns a
`Stream<T>`, with `Get ()`, `Rate`, `Wait ()`, `Condition`, `AddCallback` and `Remove ()`.
`conn.AddEvent` returns an `Event`. `conn.Compile` turns an expression lambda into a server side
function, and `conn.Run` runs one. `Connection.GetCall` builds a `ProcedureCall` from a lambda of
one call.

**Getters and setters.** Every construct that takes a call, `AddStream`, `AddEvent`, `GetCall`,
`Submit`, `batch.Submit` and `AddReverseStream`, accepts the same forms:

| | Preferred, and used in the docs | Also accepted |
| --- | --- | --- |
| Getter | `() => flight.MeanAltitude` | `flight, nameof (Flight.MeanAltitude)` |
| Setter | `() => vessel.Control.Pitch`, with the value after it | `vessel.Control, nameof (Control.Pitch)`, with the value after it |

```csharp
conn.Submit (() => vessel.Control.Pitch, 0.1f);
var pitch = conn.AddReverseStream (() => vessel.Control.Pitch);
pitch.Update (0.5f);
```

Both columns send the same procedure call. The reasons and the work before the synchronization
work are in [getter-setter-forms.md](../../../../issues/getter-setter-forms.md).

## 1. Phases and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a `[Flags]` enumeration, so `|` combines phases:

```csharp
var krpc = conn.KRPC ();
var phases = TickPhase.BeforePhysics | TickPhase.AfterPhysics;

ulong? tick = krpc.CurrentTick;      // null before the first tick
```

`krpc.CurrentPhase` is useful only inside a server side function, where it gives the phase the
evaluation runs at.

## 2. Streams and Events with Settings

A stream starts at `BeforeInput` with no rate limit, as today:

```csharp
var alt = conn.AddStream (() => flight.MeanAltitude);
```

To start a stream with other settings, pass them as named optional parameters:

```csharp
var alt = conn.AddStream (() => flight.MeanAltitude,
    phases: TickPhase.AfterInput, rate: 10);
var landed = conn.AddEvent (
    () => vessel.Situation == VesselSituation.Landed,
    phases: TickPhase.AfterInput);
```

* `changesOnly: false` sends an update every evaluation, not only when the value changes
  (section 3). `AddEvent` does not take it.
* The procedure's arguments are inside the lambda, so the settings never clash with them, as they
  can in Python.
* The overloads taking a compiled `Services.KRPC.Expression` take the same parameters.

The phases can change while the stream runs, like `Rate`:

```csharp
alt.Phases = TickPhase.BeforeInput | TickPhase.Paused;
```

The setter calls `SetStreamPhase`. `Event` gains the same property, as it has `Rate` through its
stream.

## 3. The Tick and Phase of a Value

`Get ()` returns the value, as today. `Sample ()` returns the value with the tick and phase of its
update, as one consistent record. By default that is where the value last changed. With
`changesOnly: false` it is where the stream last ran:

```csharp
var s = alt.Sample ();
Console.WriteLine ($"{s.Value} {s.Tick} {s.Phase}");
var (value, tick, phase) = alt.Sample ();
```

* `Sample<T>` is a `readonly struct` with `Value`, `Tick` and `Phase`, and a `Deconstruct`.
  A stream with no value, from `AddStream (Expression<Action>)`, returns a `Sample` with `Tick`
  and `Phase` only.
* `Tick` is a `ulong?` and `Phase` a `TickPhase?`. Both are null from an older server, which sends
  neither, and before the game's first tick.
* `Sample ()` blocks for the first value, as `Get ()` does, and throws the stream's error.
* There are no `Tick` or `Phase` properties on the stream, so a value's phase is never confused
  with `Phases`.

A stream at several phases reports each phase's value in turn. To keep the value from one phase,
read it in a callback:

```csharp
var alt = conn.AddStream (() => flight.MeanAltitude,
    phases: TickPhase.BeforePhysics | TickPhase.AfterPhysics,
    changesOnly: false);
var before = new Dictionary<ulong, double> ();
alt.AddSampleCallback (s => {
    if (s.Phase == TickPhase.BeforePhysics)
        before [s.Tick.Value] = s.Value;
});
```

`AddCallback` keeps passing the value alone, and `AddSampleCallback` passes the `Sample<T>`. Both
run on the stream thread, for each update, and return a tag for `RemoveCallback` and
`RemoveSampleCallback`. Event callbacks take no arguments, as in Python.

## 4. A Lockstep Loop

In 1.0 the loop calls the generated procedures directly:

```csharp
var pitch = conn.AddStream (() => flight.Pitch,
    phases: TickPhase.AfterInput, changesOnly: false);
try {
    while (true) {
        var tick = krpc.WaitForPhase (TickPhase.AfterInput, true);
        var (value, valueTick, _) = pitch.Sample ();
        Debug.Assert (valueTick == tick);
        vessel.Control.Pitch = ControlLaw (value);
    }
} finally {
    krpc.ReleaseTick ();
}
```

**Later: a loop helper** wraps the hold, the release and the tick check:

```csharp
foreach (var tick in conn.Ticks (TickPhase.AfterInput, hold: true))
    vessel.Control.Pitch = ControlLaw (pitch.Get ());
```

* `conn.Ticks (phase, hold: false)` is an `IEnumerable<ulong>` of the tick numbers from
  `WaitForPhase`. Without a hold, the body's calls run at `BeforeInput` of a later tick.
* With `hold`, leaving the loop disposes the enumerator, which calls `ReleaseTick`. `foreach`
  disposes it on `break`, `return` and an exception alike.
* A gap in the tick numbers writes a warning to `Console.Error`, as the client reports other
  callback errors. Decided 2026-11-24. `onMissed:` takes an `Action<ulong>` in its place, called with the number of
  ticks missed.

## 5. Reverse Streams

**Of a property.** The getter's lambda names the setter
([getter-setter-forms.md](../../../../issues/getter-setter-forms.md)):

```csharp
var pitch = conn.AddReverseStream (() => vessel.Control.Pitch);
pitch.Update (0.5f);                 // returns at once, latest wins
```

**Of a method.** The lambda's parameters are the arguments each update gives. Other arguments are
fixed at registration:

```csharp
var group = conn.AddReverseStream (
    (bool state) => vessel.Control.SetActionGroup (5, state));
group.Update (true);

var groups = conn.AddReverseStream (
    (uint g, bool state) => vessel.Control.SetActionGroup (g, state));
groups.Update (5, true);
```

* `AddReverseStream` takes an `Expression<Action<T1>>` up to `Action<T1, T2, T3, T4>`, as
  `Compile` does, and returns a `ReverseStream<T1>` up to `ReverseStream<T1, T2, T3, T4>`.
  `Update` is typed, so an argument that does not encode is a compile error.
* The lambda is a procedure call when its body is one call, each parameter used once as an
  argument, and each other argument a constant or a captured value. The client builds a call
  template, as `GetCallTemplate` does, and fills the parameters' positions on each update.
* Any other lambda is a server side function, compiled once.
* The `nameof` form: `conn.AddReverseStream<float> (vessel.Control, nameof (Control.Pitch))`.

**Of a function.** A compiled function with parameters. Each update gives all of them:

```csharp
var steer = conn.Compile ((float p) =>
    vessel.AutoPilot.TargetPitchAndHeading (p, 90));
var rs = conn.AddReverseStream (steer, phases: TickPhase.AfterInput);
rs.Update (10f);
```

* A C# lambda is one expression, so a compiled function makes one call. To write several
  properties, add a reverse stream for each. Their updates are separate messages, and can apply a
  tick apart.
* A function that writes several properties in one tick is built with the `Expression` API, as
  other server side functions are: `Block` of `CallWithArguments`, each on a setter template from
  `GetSetCallTemplate`.

**The `ReverseStream` object:**

| Member | Does |
| --- | --- |
| `Update (...)` | Sends the latest arguments. Throws the error that ended the stream |
| `Phases` | The phases it applies at, settable, as on a stream |
| `AddEndCallback (cb)` | Called with the error once, on the stream thread, as on a stream |
| `Remove ()` | Calls `RemoveStream`. Also `Dispose ()`, for `using` |

**Sending, and reverse stream batches.** As in [Python](python.md#5-reverse-streams) (D42,
D43). A reverse stream batch is an object with an explicit send, as a call batch is:

```csharp
var updates = conn.NewReverseStreamBatch ();
updates.Update (pitch, 0.1f);
updates.Update (yaw, 0f);
updates.Send ();
```

## 6. Calls While Paused, and the Auto-pilot at a Phase

All generated, set like any property:

```csharp
krpc.CallsWhilePaused = true;
vessel.AutoPilot.Phase = TickPhase.AfterInput;
```

A manual auto-pilot, `Phase = TickPhase.None`, computes when the loop calls `Update ()`, as in
Python.

## 7. `Submit` and Futures

1.0 (D40). Designed in [non-blocking-calls.md](../non-blocking-calls.md#submit):

```csharp
var alt = conn.Submit (() => flight.MeanAltitude);
conn.Submit (() => vessel.Control.Pitch, 0.1f);
Console.WriteLine (alt.Result);
```

`Submit` of an operation starts it ([operations.md](../operations.md)):

```csharp
var staged = conn.Submit (() => vessel.Control.ActivateNextStage ());
foreach (var tick in conn.Ticks (TickPhase.AfterInput, hold: true)) {
    Steer ();
    if (staged.IsCompleted) {
        var newVessels = staged.Result;
        break;
    }
}
```

* `Submit` returns a `Future<T>`, a `Task`-like future with `Task`, `Result`, `IsCompleted`,
  `Wait ()` and `Cancel ()`. Its `GetAwaiter ()` makes it awaitable. A method with no value returns
  a `Future`. `Task<T>` cannot be derived from with its own completion, hence the wrapper.
* `Future.Cancel ()` stops an operation, and returns `false` for a plain call. `Future.Sample` gives
  the value with the tick and phase where the call completed.
* `Submit` takes an optional `CancellationToken`, which calls `Cancel ()`. A plain call ignores it,
  as the server has no cancel for one.
* Continuations run asynchronously (`TaskCreationOptions.RunContinuationsAsynchronously`), so
  user code never runs on the receive thread.
* Later, as Python's asyncio work: generated `Async` twins, `ActivateNextStageAsync ()` and
  `GetMeanAltitudeAsync ()`, the C# convention for a non-blocking call. They go through `Submit`,
  and return the same `Future<T>`, so adding them breaks nothing.
* The twins cover a subset of `Submit`: the common call, in the usual C# syntax. Batches,
  compiled functions and fire-and-forget stay on `Submit`.
* `Submit` of a compiled function runs it once, as `Run` does, without waiting:
  `conn.Submit (steer, 10f)`.

## 8. Batches

After the split. A batch sends its calls in one request:

```csharp
var batch = conn.NewBatch (phase: TickPhase.AfterInput);
var alt = batch.Submit (() => flight.MeanAltitude);
batch.Submit (() => vessel.Control.Pitch, 0.1f);
batch.Send ();
Console.WriteLine (alt.Result);
```

`phase`, operations in a batch and pacing a loop of batches are as in
[Python](python.md#8-batches). C# has no form like Python's `with`, as `using` cannot send on a
normal exit only, so `Send ()` is explicit. A batch never sent is never run, and its futures are
cancelled when it is garbage collected.

An update inside a batch, and the rule against nesting, are as in [Python](python.md#8-batches).

## 9. Fire-and-forget

After the split:

```csharp
conn.Submit (() => vessel.Control.Pitch, 0.1f, noResponse: true);
batch.Send (noResponse: true);
```

`Submit` with `noResponse: true` returns null. The futures of a batch sent that way are never
completed. The rest is as in [Python](python.md#9-fire-and-forget).

The `Async` twins (section 7) take no `noResponse`. A twin returns a `Future<T>` to await, and a
fire-and-forget call returns none. A parameter on every twin would also sit among the procedure's
own optional parameters. Fire-and-forget goes through `Submit`.

## 10. Async Integration

`Submit` returns an awaitable `Future<T>`, with its `Task` for `Task.WhenAll`, so `async` code needs no further design:

```csharp
var alt = await conn.Submit (() => flight.MeanAltitude);
```

| An async program needs | Built from | Gap |
| --- | --- | --- |
| A call that does not block | `Submit` and `await` | None |
| A write with no reply | Reverse stream `Update`, `noResponse: true` | None |
| Awaiting a stream's next value | `AddSampleCallback`, completing a `TaskCompletionSource` | No helper yet |
| Awaiting an event | `Event.Wait ()` blocks. `AddCallback` completes a `TaskCompletionSource` | No helper yet |
| A lockstep loop | `WaitForPhase` through `Submit`, `ReleaseTick` in a `finally` | No `await foreach`, which needs `IAsyncEnumerable` and netstandard2.1 |
| Cancelling | `CancellationToken` on `Submit` | Plain calls run on |
| Connecting | `new Connection (...)`, which blocks | `Task.Run` works |
| A method named as C# expects | `Submit (() => ...)` | Generated `Async` twins, later (section 7) |

## Settled

2026-11-24: the getter and setter forms. Missed ticks warn on `Console.Error`. `Submit` in 1.0,
with generated `Async` twins over it later. A function that writes several properties is built
with the `Expression` API, and the lambda forms stay one call.
