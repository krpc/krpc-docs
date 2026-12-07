# Operations

**Status:** in progress. PR 0 merged as #1468, with no protocol change.
`Procedure.operation`, its docgen and clientgen notes, overtakeable requests and `Cancel` are in 1.0.
See [As built in PR 0](#as-built-in-pr-0). PR 0 is #1468, which also holds
[getter operations](../../../issues/getter-operations.md) since 2026-12-07: D39's
`NotReadyException` and the refusal of a stream of an operation are not in it.
Replaces `YieldException` for procedures that span several ticks. Revises D32 to D35 in the
[scheduling index](README.md#decisions), as D36 to D41. The survey behind it is
[analysis/yielding-calls.md](../../../analysis/yielding-calls.md).

An operation is a procedure that spans several ticks, such as staging, a warp or a scene load. The
service writes it as a C# iterator, and the core runs its steps. A plain call waits for it, as a
yielding call does today. A request marked `overtakeable` lets the client's later requests run past
it while it waits, and its response comes when it completes. `submit` marks every request.

## Use Cases

| Use case | Form |
| --- | --- |
| A launch script: stage, wait, read the new vessel | A plain call, unchanged: `vessel.control.activate_next_stage()` returns once staging settles |
| A lockstep loop that stages without losing its tick | `op = conn.submit(control.activate_next_stage)`, then the loop watches `op` |
| A warp that runs while a program reads streams and calls | `submit(space_center.warp_to, ut)`, with its later calls unblocked |
| A wait the program gives up on | `op.cancel()`, which stops the operation and releases what it holds |
| When an operation finished | Its response carries the completion's tick and phase |

A plain call blocking its client is the point of the plain form. Most scripts are sequences of
actions, and a launch script reads best as one call per step.

## Writing an Operation

A method returns `Operation<T>`, or `Operation` for no value. The steps are an iterator of
`Step`:

```csharp
[KRPCMethod]
public Operation<IList<Vessel>> ActivateNextStage ()
{
    var before = VesselIds ();
    StageManager.ActivateNextStage ();
    return Operation.Of<IList<Vessel>> (SettleStage (before));
}

static IEnumerator<Step> SettleStage (HashSet<Guid> before)
{
    yield return Step.Ticks (SettleTicks);
    yield return Step.Until (() => Separated (before), timeoutTicks: 500);
    yield return Step.Return (NewVessels (before));
}
```

* **The type declares it.** The scanner reads `Operation<T>`, reports the procedure's return type as
  `T`, and sets `Procedure.operation` in the service definitions. The type is the static check D34
  could not have, and the run-time check for an undeclared yield goes.
* **The method body runs at once**, at the place of the call. An error there is the call's error,
  before any step.
* **Steps say where to resume:**

  | Step | Resumes |
  | --- | --- |
  | `Step.Next` | At the operation's place in the next tick |
  | `Step.Ticks (n)` | After `n` ticks, at its place. A pause does not count |
  | `Step.Until (condition, timeoutTicks)` | At its place in each tick, until the condition holds. Past the timeout the operation fails |
  | `Step.Phase (phase)` | At the next occurrence of `phase`. The operation's place becomes `phase` |
  | `Step.Update` | In the game's frame update, where the game's own buttons act: Unity's `Update` in KSP. Scene loads and EVA spawns use it, in place of `RunInUpdate` (D35) |
  | `Step.Return (value)` | Completes with `value`, checked against `T` |

* **An operation's place** is where its call ran: the phase of a placed call, or where the
  connection's plain calls run (D33's rule).
* **Cleanup is `finally`.** A cancel or a disconnect disposes the iterator, which runs the `finally`
  blocks of the step it stopped in. `ScanSat.Map` destroys its texture there.
* **A setter that waits**, such as `ActiveVessel` or `Camera.Mode`, is its own method, as a C#
  setter cannot return a value. The property keeps its getter, and the method takes the value and
  returns `Operation`:

  ```csharp
  [KRPCPropertySetter (nameof (ActiveVessel))]
  public static Operation SetActiveVessel (Vessel vessel)
  ```

  The scanner names its parameter `value`, so the service definitions match a plain setter. An
  extension setter may return `Operation` too.
* **A getter cannot be an operation**, and the scanner rejects one. A stream or a function reads a
  getter within one tick. A value that needs an action first is a method that does the action,
  followed by a plain getter.
* **No exceptions in normal flow.** `YieldException` is removed. Third-party services move to
  operations, which 1.0 may require (D19).

### On KSP's Runtime

Services build for net472 and run on KSP's Mono, and already use `yield return`. An iterator is a
compiler feature: Roslyn emits a class implementing `IEnumerator<T>` and `IDisposable`, and
`Dispose` runs the pending `finally` blocks. It needs nothing from the runtime beyond `mscorlib`. An
iterator method must return `IEnumerator` or `IEnumerable`, so `Operation.Of` wraps it in the typed
`Operation<T>`.

## Values Not Ready Yet

A readout the game computes over several ticks, such as a Kerbal Engineer Redux figure before its
first simulation, is not an operation. Its getter throws `NotReadyException`:

* A plain call runs the getter again in each tick at its place, until it returns. The first try is
  not counted, so the exception's limit gives that many ticks after it. Past the limit the call
  fails with `TimeoutException` and the exception's message.
* A stream holds at its last value, as for `ObjectNotLoadedException`.
* In a function it is a plain error, which only a catch-all handler catches.

So the readouts keep working as properties and as streams, and no stream ever runs an operation.

## In Each Context

| Context | Behavior |
| --- | --- |
| A plain call | Waits for the operation. The request stops there, and its later calls run once it completes (D32) |
| A plain call in a hold | Ends the caller's share of the hold, as the call cannot complete inside it. A lockstep loop submits it instead |
| An overtakeable request | Stops at the operation as any request does (D32), and the client's later requests run past it. The hold is kept |
| A stream, a reverse stream, an event | Refused when added |
| A function | A plain call to an operation is refused when built. `RunFunction` may start one, and its request then completes with the operations it started (D41) |
| Disconnect | Disposes every operation of the client |
| `Cancel { id }` | Disposes the operation the request is waiting on, and ends the request with a cancelled error ([call-cancellation-and-deadlines.md](../../../issues/call-cancellation-and-deadlines.md)) |

`WaitForPhase` stays a core procedure that suspends its request. With operations, it and the plain
operation call are the only calls that stop a request.

## Starting an Operation from a Function

`RunFunction` may start an operation and carry on, as a deferred call does in
[yielding-procedures.md](../../server-side-functions/yielding-procedures.md):

```python
def stage_and_point():
    krpc.start(vessel.control.activate_next_stage())
    vessel.auto_pilot.target_pitch = 80

conn.run(stage_and_point)
```

* `Expression.Start (call)` is a statement, and the operation's value is discarded. Python spells it
  `krpc.start(call)`, a marker recognized by identity, and C# `Function.Start (() => call)`.
* **The action runs in place.** The operation's body runs when the function reaches it, so the
  function's later statements see its first effects, and its steps run at the function's place
  (D33).
* **The request completes with its operations.** `RunFunction`'s response waits for the function
  and for every operation it started. A submitted `RunFunction` is overtakeable, so it blocks
  nothing while it waits.
* **Errors reach the client.** The response carries the function's value, or the first error, from
  the function or from an operation it started.
* **Cancel and disconnect** dispose the operations the function started, through its request.
* **Only `RunFunction`.** A function stream, an event or a reverse function stream would start the
  operation on every evaluation, so `Start` in one is refused when it is added.
* **The function cannot use the result.** Waiting on an operation inside a function is the
  resumable function of `yielding-procedures.md`, after the split.

## Overtakeable Requests

Phase 3 of [request-ids.md](../../protocol/request-ids.md), per request:

```proto
message Request {
  ...
  bool overtakeable = 4;
}

message Response {
  ...
  uint64 tick = 4;      // where the request completed, 0 when unknown
  TickPhase phase = 5;
}

message Cancel {        // a new Message case
  uint64 id = 1;
}
```

* **The request runs in order**, as any request does. Its calls start in their place among the
  client's calls, so an operation's action happens in the order the client wrote.
* **A wait lets later requests past.** When an overtakeable request stops at an operation, the
  server goes on reading and running the client's later requests. The request finishes its calls
  when the operation completes, and its response is sent then. A request that never waits completes
  in order, as any other.
* **Clients match responses by id**, the rule since 0.8, so a response out of order needs no
  reader change.
* **`Response.tick` and `phase`** say where the request completed. For a submitted operation that
  is the completion, and for a plain call the tick it ran in. 0 means unknown, as from an older
  server. This revises D9, which left them out when a yielding request spanned ticks unseen.
* **`Cancel { id }`** disposes the operation an overtakeable request waits on, and the request ends
  with a cancelled error. A cancel for a request already complete does nothing. Cancelling a
  request that is not overtakeable is the rest of
  [call-cancellation-and-deadlines.md](../../../issues/call-cancellation-and-deadlines.md).
* **No negotiation.** A 0.8 server ignores the field and runs the request in line, so a submitted
  operation blocks later calls there, as in 0.8. It skips the unknown `Cancel` message.
* `ServerStatistics.Operations` counts the operations running.

In the clients, `submit` marks every request overtakeable, so a program uses one form for plain
calls and operations ([non-blocking-calls.md](non-blocking-calls.md#submit)):

| Client | Form |
| --- | --- |
| Python | `op = conn.submit(vessel.control.activate_next_stage)`, `op.result(timeout=None)`, `op.done()`, `op.cancel()`, `op.add_done_callback(cb)`, `op.sample()` for the completion's tick and phase |
| C# | `var op = conn.Submit (() => vessel.Control.ActivateNextStage ())`, a `Task`-like future with `Result`, `Wait ()` and `Cancel ()` |
| Java, JavaScript, C++ | The same, in each client's future idiom |
| Lua, C-nano | A non-blocking call, if each adds one, is the same marked request. Blocking calls wait as today |

### Rejected: a Stream Handle

`KRPC.StartOperation (call)` returning a one-shot stream was the first form. A stream update goes
out at the next phase's output step, so a result arrives a phase or a tick late. Each call costs two
messages and a stream entry, completions leave the response order, so a blocking call stops being a
fence, and Lua and C-nano have no streams.

## Decisions

| # | Decision | Why |
| --- | --- | --- |
| D36 | Procedures that span ticks are operations: a method returning `Operation<T>` built from an iterator of `Step`, or, for a setter, a `KRPCPropertySetter` method returning `Operation`. A getter cannot be one. `Procedure.operation` in the definitions. `YieldException` is removed. Replaces D34's `Yields` flags | The type is a static declaration, so no undeclared yield can exist. The compiler builds the state machine, which each procedure builds by hand today. Disposing runs `finally`, so cleanup and cancellation come free |
| D37 | Steps place themselves: `Next`, `Ticks`, `Until` with a timeout, `Phase`, `Update`, `Return`. The place is D33's: the call's phase, or where the connection's plain calls run. `Step.Update` replaces `RunInUpdate` (D35) | Waits count ticks by construction. Deferral to the game's frame update is one step, not a queue per service |
| D38 | A plain call to an operation waits, as a yielding call does today. A request marked `overtakeable` lets the client's later requests run past it while it waits, with its response sent when it completes. `Response.tick` and `phase` say where a request completed. `Cancel { id }` disposes the operation an overtakeable request waits on | Scripts stay sequential and every program keeps working. A program that must not block, such as a lockstep loop or a warp beside other calls, submits the operation. A response out of order is one message, sent as soon as the request completes, and clients already match by id. A stream handle would arrive a phase late, cost two messages, and need streams |
| D39 | A value the game has not computed yet throws `NotReadyException`. A plain call retries it at its place each tick, up to its limit, and a stream holds | Readouts stay properties and streams. No stream runs an operation, so a stream never repeats an action |
| D40 | One non-blocking call in the clients, `submit`, in 1.0. It marks every request overtakeable, for plain calls and operations alike, with one future type. Blocking calls send unmarked requests | One form needs no knowledge of which procedures are operations. A plain call never waits, so the mark changes nothing for it, and it gains a completion tick |
| D41 | `RunFunction` may start an operation with `Expression.Start (call)`, in 1.0. The action runs in place, and the request completes once the function and every operation it started have, with the first error if any. Function streams, events and reverse function streams refuse `Start` | A function stages, undocks or warps and carries on in the same tick, which the deferred call was for. Tying the operations to the request gives the client their errors and lets `Cancel` and disconnect stop them, the deferred call's open problems. A stream would start the operation on every evaluation |

D32 stands, for the plain operation call and `WaitForPhase`. D33 stands as the rule for an
operation's place. D35's phase declarations stand.

## Work

In the [work table](README.md#work):

| PR | Content |
| --- | --- |
| 0 | `Operation<T>`, `Step`, the core runner, plain-call waiting, `NotReadyException`, the scanner. Every yielding procedure moved to an operation, each with a test that waits. `YieldException` removed |
| 5 | `Procedure.operation`, with docgen and clientgen notes. Overtakeable requests, `Response.tick` and `phase`, `Cancel` for an overtakeable request, `ServerStatistics.Operations` |
| 10 | Clients with streams: `submit` with overtakeable requests and `Cancel` (D40). Conformance tests |
| 11 | Functions starting operations (D41): `Expression.Start`, `RunFunction` completing with its operations, the refusal in streams and events, Python `krpc.start` and C# `Function.Start` |

## As built in PR 0

Where PR 0 departs from the design above, or settles what it left open:

* **No phases yet.** There is no `Step.Phase`. A tick is a server update in which the game is not
  paused, until PR 1 adds the tick counter. `Step.Next` resumes in the next update, paused or not.
* **Batch order is unchanged.** A request's later calls still run in the first update, behind a
  waiting call. D32 comes with PR 2.
* **Iterators are `IEnumerable<Step>`**, so helpers compose with `foreach`. `Operation.Of` and
  `Operation.Of<T>` take one. The untyped `Operation.Of` also takes a `params Step[]`.
* **`Step.Until (condition, timeoutTicks, message)`** fails with `TimeoutException` and the message.
  Waits that failed with `InvalidOperationException` before now time out with `TimeoutException`.
* **Streams refuse an operation** when added. **Functions refuse one** when built.
* **A failure in a `finally`** run by a disconnect is logged.
* **KSP `WarpTo`** stops the warp in a `finally`, so a disconnect stops it.
* **KSA waits** that fail use the core `Step.Until`, so they time out with `TimeoutException` in
  place of `InvalidOperationException`. Waits that give up silently keep `Waits.Until`, with their
  limits in server updates.
* **MechJeb** has a service class named `Operation`, so its service qualifies the name.

## Open Questions

None at present.
