# Yielding calls

**Status:** survey, 2026-11-23. Adopted 2026-11-24 into the
[scheduling design](../design/synchronization/scheduling/README.md#decisions) as D32 to D35, which
refine the recommendation below. D36 to D39 then replace `YieldException` with operations
([operations.md](../design/synchronization/scheduling/operations.md)). Also feeds the server side function follow-ups
([yielding-procedures.md](../design/server-side-functions/yielding-procedures.md)).

A yielding call is a procedure that cannot finish in the update it is called in. This survey covers
how yielding works today, which procedures yield, and how each calling context treats a yield. It
ends with the options for each context, leaning toward "supported in a few contexts, an error in
the rest".

## The Mechanism

A procedure yields by throwing `YieldException<T>`, where `T` is an `Action` or a `Func<R>` that
resumes the work. The resumption may throw again, so a call is a chain of steps
([extending/multi-tick.rst](https://krpc.github.io/krpc/extending/multi-tick.html)).

| Layer | On a yield |
| --- | --- |
| `Services.ExecuteCall` | Rethrows it untouched. Every other exception becomes the call's error |
| `ProcedureCallContinuation.Run` | Wraps the step in a new continuation for the same procedure |
| `RequestContinuation.Run` | Records the yielded call, **runs the request's later calls anyway**, then throws for the request |
| `Core.UpdateRPCs` | Parks the request, and runs it first in the next update. Drops it if the client has gone. A yield ends the client's tick hold, with a warning |
| `StreamContinuation`, `ProcedureCallStream` | Skips the update and keeps the step. The next update resumes it, so the stream's value lags |
| `Expression.Evaluate` | Turns the yield into an `InvalidOperationException`. `RunFunction` fails, and a function stream or event ends |
| `Expression.TryCatchAll` | Rethrows a yield ahead of the catch-all, so a handler cannot swallow it |

Properties of the mechanism:

* **Yielding is decided at run time.** `WarpTo` yields only while the warp is incomplete, so
  nothing in a signature says a procedure yields.
* **A step resumes on the next update**, which is the next `FixedUpdate`, or the next frame while
  paused. Procedures count updates as if they were ticks: `PartSeparation.SettleFrames`, the
  `FlightDeltaV` and IVA retry limits, KSA's `Waits.Until`.
* **The continuation holds no resources the core knows of.** A disconnect drops it, with no hook to
  release what it holds ([yielded-call-cleanup.md](../issues/yielded-call-cleanup.md)). Effects
  made by earlier steps stay.
* **Steps resume outside the time budget's fairness.** Parked requests run first in the next
  update.
* **A yielded call holds up its client.** The client's later requests wait behind it, in FIFO
  order. `ServerStatistics.DeferredCalls` counts yielded and over-budget calls together.

## Which Procedures Yield

Three kinds, by what the call does before it waits:

| Kind | Procedures | Stream of it |
| --- | --- | --- |
| **Act, then wait** for the game to settle. The effect happens in the first step | `Control.ActivateNextStage`, `Decoupler.Decouple`, `DockingPort.Undock`, `CrewMember.EVA`, `Control.Board`, `Control.ReleaseLadder`, `SpaceCenter.LaunchVessel`, `Editor.LaunchVessel`, `Editor.LoadVessel`, `SpaceCenter.Load`, `Quickload`, the `ActiveVessel` setter, `Camera.Mode` set to IVA, `WarpTo`, the `Debug` teleports (`SetOrbit`, `SetPosition`, ...), RPM `PressButton`, `ScanSat.Map`. KSA: `LaunchVehicle`, `Load`, `WarpTo`, `Vehicle.AddBurn`, `DuplicateVehicle`, `TakeScreenshot` | Repeats the action on every evaluation |
| **Wait** for a condition, with no effect | `AutoPilot.Wait`, `FlightDeltaV` waits, KSA `AutoPilot.Wait`, KFS `Computer.Wait` | Meaningless |
| **Read** a value the game computes over several updates | Kerbal Engineer Redux readouts (no simulation yet), `FlightDeltaV` figures (a run requested), KFS `Computer.ReadGlobal` | The intended use. The value arrives late |

Plus the core's own: `KRPC.HoldTick` waits for the next tick when this one was already held. In 1.0
`KRPC.WaitForPhase` is a yield by design ([tick-control.md](../design/synchronization/scheduling/tick-control.md)).

Setters yield too: `ActiveVessel`, `Camera.Mode`, and the `Debug` teleports.

## Contexts

| Context | Today | Problem |
| --- | --- | --- |
| A request of one call | Supported: the call takes several updates | None. This is what yielding was built for |
| A batch | Later calls run in the same update, while the yielded call is still pending | Order breaks. `[ActivateNextStage, vessel.parts]` reads the parts before staging settles. Two waits in one batch run side by side |
| `WaitForPhase` at a batch head (1.0) | Same as a batch | The design says the rest of the batch runs at the phase. `RequestContinuation` runs it at once |
| A call during a tick hold | Ends the hold, logs a warning | A lockstep loop that stages loses its tick without an error. 1.0 keeps this rule, reported only through the tick gap |
| A call at a phase (1.0) | Not defined | The next step resumes at `BeforeInput` today. A step yielded at `AfterInput` should resume at `AfterInput`, or the act-then-wait procedures settle at a different place in the tick each time |
| Paused, with `CallsWhilePaused` (1.0) | Resumes once a frame | Waits that count updates finish while no tick has run. `PartSeparation` settles in 10 paused frames |
| A procedure stream | Skips the update, resumes on the next | Right for the read kind. The act kind repeats its effect each time the chain completes |
| A stream of several phases (1.0) | Not defined | A step pending at one phase resumes at the next phase the stream runs at |
| `changesOnly = false` (1.0) | Not defined | An update with a pending step sends nothing, so "every evaluation sends an update" needs a qualifier |
| A reverse stream (1.0) | Designed as an error that ends it | The yielding setters are the vessel switch, the camera and the teleports. No control input yields |
| `RunFunction` | An error naming the pause | Staging, undocking and launching are what a function most wants to do. [yielding-procedures.md](../design/server-side-functions/yielding-procedures.md) designs deferred calls and resumable functions, after the split |
| A function stream or `AddEvent` | Ends with an error | A function over a KER readout fails where a procedure stream of the same readout works |
| A Python lambda of one call ([getter-setter-forms.md](../issues/getter-setter-forms.md)) | A function, so an error | Becomes a procedure stream, so the read kind starts working |
| Fire-and-forget (after the split) | A batch with no response | The batch rules apply. A failure in a later step reaches no one |
| `submit` and futures (after the split) | One request per call | A yielding call holds up the client's later requests. `submit(warp_to)` then `submit(read)` waits for the warp |
| Disconnect | Drops the continuation | Leaks resources (`ScanSat.Map`), leaves effects part done |
| Cancellation ([call-cancellation-and-deadlines.md](../issues/call-cancellation-and-deadlines.md)) | Not built | A yielding call is the main thing to cancel. Same leak and partial effects as a disconnect |

## Options

Each context needs one of three answers: support the yield, make it an error, or leave today's
behavior. An error needs no static knowledge, as `Expression` shows: catch the `YieldException`
where the context cannot honor it, and turn it into an error naming the context.

### Batches

| Option | Use cases served | Cost |
| --- | --- | --- |
| **A. Stop at the first yield.** Later calls run once it completes, in a later update | `WaitForPhase` at a batch head. `[ActivateNextStage, vessel.parts]` reads the new vessel. Matches "calls run in order" | The batch spans updates. Its later calls no longer share the first call's tick |
| B. An error when a yield is not the last call | Keeps a batch within one update, except at its end | Breaks `WaitForPhase` at a batch head, which then needs its own case |
| C. Today: run on, resume the yielded call alone | None found | Order breaks silently |

A is the only option that serves the scheduling design, since `WaitForPhase` is itself a yield.

### Holds

| Option | Use cases served | Cost |
| --- | --- | --- |
| **A. End the hold, as today.** The tick gap tells the program | A lockstep loop that stages now and then. It loses a tick, sees the gap, and carries on | The loss is silent unless the program checks |
| B. An error | A program learns at once that the call cannot run in a hold | Staging inside a lockstep loop needs the hold released first |
| C. Keep the hold across updates | None: a hold stops the tick a yield waits for | Deadlock until the timeout |

### Where a Step Resumes

| Option | Use cases served | Cost |
| --- | --- | --- |
| **A. At the phase it yielded at**, next occurrence | Act-then-wait procedures settle at a fixed place in the tick. A batch placed at a phase stays there | Parked work per phase, which the scheduling design already has for `WaitForPhase` |
| B. At `BeforeInput`, as today | No change to the core | A batch at `AfterInput` that stages finishes at `BeforeInput` |

D33 refines A: a step of a plain call runs where the connection's plain calls run, so it waits out
a pause unless the connection set `CallsWhilePaused`. Procedures that count updates count ticks
instead, through `KRPC.CurrentTick`, so a pause does not shorten a settle wait.

### Streams

| Option | Use cases served | Cost |
| --- | --- | --- |
| **A. Procedure streams keep resuming.** Functions, events and reverse streams stay errors | KER and delta-v readouts, the only kind worth streaming | A stream of the act kind repeats its effect, as it would with no yield |
| B. A yield is an error everywhere in streams | One rule | Breaks the readouts, which work today |

Under A, a stream with `changesOnly = false` sends an update per completed evaluation, and a step
pending at one of a stream's phases resumes at its next phase.

### Declared Yields

A procedure that may yield declares it, and the declaration is enforced at run time:

```csharp
[KRPCMethod (Yields = true)]
public IList<Vessel> ActivateNextStage ()
```

* **Declared per procedure.** A property declares each accessor apart, as the `ActiveVessel` and
  `Camera.Mode` setters yield and their getters do not: `[KRPCProperty (SetterYields = true)]`.
  The core's `WaitForPhase` and `HoldTick` declare it too.
* **An undeclared yield is an error.** `ProcedureCallContinuation` catches a `YieldException` from
  a procedure without the flag, and returns an error naming it. The in-game service tests then
  catch a missing flag, on any test that reaches the yielding path.
* **The flag is complete, not a hint.** Since an undeclared procedure cannot yield, a context that
  rejects declared procedures when the call is made needs no run-time yield handling.
  `AddReverseStream` and the function builder's `Call` can refuse a yielding procedure at once.
* **It reaches clients and docs.** `Procedure.yields`, a new field in the service definitions,
  additive on the wire. docgen marks the procedure as taking several ticks, and clientgen can put
  the same note in the stubs' doc comments.
* **Breaking for third-party services** whose procedures yield, which then fail until they add the
  flag. 1.0 may break services ([1.0 scope](../RELEASE_PLAN.md)).

**A static check is not practical.** The service scanner sees signatures and attributes through
reflection, not method bodies. Most yields are thrown in helpers shared by several procedures:
`PartSeparation.NewVessel`, KER's `ReadSimulation`, `FlightDeltaV.Read`, KSA's `Waits.Until`, and
lambdas built inside them. Finding them means a transitive call graph over IL, across service
assemblies, with false positives where a helper yields for only some callers. The run-time check
is exact for every path a test reaches.

**The gap is untested paths.** `WarpTo` yields only while a warp is under way, so a test that
never warps far leaves a missing flag unseen. The yielding procedures above each need a test that
yields.

## Recommendation

| Context | Answer |
| --- | --- |
| A request of one call | Supported |
| A batch | Supported, stopping at the first yield (Batches A) |
| A call in a hold | Ends the hold (Holds A) |
| A step's next update | Its own phase for a placed call, where plain calls run for a plain call (Resume A, refined by D33) |
| A procedure stream | Supported, resuming (Streams A) |
| A reverse stream, a function stream, `AddEvent` | An error, ending it. A declared procedure is refused when the stream is added or the function built |
| `RunFunction` | An error until [yielding-procedures.md](../design/server-side-functions/yielding-procedures.md) |
| Which procedures yield | Declared with `Yields`, enforced at run time, in the service definitions and docs |
| Disconnect and cancellation | A release hook on the continuation ([yielded-call-cleanup.md](../issues/yielded-call-cleanup.md)) |

The batch and resume answers are 1.0 work, inside the tick control PRs, since `WaitForPhase`
depends on both. The rest is today's behavior, written down and tested. D35 adds procedure
phases, and moves the services' own deferral to `Update` onto one core queue.
