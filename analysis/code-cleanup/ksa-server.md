# Cleanup: the KSA server

Wave 2 of the [code cleanup sweep](../../design/code-cleanup.md), unit `experimental/ksa`
server: the kRPC for KSA mod's server, `KRPC.KSA.dll`, and its gRPC transport,
`KRPC.KSA.Grpc.dll`. Like [`server/src`](server.md), it lands on `main` before the `release/0.8`
cut, so `core` and the KSA server match on both branches. It stacks on `cleanup-server`
(7c424cec0, 23 commits, no PR yet).

**Status:** done on branch `cleanup-ksa-server` (17 commits, tip 528661453), verified in both
games; PR not opened yet.

## Rulings

Ruled 2026-12-02, all as recommended, and one bug more:

 * **D12: KSP's model in core.** `ClientOwnedObjects`, `ClientOwnedState` and `ClientConnections`
   move into `core`, with the frame counted by `Core.EndFrame`. KSA's services adopt them and
   `ClientObjects` goes: KSA gains the owner check, release at the next sweep, the deferred store
   sweep and KSP's release order.
 * **C17: KSP's relay in core, with no stop policy.** A core `ConnectionPrompt` with KSP's
   behavior and log lines, closing when the client disconnects. Neither game closes the prompt
   on a server stop, as a stop disconnects the pending client. E5 goes first. KSA's lost answer
   and held prompt are fixed by the move.
 * **Structural.** E18 (a core edit model), B6 (the origins cache in core) and C2 (an
   `RpcException`) go in. E17 and C3 are rejected.
 * **Bugs.** The info window clock, KSP's rule for the default servers (A8), and a retry of a
   kept settings file are fixed after the cleanup commits. The rest stay in the issue.
 * **An unreadable settings file**, for Dropbox and similar locks, in both games, ruled
   2026-12-02 in place of a first ruling that retried at later game events: the first read at
   startup tries three times, one second apart. If the file still cannot be read, no server
   starts and nothing is saved. The server window opens with a message and two buttons: Retry,
   one more read, and Use defaults, which copies the file to `.bak` and saves the defaults (a
   failed copy is shown, and nothing is saved). Either one that works loads the servers and
   auto-starts them as at startup.
 * **A failed save** shows in the server window, with its error, until a save succeeds.

## Scope

| In | Out |
| --- | --- |
| The 13 C# files of `experimental/ksa/server/src` and `grpc/src` (3.0k lines), both `BUILD.bazel` files | `server/test` (Python); the KSA services, except `ClientObjects` where D12 reaches it; KSP's side, except where a move into `core` reaches it |

| Files | Lines |
| --- | ---: |
| `Addon.cs`, `ConfigurationFile.cs`, `GameCompatibility.cs`, `GrpcLoadContext.cs`, `GrpcProtocol.cs` | 1.0k |
| `UI/` (`MainWindow`, `EditServer`, `InfoWindow`, `ConsoleWindow`, `CompatibilityPopup`, `PromptPopup`) | 0.8k |
| `grpc/src` (`GrpcServer`, `GrpcClient`, `ProcedureMethods`, `ProtoCodec`) | 1.2k |

**Overlapping work.**

 * Branch `ksa-kitten-engineer-redux`, 590 commits behind `main`, carries older copies of
   `Addon.cs`, `ConfigurationFile.cs`, `GameCompatibility.cs`, the UI, `grpc/src` and
   `ClientObjects.cs`, from before the StarMap menu, the user-folder settings and the Bazel build.
   Every finding in those files conflicts textually; the branch rebases over `main` anyway.
 * `cleanup-server`, below this branch, moved six pieces into `core` that KSA uses:
   `SettingsFile`, `StatisticsText`, `Server.SplitInfoLine`, `Core.IsClientActive`,
   `Configuration.RegisterProtocols` and `SetExpandedServers`. KSA uses each fully. The only
   hand-written copies left are A2, A3 and A7.
 * Design docs naming the unit's code: [ksa/server.md](../../design/ksa/server.md),
   [ksa/grpc.md](../../design/ksa/grpc.md),
   [ksa/kitten-engineer-redux.md](../../design/ksa/kitten-engineer-redux.md), and the
   transports design [server/transports-outside-core.md](../../design/server/transports-outside-core.md).

**Invariants.** There are no C# unit tests for the KSA server. The safety net is:

 * the 16 service definition files byte-identical, KSA's `KRPC.KSA.json` and `KRPC.KSA.KFS.json`
   among them (`check-service-definitions.sh` now covers `experimental/ksa/service/*`);
 * the clientgen and docgen goldens unchanged (`bazel run //:update-goldens` leaves no diff);
 * `//experimental/ksa/...` and `//:krpc` build;
 * core tests for each move into `core`;
 * the KSA in-game tests but the slow ones, `server/test` included; for a change to KSP's side,
   the KSP server window checked by hand.

All hold on the baseline (7c424cec0).

**Missing tests.** No unit test reaches the KSA server: the settings file load and save, the
edit form, the connection prompt relay and the gRPC codec are reached only in game. `test_grpc.py`
has no packed repeated field, and no KSA RPC has a list of scalars.

## Findings

Ids are those of the four reviewers: A (`Addon`, settings, build files), B (UI), C (gRPC), E
(cross-file). Duplicates merged under the first id. No finding failed verification. No finding
changes log text, window text, the wire format or the settings file format unless it says so.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A1, E7 | `Addon.Core`, `Addon.MainWindow` | Dead code | `Core` has no reader (B12 of unit 6); `MainWindow` is read only in `Addon` | Fix: delete `Core`, `MainWindow` private |
| A2, B3, E6 | `MainWindow.DrawStartServer`, `Addon.StopAllServers` | Duplication | The start or stop button repeats `StartAllServers` and `StopAllServers` call for call; `StopAllServers` has no caller | Fix |
| A3 | `Addon.ServerErrors` | Bypassed mechanism | Hand-written get or add | Fix: `DictionaryExtensions.GetOrAdd` |
| A4 | `Addon.Required` | Defensive noise | A null type check; every caller passes `typeof` | Fix |
| A5, E8 | `ConfigurationFile` constructor | Dead code | Sets auto-start and auto-accept to core's own defaults; the comment is false for both | Fix: the hidden main window stays |
| A6 | `ConfigurationFile` constructor, `DefaultPath` | Dead code | The path is always `DefaultPath` (KSP's A14) | Fix |
| A7, E9 | `ConfigurationFile.NewServerName` | Duplication | A copy of `Configuration.NewServer`'s naming | Fix: a public core `Configuration.NewServerName`, as KSA has no friend access |
| A10 | `Addon`, `ConfigurationFile.Load` | Comment smell | A comment cloned from KSP's `ConfigurationFile`; a summary restating `SettingsFile`'s policy | Fix |
| A11, E17 | `KRPC.KSA` deps | Build smell | `google.protobuf` with no user | Fix if the build passes without it (KSP's A21) |
| A12, E14 | `Addon.ResolveSerialPortsNative`, `GrpcLoadContext` | Duplication | The runtime folder name built twice | Fix: one helper |
| E15 | `GameCompatibility` | Build smell | `BuiltFor`, `Running`, `PatchFailed` public; TestingTools uses the other two members only | Fix: internal |
| B1, B2, E12 | `MainWindow.DrawSettings`, `DrawNumberRow` | Duplication | Ten closures per frame; a number parsed up to three times per row per frame | Fix: non-capturing setters, one parse |
| B4 | Both `MainWindow.DrawClients` | Duplication | A collection of descriptions built per server per frame to know whether any client is left | Rejected at fix time: the copy keeps a Disconnect click safe for a protocol whose `Close` removes the client from its list at once |
| B5 | `MainWindow.DrawServer` | Duplication | Two header calls differing in status | Fix |
| B7, E11 | `InfoWindow` | Inconsistency | Every value built each frame and dropped unless 0.2 s passed (KSP's C10) | Fix: values as non-capturing `Func`s |
| B9, E13 | `ConsoleWindow` | Bypassed mechanism | `FieldInfo.GetValue` per frame per window, boxing | Fix: `Accessor.StaticGetter`, the log line kept |
| B10 | `ConsoleWindow.DrawContent` | Inconsistency | A rectangle tuple per frame per window | Fix: a new tuple only on change |
| B11 | `ConsoleWindow.Transpiler` | Duplication | The two methods looked up again after `Patch` | Fix |
| B12, B13 | `ConsoleWindow.DrawTextRow`, `EditServer` | Dead code | An unused parameter default; an unused `using` | Fix |
| C1 | `ProcedureMethods.EncodeResponse` | Defensive noise | A result count check that cannot fail: `DecodeRequest` makes one call | Fix |
| C4 | `ProtoCodec.DecodeRequest` | Inconsistency | Open-codes the file's `Field` helper | Fix |
| C5 | `ProtoCodec.Decode` | Dead code | A tuple clause `IsSupported` makes unreachable | Fix |
| C6 | `GrpcClient` equality | Inconsistency | By `Guid`, where every core client is by reference; same result | Fix |
| C7 | `GrpcStream.Denied` | Indirection | Forwards `client.Denied` for one caller | Fix: `PendingCall` takes the client |
| C8, C9, C10, E16 | `GrpcServer`, `ProcedureMethods` | Dead code, comment smell, build smell | An unused `using`; a comment wrong about which threads write; `GrpcName` wider than its user | Fix |

### For ruling

| Id | Where | Category | Finding | Ruling |
| --- | --- | --- | --- | --- |
| D12, E1 | KSP `ClientOwnedObjects` (`server/src/Utils`), KSA `ClientObjects` | Duplication | One model for both. They differ in disconnect detection (KSP polls per frame, KSA on the core event), release timing (KSP at the next sweep, KSA at once inside the server update), owner checks (KSP throws on another client's object, KSA has none), release order, the store sweep (KSP deferred, KSA a full sweep per removal) and objects the game destroyed | Fix: KSP's model |
| C17, A9, E4, E5 | KSP `ClientConnectingDialog`, KSA `Addon` | Duplication | The connection prompt relay. KSP closes on disconnect and holds other clients until it closes; KSA never closes on disconnect, drops an answered request at another client's event, and closes only once no server runs. `GrpcClient.Connected` is false while pending, so a disconnect check needs it true then (E5). Log text differs | Fix: KSP's behavior, no stop policy |
| E17, E2 | Both `MainWindow`s | Duplication | Add, replace, remove a server: the same order in both. KSA also expands a server on add and edit, and clears its errors at edit; errors are kept on the window (KSP) or the addon (KSA) | Rejected: a helper needs a save callback and an expand flag |
| E18, B14, E3 | Both `EditServer`s | Duplication | The edit form's model is identical: id, name, protocol, settings copy, manual addresses, validation, the saved server. Only the widgets differ | Fix |
| B6 | KSP `MainWindow.AllowedOriginsText`, KSA `MainWindow` | Inconsistency | KSP caches the origins text, KSA parses it each frame | Fix: in core |
| C2 | `ProcedureMethods.EncodeResponse`, `PendingCall` | Wrong altitude | A tuple standing in for an `RpcException`, unpacked field by field | Fix |
| C3 | `ProtoCodec` | Duplication | The value type to wire type map written five times. No test reaches the packed paths | Rejected: no test or RPC reaches the packed paths |
| A8, E10 | KSA `ConfigurationFile.Load` | Inconsistency | KSA adds the default servers whenever the list is empty, KSP only with no settings: a KSA player who removes every server gets them back | Fix after the cleanup: KSP's rule |

## Bugs

Recorded in [ksa-server-defects.md](../../issues/ksa-server-defects.md).

## Rejected

| Finding | Why |
| --- | --- |
| `ReadTag` outside `Encoder` in `ProtoCodec` | `ProtoCodec` reads protobuf messages in protogen's layout, a format `Encoder` does not handle |
| `ErrorStatus` against HTTP's status switch | Each transport maps the error categories to its own statuses, by design |
| `ProtoCodec.Property` against `TypeUtils.GetStructFieldsAndSpecs` | The helper is internal, and KSA has no friend access |
| `Struct` and `Property` one-line wrappers; `ShowStartError` | Each names a step with several callers |
| `GrpcServer` public with a static `Create` | Found by name across the load context |
| `Remove` ending the stream before `Disconnected` ends it again | The first end stops the reads in the update that closed the client |
| "Allow with no handler" in `GrpcServer.RequestConnection` | Mirrors `Message.Server`, three lines, no shared base |
| The empty `ProcedureMethods.Service` and `Flush` | A gRPC service type, an interface member |
| `InitLogger`'s interpolated strings | Brutal's log methods take an interpolated string handler |
| `Hook`, the transpiler's `GetMethod`, `GrpcProtocol.Create`'s `Invoke` | Harmony needs a `MethodInfo`; the gRPC call crosses a load context once per server |
| The static `windowChecksReplaced` | A transpiler is static; the counter is its only way back |
| The `core == null` checks in the StarMap hooks | StarMap can call them without a completed `OnAllModsLoaded` |
| The `Clear` calls at the start of `ConfigurationFile.Load` | `Load` is documented as reloadable |
| The breakage union in `Addon` and TestingTools | One line, in another unit, and `Addon`'s runs only on a mismatch |
| `modDirectory` in `Addon` and `GrpcProtocol`; `GrpcProtocol.ProtocolId` public | One line each; the id matches core's protocols |
| `Servers.ToList ()`, `core.Servers.ToDictionary`, `SplitInfoLine` per frame | Rejected for KSP: a remove mutates the list; a structured `Info` is 1.0 API work |
| Per-frame strings (footer, header id, counts, labels, `"##" + id`, `PushID`) | Each varies per server; index ids move widget state on a remove |
| `new ImInputString` per frame | The game's `InputText` takes a buffer per call |
| Moving `DrawComboRow` and `DrawTextRow` off `ConsoleWindow`; renaming `CompatibilityPopup.size` | Renames for taste (rule 7) |
| The rate clamp on load, the `Configuration` wrapper, the per-game texts and labels | Unit 6 and `server/src` |
| `RuntimeInformation.RuntimeIdentifier` for A12 | A self-contained runtime may report a RID that is not portable |
| The TOML read and write into core | The file format is each game's own |

## Result

17 commits on `cleanup-server`: seven mechanical, three structural (E18, B6, C2), D12 in two, the
prompt relay (C17) with E5, and four ruled bug fixes. 49 files: source +888 -595, tests +739 -7.
Core gains `ServerEdit`, `ConnectionPrompt`, `ClientOwnedObjects` and its state, and the settings
file's retry, read error and save error, each with tests.

 * **Checks.** The service definitions (16, KSA's included) and the goldens are unchanged. The
   gates pass on the tip.
 * **In game.** The not-slow KSA suite passed before the settings redesign (438 passed). After
   it, two files per game passed: KSA `test_server.py` and `test_drawing.py` (25), KSP
   `test_ui.py` and `test_line.py` (11). A fuller run is left for later, by the user's choice.
 * **By hand, both games.** The connection prompt was driven by a script client: Deny, Allow,
   a client leaving, a second client queued, Allow (don't ask again), and in KSP a stop of
   another server, a stop of its own server and a scene change. The edit form, the origins line,
   the info window and the save error passed too. The unreadable file was checked with the file
   at mode 000: the window opens with no servers, Retry, and Use defaults with and without a
   backup. In KSA, removing every server and restarting brings none back.

### Review outcomes

 * `/simplify` and `/code-review high` fixes were folded. Skipped: the per-frame sweep scan (the
   ruled design), `RemoveOwnedByCaller`'s double scan and `GetInstance` throwing for a destroyed
   object (both KSP behavior), the gRPC result count check (unreachable).
 * B4 was rejected at fix time, as recorded above.

### Deviations from the rulings

 * KSA's `Remove` and `Clear` RPCs still sweep the object store at once, through
   `ObjectSweep.Flush`. KSA's objects have no existence check, so a deferred sweep would let a
   removed object answer calls. Only the disconnect release waits for the next frame.
 * KSP's `ClientConnections` cache clears at `Addon.Update`, where it cleared at frame start.
 * KSP's server stop closes the dialog on the next frame and logs the disconnect line, where it
   closed silently.
 * **The unreadable settings file was redesigned during the unit** (ruled 2026-12-02, above), in
   place of the first ruling's later retries. Use defaults backs the file up when it can, and
   never blocks the defaults. Retry hides the message for a second. The redesign at first added
   KSP's servers before reading the file, which the in-game run caught.
 * The KSA prompt is modal, as before, so a server stop with the prompt open cannot be done by
   hand in KSA. Core's `ConnectionPrompt` tests and the KSP check cover it.

### Left open

 * The games' wiring of the settings file (`ConfigurationFile`, `Addon`, `MainWindow`) has no
   unit test assembly in either game. The one-second retry hiding has no test, as the clock
   cannot be replaced.
 * KSA's game version warning is decided from the defaults when the file is unreadable, so an
   ignored version can show its popup once.

