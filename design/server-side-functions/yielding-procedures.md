# Yielding procedures in server side functions

**Status:** proposal, not started. Two follow-ups to server side functions. Deferred calls land in
1.0 as `Expression.Start`, with operations. Resumable functions, revised 2026-11-24 to lower
functions to state machines, are planned for after the 1.0 split. Server side functions merged in
#1124 to #1130.

[`server-side-functions.md`](server-side-functions.md) describes the problem under "Yielding
procedures inside a function". This doc holds the design of both follow-ups.

**Operations in 1.0** (D36 to D41 in the
[scheduling design](../synchronization/scheduling/README.md#decisions), surveyed in
[analysis/yielding-calls.md](../../analysis/yielding-calls.md)) change the starting point:

* A procedure that spans ticks returns `Operation<T>`
  ([operations.md](../synchronization/scheduling/operations.md)). So the function builder refuses
  one when the function is built, which `server-side-functions.md` found impossible.
* `YieldException` and `Expression.YieldedMessage` go.
* **Deferred calls land in 1.0** as `Expression.Start` (D41 in
  [operations.md](../synchronization/scheduling/operations.md#starting-an-operation-from-a-function)).
  `RunFunction`'s request completes with the operations it started, so their errors reach the
  client and a cancel or disconnect stops them. The deferred call design below is the record of
  what it replaces. Resumable functions stay after the split.
* A resumable function waits on operations and on wait nodes, lowered to a state machine (below).
* Function streams and events keep refusing operations. A resumed function's steps run where D33
  places an operation's steps.

## The problem

`KRPC.RunFunction` reports an error when a procedure inside the function pauses execution. The
procedures that pause are the actions people most want a function to perform:

| Procedure | Returns | Deferred call | Needs resumption |
| --- | --- | --- | --- |
| `WarpTo`, `LaunchVessel` | nothing | fits | no |
| `AutoPilot.Wait` | nothing | meaningless | yes |
| `ActivateNextStage`, `Undock`, `Part.Separate` | the vessel(s) produced | discards the result | yes |

The two follow-ups take opposite sides of one trade. A deferred call keeps the function within a
single tick, and detaches the paused call from it. A resumable function waits for the call, and
spans several ticks. They compose: a resumable function can still start a warp it does not wait
for.

## Deferred calls

A deferred call starts a procedure that pauses, and the function carries on without waiting for
it. The core drives the paused call to completion on later updates, detached from the function.

It was built as three phases of the server side functions stack, and removed before review. The
design below is what was built. "Open questions" lists what needs more design.

### API

* `Expression.DeferredCall (call)` and `Expression.DeferredCallWithArguments (call, args)`, beside
  `Call` and `CallWithArguments`. The node is a statement, and the procedure's value is discarded.
* Python spells it `krpc.defer(call)`, a marker recognized by identity like the `math` module
  functions, allowed wherever a statement goes.
* C# spells it `Function.Defer(() => call)`, a marker taking a lambda, since a call returning
  nothing cannot be an argument. An expression tree carries a single expression, so it is the whole
  body of a `RunFunction` or `CompileFunction` lambda.

### Emission

The emission wraps the ordinary direct call and its scene check in an `Action`, and passes that to
`Services.ExecuteDeferredCall` with the procedure's signature. A failure to start the call
propagates to the function, so an unavailable procedure is still reported to the client.

A `YieldException` hands a `DeferredCall` to the core. The core runs the ones it holds ahead of
each update's calls, outside `MaxTimePerUpdate`, and logs a failure against the procedure's name.

The arguments are evaluated into temporaries before the `Action`, so a pause in an argument belongs
to the function, and is reported as any other pause is.

### Rules

**Only `RunFunction` may contain one.** A stream or event evaluates its function on every update,
so a deferred call in one would start the procedure again each time, and the pending calls would
accumulate without bound. `AddFunctionStream` and `AddEvent` reject such a function when they are
called, through `Expression.CheckNoDeferredCalls`.

**A deferred call is owned by the client that started it.** `ExecuteDeferredCall` records
`CallContext.Client`, and each resumption runs with that client set, as an ordinary resumed call
does. The call is canceled when its client disconnects, and every call is canceled once no server
is running. Canceling drops the continuation and logs it. The procedures have no undo, so a
canceled `WarpTo` leaves the game warping. The precedent is `RPCServerUpdate`, which drops a
yielded continuation whose client has disconnected.

### Open questions

* **The result is discarded.** The form is restricted to statement position. `Undock`,
  `Part.Separate` and `ActivateNextStage` return the vessels they produce, which is usually the
  reason for calling them, so a deferred call suits only `WarpTo` and `LaunchVessel`.
* **A failure after the pause is only logged.** A detached continuation has no request to report
  to, so the client never learns of it.
* **The function sees stale state.** Everything after the deferred call reads the game from before
  the action completes.
* **Cancellation is partial.** A canceled call leaves its effect part way through.
* **Interaction with resumable functions.** A deferred call inside a resumable function needs a
  journal index, or each replay starts it again (problem 3 below).

## Resumable functions

**Revised 2026-11-24** for operations
([operations.md](../synchronization/scheduling/operations.md)). The journal and replay design that
stood here is summarized under "Rejected: journal and replay".

A resumable function waits on an operation, or on a wait node, and carries on in a later tick.
`RunFunction` returns `Operation<T>`, so the core runs and resumes it as any other operation. A client
can then push a whole sequence to the server:

```python
def ascent():
    krpc.wait_until(lambda: flight.mean_altitude > 10000)
    new = vessel.control.activate_next_stage()     # waits for staging to settle
    vessel.auto_pilot.target_pitch = 45
    return len(new)

conn.run(ascent)
```

**Scope is `RunFunction` alone.** Function streams and events keep refusing operations and waits.
`Expression.Start` (D41) stays the way to start an operation without waiting.
A function stream or event that pauses is a separate issue,
[function-stream-pause.md](../../issues/function-stream-pause.md), as it needs no resume point.

### API

| Node | Waits |
| --- | --- |
| A plain call to an operation | Until it completes, then gives its value. Refused when built today |
| `Expression.WaitTicks (n)` | `n` ticks, as `Step.Ticks` |
| `Expression.WaitUntil (condition, timeoutTicks)` | Until `condition` holds, evaluated afresh each tick, as `Step.Until` |
| `Expression.WaitPhase (phase)` | The next occurrence of `phase`, as `Step.Phase` |

Python spells them `krpc.wait_ticks`, `krpc.wait_until` and `krpc.wait_phase`, markers recognized by
identity like the `math` functions. C# spells them `Function.WaitTicks` and so on.

`RunFunction` keeps its signature in every client. A function that never waits completes in its
first step, at no extra cost.

### Strategy: Lowering to a State Machine

`Expression` builds a LINQ tree as each node is made. Before the tree is compiled, a pass rewrites a
function that contains a wait into a state machine, as Roslyn does for `yield` and `async`:

* **Locals move into a frame object**, one per running function, so they survive between steps.
  The enumerator of a `ForEach` that contains a wait moves there too.
* **Each wait becomes a resume point.** The compiled step runs until it reaches one, stores the state
  number and the pending operation or wait in the frame, and returns a `Step`. The next step
  dispatches on the state number to the code after it.
* **Control flow around a wait** is lowered by the same rules as C#: `Block`, `IfThen`,
  `IfThenElse`, `While`, `ForEach`, `Break`, `Continue` and `Return`.
* **A wait inside `TryCatch` or `TryFinally`** is refused when the function is built, at first. C#
  lowers these too, and the pass can grow to cover them.
* **Only functions with a wait are lowered.** Every other function compiles exactly as today, with
  direct calls the JIT can inline. Call nodes are marked as the operation they call, through an
  `ExpressionType.Extension` node, verified to reduce on KSP's `System.Core`.

The pass is linear in the number of waits. A function that waits once a tick in a loop runs each
statement once, and the replay design's two correctness problems do not arise: a journaled result
mutated twice, and a `finally` run once per attempt.

### Semantics

* **The function spans ticks.** Its locals keep the values they had, so a read before a wait is
  stale after it. The tutorial's "within one tick" becomes "within one tick between waits".
* **Each step runs at the function's place** (D33): the phase of a placed call, or where the
  connection's plain calls run. `WaitPhase` moves it.
* **Every side effect happens once.**
* **Cancel and disconnect** dispose the function's operation, which disposes the pending inner
  operation and runs its `finally` blocks.
* **A submitted `RunFunction` is overtakeable** (D40), so a long script blocks no other call.

### Rejected: Journal and Replay

The earlier design re-ran the function from the start on each resume, serving each completed call
from a journal. It needed no compiler pass. It was rejected for three costs:

* **Quadratic in waits.** A loop that waits once a tick for 1000 ticks replays about 500,000 steps.
  Wait nodes make such loops the normal case.
* **Replay repeats local mutation** of a journaled result, such as appending to a list a call
  returned.
* **A `finally` runs once per attempt**, as each pause unwound through it.

A thread per function was ruled out earlier, as KSP's APIs are main-thread affine.

### Phases

| Phase | Content |
| --- | --- |
| 1 | The lowering pass for `Block`, `If`, `While`, `ForEach`, `Break`, `Continue` and `Return`, with `RunFunction` returning `Operation<T>` |
| 2 | Plain calls to operations inside a function, and the wait nodes, with the Python and C# markers |
| 3 | Waits inside `TryCatch` and `TryFinally` |
| 4 | Documentation, tutorial and changelog |

### Testing

A test operation in `TestService` that waits `n` ticks and returns a sum makes the pass testable in
the `ExpressionTest` partial files in `core/test/Service/KRPC/`, with no game running. Cover a wait in
each control flow form, locals across waits, a side effect before a wait happening once, a cancel
disposing the inner operation, and the refusal inside `TryCatch`. In game, the ascent script above,
reading the vessels staging produced.
