# Cleanup: the KSP server plugin

Wave 2 of the [code cleanup sweep](../../design/code-cleanup.md), unit `server/src`: the KSP
server plugin, `KRPC.dll`. It lands on `main` before the `release/0.8` cut, so that a move into
`core` matches on both branches.

**Status:** fixed on branch `cleanup-server` (23 commits, unpushed): the cleanup, then four
bug fixes (ruled). Gates pass. 1093 in-game tests pass on 12 games (2026-12-02): the scene, game
state, object lifetime, editor, orbit, resource transfer and part tests of SpaceCenter, all of
Drawing and UI, and the doc examples but the slow ones. The server window and its two dialogs passed a smoke test
by hand, which found one defect from #1448, fixed in the branch after the four (asked for) and
checked in game: the prompt after re-disabling auto-accept, Deny and Allow. Gates pass on 7c424cec0.

## Scope

| In | Out |
| --- | --- |
| The 33 C# files of `server/src` (4.1k lines), `KRPC.csproj`, `server/BUILD.bazel` | `server/src/icons` (SVG sources); the KSA server, except where a move into `core` reaches it |

| Files | Lines |
| --- | ---: |
| `Addon.cs`, `NoGameAddon.cs`, `ServicesChecker.cs`, `ConfigurationFile.cs`, `Utils/ConfigurationStorage*.cs`, `Utils/RectStorage.cs` and the small `Utils` helpers | 1.3k |
| `UI/` (windows, dialogs, `GUILayoutExtensions`) | 2.1k |
| `Utils/ClientOwned*`, `ClientCleanupAddon`, `ClientConnections`, `GameSceneSwitcher` | 0.9k |

**Overlapping work.**

 * Branch `ksa-kitten-engineer-redux`, 590 commits behind `main`, changes 7 lines of
   `ConfigurationFile.cs` and `UI/EditServer.cs`. No other unmerged branch touches `server/src`.
   The inheritance stack does not.
 * Planned designs that name the unit's code:
   [server-window-polish.md](../../design/server/server-window-polish.md) (proposal) restyles
   `UI/`; tick control ([scheduling/](../../design/synchronization/scheduling/README.md)) names
   `Addon.FixedUpdate` and `Addon.Update`, and D35 plans one core `RunInUpdate` queue run from
   `Addon.Update`; [yielded-call-cleanup.md](../../issues/yielded-call-cleanup.md) names
   `ClientOwnedObjects` and `ClientCleanupAddon`;
   [ingame-protocol-tests.md](../../issues/ingame-protocol-tests.md) names `ConfigurationFile`,
   `NoGameAddon` and `EditServer`.

**Invariants.** There is no `//server:test`: the server's unit tests moved into `core` long ago,
and `server/BUILD.bazel` still names their `KRPC.Test` assembly (A20). The design doc's invariant
row is corrected. The safety net is:

 * the 14 service definition files byte-identical (`check-service-definitions.sh`);
 * the clientgen and docgen goldens unchanged (`bazel run //:update-goldens` leaves no diff);
 * `//:krpc` builds;
 * the in-game tests that reach the changed code, and a smoke test of the server window by hand.

All hold on the baseline (15e31a763).

## Rulings

Ruled 2026-12-02, all as recommended but one:

 * **Moves into core.** The settings glue (A1, A2, E22) and the window logic (B21, B22, C9) move
   into `core` here. The server list operations and edit model (E17, E18) and the connection
   prompt relay (C17) go to the KSA unit, as the games differ in behavior there.
 * **Settings file policy (A3).** One core helper, with KSP's warnings for both games: KSA's read
   and parse lines change.
 * **KSP restructures.** A17 (fold the storage bases), A18 (event subscribe helper) and B20
   (`OptionDialog.Init`) go in. C14, dropping the reloads before a window or problems save, goes
   in too, against the recommendation: a hand edit to `settings.cfg` during play is overwritten
   by the next save of any kind. The reloads also retried a file unreadable at startup; ruled
   in their place: `Addon.Awake` retries the load at each scene change while the file is kept. D11 is deferred to tick control, D12 goes to the KSA unit, A4
   is rejected.
 * **Bugs.** The server window pair, the settings load pair and the wall clock are fixed after
   the cleanup commits. The client-owned pair stays in the issue, and the SpaceCenter pair goes
   to its unit.

## Findings

Ids are those of the five reviewers: A (`Addon`, settings, build files), B (main window, edit
form, `Window`), C (info and problems windows, dialogs, `GUILayoutExtensions`), D (client-owned
state, `GameSceneSwitcher`), E (cross-file). Duplicates merged under the first id. No finding
failed verification. No finding changes log text, window text or the settings file format
unless it says so.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A5, C15, E8 | `Addon.config` | Inconsistency | A static copy of `ConfigurationFile.Instance`; two dialogs read it, the other windows read the singleton | Fix: the singleton everywhere |
| A6, E9 | `Addon.Init` | Dead code | `InitLogger` already ran in `ServicesChecker.Run`, which `Awake` passes first | Fix: drop the call; `InitLogger` moves to `ServicesChecker` |
| A7 | `OnServerStarted`, `OnServerStopped` | Duplication | Identical bodies; the button texture choice three times | Fix |
| A8, E10 | `Awake`, `OnEditorRestart`, `GameScenesExtensions` | Duplication | The scene set and its log line twice; a one-method "Extensions" class with one user | Fix: one `Addon` method; the file goes |
| A9 | `FixedUpdate` | Defensive noise | `core != null` after `ServicesChecker.OK` | Fix |
| A10 | `SweepObjectStore` | Duplication | `Reset` then `Start` | Fix: `Restart` |
| A11 | `OnGUIApplicationLauncherReady` | Duplication | Two identical toggle lambdas | Fix |
| A12 | `AssemblyKSPVersion.MinVersion` | Dead code | No reader | Fix: drop it, pass the max version only |
| A13 | `ConfigurationStorage` | Indirection | One-use private properties | Fix (moot under A17) |
| A14 | `ConfigurationFile` constructor | Dead code | Parameters always the same | Fix |
| A15 | `RectStorage` | Indirection | Tuple to `Rect` to fields and back | Fix: build from and return the tuple; field names kept |
| A16, D5-D9, B18, C6, C7 | `Addon`, `NoGameAddon`, `ConfigurationStorage*`, `ClientOwned*`, `ClientCleanupAddon`, `GameSceneSwitcher`, `Icons`, `GUILayoutExtensions` | Comment smell | False summaries, history narrated, multi-paragraph remarks repeating the design docs, anthropomorphism, British spelling, one rationale in two places | Fix |
| A19, E2 | `server/BUILD.bazel` | Build smell | `KRPC-src` and `AssemblyInfo` visible to `//tools/ServiceDefinitions`, which no longer uses them; the `//:csproj-deps` comment names a target that is gone | Fix here; the other eight copies of the comment go to the tooling unit |
| A20, E1 | `internals_visible_to` | Build smell | `KRPC.Test` and Moq's proxy assembly: no server test assembly exists | Fix |
| A21, E3 | `Google.Protobuf` dep | Build smell | No file uses it | Fix if the build passes without it (CS0012) |
| B1, B2, B4 | `MainWindow` toggles, `DrawAdvancedServerOptions` | Duplication | Six copies of a settings toggle; the indented row ten times; an empty `GUILayoutOption[]` per toggle per frame | Fix: one toggle helper and one row helper, non-capturing lambdas |
| B3 | `DrawNumberField` | Duplication | Capturing lambdas per frame; the range check twice | Fix |
| B5, C13 | `MainWindow`, `Window`, `ProblemsWindow` | Inconsistency | `GUIContent`s and a constant label built per frame | Fix: build once in `Init` |
| B6, B7 | `MainWindow`, `EditServer` | Defensive noise | LINQ `Any` on dictionaries; a copied client list only to test its count | Fix |
| B8 | `AllowedOriginsText` | Defensive noise | A fallback for a server that is always configured; a closure per frame | Fix: `GetServer` |
| B9 | `DrawShowInfoWindow`, `DrawShowProblemsWindow` | Defensive noise | The `Visible` setter already fires on change only | Fix |
| B11 | Start and stop buttons | Duplication | The start or stop dispatch twice | Fix; the two remove paths differ and stay |
| B12 | `MainWindow` styles, `ClientDisconnectDialog` | Build smell | Internal or public members only `MainWindow` uses | Fix |
| B13, B14, B15, B16 | `MainWindow`, `InfoWindow`, `ProblemsWindow`, `Skin`, `GUILayoutExtensions` | Duplication | The per-style rescale; the height reset in three windows; the separator style twice; the solid texture four times | Fix; SpaceCenter's copies go to its unit |
| B17 | `Icons.LoadTexture` | Defensive noise | A `.png` check on constant names | Fix; the applauncher textures stay in `Addon`, as moving them adds a log line |
| B19 | `OptionDialog.dialog` | Dead code | Written, never read | Fix |
| B23, B24, B25 | `EditServer` | Duplication | An address validated twice per frame; a field that can be `readonly`; a control name built per frame | Fix |
| C1-C4 | `GUILayoutExtensions` | Dead code | An unused using; two style lines `Show` overwrites; a condition that is the `if`'s negation; a double lookup | Fix |
| C5, E4, E5, E6, E7, D3, D4 | `GUILayoutExtensions`, `Icons`, `Skin`, `ClientOwnedObjects`, `ClientOwnedState`, `ClientOwnedEntry.Owner`, `Addon.IsPaused`, `Window` events, `MovedEventArgs` | Build smell | Public members with no user outside `KRPC.dll`; `OwnedByCaller` with one caller; `Remove`'s unread result | Fix: internal or private, `OwnedByCaller` inlined, `Remove` void. None is documented |
| C8, C10, C12 | `GUILayoutExtensions.Filter`, `ScrollingTextField`, `InfoWindow` | Inconsistency | A `StringBuilder` and a `GUIContent` per field per frame; the info values built every pass and dropped unless 0.2 s passed; an array per call | Fix |
| C16 | `ClientConnectingDialog.Update` | Defensive noise | `Visible &&` after a `!Visible` return; comments restating the branches | Fix |
| C18, C20 | `ClientDisconnectDialog.Show`, `RectExtensions.ToRect` | Inconsistency | A parameter named for the other dialog; a `Rect` built unlike its siblings | Fix |
| C19 | `OptionDialog.Options` | Indirection | A list built to be converted to an array | Fix: an array |
| D1, D2 | `ClientOwnedObjects` | Duplication | `Sweep` and `Clear (owner)` one loop; `Clear` and `ReleaseDetached` one tail | Fix, release order kept |
| D10 | `GameSceneSwitcher` | Duplication | The persistent save twice | Fix |

### For ruling

| Id | Where | Category | Finding | Ruling |
| --- | --- | --- | --- | --- |
| A1, E14 | Both games' start | Duplication | `RegisterBuiltInProtocols` then `CompleteProtocolRegistration`, with KSP's guard flag | Fix |
| A2 | Both `ConfigurationFile`s | Duplication | The expanded-server id filter | Fix |
| E22 | `Configuration.HiddenServiceProblems` | Wrong altitude | A KSP-only setting in core | Fix |
| B21, E15 | Both `MainWindow`s | Wrong altitude | A last-activity dictionary per window, fed by `OnClientActivity`; KSP's on the wall clock | Fix |
| B22, E19 | Both `MainWindow`s | Duplication | The `Server.Info` line split | Fix |
| C9, E16 | Both `InfoWindow`s | Duplication | Four identical value formatters | Fix; labels stay per window (unit 6) |
| A3, E21 | `ConfigurationStorage`, KSA `ConfigurationFile` | Duplication | One settings-file policy (read, keep, back up, save), two wordings of the read and parse warnings | Fix, KSP's warnings |
| E17, E18 | Both `MainWindow`s, `EditServer`s | Duplication | Add, replace, remove a server; the edit form's model. The games differ in order and error handling | To the KSA unit |
| C17, E20 | `ClientConnectingDialog`, KSA `Addon` | Duplication | The connection prompt relay. The games differ on a disconnected client, and in log text | To the KSA unit |
| A17, E11 | `ConfigurationStorage`, `ConfigurationStorageNode` | Indirection | Two bases with one real subclass | Fix |
| A18 | `Addon` game events | Duplication | 16 events listed in `InitEvents` and `OnDestroy`; eight handlers exist to be removed | Fix |
| B20 | `OptionDialog.Init` | Indirection | An abstract `Init` and flag to set two constants | Fix |
| C14, E13 | `Addon.PersistWindow`, `ProblemsWindow` | Inconsistency | Some saves reload the file first, picking up hand edits; the rest overwrite them | Fix, its own commit (behavior change) |
| D11, E23 | `GameSceneSwitcher.QueueLoad`, SpaceCenter `EVAAddon` | Inconsistency | Two "run in `Update`" mechanisms | Deferred to tick control (D35) |
| D12 | `ClientOwnedObjects`, KSA `ClientObjects` | Duplication | Unit 6's deferral. The two differ in disconnect detection, owner checks and sweep timing | To the KSA unit |
| A4 | Both `Addon`s | Duplication | Version and add servers, two lines each | Rejected |

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on `main...HEAD`.

| Finding | Outcome |
| --- | --- |
| The edit-save fix commit held only its changelog entry (a failed command chain skipped the edit) | Fixed: the code restored into its commit |
| The log level check took a defined number such as `2` | Fixed: the name is looked up |
| The `%2F` fix only narrowed the collision | Fixed: `%` is written as `%25`; a value saved by an earlier release holding a literal `%25` reads as `%` |
| `DrawIndentedRow` nested a lambda per row to avoid a capture | Fixed: each row helper draws its own indent |
| A comment restating `RegisterBuiltInProtocols`; the `ClientState` comment; the info-line comment repeating `SplitInfoLine` | Fixed |
| The activity test asserted within 100 ms of wall time | Fixed: an internal overload takes the timestamp |
| The changelog missed the dropped reloads; the clock entry gave a reason | Fixed |
| SpaceCenter's copies of the solid texture, the section separator and the height reset | Deferred to the SpaceCenter unit, as recorded |
| The `Limit` labels and the compound info values in core; the number range check | Rejected: labels are each window's own (unit 6); the games parse with different cultures |
| Info rows in place of `SplitInfoLine`; a structured `IServer.Info` | Rejected: each window still splits its text per frame; a structured `Info` is API work for the 1.0 rulings |
| KSA's info refresh still on `DateTime.UtcNow` | To the KSA unit |
| KSA's parse warning lost the TOML error | As ruled: KSP's wording for both |
| `ConfigurationFile.Configuration` settable, `Resized` a property, `AfterLoad` forwarding | Rejected: one line each, and later commits rewrote the lines |
| A retried load leaves `Core` on the default servers | Pre-existing (the reloads had it), recorded in the defects issue |

## For the KSA unit

 * KSA `ConfigurationFile.NewServerName` copies `Configuration.NewServer`'s naming.
 * KSA `MainWindow`: `Valid` twice per number row; closures per frame in `DrawSettings`;
 * KSA `InfoWindow`: C10, and the refresh on `DateTime.UtcNow`.
 * The default servers: KSP adds them only with no file, KSA whenever the list is empty.
 * KSA `Addon.Core` has no users (B12 of unit 6, still open).
 * KSA's connection prompt stays open for a client that disconnected, and holds other clients
   meanwhile; KSA and KSP close it on different server stops.
 * D12, E17, E18, C17 (ruled to this unit).

## Deferred to other units

 * SpaceCenter: `AutoPilotInfoWindow`'s solid texture and height reset (B14, B16);
   `AttitudeController` polling `Connected` past `ClientConnections`; `ProceduralFairingsAvailable`
   by assembly in place of its `ModAPI`.
 * Tooling: the `//:csproj-deps` comment in eight more BUILD files; `//tools/TestingTools`
   depending on `//server:KRPC` (check with a build).

## Bugs

Recorded in [server-defects.md](../../issues/server-defects.md).

## Rejected

| Finding | Why |
| --- | --- |
| One base for `ClientOwnedObjects` and `ClientOwnedOverrides` | About 15 shared lines; storage, destroyed check and release differ (rule 5) |
| `IClientOwnedCollection` as indirection | Two implementations, every member called through it |
| `ClientConnections` into core, or the disconnect event | Needs Unity's frame count; the per-frame poll was a design choice |
| The `Collections` override in five addons | A `MonoBehaviour` takes no constructor arguments |
| `ClientOwnedOverrides.Clear` as `Drop (_ => true)` | Changes what is left when a release throws |
| `ImageEncoder.CheckQuality` folded into `Encode` | Callers check before the costly render |
| Making the `[KSPAddon]` types internal | Created by attribute; no gain |
| `Window`, `Skin`, `Icons`, `GUILayoutExtensions` internal as a whole | SpaceCenter's auto-pilot window uses them |
| `OnStartServerPressed`, `OnStopServerPressed` with one subscriber | Keeps the window free of an `Addon` reference |
| `Configuration.Servers.ToList ()` in `MainWindow.Draw` | Remove mutates the list in the loop |
| The `AllowedOriginsText` cache | Parsing per frame; the key keeps the protocol |
| `Window`'s `Accessor` for `LoadingBufferMask.Instance` | The member is internal |
| The auto-start `Any` guard | Keeps "Auto-starting server" off every scene change |
| The rate clamp on load | Unit 6 B8 |
| A core label mapping for the info rows, the client description, the presets | Labels are each window's own (unit 6) |
| A core number-field range check | The games parse with different cultures |
| Destroying the other three window components in `OnDestroy` | Unverifiable without the game; no smell shown |
| `ResumeFlight` against SpaceCenter's `LoadFlight` | Two ways into flight; unifying changes behavior |
| The long comments in `ScrollingTextField`, `ComboBoxWindow.Draw`, `ComboOptionStyle` | Each explains a Unity or KSP quirk |
| `AssemblyKSPVersionAttribute` in the global namespace | The generated `AssemblyInfo.cs` names it with no `using` |
