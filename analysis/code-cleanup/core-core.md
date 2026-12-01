# Cleanup: Core and the scheduling helpers

Unit 6 of the [code cleanup sweep](../../design/code-cleanup.md), the last of wave 1:
`core/src/Core.cs` and `core/src/Scheduling`. It takes F7 of [unit 2](core-server-transports.md)
and the origins downcasts of [unit 1](core-server-http.md), both rejected there as log text
changes in this unit's file.

**Status:** built on branch `cleanup-core-core`, 18 commits stacked on
`cleanup-core-service-krpc` (unit 5, unmerged), not pushed: the cleanup, then three bug fixes
(ruled). Ruled 2026-12-01. Gates pass on 4edb6d63f; 765 in-game tests pass on 12 games: units
3 to 5's selection plus the tick hold and auto-pilot update mode tests (2026-12-01).

## Scope

| In | Out |
| --- | --- |
| `core/src/Core.cs` (1211 lines), `Scheduling/CallWait.cs` (137), `Scheduling/FrameBudget.cs` (154) | The hosts' windows and addons, except the glue the rulings move into `Core` |

The host glue rulings reach into `server/src` (`Addon.cs`, `UI/InfoWindow.cs`),
`experimental/ksa/server/src` (the same two) and `tools/TestServer`, and B5 into
`core/src/Server/Server.cs`.

**Overlapping work.**

 * No unmerged branch touches `Core.cs` or `Scheduling/` (checked against `origin/main` for every
   local and private branch). `inheritance-services` and `object-state` change only the core
   `.csproj`.
 * Tick control ([scheduling/](../../design/synchronization/scheduling/README.md), settled, not
   started) rewrites the update loop. Its design docs, and the update loop and tick hold docs
   they build on, name `Core.UpdateRPCs`, `Core.UpdateStreams`, `Core.ExecuteContinuation` and
   `Core.cs`; step 7 updates the ones a move or rename makes stale.
 * [yielded-call-cleanup.md](../../issues/yielded-call-cleanup.md) quotes the "Ignore the
   continuation if the client has disconnected" comment in `Core.cs`.

**Invariants.** `//core:test`, `//tools/krpctools:test` and the 14 service definition files
byte-identical. All pass on the baseline (5c5d0f9a5).

## Rulings

Ruled 2026-12-01, all as recommended:

 * **Settings log (F7 of unit 2, the origins downcasts of unit 1, B4, A18).** The built-in
   message servers append their own settings text through an internal interface; `Core` checks
   for it once in place of three downcasts. The line stays byte-identical. The shared half moves
   to `Configuration`. Logging `ProtocolDescriptor.Values` was rejected: it changes the keys,
   logs a port of 0 in place of the bound port, and needs `Server.Server` to carry settings that
   TestServer's servers lack.
 * **Core shape.** A4/B10 (one per-client record), A5 (split `UpdateRPCs`), A6 (partial files)
   go in. A19/B11 (drop the `hostEndsFrames` fallback) is rejected: it trades a few source lines
   for an `EndFrame` call in every update-driven test.
 * **Host glue.** B3 (one per-server start), B5 (`Core` subscribes to the inner server), B2
   (`Core` honors `AutoAcceptConnections`, with KSP's debug line for both games) and the
   "Limited by" decision of B1 move into `Core`.
 * **Small API.** B7 (`BudgetPerFrame` in seconds) and B13 (`Servers` read-only) go in. B8
   (clamp in the `Configuration` setters) is rejected; B6 (frame counts for the benchmarks)
   goes to the tools unit.

## Findings

Ids are those of the two reviewers: A (the unit's files), B (cross-file). Duplicates merged.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A1 | `UpdateRPCs`, the hold left behind | Dead code | Every exit from the loop follows a `TickHeld` that returned false, which clears the hold; a throw skips the block | Fix: delete; keep the `executingRPCs` reset, with a comment on why |
| A2 | `ClientDisconnected`, `ReleaseTick`, `ReleaseTickToYield` | Duplication | "Is this client holding the tick" three times | Fix: one helper |
| A3, B9 | `HoldTick`, `AddStream`, `GetStream`, `RemoveStream` | Duplication | The connected-client lookup and its error three times; `RemoveStream` looks the client up twice | Fix: one helper |
| A7 | `RPCRate`, `StreamEvaluationRate`, `BytesReadRate`, `BytesWrittenRate` | Inconsistency | A private setter adds a sample to an average; the other averages are fed directly | Fix: feed them directly |
| A8 | `rpcTimer`, `Reset (); Start ();` | Duplication | `rpcTimer` and `rpcStart` measure one interval; `Restart` exists on net472 | Fix |
| A9 | `PollRequests` | Dead code | Its parameter is always the one field | Fix |
| A10 | `UpdateStreams` | Duplication | The queued-removal loop twice, and `Count > 0` guards | Fix: one helper, log text kept |
| A11 | `HoldTick`, `ReleaseTick` | Defensive noise | Null checks on a caller that `CallContext` always sets; the stream members take the same caller unchecked | Fix |
| A12 | `FrameBudget.FrameEnded` | Defensive noise | `period <= 0`; `Core` passes only positive periods | Fix |
| A13 | `Core.FrameEnded` | Dead code | `now` is always the current timestamp | Fix |
| A14 | `LogStreamEnded` | Inconsistency | `"StreamRemovedException"` as a literal | Fix: `nameof` |
| A15, A16 | `Core.cs`, `CallWait.Deadline` | Comment smell | False summaries (`AnyRunning` "Stop all servers", rates as totals, "Also stores the configuration"), paragraphs over fields, anthropomorphism, labels that restate the code | Fix |
| A17 | `AddStream`, `HoldTick`, `ReleaseTick` | Inconsistency | Debug lines built without the `ShouldLog` guard the others use | Fix, output unchanged |
| A20 | `ScriptedClient` | Comment smell | Names a round robin scheduler that is gone | Fix the comment; the fixture duplication waits for the test phase |

### Ruled

| Id | Where | Category | Finding | Ruling |
| --- | --- | --- | --- | --- |
| B4, A18 | `SettingsText` | Wrong altitude | Downcasts to three transports, hand-written keys; the shared half reads only `Configuration` and claims KSP's key names | Fix: servers describe their own settings, shared half in `Configuration`, bytes kept |
| A4, B10 | Five per-client collections | Duplication | Kept in step by connect and disconnect; lookups guard a missing entry that cannot occur | Fix |
| A5 | `UpdateRPCs` | Oversize | 130 lines of timing, polling, execution, holds and statistics | Fix: extract the wait and the execute loops |
| A6 | `Core.cs` | Oversize | 1211 lines, six concerns, fields far from their code | Fix: partial files |
| A19, B11 | `hostEndsFrames` | Dead code | The fallback serves only the core tests | Rejected |
| B1 | Both `InfoWindow`s | Duplication | The "Limited by" decision and its thresholds copied | Fix: the decision in `Core`; `BudgetAtFloor`, `BudgetBoundShare` internal |
| B2 | Both `Addon`s, TestServer | Wrong altitude | Each host applies `AutoAcceptConnections` | Fix in `Core`, KSP's log line |
| B3 | `StartAll`, both `Addon`s | Duplication | Three start loops, one failure log line | Fix: one per-server start |
| B5 | `Server.Server` | Indirection | Relay events with one subscriber; client events wired to `Core.Instance` in the constructor | Fix: `Core` subscribes to the inner server |
| B6 | Benchmarks `GameLoop`, `FrameCounter` | Duplication | Frames measured beside `Core`'s own | Deferred to the tools unit: `FrameCounter` counts loading frames too |
| B7 | `BudgetPerFrame` | Inconsistency | Microseconds beside seconds; three of four users divide by 1e6 | Fix |
| B8 | Loaders, `FrameBudget` | Defensive noise | The rate settings clamped in three places | Rejected: changes what `Configuration` stores |
| B13 | `Servers` | Build smell | A mutable list past `Add`, `Remove` and `Replace` | Fix: `IReadOnlyList` |

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on the unit's diff
(`cleanup-core-service-krpc...HEAD`).

| Finding | Outcome |
| --- | --- |
| `Clients` allocated an iterator per count, which KSA's footer reads every frame | Fixed: a list of the connected clients, in connect order |
| The origins keys spelled again in the servers; `SerialIO.Server` casting to `ByteServer` | Fixed: keys from the protocols' prefixes, one `AppendOrigins`; `ByteServer` appends the serial settings and `Message.Server` forwards |
| Three start loops after `Core.Start` | Fixed: `StartAll` returns the failures, both games use it, each game records an error in one place |
| TestServer exited 0 when a server failed to start | Fixed: `Run` returns 1, as the thrown exception did |
| `executingRPCs` cleared by the caller of `ExecuteRequests` | Fixed: a `finally` in `ExecuteRequests`; no hold can be taken between a throw and the next update, so behavior is unchanged |
| `GetStream`'s `out`, `rpcStart`, KSP's forwarding handler, a dead using, `HoldsTick` in `HoldTick`, "What" openers | Fixed |
| One label mapping for `CallRateLimit` in core | Rejected: every other row's label is also each window's own |
| `RemoveQueuedStreams (bool log)` | Rejected: the alternatives move error log lines later in the update |
| The shared settings text back in `Core` | Rejected: ruled into `Configuration` |
| `HoldTick`, `ReleaseTick` throw `NullReferenceException` for a null caller | Rejected: every call path sets `CallContext.Client` |
| A changelog entry for the narrowed members | Rejected: none is documented (`extending/transports.rst` names the `IServer` events only) |
| A throw while answering re-runs the batch and drops its deferred calls | Pre-existing, added to the defects issue |

**Behavior noted.** KSA's auto-accept debug line is now KSP's (ruled). TestServer logs each
start failure before it exits. `KRPC.Clients` lists clients in connect order, which differed
from the dictionary's order only after a disconnect.

## Result

30 files, +1376 -1131 lines, of which the move of `Core.cs` into five files is most: core
source +1208 -1044, tests +111 -9, the games and tools +57 -78. `Core.cs` (1211 lines) is five
files of 1259, about 60 of them the partial files' headers. New: `CallRateLimit.cs`,
`Server/ISettingsText.cs`. Tests came first for the settings log line and stream removal on
disconnect; the auto-accept move and `CallRateLimit` brought their own.

## Deferred to later units

 * B12: KSA `Addon.Core` has no users (KSA server unit).
 * `ClientOwnedObjects` (KSP) and `ClientObjects` (KSA) do one job (server units).
 * A20: the fixture plumbing repeated across `CallWaitUpdateTest`, `UpdateEventsTest`,
   `TickHoldTest`, `StreamUpdateTest` and `CoreTest` (test phase).

## Bugs

Three, recorded in [core-core-defects.md](../../issues/core-core-defects.md), all fixed in this
branch after the cleanup (ruled 2026-12-01), each with a test that fails before it:

 * A throw while answering a call ran the update's calls again and dropped its deferred calls.
   The call that threw is dropped, and the rest run in the next update. Changelog entries under
   `server` and `experimental/ksa`.
 * A throwing `OnClientActivity` handler dropped the client as malformed. The event is raised
   after the request is queued. No entry, as no handler throws.
 * A throw while writing a stream update left the call context set. Cleared in a `finally`,
   in the first fix's commit.

A fourth, the two friend assembly lists differing, was dropped: every mocked type is public,
and `KRPC.Core.ScanTest` exists only as a Bazel target.

## Rejected

| Finding | Why |
| --- | --- |
| `RemoveStreamInternal`'s check for the client | A queued removal can outlive its client |
| The `Connected` skip before executing | A client can disconnect between poll and execute |
| The `Arrived` fallback in `PollRequests` | Mod transports and `ScriptedClient` leave it 0 |
| `BudgetPerFrame`, `BudgetAtFloor` configuring the budget in a getter | The window shows a new setting before the next update; `CoreTest` checks it |
| Per-frame and running time totals | Different readers: the averages and the benchmarks |
| The `keptFrames` paragraph | The measurement that sizes the constant |
| Wall-clock asserts in two tests | They measure the wait under test |
| `KRPC.SetStreamRate` validating before `Core.SetStreamRate` | One place, the RPC boundary |
| Inlining `Core.NextTick` | The hold state is private to `Core` |
| Making the other `Core` members internal | Each has a user outside the friend assemblies |
| The friend assembly lists in `core/BUILD.bazel` and `InternalsVisibleTo.cs` differing | Bazel's is a superset; the two extra are Bazel-only or unused by the `.csproj` build |
| A tick hold class in `Scheduling` | The partial file gives the separation without a new type |
