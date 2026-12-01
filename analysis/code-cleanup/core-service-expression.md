# Cleanup: the expression builder

Unit 4 of the [code cleanup sweep](../../design/code-cleanup.md), the first half of
`Service/KRPC`. It takes ruling B4 of [unit 3](core-service.md): one value walker shared by
`ParameterSignature.CheckEnumerationValues` and `Expression.CheckNoNulls`. It also takes the
pilot's deferred items for `Expression` (B19, C9): `CombineHashes` through `Hash`, and the hand
get-or-add caches. Unit 3's D6 (the `Messages` copy layer), F17 and G9 stay with unit 5, the
`KRPC` service.

**Status:** built on branch `cleanup-core-service-expression`, 26 commits stacked on
`cleanup-core-service` (unit 3, unmerged), not pushed. Ruled 2026-12-01. Gates pass on
b503f63c1; 753 in-game tests pass on 12 games: every client's non-slow doc examples, and
SpaceCenter's server side function, game scene and stream game state tests (2026-12-01).

## Scope

| In | Out |
| --- | --- |
| `core/src/Service/KRPC/Expression*.cs` (6.3k lines), `ExpressionTreePrinter.cs` (434) | The rest of `core/src/Service/KRPC` (unit 5) |

**Overlapping work.**

 * `inheritance-services` (84 commits behind `main`) adds about 100 lines to `Expression.cs`:
   class bases in `BuildCall`, `Cast`, `IsInstance` and `Downcast`. It rebases onto the cleanup
   (rule 8). B9 splits `BuildCall`, which its hunk edits.
 * `nullable-keys-and-set-elements` (parked) edits `CheckNoNulls` and `Expression.Values.cs`. The
   B4 walker visits dictionary keys, which that branch needs.
 * Planned: [function-loop-timeout.md](../../issues/function-loop-timeout.md) instruments the
   loops in `Expression.Statements.cs`;
   [yielding-procedures.md](../../design/server-side-functions/yielding-procedures.md) and
   [server-side-arbitrary-expressions.md](../../design/server-side-functions/server-side-arbitrary-expressions.md)
   extend the builder. No finding changes their plans; step 7 checks the names they cite.

**Invariants.** `//core:test`, `//tools/krpctools:test` and the 14 service definition files
byte-identical. All pass on the baseline (b7538381e). The printer goldens in
`ExpressionTreePrinterTest` and the clients' expression tree tests pin the tree shapes.

## Rulings

Ruled 2026-12-01:

 * **Structural.** All three groups as recommended: the shared helpers (tuple rebuild, empty
   collections through `Type`, `CheckNulls` without its flag, the statement markers as fields),
   the long method splits (`BuildCall`, `PrintNode`), and the dead element-spec null branches.
 * **Null arguments (E7).** The `ArgumentNullException` checks on non-nullable RPC parameters go:
   `Services.CheckArgument` rejects the null before the call, so only direct C# callers reach
   them. Checks on `[KRPCNullable]` parameters and on null elements stay. Against the
   recommendation, which was to keep them.
 * **File split (F6).** The type joining and widening helpers move into `Expression.Types.cs`.
 * **`Check` and `Compile` (G10).** Stay separate calls; only `GetValidReturnType` becomes void.

## Findings

Ids are those of the seven reviewers: A (`Expression.cs` 1-1000), B (1000-1750), C (1750-2569),
D (`Collections`), E (`Statements`, `Mutation`, `Exceptions`), F (`Values`, `Strings`, the
printer), G (cross-file). Duplicates merged.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A5, B5, C9, D1, F3, F4, G2, E1 | About 27 `typeof (Expression).GetMethod (name, Static \| NonPublic)` lookups | Duplication | `CollectionHelper` does it for one type argument; `Values.cs` looks up `"CreateDictionaryHelper"` by string; that helper alone names its type parameters `Key`, `Value` | Fix: one `Helper (name, params types)`, `nameof` throughout |
| A3, B2, F8, G7 | `Constant`, `ConstantNull`, `GroupByHelper`, the printer's three id maps | Bypassed mechanism | Hand get-or-add | Fix: `GetOrAdd`; ids still number by first appearance |
| B1, G11 | `CombineHashes` | Bypassed mechanism | The arithmetic of `Hash` written again | Fix: `Hash.Of`/`And`; hashes are in-process only |
| A4, B7, F2, G3 | `Nullable.GetUnderlyingType (t) ?? t` eight times, `NullableValueType` beside direct calls | Duplication, inconsistency | `NonNullableType` exists | Fix: the two helpers everywhere |
| A2 | `ContainedNoMoreNullable` | Duplication | A copy of the loop in `TypeSpec.IsNoMoreNullableThan` | Fix: on `TypeSpec` |
| A6, C1 | Seven binary operator preambles; `Not`, `Negate` | Duplication | `CheckOperands`, two locals, two unwraps, each time | Fix: `Operands` and `Operand` helpers; `ConditionalAnd`/`Or` keep no promotion |
| A7 | `GetValidReturnType` | Dead code | Every caller drops the type | Fix: void |
| A8, C5 | `PromoteNullableOperands`, `UnwrapNullable`, `ThrowAs` | Defensive noise | Null guards after the callers' checks | Fix: delete |
| A9, D11, G1 | 30 helpers found by `GetMethod (NonPublic)` | Build smell | `internal` with no user outside the class; siblings are private | Fix: private |
| A10 | `Expression` constructors | Duplication | Two where one optional parameter does | Fix |
| B3 | `CheckArgumentValue`, the missing argument text | Duplication | Copies `Services.CheckArgument` and `MissingArgument` messages; the exception types differ | Fix: share the message builders |
| B4 | `BuildMethodCall` | Indirection | `LinqExpression.Call` takes a null instance | Fix: inline |
| B8, B10 | `CopyOf`, `ValueEquals` | Dead code | A check `Widen` makes; `GetType` twice | Fix |
| C2, C4 | Three typed number constants; the integer test twice | Duplication | | Fix: `NumberConstant`, `IsIntegerType` |
| C3 | `ConvertElement` | Duplication | Two consecutive widen-or-throw blocks with one message | Fix: one block that picks the widener; test both first |
| C6, D5 | `AdaptFunction`, six "function of each value" prologues | Dead parameter, duplication | The position is always "A value given to the function" | Fix: a constant, one `ElementFunction` helper |
| C7, C10 | `ForEach`'s interface cast, `IsALazySequence` | Duplication, dead code | `AsCollectionInterface` exists; a conjunct the generic checks cover | Fix |
| D3, D4, D6, D7 | Set operations, `Where`/`All`/`Any`, `MinBy`/`MaxBy` wrappers, `SequenceOf` bypassed | Duplication, indirection | One body per family | Fix; messages kept |
| D10 | `Get` on a list | Dead code | `ConvertElement` of an `int` to `int` | Fix |
| D12 | The "Reshaping" section | Comment smell | Restates the remarks, and misplaces `Concat`, `OrderBy` | Fix |
| E2, G6 | `BindReturns`, `Conditional`, `CommonSpec` | Duplication | The spec join folded by hand three times | Fix: `CommonSpec` over specs |
| E3 | "A value of a list", "A value of a dictionary" | Inconsistency | Literals beside position constants | Fix: constants |
| F5 | `CommonType (IEnumerable<Type>)` | Inconsistency | Returns null where its overloads throw | Fix: `FindCommonType`, as `FindCommonNumericType` |
| F7 | `OrdinalStringCall`, `TrimCall` | Inconsistency | RPC names as literals, or built from the method name | Fix: `nameof` |
| F9, F11 | Printer member names, sub-headers | Duplication | Five `FormatType (...) + "." + Name` | Fix |
| G5 | `StringOperand` | Duplication | Repeats `NotNullOperand` | Fix |
| G8 | `NotNull`, `NotNullValue`, `DecodeArguments` | Duplication | One message built three times | Fix |
| G9 | Tuple items read by `"Item" + i` | Duplication | Five readers | Fix with B4: one helper in `TypeUtils` |

### Ruled

| Id | Where | Category | Finding | Ruling |
| --- | --- | --- | --- | --- |
| B4 (unit 3), G-B4 | `ParameterSignature.CheckEnumerationValues`, `Expression.CheckNoNulls` | Duplication | Two walks of a value by its spec | Fix: `TypeSpec.VisitValues`, keys visited (no change: a key is never null or an enumeration) |
| B6, C8, G4 | `CopyOfTuple`, `WidenTuple`, `CreateTuple` | Duplication | Two tuple rebuilds, three `Tuple.Create` lookups | Fix |
| F1 | `CreateEmptyList`, `Set`, `Dictionary` | Duplication | Repeat the checks and messages of `Type.ListType`, `SetType`, `DictionaryType` | Fix |
| A1 | `CheckNulls (topLevel)` | Wrong altitude | One caller passes `false`, the same as a nullable target | Fix |
| E1 | Statement markers | Duplication | Looked up per call, matched by name in three visitors | Fix: fields, matched by identity; test `ReturnNothing` in a void function first |
| B9 | `BuildCall` | Oversize | 128 lines, two passes over parallel arrays | Fix |
| F10 | `PrintNode` | Oversize | 185 lines | Fix: `PrintMemberInit`, `PrintTry` |
| D8, D9, E4 | Element spec and collection null branches | Defensive noise | Unreachable after the generic type checks | Fix |
| E7 | About 60 `ArgumentNullException` checks | Defensive noise | `Services.CheckArgument` rejects a null first | Fix (ruled against the recommendation) |
| F6 | Type joining and widening helpers in `Expression.cs` and `Values.cs` | Wrong altitude | One family in two files | Fix: `Expression.Types.cs` |
| G10 | `Check` then `Compile` at three call sites | Indirection | | Rejected (ruled): `RunFunction` needs the order |

## Deferred

| Id | To |
| --- | --- |
| E7 | The same null checks in `Type.cs` and `KRPC.cs`: unit 5, under this ruling |
| E6, F12, F13 | Misplaced tests, a test helper copied three times, printer tests bypassing `Check`: the test smell phase |

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on the unit's diff
(`cleanup-core-service...HEAD`). Review found no bug.

| Finding | Outcome |
| --- | --- |
| `CombineHashes` through `Aggregate` adds a delegate call per element on the per-tick path | Fixed: a loop |
| The tuple rebuild still repeated the variable and item reads; its element types were derivable | Fixed: `RebuildTuple` maps each item, `TupleOf` takes the types from the elements |
| `Concat` repeated `SetOperation`; joined specs, `ElementOf` and `IsALazySequence` bypassed `CommonSpec`, `SpecLike` and the list, set and dictionary tests | Fixed |
| `GetValidReturnType` void but named a getter; `ArgumentTypeError` beside `MissingArgumentMessage` | Fixed: `CheckValidReturnType`, `ArgumentTypeMessage` |
| `Arguments` handing the instance back through `out`; redundant guards in `Conditional`, two paths in `BindReturns`; the empty collections rebuilding a spec they hold | Fixed |
| A comment naming `Services` as the actor; a hash label missing the count | Fixed |
| Drop `VisitValues`'s state parameter | Rejected: it keeps the per-tick `NoNulls` lambda from capturing (now commented) |
| `VisitValues` visits dictionary keys, one call per entry more than before | Rejected: a key is never null; `nullable-keys-and-set-elements` needs the keys visited |
| One `EnumerableMethod` lookup | Rejected, as D2 |

**Error order.** None changed: `BuildCall`'s split keeps every check in order. E7 changes what
a direct C# caller gets for a null argument (a `NullReferenceException`), which no client can
reach. `ExpressionTest.Nulls.NullsGiveKRPCExceptions` now passes a top-level null only to
`[KRPCNullable]` parameters.

## Result

26 files, +1341 -1536 lines: source +1241 -1484, tests +100 -52. The unit went from 6,735 to
6,442 lines; `Expression.cs` from 2,569 to 2,080, with 522 in the new `Expression.Types.cs`. One
test commit came first: nothing reached `CopyOfTuple`, `ReturnNothing` in a void function, or the
tuple widening failure. 58 null argument checks went (E7). Outside the unit: `TypeSpec.VisitValues`
and `ContainsNoMoreNullableThan`, `TypeUtils.TupleItem` (also used by `Encoder`), and the argument
messages in `Services`.

## Bugs

Recorded in [core-service-expression-defects.md](../../issues/core-service-expression-defects.md),
not fixed here.

## Rejected

| Finding | Why |
| --- | --- |
| D2: one `EnumerableMethod` lookup for the `Enumerable` overloads | The overload sets differ between net472 and net10, and the unit tests run on net10 only, so a changed filter is unchecked on Mono |
| E5: `ExpressionExceptionIsNamed` internal | `Services` is an internal class |
| `CopyList`/`Set`/`Dictionary` with `WidenList`/`Set`/`Dictionary` | Different comparers, a no-copy fast path, keys mapped |
| The `YieldException` rethrow in `TryCatchAll` | Required by design (server-side-functions.md) |
| A loop body helper for `While` and `ForEach` | Four lines each; the loop timeout rewrites both |
| `ForEachIndex`'s eight parameters | The index and enumerator paths differ on purpose (commented) |
| `IStructuralEquatable` path in `TuplesEqual` | Avoids reflection per element |
| `CombineUnorderedHashes` | No `Hash` equivalent, commented |
| `global::KRPC.Service.KRPC.Type`, `System.NotSupportedException` qualified | Shadowed names |
| `KeyOfConstant` float bits through `BitConverter` | net472 has no `SingleToInt32Bits` |
| `TrimCall` passing an empty `char[]` | net472 has no parameterless `TrimStart` |
| `StringContains` as `IndexOf >= 0` | Keeps the ordinal comparison explicit |
| The `IsAssignableFrom` check in `CreateStruct` | Reached by a string into an int field (tested) |
| Validation order in `Remove`, `RemoveAt`, `Clear` | Decides the error a client sees |
| The two "too many tuple elements" checks | Adjacent messages differ |
| Flattening the printer's nested `Printer` class | Re-indents the file (rule 7) |
| Making `Expression`'s implicit operators internal | C# requires them public |
| Unlocked static constant caches | Expressions are built by RPCs on the game thread |
