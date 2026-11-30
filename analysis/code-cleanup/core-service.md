# Cleanup: the Service layer

Unit 3 of the [code cleanup sweep](../../design/code-cleanup.md). It also takes in the item unit 2
deferred: `TypeUtils.SerializeType` repeats the `IsA*` chain that `MessageExtensions` replaced
with a switch on `TypeSpec.Kind`.

**Status:** audited and verified on branch `cleanup-core-service`, stacked on
`cleanup-core-server-transports` (unit 2, unmerged). Ruled 2026-11-30.

## Scope

| In | Out |
| --- | --- |
| `core/src/Service/{Attributes,Messages,Scanner}` (3.0k lines), the top-level `core/src/Service/*.cs` (5.0k) | `core/src/Service/KRPC` (units 4-5), `core/src/Service/StdLib` |

At 8.0k lines the unit sits at the split threshold; the design doc sized it as one unit (~9k).

**Overlapping work.**

 * `inheritance` (and `inheritance-part-modules`, `inheritance-services`, 13 commits behind
   `main`) adds about 400 lines to `Scanner.cs`, rewrites 130 of `ServiceSignature.cs`, and adds
   to `TypeUtils.cs` (+95), `Services.cs` (+61), `ClassSignature.cs`, `ProcedureSignature.cs`,
   `Messages/Class.cs` and the scene check in `Services.Invoke`/`ExecuteCallInto`. It rebases
   onto the cleanup (rule 8). Several findings move toward its shape (A5, A9).
 * `nullable-keys-and-set-elements` (parked) touches `Position.cs`, `TypeSpec.PositionsOf` and
   `TypeUtils`; `object-state` (parked) touches `ObjectStore.cs`.
 * Planned work: [function-stream-pause.md](../../issues/function-stream-pause.md),
   [function-scene-check-exception.md](../../issues/function-scene-check-exception.md) and
   [events-with-values.md](../../issues/events-with-values.md) change `FunctionStream`,
   `EventStream` and `Services.CheckExpressionAvailable`. No finding changes their plan.

**Invariants.** `//core:test`, `//tools/krpctools:test`, `bazel run //:update-goldens` leaving no
diff, and the 14 service definition files byte-identical. All pass on the baseline (76795970bc).

## Rulings

Ruled 2026-11-30, every recommendation taken:

 * **API.** The undocumented public members used only by core and its friends become internal.
 * **Call path.** One call path, `StreamContinuation` folded into `ProcedureCallStream`, one
   handler class, `Stream.Result` get-only.
 * **Scanner.** `SerializeType` and `IsAValidType` on `TypeSpec.Kind`; validation once, at the
   scanner boundary; an internal interface on the four type attributes; a `TypeSignature` base.
 * **Larger.** `TypeUtils.cs` and `GetServices` split; structured scanner errors. The `Messages`
   copy layer (D6) and the value walker (B4) go to the `KRPC` service unit.

## Findings

Ids are those of the seven reviewers: A (`Scanner.cs`, `ServiceSignature.cs`), B (the other
signatures, attributes), C (`TypeUtils`, `TypeKind`, `Enumerations`), D (`TypeSpec`, `Messages`,
documentation), E (`Services`, handlers, problems, game state), F (streams, continuations,
`ObjectStore`, exceptions), G (cross-file). Duplicates merged.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A1, F11, G1 | `Scanner.CurrentAssembly`, `ServiceException.Assembly` | Dead code | Set in seven places to feed a property nothing reads | Fix |
| F11, D7 | `ServiceException`, `DocumentationException` | Dead code | Unused constructors of internal exceptions | Fix, under unit 1's D6 rule |
| A2 | `Scanner.GetServices` | Duplication | The enumeration, structure and exception loops are one loop three times; `ContainsKey` then the indexer five times | Fix: one generic helper, `TryGetValue`; error text and order kept |
| A6 | `ServiceSignature.AddClass*` | Dead code | `cls` always `classType.Name`; `ValidateIdentifier (cls)` repeats `AddClass` | Fix |
| A7 | `AddClassMethod`, `AddClassProperty` | Inconsistency | `ArgumentException` where the extension adders use `CheckClassExists` | Fix: `CheckClassExists`; neither throw is reachable |
| A8 | `AddClassMethod` | Duplication | The `new ProcedureSignature` call written for each branch | Fix |
| A9 | `AddClassExtensionMethod`, `AddClassExtensionProperty` | Duplication | Both compute scene, deprecation, docs and handler for an 11-parameter `AddExtensionProcedure` | Fix: computed inside; `inheritance` makes the same move |
| A10 | `ServiceSignature` constructors | Duplication | Five dictionary initializations twice | Fix: initialized at their declarations |
| A12 | `Scanner.HandleError`, `TypeContext` | Duplication | The "In context: " prefix twice; `Name ?? type.Name` twice | Fix |
| B1, G11 | Eight `Serialize` methods | Duplication | The deprecation block eight times | Fix: one helper, key order kept |
| B5, C8, D2, D10, E6, E8, E12, F9, F13, F14 | Comments across the unit | Comment smell | Wrong or copied summaries ("Documentation for the procedure" on an enum, "set" on `IsASetCollectionType` says list, `ClassMethodHandler` names a guid), nine cloned `// Note: ... AttributeUsage` lines and nine `// Validate the identifier.`, an orphaned `<summary>` over the argument buffers, `GameState` remarks as design rationale, "whatever", "it's", "explicity" | Fix; exception and log texts kept |
| C5 | `TypeUtils.GetStructFieldType`, `GetStructFieldNullable` | Dead code | An unwrap and a nullable arm that `IsAValidType` and `TypeSpec.Build` already do | Fix |
| C6, G15 | `TypeSpec` constructor | Duplication | Re-aggregates `Enumerations.Mask` | Fix |
| D1, G14 | `TypeSpec.Equals`, `GetHashCode` | Bypassed mechanism | Hand equality with `*31` | Fix: `Equatable<TypeSpec>`, `Hash.Of`; no non-null `==` on specs in core or KSA |
| D3, D4 | `Messages.ProcedureCall`, `Messages.Error` | Duplication | Short constructors repeat the long ones | Fix: chain |
| D5 | `MessageExtensions.ToProtobufMessage (Procedure)` | Inconsistency | `ReturnType != null` beside `HasReturnType` | Fix |
| D9 | `DocumentationUtils.FormatPropertyCref` | Duplication | One attribute test in three branches | Fix |
| E2, G5 | `Services.GetArguments`, `SetArguments` | Duplication | The three argument checks and messages twice; `GetArguments` returns an array its one caller drops | Fix: one check, `CheckArguments` returns void; message texts kept |
| E3 | `Services.GetServiceSignature (call)`, `GetProcedureSignature` | Indirection | Id to name to signature; an unreachable "not found" branch | Fix: signature from the id maps, messages kept |
| E4 | `Services.HandleException` | Dead code | `mappedType ?? exn.GetType ()`: the mapping never returns null | Fix |
| E5 | `CheckExpressionAvailable`, `NullArgumentException` | Defensive noise | Null checks on a constant compiled into the expression | Fix |
| E11 | `GameState.Settled` | Inconsistency | A hand backing field beside auto properties | Fix |
| E13 | `BrokenProcedures.Find (IEnumerable)` | Indirection | One caller | Fix: inline |
| F1, F3, F15 | `StreamContinuation.Run`, `ProcedureCallContinuation` constructor, `ProcedureCallStream` fields | Dead code | An unused `Run`; two identical catches; a field read only in the constructor | Fix (F1 folds into F2 if ruled) |
| F5 | `RequestContinuation.Calls` | Indirection | A list and a read-only wrapper per read, for a Debug log | Fix: `IList` over the array or the single call |
| F6, G16 | `Event` constructors | Duplication, dead code | The registration three times; `client` and `streamId` never read | Fix: one helper; `KRPC.AddEvent` uses it |
| F12, G2 | `ObjectStore.GetObjectId` | Dead code | Only tests call it | Fix: tests use the id `AddInstance` returns |
| F16 | `EventStream` | Duplication | `HasValue && (bool)Value` twice, `Sent` repeats the base, two constructors for one optional flag | Fix |
| G17 | `Services`, `KRPC/Type.cs` | Duplication | The by-name service lookup and its message twice | Fix: `GetServiceSignature (string)` |

### Rulings needed

| Id | Where | Category | Finding | Risk |
| --- | --- | --- | --- | --- |
| A11, B3, C7, E9, E10, F7, F9, G13 | Signature constructors and `Add*`, `Scanner.GetMappedExceptionTypes`, `Enumerations`, `IProcedureHandler`, `ProcedureParameter`, `ProcedureSignature.Handler`, `Stream`, `YieldException.UntypedValue`/`CallUntyped`, `ServiceProblems.Failure`/`Errors`/`Warnings`, `Services` id maps, `TypeSpec.Join`/`WithNullable`/... | Build smell | Public, undocumented, used only by core and its friends. Stay public: signature properties (`transports.rst`, KSA gRPC), `ServiceSignature.Serialize` and `Scanner.GetServices` (ServiceDefinitions), `ProcedureKind`, `TypeKind`, `TypeSpec`'s read members, `Event`, `YieldException<T>` | api |
| C1, C2 | `TypeUtils.SerializeType`, `IsAValidType`, `IsAValueType` | Duplication | Unit 2's deferred item: a second classification of the type; `IsAValidType` parallels `KindOf` | structural |
| E1, F4, G4, F2 | `Services.ExecuteCall` (3) and `ExecuteCallInto` (3), `ProcedureCallContinuation.Run`/`RunInto`, `StreamContinuation` | Duplication, indirection | Two copies of the call path, one returning a result, one filling one; a one-user wrapper whose re-run guard cannot fire | structural |
| E7, G6 | `ProcedureHandler`, `ClassMethodHandler`, `ClassStaticMethodHandler`, `IProcedureHandler` | Duplication | Three handlers with one body; the interface has one implementation family and no seam | structural |
| F8 | `Stream.Result` setter | Dead code | Only the test streams use it; production streams write in place | structural |
| C3, G7, A3 | `TypeUtils.Get*GameScene`, `Get*ServiceName`, `GetServiceId`; `Scanner` | Defensive noise | Every getter validates again; a struct is checked three times per scan and at run time on each encode | structural |
| G8, C4, A2 | The four type attributes, `GetTypeId`, `Get*ServiceName`, the placement check | Duplication | Four attributes with `Service` and `Id`, dispatched by hand in five places; the placement check copied four times | structural |
| B2, B6, A5 | `ClassSignature`, `StructSignature`, `EnumerationSignature`, `ExceptionSignature` | Duplication | Seven shared members, constructors fed what they could read; class scene recomputed four times | structural |
| C9, G19, A4 | `TypeUtils.cs` (1.2k lines), `Scanner.GetServices` (160 lines) | Oversize | Predicates, attribute reads, 450 lines of validation and serialization in one file | structural |
| D6, G10 | `Messages.{Service,Procedure,...}` (nine classes), `KRPC.GetServices` | Indirection | A copy layer between the signatures and the protobuf | structural |
| G12 | `ServiceProblems.Split`, `Scanner.HandleError` | Wrong altitude | Problems parse back the "In service X, ..." text the scanner built | structural |
| B4 | `ParameterSignature.CheckEnumerationValues`, `Expression.CheckNoNulls` | Duplication | Two walks of a value by its spec | structural |

## Deferred

| Id | To |
| --- | --- |
| F17 | `ProcedureCallStream` names four `KRPC` procedures that cannot be streamed: the `KRPC` service unit |
| G9 | `KRPC/Type.Code` and `Service`/`Name` repeat the `IsA*` chain: the `KRPC` service unit |
| D6, G10 | The nine `Messages` description classes, a copy layer filled by `KRPC.GetServices`: the `KRPC` service unit (ruled) |
| B4 | One value walker for `ParameterSignature.CheckEnumerationValues` and `Expression.CheckNoNulls`: the `KRPC` service unit (ruled) |

## Bugs

Recorded in [core-service-defects.md](../../issues/core-service-defects.md), not fixed here. The
scene error of a server side function is already
[function-scene-check-exception.md](../../issues/function-scene-check-exception.md).

## Rejected

| Finding | Why |
| --- | --- |
| D8: `TryResolveMember`'s `GetMethod` with a filtered fallback | Rule 4 needs a test of an overloaded name first, and an overload in the shared test service breaks nine tests that look the method up by name (it also confirmed the cref bug, recorded) |
| F10: unused `RPCException` constructors | `RPCException` is documented service-author API (`attributes.rst`) |
| G18: `GameSceneUtils.Serialize` through `Naming.UpperSnakeCase` | The wire names are a fixed list; the explicit table reads as one |
| F5, larger: drop the single-call case of `RequestContinuation` | Avoids two allocations per request on purpose |
| G11, first half: resolve crefs in one helper | `DocumentationExtensionsTest` relies on raw crefs from non-kRPC types; it moves eight calls to twelve |
| Shared base for `KRPCProcedure`/`Method`/`Property` attributes | Sealed, documented attributes, a few lines saved |
| `path ?? new Position[0]` in attributes | A `params` argument can be an explicit null |
| The 12-parameter `ProcedureSignature` constructor | Every argument used |
| `ExceptionSignature.MappedType` empty sentinel | Asserted, and the `Messages.Exception` form |
| Three id checks in `Scanner` | Different contexts, messages and removal keys |
| `CheckServiceNames` into `CheckNames` | Different error text |
| `RemoveMembersOfMissingClasses` | A no-op on `main` that `inheritance` depends on |
| `AddPropertyProcedure` with `AddClassPropertyMethod` | Handler, id, scene and mod rules all differ |
| `Validate*` in `ServiceSignature.Add*` | Entry points the tests call directly |
| Dropping validation from `Get*ServiceName` alone | Run-time callers would see a different error; part of the G7 ruling |
| Two struct field caches | Validation needs the fields before a spec can be built |
| `IsHeld (Exception)` and `IsHeld (Error)` | Two inputs: a thrown exception and an encoded error |
| `CheckExpression*` public on internal `Services` | Found with `GetMethod (nameof ...)`, public only |
| `FunctionStream` encoding on its own | It must encode before deciding to reset the result |
| `ObjectStore.Sweep` catch-and-log | One instance must not stop the sweep (commented) |
| `Messages` types internal | RasterPropMonitor and KSA gRPC use them |
| `StreamUpdate.Results` as `List<T>` | The allocation-free per-tick path |
| `KRPCDefaultValueAttribute.Value` through `GetMethod` | Documented attribute, once per parameter at scan time |
| `MessageExtensions.SetTypeIds` beside `GetTypeId` | Commented rule: ids stay 0 for a service that did not load |
| `TypeKind`, `ProcedureKind`, `Position.cs` | Clean; KSA uses the enums |
