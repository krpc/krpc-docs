# Yielding procedures in server side functions

**Status:** in progress, #1470. Resumable functions are planned for 0.9, for the
features 0.9 has: operations, getter operations and streams that run operations. Tick phases and
the rest of the scheduling work join them in 1.0. Deferred calls land in 1.0 as
`Expression.Start`, with operations. Server side functions merged in #1124 to #1130.

[`server-side-functions.md`](server-side-functions.md) describes the problem under "Yielding
procedures inside a function". This doc holds the design of both follow-ups.

**Operations** (PR 0 of tick control, #1468;
[operations.md](../synchronization/scheduling/operations.md)) change the starting point:

* A procedure that spans ticks returns `Operation<T>`. So the function builder refuses one when
  the function is built, which `server-side-functions.md` found impossible.
* `YieldException` and `Expression.YieldedMessage` are gone.
* **A getter can be an operation**, and streams run operations
  ([getter-operations.md](../../issues/getter-operations.md)). The delta-v, Kerbal Engineer Redux
  and `KFS.Computer.ReadGlobal` readouts are operations, so a function that reads one is refused
  when built. Before #1468 such a function worked whenever the value was ready. Resumable
  functions remove that regression, which is why they come in 0.9. Getter operations are part
  of #1468, and resumable functions are #1470.
* **Deferred calls land in 1.0** as `Expression.Start` (D41 in
  [operations.md](../synchronization/scheduling/operations.md#starting-an-operation-from-a-function)).
  The deferred call design below is the record of what it replaces.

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

**Revised 2026-12-06** for a 0.9 scope: function streams and events run resumable functions too,
waits can sit inside expressions, and nothing depends on tick phases. The 2026-11-24 revision
moved the design from journal and replay to a state machine. Journal and replay is summarized under
"Rejected: Journal and Replay".

A resumable function waits on an operation, or on a wait node, and carries on in a later tick. A
client can then push a whole sequence to the server:

```python
def ascent():
    krpc.wait_until(lambda: flight.mean_altitude > 10000)
    new = vessel.control.activate_next_stage()     # waits for staging to settle
    vessel.auto_pilot.target_pitch = 45
    return len(new)

conn.run(ascent)
```

And a stream or an event can read a value the game computes over several ticks:

```python
low = conn.add_event(lambda: vessel.stages[0].delta_v < 50 and flight.mean_altitude > 1000)
```

### Scope in 0.9

| Feature | 0.9 | 1.0 |
| --- | --- | --- |
| A plain call to an operation inside a function, a getter included | Yes | |
| `WaitTicks`, `WaitUntil` | Yes | |
| `RunFunction`, function streams and events run resumable functions | Yes | |
| Waits inside expressions | Yes | |
| Waits inside `TryCatch` and `TryFinally` bodies and handlers | Yes | |
| Waits inside a `finally` block | Refused | |
| Waits inside a lambda passed to a collection operation, comprehensions included | Refused | Later |
| `WaitPhase`, and steps placed at a tick phase (D33) | | With tick control |
| `Expression.Start` (D41) | | With tick control |
| A submitted `RunFunction` is overtakeable (D40) | | With `submit` |

### API

| Node | Waits |
| --- | --- |
| A plain call to an operation | Until it completes, then gives its value |
| `Expression.WaitTicks (n)` | `n` ticks, as `Step.Ticks` |
| `Expression.WaitUntil (condition, timeoutTicks)` | Until `condition` holds, evaluated afresh each tick, as `Step.Until`. The timeout is an expression, evaluated once when the wait starts. A timeout of 0 waits for good |

Python spells the wait nodes `krpc.wait_ticks` and `krpc.wait_until`, markers recognized by identity
like the `math` functions. The condition of `wait_until` is a lambda, compiled in the function's
scope, and the timeout an expression like any other argument. C# spells them `Function.WaitTicks`
and `Function.WaitUntil`, and JavaScript `waitTicks` and `waitUntil`, passed in the captures, with
the same rules. The other clients build the nodes through the `Expression` API, as for every other
node.

`RunFunction` keeps its signature in every client. A function that never waits completes in its
first step, at no extra cost.

### Strategy: Lowering to a State Machine

`Expression` builds a LINQ tree as each node is made. Before the tree is compiled, a pass rewrites
a function that contains a wait into a state machine, as Roslyn does for `yield` and `async`. The
compiled function is an iterator of `Step`, so the core runs it as any other operation:

* **Locals become variables of a closure**, one per run, so they survive between steps. The step
  is a compiled lambda over them.
* **Each wait becomes a resume point.** The step runs until it reaches one, stores the state
  number and the pending operation, and returns the operation. The run drives the operation by its
  own `Run`, one `Step.Next` per update, so its steps keep their meaning. The next step dispatches
  on the state number to the code after the wait.
* **Control flow around a wait** is lowered by the same rules as C#: `Block`, `IfThen`,
  `IfThenElse`, `While`, `ForEach`, `Break`, `Continue`, `Return`, `Match` and `Switch`.
* **A wait inside an expression spills.** The operands evaluated before the wait move into frame
  temporaries, as C# does for `await` inside an expression. `ConditionalAnd`, `ConditionalOr` and
  `Conditional` become branches first, so the wait runs only when its operand is reached.
* **A wait inside `TryCatch` or `TryFinally`** is lowered as C# lowers `await` there. A jump cannot
  enter a try body, so the body has a dispatch of its own, and the outer dispatch jumps to the
  start of the `try`. A `finally` runs only while the state is 0, so a step that returns to wait
  skips it. A handler that waits moves after the `try`: the catch keeps the exception, and a
  rethrow in the handler throws it again. A wait inside a `finally` is refused.
* **An operation's failure is thrown at its wait.** The run catches it and gives it to the next
  step, so a `catch` around the wait handles it.
* **A disposed run leaves through its `finally` blocks.** The run gives the step a dispose signal,
  and the step jumps from the resume point to its exit with the state 0.
* **A nested function called directly**, through `Invoke`, is inlined with its own copy of its
  variables and labels, and its waits are lowered with the rest. Python and C# local functions
  compile to such calls.
* **A wait inside any other `Lambda`** is refused when the function is built. A collection operation
  passes its lambda to LINQ, which calls it within one evaluation. Python comprehensions compile
  to such lambdas, so `sum(s.delta_v for s in stages)` is refused, and an explicit loop works.
* **A `ForEach` over a list** iterates by index. One over any other collection holds its
  enumerator in a `try`/`finally`, which the rules for `try` cover.
* **A wait in a state variable's initial value** is refused, as the value is computed when the
  node is made.
* **Only functions with a wait are lowered.** Every other function compiles exactly as today, with
  direct calls the JIT can inline. A call to an operation is an `ExpressionType.Extension` node,
  which the lowering replaces, so it never reaches the LINQ compiler.
* **A function stream or event runs the function as a stream runs an operation.** A run starts
  once the last one ends and advances in every update, whatever the stream's rate. The stream
  keeps its last value during a run, and removing it disposes the run. An event checks the value
  of each run that ends.

The pass is linear in the number of waits. A function that waits once a tick in a loop runs each
statement once.

### Semantics

* **The function spans ticks.** Its locals keep the values they had, so a read before a wait is
  stale after it. The guide's "within one tick" becomes "within one tick between waits".
* **Each step runs where an operation's steps run today**, in the update after the last one. 1.0
  places it as D33 gives, and adds `WaitPhase`.
* **Every side effect happens once** per run.
* **A disconnect disposes the function's operation.** That disposes the pending inner operation and
  runs the `finally` blocks of both.
* **A tick hold ends** when a function waits, as for any call that spans an update. A function that
  does not wait keeps the hold.

### Streams and Events

A function stream and an event run a resumable function as a procedure stream runs an operation
([getter-operations.md](../../issues/getter-operations.md#streaming-an-operation)):

* **A run starts when the last one ends.** The stream keeps its last value during a run, and an
  event neither fires nor clears.
* **A run advances in every update**, whatever the stream's rate.
* **Removing the stream or event disposes the run.**
* **A run that fails ends the stream or event** with its error, as today.
* **A state variable keeps its value across runs**, as it does across evaluations today.

A function stream or event of an action, such as one that calls `WarpTo`, repeats the action after
each run, as a procedure stream does.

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

All in 0.9, each a branch of one local stack, submitted together as one pull request.

| Phase | Content |
| --- | --- |
| 1 | The lowering pass for statements and expressions, outside `try`, with `RunFunction` running a lowered function as an operation. Plain calls to operations, getters included, in `RunFunction` |
| 2 | Function streams and events run lowered functions. `WaitTicks` and `WaitUntil`, with the Python and C# markers |
| 3 | Waits inside `TryCatch` and `TryFinally` |
| 4 | Documentation: a "Waiting on the Server" section in the server side functions guide, the client guides, a pointer from the launch tutorial, and the changelog |

### Testing

A test operation in `TestService` that waits `n` ticks and returns a sum, and a getter operation,
make the pass testable in the `ExpressionTest` partial files in `core/test/Service/KRPC/`, with no
game running. Cover:

* A wait in each control flow form, and inside an expression, a short circuit operand included.
* Locals across waits, and a side effect before a wait happening once.
* A disconnect disposing the inner operation and running the function's `finally`.
* The refusals: a wait inside a lambda and in a state variable's initial value.
* A function stream and an event over a getter operation, following the stream rules.

The conformance suite gets a requirement for a function that waits, through `ValueAfter`, so every
client's function builder is checked. In game: the ascent script above, reading the vessels staging
produced, and an event over a stage's delta-v.

## Rulings

* **Waits inside collection lambdas** are refused in 0.9, and the error suggests a loop. Lowering
  a collection operation with a wait in its lambda into a loop, so comprehensions over readouts
  work, is a later pass with its own rules for laziness (2026-12-06).
* **Function streams and events of actions are not restricted.** A function event that calls
  `WarpTo` warps after each run, and using side effects sensibly in a stream or event is up to the
  program (2026-12-06).
* **The phases are a local branch stack, submitted as one pull request** (2026-12-06).
