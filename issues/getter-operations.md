# Server: a property getter that spans several ticks is an operation

**Status:** in progress, for 0.9, so that `NotReadyException` never ships. Getter operations and streams that run operations are built on the branch stacked on #1468; see [As Built](#as-built). Functions that run operations are separate work.

Operations (PR 0 of tick control, #1468) cover every procedure that spans several ticks but one kind. A method returns `Operation<T>`, and a setter is a `KRPCPropertySetter` method that returns `Operation`. A getter cannot be an operation, and the scanner rejects one (D36 in [operations.md](../design/synchronization/scheduling/operations.md)). A getter whose value the game computes a few ticks later throws `NotReadyException` instead (D39):

| Context | On `NotReadyException` |
| --- | --- |
| A plain call | Runs the getter again each tick, up to the tick limit the exception gives, then fails with a timeout error |
| A stream | Holds its last value |
| A server side function | Fails when evaluated |

The getters that throw it are the Kerbal Engineer Redux readouts, the SpaceCenter delta-V figures and KSA's `KFS.Computer.ReadGlobal`.

D39 kept these readouts as getters so that streams and functions can read them, as both refuse an operation. That is a limit of streams and functions as they stand, not of getters. A getter that only returns state is a convention: a getter can have side effects, and can need several ticks like any other procedure.

## Proposal

Revisit once both of these land:

* **Server side functions run operations** ([yielding-procedures.md](../design/server-side-functions/yielding-procedures.md)). A function over a readout fails today when the value is not ready, and would wait instead.
* **Streams run operations**, under the rules in [Streaming an Operation](#streaming-an-operation). A stream of a readout holds its last value today, and would keep doing so.

Then:

* **A getter that spans several ticks returns `Operation<T>`**, so every multi-tick procedure is an operation, with no second mechanism.
* **`NotReadyException` is removed**, and the readouts that throw it become operations.

## Questions

* **Streams of the act kind.** Ruled 2026-12-06: streams run every operation, so a stream of `WarpTo` repeats it. See [As Built](#as-built).
* **C# callers.** `FlightDeltaV.Read` and KER's `ReadSimulation` sit under many properties. No other service code reads the readouts, so the change stayed inside the two helpers.
* **The protocol.** `Procedure.operation` reports operations to clients in 1.0. A getter operation would be reported the same way.

## Streaming an Operation

Nothing in the core prevents a stream of an operation. Before #1468, `ProcedureCallStream` caught a `YieldException`, skipped the update and resumed the call in the next one. Once the call completed, the stream took its value and started a new call. #1468 refuses a stream of an operation, as a choice.

[yielding-calls.md](../analysis/yielding-calls.md) sorts multi-tick procedures in two kinds:

| Kind | Examples | Streamed |
| --- | --- | --- |
| Read | KER readouts, delta-V figures, `ReadGlobal` | Works, and the value lags by the ticks a run takes |
| Act | `WarpTo`, setting `Camera.Mode`, boarding, RPM `PressButton` | Repeats the action each time a run completes |

D39 moved the read kind to `NotReadyException`, which kept the readouts streamable. Every operation left is the act kind, so the refusal costs no stream in use.

The repeated action is a weak reason to refuse. A stream of a plain getter with side effects already repeats them in every update. A stream of an operation repeats them once per run.

Rules for a stream of an operation:

* **Runs.** Each update advances the current run. The update after a run completes starts the next one.
* **Value.** The stream holds its last value while a run is in progress, as a held stream does.
* **Removal.** Removing the stream, or the client disconnecting, disposes the run, which runs its `finally` blocks.
* **Phases (1.0).** A step pending at one of the stream's phases resumes at its next phase.

With these rules a getter operation is streamable, and `NotReadyException` goes. Whether streaming the act kind makes sense is up to the procedure's author, as it is for a plain getter with side effects.

## As Built

Rulings of 2026-12-06, built on the branch stacked on #1468:

| Question | Ruling |
| --- | --- |
| Form of a getter operation | The property's type is `Operation<T>`, and clients see `T`. Such a property has no set accessor; its setter is a `KRPCPropertySetter` method taking `T` |
| Which operations streams run | Every operation. `KRPC.HoldTick` and `KRPC.NextTick` are marked `NotStreamable` |
| A run that times out in a stream | Ends the stream, as any error does |

* Streams follow the four rules above. A rate-limited stream starts a run only when its rate allows.
* `NotReadyException` is removed. `Operation.Return` builds an operation that returns a value at once, for the editor path of the stage figures.
* The KER readouts, previously waiting with no limit on `main`, time out after 1000 ticks.
* Functions refuse a getter operation when built, so a function over the delta-V or KER readouts fails until functions run operations.

Open: `NotStreamableAttribute` is internal to the core, so a third-party service cannot keep a stream from repeating its action.
