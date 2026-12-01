# Cleanup: the KRPC service

Unit 5 of the [code cleanup sweep](../../design/code-cleanup.md), the second half of
`Service/KRPC`. It takes the items deferred to it: D6, F17 and G9 of [unit 3](core-service.md),
unit 3's review item of one stream helper for `KRPC.AddStream`, and E7 of
[unit 4](core-service-expression.md) for `Type.cs` and `KRPC.cs`.

**Status:** built on branch `cleanup-core-service-krpc`, 11 commits stacked on
`cleanup-core-service-expression` (unit 4, unmerged), not pushed. Ruled 2026-12-01. Gates pass
on 5c5d0f9a5; 753 in-game tests pass on 12 games: every client's non-slow doc examples, and
SpaceCenter's server side function, game scene and stream game state tests (2026-12-01).

## Scope

| In | Out |
| --- | --- |
| `core/src/Service/KRPC/` without `Expression*.cs` (1.8k lines); `core/src/Service/Messages/` for D6 only (0.7k) | `Expression*.cs`, `ExpressionTreePrinter.cs` (unit 4) |

The fold of D6 reaches into `core/src/Server/ProtocolBuffers/MessageExtensions.cs`, and F17 into
`ProcedureCallStream.cs` and `ProcedureSignature.cs`.

**Overlapping work.**

 * `inheritance-services` (84 commits behind `main`) adds `cls.Base` to `Messages/Class.cs`,
   `KRPC.GetServices` and `MessageExtensions`. After D6 it is one line in
   `ToProtobufMessage (ClassSignature)`.
 * `object-state` (parked) adds `GetObjectState` to `KRPC.cs`; `nullable-keys-and-set-elements`
   (parked) edits `Type.SetType` and `DictionaryType`, next to the E7 lines.
 * `encode-performance` (unpushed) edits the `ProcedureResult` overloads of `MessageExtensions`,
   outside the D6 overloads.

**Invariants.** `//core:test`, `//tools/krpctools:test` and the 14 service definition files
byte-identical. All pass on the baseline (b503f63c1).

## Rulings

Ruled 2026-12-01:

 * **D6.** `Messages.Services` carries the service signatures, and `MessageExtensions` builds the
   protobuf from them. The nine description classes go. `Services` stays public, as
   `extending/types.rst` documents it. Its undocumented `ServicesList` goes and its constructor
   becomes internal (against the recommendation, which was to keep it public as no services).
 * **F17.** An internal `[NotStreamable]` attribute on the four procedures; `ProcedureSignature`
   reads it into a flag that is not serialized.
 * **G9, B1.** Both as recommended.
 * **Bugs.** Both fixed in this branch, after the cleanup. `SetStreamRate` refuses NaN and
   negative rates. For the event, the first ruling (refuse a nullable function in `AddEvent`)
   was reversed after review: `If` and `While` accept a `bool?` condition, so an event does too,
   and a null now fails with "The function evaluated to null, which an event does not allow".
 * **Review (2026-12-01).** A conformance requirement for the refused rate, with the Python, C#
   and C++ setters fixed to store the rate after the call, as Java does. A rate below about
   1e-35 Hz, which overflows the delay, is recorded, not fixed.

## Findings

Ids are those of the two reviewers: A (the unit's files), B (cross-file and D6). Duplicates
merged.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A2 (E7) | `KRPC.cs` 298, 316, 341, 387; `Type.cs` 230, 235, 250, 263, 280-283, 301 | Defensive noise | Null checks on non-nullable RPC parameters, which `Services.CheckArgument` rejects first; the null tuple element cannot decode | Fix under unit 4's ruling; `TupleType` keeps its empty check; `TupleTypeWithANullElement` and the `CompileFunction (null)` assert go |
| A3 | `KRPC.AddStream`, `AddFunctionStream`, `Event.AddStream` | Duplication | `new Messages.Stream (Core.Instance.AddStream (CallContext.Client, s))` three times | Fix: one helper |
| A5 | `KRPC.GetServices` | Dead code | Eight `Documentation.Length > 0` guards; the signatures' documentation is never null and the messages default to empty | Fix, through D6 |
| A7 | `KRPC.GameScene` getter | Duplication | Ten `if ((scene & flag) != 0) return X` | Rejected at fix time: the table and its pair helper were longer, and the chain reads as one table; the test went in |
| A8 | `KRPC.GameScene` | Inconsistency | `System.InvalidOperationException` where the rest uses the mapped `KRPC.InvalidOperationException` | Fix: same wire error |

### Ruled

| Id | Where | Category | Finding | Ruling |
| --- | --- | --- | --- | --- |
| D6, B-D6 | Nine `Messages` description classes, `KRPC.GetServices`, `MessageExtensions` | Indirection | A copy layer between the signatures and the protobuf; every field a straight copy | Fix, constructor internal |
| F17, A4 | `ProcedureCallStream` | Wrong altitude | Four procedures refused by name | Fix: `[NotStreamable]` |
| G9, A1, B2 | `Type.Code`, `Service`, `Name`, `Types` | Duplication | The `IsA*` chain that `TypeSpec.Kind` replaced; `Types` guards what `Spec.Types` gives | Fix: switch on `Kind`; test the unsendable throw first |
| B1, A6 | `Type.ClassType`, `StructType`, the `ById` variants, `GetEnumeration`, `Services.GetExceptionTypes` | Duplication | The by-name and by-id lookup eight times | Fix: two generic helpers, messages kept |

## Bugs

 * **An event on a nullable boolean function** (from
   [core-service-expression-defects.md](../../issues/core-service-expression-defects.md)).
   Confirmed by `EventStreamTest.FunctionEvaluatingToNullIsAnError`, which pins the false error.
   Ruled: refuse in `AddEvent`.
 * **NaN and negative stream rates** (from
   [core-service-defects.md](../../issues/core-service-defects.md)). Ruled: refuse in
   `SetStreamRate`.
 * New, recorded in [core-service-defects.md](../../issues/core-service-defects.md): in KSA with
   no system loaded, `CallContext.GameScene` is `None` and `KRPC.GameScene` throws "Unknown game
   scene"; `GetStatus` reports protocol version 0 over a transport other than the message
   server, which its documentation does not say.

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on the unit's diff
(`cleanup-core-service-expression...HEAD`).

| Finding | Outcome |
| --- | --- |
| `GetTypeSignature`'s by-name overload lacked the `TypeSignature` constraint; a dead `using` in `ScannerTest` | Fixed |
| The event refusal disagrees with `If` and `While`, which accept a `bool?` condition | Ruled: accept, name the event in the null error |
| Clients store a refused rate; no conformance requirement for the refusal | Ruled: requirement added, three clients fixed |
| A tiny positive rate overflows the delay | Pre-existing, recorded |
| The changelog's rationale clause, the `GameScene` test's exception type, the `SetStreamRate` doc and protocol page | Fixed |
| Read `NotStreamable` through an `AttributeUtils` helper passed to the constructor | Rejected: the constructor read covers all five construction paths |
| A kind string derived from `T`; the event-return refusal folded into `Streamable` | Rejected: a type map for ten call sites; that refusal has its own message |
| `Code`, `Service`, `Name`, `MessageExtensions` and `SerializeType` each switch on `Kind` | Pre-existing |

**Wire.** The `GetServices` reply is byte-identical before and after D6 (106,530 bytes on the
test services, compared with a temporary dump test).

## Result

38 files, +416 -649 lines: core source +161 -509, tests and conformance +228 -135, clients
+3 -4. `KRPC.cs` went from 464 to 384 lines; nine `Messages` files are gone, and
`NotStreamableAttribute.cs` is new. One test commit came first: nothing read `KRPC.GameScene`
or `Type.Code` for a type that cannot be sent.

## Rejected

| Finding | Why |
| --- | --- |
| A shared base for the 15 exception classes | Public wire types; a base changes the public hierarchy |
| One-sentence summaries in `KRPC.cs` | The documentation is in the service definitions, an invariant; for the 1.0 rulings |
| `NoArguments.Create` | Found by name through `[KRPCDefaultValue]` |
| `KRPC.GameScene` through `GameSceneUtils` | One picks a scene by precedence, the other lists wire names |
| `GetStatus` reaching for `Server.Message.Client` | The fix adds a member to the public `IClient` |
| `GetClientID` beside `ClientInfo.Id` | One call |
| `Type.Service` beside `MessageExtensions`' per-kind service name | `MessageExtensions` is outside the unit |
| An empty `Services` read from `Services.Instance` by the encoder | Hides a global read in the encoder |
