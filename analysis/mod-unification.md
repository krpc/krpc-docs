# Audit: the KSP and KSA mods, for unification

**Status:** done 2026-12-02. The plan that acts on it is
[design/server/mod-unification.md](../design/server/mod-unification.md).

This audit covers each game's server code. It sorts the code into what must stay in the game and
what can move into `core`, and lists every user-visible difference between the games. It read
the code only. One fact came from the KSP assembly: KSP's `PopupDialog` is modal by default.

| Folder | Lines | Game |
| --- | --- | --- |
| `server/src` | 3,442 | KSP |
| `experimental/ksa/server/src` | 1,896 | KSA |
| `experimental/ksa/server/grpc/src` | 1,157 | KSA's gRPC transport |

Five reviewers read the folders in parallel: KSP's startup and utilities, KSP's windows, the
KSA mod, KSA's gRPC transport, and one comparing the games feature by feature. Their findings
were checked against the code.

## What stays and what moves

The user's rules: user-visible behavior lives in `core`; each game keeps its hooks, its drawing
and its own problem checks; any other logic that can live in `core` moves there, so that the core
tests reach it.

### KSP, `server/src`

| File | Lines | Stays in the game | Moves to `core` |
| --- | --- | --- | --- |
| `Addon.cs` | 488 | The `KSPAddon` shell, the `GameEvents` subscriptions, the application launcher button, the `CallContext` hooks, the scene mapping, the vessel and part counts | The startup sequence (`Init`, `AutoStartServers`, `OnSettingsLoaded`), the start errors, the open-at-start rule, the sweep settle detector (`SweepObjectStore`'s counting) |
| `NoGameAddon.cs` | 56 | When to call it: the main menu, then one frame later | Leaving a game: stop the servers and release the client state, with their log lines |
| `ServicesChecker.cs` | 157 | The loading screen step, the logger's Unity writer, the KSP version lookup | The check sequence (mod bindings, the scan, the missing member check), the game version category, the show-at-start decision of `ServicesProblemsAddon` |
| `ConfigurationFile.cs` | 274 | The `ConfigNode` reading and writing, the `//` escape, `RectStorage` | The load, retry, defaults and save sequence, the clamps, the handling of an invalid server entry, `HiddenServiceProblems` |
| `UI/MainWindow.cs` | 638 | IMGUI drawing, styles, icons, height bookkeeping | Every decision it makes: rows, labels, enabled states, per-server errors, the open edits, the advanced settings and their validation, start and stop all |
| `UI/EditServer.cs` | 125 | Drawing | Labels, the name length, the character filters |
| `UI/InfoWindow.cs` | 180 | Drawing | The rows, the 0.2 s refresh, the limit names |
| `UI/ProblemsWindow.cs` | 105 | Drawing | The categories, their labels and expansion, the log line, Hide |
| `UI/ClientConnectingDialog.cs`, `ClientDisconnectDialog.cs`, `OptionDialog.cs` | 148 | The `PopupDialog` adapter | The disconnect prompt's text, its answers and its one-at-a-time rule |
| `UI/GUILayoutExtensions.cs` | 412 | Everything but the filters | `FilterDigits`, `FilterDigitsAndPeriods` |
| `UI/Window.cs`, `Icons.cs`, `Skin.cs`, `MovedEventArgs.cs` | 270 | All | None |
| `Utils/ClientOwnedOverrides.cs` | 167 | A Unity null check passed in | The rest: it repeats `ClientOwnedObjects`' owner tagging and sweep |
| `Utils/ClientCleanupAddon.cs` | 62 | The `MonoBehaviour` base | The detach and sweep state |
| `Utils/GameSceneSwitcher.cs` | 228 | The scene loads | The deferred action slot, one of three copies |
| `Utils/ModAssembly.cs`, `GameModAssemblies.cs` | 34 | The `AssemblyLoader` adapter | `IsLoaded`, a copy of the name match in `ModAPI` |
| `Utils/ImageEncoder.cs`, `RectExtensions.cs`, `RectStorage.cs`, `Properties/` | 98 | All | None worth moving |

### KSA, `experimental/ksa/server/src`

| File | Lines | Stays in the game | Moves to `core` |
| --- | --- | --- | --- |
| `Addon.cs` | 549 | The StarMap entry points, the Harmony patches, the Mods menu item, the logger's writer, the pause check, the assembly resolvers | The startup sequence, auto-start, the start errors, the window save rule, the disconnect confirmation, the unload sequence |
| `ConfigurationFile.cs` | 315 | The Tomlet reading and the TOML writer | The load, retry, defaults and save sequence, the clamps, the handling of an invalid entry and its log lines |
| `GameCompatibility.cs` | 67 | The KSA version lookup, the patch list | The broken RPC category |
| `UI/MainWindow.cs` | 396 | ImGui drawing | As for KSP's main window |
| `UI/EditServer.cs` | 72 | Drawing | As for KSP |
| `UI/InfoWindow.cs` | 94 | Drawing | As for KSP |
| `UI/CompatibilityPopup.cs` | 68 | None: the problems window replaces it | |
| `UI/PromptPopup.cs`, `ConsoleWindow.cs` | 230 | All: the modal adapter and the console style window | None |
| `GrpcProtocol.cs`, `GrpcLoadContext.cs` | 105 | All: the load context isolates ASP.NET Core from KSA's newer assemblies | |

### KSA's gRPC transport, `experimental/ksa/server/grpc/src`

It uses no KSA API. It needs ASP.NET Core, so it cannot join `KRPC.Core.dll`: that assembly ships
to KSP on net472, and it loads outside the gRPC load context.

| File | Lines | Proposal |
| --- | --- | --- |
| `ProtoCodec.cs` | 518 | Into `core`, beside `Encoder`. It needs only Google.Protobuf. It shares tuple, struct, collection and range checks with `Encoder` |
| `GrpcServer.cs`, `GrpcClient.cs`, `ProcedureMethods.cs` | 639 | A net10 assembly beside `core`, with unit tests that run Kestrel in process |

No C# test covers gRPC. `test_grpc.py` runs in the game.

## Differences between the games

Each row needs a ruling, numbered as in the plan. The plan gives a recommendation for each.

| # | Area | KSP | KSA |
| --- | --- | --- | --- |
| D1 | Server lifetime | Stops every server at the main menu, and releases the client state | Servers run from load to unload, the main menu included |
| D2 | Auto-start | At every scene's `Awake`, when any server is stopped: a server stopped by hand starts again at the next scene change | Once, and again when a Retry or Use defaults loads the settings |
| D3 | Start errors | A failure replaces the server's errors. Start all keeps the others. All are lost at a scene change | Start all clears every error, then failures append. Kept for the session |
| D4 | Services that fail to load | kRPC disabled, the failure shown in the problems window | The exception leaves `OnAllModsLoaded`: no menu item, no windows, nothing logged by kRPC |
| D5 | Main window on a new install | Open (`mainWindowVisible` true) | Closed, opened from Mods > kRPC |
| D6 | Logging setting | `logLevel`, any severity. The window's checkbox turns Warning or Error into Info | `debug_logging`, a bool |
| D7 | An invalid server entry | No protocol becomes TCP/IP, no name becomes "TCP/IP Server". A malformed id throws out of the settings read, and kRPC's windows never appear | Dropped with a warning when it has no protocol; a new id for a bad one; a nameless server named "Server N" |
| D8 | Missing file, invalid setting | Silent | "No settings file at P, creating one with the defaults"; a warning per invalid setting |
| D9 | Problems shown | Scan errors and warnings, failed mod integrations, RPCs broken by missing members, in `ProblemsWindow` at the first main menu | The log only. RPCs broken by a game update, and by a failed patch, in `CompatibilityPopup` |
| D10 | A game version change with nothing broken | Logged | The popup, saying "kRPC version not supported by this version of KSA" |
| D11 | The broken RPC check | Always runs | Runs only on a version change. Failed patches always count |
| D12 | Broken RPC lines | `Service.Class.Member: missing member` | RPC names only |
| D13 | Hiding problems | Hide stores a digest of the problems; a change shows them again | Hide stores the game version |
| D14 | "Show problems" toggle | In the main window while there are problems | None |
| D15 | Window title | "kRPC v0.8.x" | "kRPC" |
| D16 | Unavailable server status | Unlit lamp | "ERROR" |
| D17 | Address row | Labeled "Address" | The address unlabeled: `SplitInfoLine` finds no separator in `host:port` |
| D18 | Edit | Keeps the errors, leaves the row as it was | Clears the errors, expands the row |
| D19 | Cancel an edit | None: a valid Save or a scene change closes the form | "Cancel" |
| D20 | Add server | The new row collapsed | The new row expanded |
| D21 | Advanced settings | A "Show advanced settings" toggle, reset each scene | An "Advanced settings" header |
| D22 | Pause label | "Pause the server when the game pauses" | "Pause the server with the game" |
| D23 | Number fields | Digits only, tinted when invalid, no message, current culture | Any text, and "<Label> must be a whole number from A to B", invariant culture |
| D24 | Unit placement | After the field | In the label, "Tick hold timeout (us)" |
| D25 | "Show info" | Always shown | Inside "Advanced settings" |
| D26 | Server name field | In the header row, 30 characters | A "Name" row, 256 characters |
| D27 | Field labels | "Protocol:", "Port:" | "Protocol", "Port" |
| D28 | Manual address | Beside the list, digits and periods only | A "Manual address" row, any text |
| D29 | Setting length | `Setting.MaxLength` enforced | 256 characters for every field, below the 1024 of "Origins" |
| D30 | Disconnect confirmation | "... disconnect 'name' at address X?", one at a time | No address; a new popup per click |
| D31 | The window's state across scenes | Errors, open edits and the advanced toggle are lost at a scene change | Kept |
| D32 | Log line prefix | "[kRPC] Info - message" | The same inside KSA's "kRPC" log category, so the prefix repeats |

### The same in both

The connection prompt's text, answers and auto-accept, and both prompts are modal. The info
window's rows, refresh and "Clear statistics". The unreadable settings flow, Retry and Use
defaults. The save error. The default servers. Start and stop all, and their labels. The client
rows' text. The clamps on the frame rate and the time per frame. Unknown keys are dropped at the
next save.

The [mod tests design](../design/server/mod-tests.md) had two rows wrong: KSP's connection
prompt is a modal `PopupDialog`, and the info windows already show the same rows.

### Per game, and needing no ruling

The settings file's format, place and key names. The window toolkit, its colors, sizes and
chrome. The application launcher button and its status icon (KSP), and the Mods menu item and
the status footer (KSA). Window placement: KSP saves at the end of a move, KSA on mouse up.

## Logic written twice

| Logic | KSP | KSA | Core today |
| --- | --- | --- | --- |
| Startup sequence | `Addon.Init`, `ConfigurationFile.Instance` | `Addon.OnAllModsLoaded` | None |
| Settings load, retry, defaults, clamps | `ConfigurationFile` | `ConfigurationFile` | `SettingsFile` holds the file |
| Main window decisions | `MainWindow` | `MainWindow` | `ServerEdit` for the form |
| Per-server errors | `MainWindow.Errors` | `Addon.Errors` | None |
| Info window rows | `InfoWindow` | `InfoWindow` | `StatisticsText` for the values |
| Broken RPC category | `ServicesChecker.CheckMissingMembers` | `GameCompatibility` | `BrokenProcedures.Find` |
| Disconnect confirmation | `ClientDisconnectDialog` | `Addon.ConfirmDisconnect` | None |
| Connection prompt text | `ClientConnectingDialog` | `Addon.OpenConnectionPrompt` | `ConnectionPrompt` for the flow |
| Deferred main thread actions | `GameSceneSwitcher.QueueLoad`, SpaceCenter's `EVAAddon.RunInUpdate` | The KSA service's `AfterFrame` | None |
| The sweep pair `GameState.Sweep`, `ClientOwnedState.RemoveDestroyed` | `Addon.SweepObjectStore` | The KSA service's `ObjectSweep` | Both halves |
| Client owned overrides | `ClientOwnedOverrides` | None | `ClientOwnedObjects` |

Every window in both games allocates each frame: the server list, the client strings, the labels
with counts. A model in `core` that caches its text removes them.

## Defects found

Each is fixed by the unit of the plan it names.

| Defect | Fixed by |
| --- | --- |
| KSP: a malformed server id or a repeated setting key in `settings.cfg` throws out of the settings read. Every later read throws again, so no kRPC window appears, and `Addon.OnDestroy` dereferences a null dialog | The settings store (D7) |
| KSA: services that fail to load leave kRPC absent with no message | The problems window (D4) |
| KSA: the compatibility popup says the version is not supported when only a patch failed | The problems window |
| KSA: hiding per version keeps a new breakage on the same version hidden | The digest (D13) |
| KSA: log lines repeat the "[kRPC]" prefix | D32 |
| Both: the log setting applies after the service scan, so its debug lines never show | The startup sequence |
| Both: `Configuration.AppendSettings` logs KSP's key names, also on KSA | The settings store |
| KSP: the problems window is off center at a UI scale other than 1 | Its drawing, in the problems unit |
| KSP: an exception from a queued scene load escapes `Addon.Update` | The deferred actions |
| KSA: a text field holds 256 characters, below the 1024 of "Origins". Unverified in the game | The edit form (D29) |
| gRPC: `Stop` waits for Kestrel's graceful shutdown on the main thread before ending the clients' streams, so a call in flight can hold the game until the shutdown timeout. Unverified in the game | The gRPC unit |
| gRPC: a client the player disconnects stays in `connections`, so every later call on that connection fails | The gRPC unit |
| gRPC: `ProtoCodec` accepts an undeclared enum value, and truncates an out-of-range 32-bit integer, where `Encoder` rejects both | The gRPC unit |
| gRPC: the KRPC service is not served, where HTTP serves it except `Expression` and `Type` | A ruling in the gRPC unit |
