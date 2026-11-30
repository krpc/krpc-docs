# Cleanup: core utilities (pilot)

The pilot unit of the [code cleanup sweep](../../design/code-cleanup.md).

**Status:** built and reviewed on branch `cleanup-core-utils`, 13 commits, not pushed. Gates pass on
98c95f593e (2026-11-30). In game, after the restructure: 514 of 518 passed on 12 games across every
`ModAPI` integration's tests and SpaceCenter server side functions, 3 skipped, and the known SCANsat
`test_state_out_of_range` flake passed on rerun (2026-11-30).

## Scope

| In | Out |
| --- | --- |
| `core/src/Utils/*.cs` (2.3k lines), `core/src/Configuration.cs` (526) | `core/src/IO/Ports` (2k): imported from Mono and kept close to upstream (its `.editorconfig`) |

**Overlapping work.** The inheritance stack edits `ModRequirement.cs`, `Reflection.cs` and
`Equatable.cs`; findings there avoid its hunks. `ksa-kitten-engineer-redux` edits
`Configuration.cs`, but sits 419 commits behind `main` and needs a full rebase anyway.

**Invariants.** `//core:test`, and the 14 service definition files byte-identical.

## Rulings

 * **API.** Members the docs site documents stay: `ModAPI`, `ModBinder` (`Bind`, `Type`,
   `Require`), `Hash.Of`/`And`, `Equatable`. Undocumented public members with no user in the repo
   may go, or become internal.
 * **Events.** `EventHandlerExtensions` goes; its callers use `?.Invoke`.
 * **Structural.** All three proposed: `MemoryStream` for `DynamicBuffer`, the allowed origins
   warning moved to the protocol layer, and the `Assembly-CSharp` skip deleted.

## Findings

Ids are those of the three reviewers: A (reflection files), B (the rest and `Configuration`),
C (cross-file). Duplicates merged.

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A1, C1 | `Accessor.MemberType` | Dead code | Test-only | Fix: delete |
| A2, C2 | `Accessor.Missing` public overloads | Dead code | Test-only; the stored message is never read | Fix: delete, store no message |
| A3, C3 | `MemberBinder (string, string)` | Dead code | Test-only constructor | Fix: delete |
| B13, C4 | `Hash` equality members | Dead code | No `Hash` value is ever compared | Fix: delete, keep `GetHashCode` |
| C5 | `ModBinder.Name`, `Assembly`, `ModAPI.AssemblyName`, `ModRequirement.Alternatives` | Dead code | Public, read only inside core | Fix: internal |
| A10 | `Reflection.*With (inherit)` | Dead code | Parameter never passed | Fix: delete |
| B14 | `EventHandlerExtensions` | Indirection | `handler?.Invoke` | Fix: delete, ~40 callers |
| B1, B2, C14 | `DynamicBuffer` | Variant of a BCL type | A reduced `MemoryStream`; dead `offset` parameter | Fix: `MemoryStream` |
| B3 | `Equatable` `!=` | Duplication | Repeats `==` | Fix |
| A4, C7 | `MemberBinder.Field`, `ReadOnlyField` | Duplication | Identical but for the setter | Fix |
| A7 | `Accessor.Setter`, `StaticSetter` | Duplication | Same assign sequence | Fix |
| A8, C6 | Missing type and member messages | Duplication | One phrase built in five places | Fix |
| A11, C15 | `Reflection.AllTypes`, `GetUnloadableAssemblies` | Duplication | Same assembly loop | Fix |
| B8 | `Configuration` server lookups | Duplication | Three hand loops by id | Fix |
| A5 | `Accessor.Constructor` | Wrong altitude | Null type guarded by its one caller | Fix |
| A6 | `Accessor.ReadOnlySetter` | Defensive noise | Redundant null check | Fix |
| A9 | `ModAPI.NotReadyReason` | Defensive noise | `IsAvailable` checked by both callers | Rejected in review: the guard keeps a later caller from running `NotReady` on stub bindings |
| B9 | `Configuration.Server.Create` | Wrong altitude | Parses allowed origins only to warn | Fix: `ProtocolDescriptor` warns, with the same message |
| A12 | `Reflection` `Assembly-CSharp` skip | Dead branch | Predates the `CanDeclare` filter | Fix, check the scan in game |
| B4, B5, B6, B7 | `DocumentationExtensions` | Bypassed mechanism, indirection | Hand get-or-add, enumerator loops, `newindex` equals `j`, one-use wrapper | Fix |
| C13 | `DocumentationExtensions` | Wrong altitude | One user, in `KRPC.Service` | Fix: move beside `DocumentationUtils` |
| B10, B11 | `Logger` | Inconsistency | Hand properties; `[Flags]` on an ordinal enum | Fix |
| B12 | `Logger.Enabled` | Dead setting | TestServer sets it | Rejected: a tool uses it |
| B15, B16 | `Text` | Allocation, parameter shape | Encoding per call; `ref` used as `out` | Fix, tests first |
| B17, C8 | `ExponentialMovingAverage` | Dead default, bypassed mechanism | Default never used; hand tick conversion | Fix |
| C16 | `Configuration` | Build smell | Redundant `using` alias | Fix |
| B18, A13 | Several | Comment smell | Typos, missing unit, signature-restating summaries | Fix, the `Reflection` lines beside the inheritance hunks included (rule 8 as revised) |

### Deferred to later units

| Id | Where | Unit |
| --- | --- | --- |
| B19, C11 | `Expression.CombineHashes`, `TypeSpec` equality: use `Hash`, `Equatable` | `core/src/Service` |
| C9, C10 | Hand get-or-add and get-or-default in HTTP, Scanner, TypeUtils, Expression, StreamUpdateMessage | `core/src/Server`, `core/src/Service` |
| C12 | `IClient : IEquatable`: four transports hand-roll identity equality. Public transport API | `core/src/Server` |
| C (later) | Accessor bypasses in KSA services; Encoder tuple accessors by `Invoke`; per-field `Naming.SnakeCase` in the HTTP codec; `MainWindow` version string | Their units |

### Bugs

Recorded in [core-utils-defects.md](../../issues/core-utils-defects.md), not fixed here.

### Rejected

| Finding | Why |
| --- | --- |
| `DictionaryExtensions.GetValueOrDefault` duplicates the BCL | net472 has no such method on `IDictionary` |
| Null checks in `DictionaryExtensions` | They set the public exception type |
| `ModBinder.Require` has no production caller | The documented mechanism, tested |
| `ModAPI.MissingMembers` looks write-only | `tools/TestingTools` reads it |
| `IModAssemblies` has one implementation | Core cannot reference KSP's loader; the tests fake it |
| `MemberBinder.Method (Type, string)` invokes by reflection | The delegate type is only known at run time |
| Exception `Mod` properties unread | An exception carries its data |
| `Equatable.Equals (object)` null check | The inheritance stack needs it |
| `GameObjectState` out of `Utils` | Touches ~150 files for no gain |

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on the branch diff.

| Finding | Outcome |
| --- | --- |
| `List.Find` and `FindIndex` lambdas allocate on each call, and the server windows look up protocols and servers every frame | Fixed: plain loops |
| The exception message helpers mirrored three members across two classes | Fixed: each exception overrides `Message` |
| Repeated `(int)` casts of `MemoryStream.Length` | Fixed: one local |
| Logging every invalid setting through `ProtocolDescriptor.Errors`, tried as a general fix for B9, doubled the serial flow control warning and lost "allowing none" | Reverted to the allowed origins warning |
| `NotReady` as `protected internal` in place of `NotReadyReason` | Rejected: friend assemblies must then override it as `protected internal` (CS0507) |
| Move `Accessor.Missing` and `IsMissing` into `MemberBinder`; fold `ModTypeMissingException` into the member exception | Rejected: public API, and KerbalEngineerRedux calls `IsMissing` |
| Removed public members need a changelog entry | Rejected by the user: undocumented members were never meant for third parties |
| One helper for the two UTF-8 checks in the WebSockets connection | Deferred to the `core/src/Server` unit |

## Result

37 files, +414 -495 lines: source +233 -395, tests +172 -100. Two test commits came first:
`Text` had no tests, and no test read a WebSockets text fragment in parts.

## Restructure

Added on the user's request after the pilot, on the same branch:

| Move | Namespace | API |
| --- | --- | --- |
| `CallWait`, `FrameBudget` | `KRPC` to `KRPC.Scheduling` | Internal, no change |
| `ModAPI`, `ModBinder`, `MemberBinder`, `Field`, `ModRequirement`, `IModAssemblies`, the two missing-member exceptions | `KRPC.Utils` to `KRPC.Mods` | Documented: a **Breaking:** entry, the mods docs page updated. The types are new in v0.8.0 |

`Accessor`, `Reflection` and the general helpers stay in `KRPC.Utils`. `GameObjectState` stays,
as it has 131 users.
