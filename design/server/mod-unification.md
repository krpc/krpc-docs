# One mod for both games

**Status:** in progress. PR 0 merged as [#1453](https://github.com/krpc/krpc/pull/1453)
(2026-12-02). PRs 1 to 6 are built and tested in both games as the branch `unify-mods` (2026-12-03),
complete and not yet opened. Phase 0 of the
[mod tests design](mod-tests.md). Audit: [analysis/mod-unification.md](../../analysis/mod-unification.md).

The KSP and KSA mods do the same job with 3.4k and 1.9k lines of their own code. Most of it makes
the same decisions twice, and 32 of those decisions differ between the games. This design moves
every decision into `core`, where the core tests reach it. Each game keeps what only it can do.

## Rules

Set by the user:

1. **User-visible behavior lives in `core`**, wherever it can.
2. **Each game keeps only game code**: its hooks, its drawing, and its own problem checks.
3. **Any other logic that can live in `core` moves there**, so the core tests reach it. Code in a
   game's assembly runs only in the game.
4. **One problems window.** Its model and the common checks are in `core`. The window's whole
   content is hashed, and Hide stores the hash, so any change shows the window again. The game
   adds its own checks, and chooses when to show the window: the main menu, or the first scene
   when the main menu was skipped.

Following from them:

* **A model per window, read by the game's drawing.** The game draws the model's text and
  enabled states, and calls its methods on a click. The model caches its text, so drawing
  allocates nothing per frame.
* **The settings format stays per game**: `settings.cfg` through `ConfigNode`, and
  `settings.toml` through Tomlet, with each format's key names. `core` holds the sequence around
  the format: read, retry, defaults, clamps, invalid entries, save.
* **Code only one game will ever run stays in that game.** KSA's gRPC transport stays in KSA, as
  KSP cannot host it (ruled 2026-12-02).
* **The same assemblies in both games**, ruled 2026-12-02:

  | Game | Assemblies |
  | --- | --- |
  | KSP | `KRPC.dll`, `KRPC.Core.dll` |
  | KSA | `KRPC.dll`, `KRPC.Core.dll`, `KRPC.Grpc.dll` |

  `KRPC.Core.dll` is one source, built for net472 and net10. KSA's `KRPC.KSA.dll` and
  `KRPC.KSA.Grpc.dll` lose the `.KSA`. `KRPC.Grpc.dll` is its own assembly, built from
  `experimental/ksa/server/grpc`, and stays in `kRPC/grpc/` for its load context. The services
  keep their names.
* **How a prompt shows is per game.** KSP uses the stock modal `PopupDialog`, as the game's own
  questions do; KSA its modal console popup. The `Prompt` model gives the message and the
  answers. A prompt closes when its client leaves or its server stops, so no window needs to stay
  usable while it is open.
* **Look stays per game**: colors, sizes, lamps or status text, window chrome. The text, the
  rules and the order come from the model.

## What each game keeps

| | KSP | KSA |
| --- | --- | --- |
| Entry points | `KSPAddon`s per scene, the loading screen step | StarMap's attributes |
| Hooks | `GameEvents`, `CallContext` hooks, scene mapping, the vessel and part counts, the pause menu | Harmony patches, `CallContext` hooks, the save load, the pause |
| Settings format | `ConfigNode`, `RectStorage` | Tomlet, the TOML writer |
| Drawing | IMGUI windows, `PopupDialog`s, the application launcher button | ImGui console windows, the modal popup, the Mods menu item, the status footer |
| Problem checks | The KSP version lookup | The KSA version lookup, failed patches |
| Logger | Unity's log | KSA's log category |
| Transports | | gRPC, its load context and its runtime folder |

## What moves into `core`

| Unit | `core` gains | Replaces |
| --- | --- | --- |
| Problems | `ProblemsModel`: the categories from the scan, the mod bindings and the game's checks; the digest of the whole content; open at start against `HiddenProblems`; Hide; the toggle. A game version check given the game's name and both versions, and extra broken RPCs. One entry point that runs the checks, catching a failed scan | `ServicesChecker`, `ServicesProblemsAddon`, `ProblemsWindow`'s logic, `GameCompatibility`, `CompatibilityPopup`, `ignored_ksa_version` |
| Settings | A settings store: the startup read with retries, Retry, Use defaults, the defaults when there is no file, clamps, tolerant server entries, the missing file and invalid setting log lines, save. The game passes a format with `Parse` and `Write` | Each `ConfigurationFile`'s sequence |
| Startup | The start of a `Core`: check the services, read the settings, apply the log level, register the protocols, load the servers, auto-start, own the connection prompt. Leaving a game. Dispose stops the servers and closes the prompt | Each `Addon`'s startup, `NoGameAddon`'s body |
| Main window | `ServerWindow`, `ServerRow`, `ClientRow` and `SettingsForm` models, with the per-server errors, the open edits, the number fields' validation, start and stop all, add, remove, Cancel. `ServerEdit` gains its labels, the name length and the character filters | Both `MainWindow`s and `EditServer`s, less the drawing |
| Prompts | `Prompt`: a message and its answers. The connection prompt and the disconnect confirmation both give one | The prompt text in each game, `ClientDisconnectDialog`'s logic, `Addon.ConfirmDisconnect` |
| Info window | `InfoModel`: sections, rows, the 0.2 s refresh on an injectable clock | Both `InfoWindow`s' rows and refresh |
| Utilities | Deferred main thread actions (one queue for the three copies), the sweep settle detector, client owned overrides, `IsLoaded` for mod assemblies | `GameSceneSwitcher.QueueLoad`, SpaceCenter's `RunInUpdate`, KSA's `AfterFrame`, `SweepObjectStore`'s counting, `ClientOwnedOverrides`, `ModAssembly` |

The models go in a new `core/src/UI/` folder, namespace `KRPC.UI`. KSP's windows and the UI
service already share that namespace. A model's name must differ from each game's window classes
in it, such as `MainWindow`, `InfoWindow` and `ProblemsWindow`. So the models are
`ServerWindow`, `ProblemsModel`, `InfoModel` and `Prompt`.

The startup unit is phase 1 of the [mod tests design](mod-tests.md), one `Core` per start, and the
main window unit is its phase 2. This design takes both into phase 0, as the start and the window
are where the games differ most.

## Rulings

Each difference the [audit](../../analysis/mod-unification.md#differences-between-the-games)
found, with a recommendation.

### Lifecycle

| # | Difference | Recommendation |
| --- | --- | --- |
| D1 | KSP stops the servers at the main menu; KSA runs them always | **Ruled:** neither game runs the servers at the main menu. `core` gives "enter a game" and "leave the game", which each game calls. KSA leaves when no system is loaded (`Universe.CurrentSystem` null). KSA's test launcher connects before the game loads its system, so it waits for the server |
| D2 | KSP auto-starts at every scene; KSA once | **Ruled:** auto-start when a game starts: a new game, or a save loaded, from the main menu or within a game. A scene change starts nothing, so a server stopped by hand stays stopped until the next game or save. Also after Retry or Use defaults loads the settings. KSP hooks its game load; KSA its first system and `Universe.DeserializeSave` |
| D3 | Auto-start keeps old errors in KSP and clears them in KSA; KSP loses every error at a scene change | **Ruled:** one rule in the window model. Any start or stop of a server, from its button, start all or auto-start, first clears its errors, then a failure records its message. Errors last until the server is next started, stopped, edited, saved, cancelled or removed, across scenes. A save with no errors leaves no entry |
| D4 | Services that fail to load | **Ruled:** kRPC is disabled only when the KRPC service is missing, in both games. Any other exception in the scan disables only the service it came from, as that service's error: the scan catches every exception per service, not only `IsScanError`'s list. The fatal failure shows in the same problems window, always, with no Hide: only Close. KSA catches the failure in place of failing out of `OnAllModsLoaded` |
| D31 | KSP loses the window's state at a scene change | **Ruled:** the state lasts, as the models in `core` hold it: the errors, the open edits and the advanced section, for the life of the `Core` |

### Settings

| # | Difference | Recommendation |
| --- | --- | --- |
| D5 | Main window open on a new install: KSP yes, KSA no | **Ruled:** open in both, as the window is how a new player finds the servers. KSA's `ConfigurationFile` stops setting `MainWindowVisible` false |
| D6 | `logLevel` against `debug_logging` | **Ruled:** a bool in both, `debugLogging` and `debug_logging`. A KSP file's `logLevel` is dropped at the next save. A changelog entry, and `doc/src/extending/testing.rst` if a test settings file sets `logLevel` |
| D7 | An invalid server entry | **Ruled:** KSA's rules in both: drop an entry with no protocol, with a warning; a new id for a bad or missing one; "Server N" for no name; the last of a repeated setting key. Fixes KSP's malformed id, which throws out of the settings read |
| D8 | Missing file and invalid setting log lines | **Ruled:** KSA's lines in both: "No settings file at P, creating one with the defaults", and "The setting K in the settings file is not valid, using the default" |

### Problems

| # | Difference | Recommendation |
| --- | --- | --- |
| D9 | What is shown | **Ruled:** everything in one problems window in both games, the window of D4: scan errors and warnings, failed mod integrations, broken RPCs, failed patches (KSA). These problems can be hidden; D4's fatal failure cannot. `CompatibilityPopup` goes |
| D10 | A game version change with nothing broken | **Ruled:** a problem whenever the game is not exactly the version kRPC was built and tested for, in both games. The broken RPC check is best effort, so finding nothing proves nothing. Compared as each game gives its version: KSP major.minor.revision, KSA its full version. Hidden by the digest until the version changes again. Each game has one supported version: `config.bzl`'s `ksp_version_min` and `ksp_version_max` (both 1.12.5 today) become one `ksp_version`, and the AVC file and the SpaceDock release script read it. To revisit for KSA once it is finished |
| D11 | When the broken RPC check runs | **Ruled:** always, in both games, as KSP does |
| D12 | Broken RPC lines | **Ruled:** KSP's, in both: `Service.Class.Member: missing member`. A failed patch gives `RPC: needs the patch of X` |
| D13 | Hiding | **Ruled:** KSP's digest of the whole content, in both. The version is in the content, so a hide holds until the game updates. `HiddenProblems` in `Configuration`, saved as `hiddenServiceProblems` (KSP) and `hidden_problems` (KSA). `ignored_ksa_version` goes |
| D14 | "Show problems" toggle | **Ruled:** in both, in the main window while there are problems |

### Main window

| # | Difference | Recommendation |
| --- | --- | --- |
| D15 | Title | **Ruled:** "kRPC v0.8.x" in both, from `Core.Version` |
| D16 | Unavailable server | **Ruled:** the model's status is Running, Stopped or Unavailable. KSP draws Unavailable as its unlit lamp; KSA keeps "ERROR" |
| D17 | Address row | **Ruled:** labeled "Address" in both, which fixes KSA's unlabeled address |
| D18 | Edit | **Ruled:** KSA's, in both: Edit clears the server's errors (as D3) and expands its row |
| D19 | Cancel | **Ruled:** KSA's, in both: a "Cancel" button while editing, which drops the edit and clears the server's errors |
| D20 | Add server | **Ruled:** in both, the new row expanded with its edit form open. Changed 2026-12-02 from KSA's expanded row, as a new server is nearly always edited first |
| D21 | Advanced settings | **Ruled:** one label, "Advanced settings", from the model. KSP keeps its toggle and KSA its header. The open state lasts the session (D31) |
| D22 | Pause label | **Ruled:** KSA's "Pause the server with the game", in both: shorter and as clear. The KSP docs that quote the old label change with it |
| D23 | Number fields | **Ruled:** in both: a digit filter, KSA's message "<Label> must be a whole number from A to B", and an invariant culture parse. The field refuses a letter as it is typed, in both games |
| D24 | Unit placement | **Ruled:** after the field, in both. The model gives the label and the unit apart, and KSA draws the unit after its field, as KSP does |
| D25 | "Show info" | **Ruled:** KSP's, in both: always shown, outside "Advanced settings", as the docs describe |
| D26 | Server name | **Ruled:** 30 characters in both, from `ServerEdit`. Its place stays per toolkit: KSP's header row, KSA's "Name" row |
| D27 | Field labels | **Ruled:** no colon, in both, as KSA and the main window's rows |
| D28 | Manual address | **Ruled:** KSA's, in both: a "Manual address" row with no character filter, checked on Save. The address setting also accepts IPv6: 45 characters, the error text names both forms, a server shows `[::1]:50000`, and `::` counts as any client. The address list stays IPv4, with IPv6 typed by hand. Host names are [an issue](../../issues/server-host-name-address.md) |
| D29 | Field length | **Ruled:** `Setting.MaxLength` in both. KSA sizes each field's buffer from it, so an "Origins" list of up to 1024 characters fits, and the field stops at the length as it is typed |
| D30 | Disconnect confirmation | **Ruled:** KSP's, in both: "Are you sure you want to disconnect 'name' at address X?", as two clients can share a name; one confirmation at a time |
| D32 | KSA's repeated log prefix | **Ruled:** KSA's writer drops the prefix its "kRPC" log category already gives, so each line carries it once. KSP's lines are unchanged |

## Pull requests

Each merges on its own, with its core tests, changelog entries under `## server` and
`## experimental/ksa`, and the docs pages it changes. The order puts the problems window first, as
the user asked, then builds the start and the window on the settings store.

| # | Unit | Rulings | Notes |
| --- | --- | --- | --- |
| 0 | KSA assembly names, merged as #1453 | | `KRPC.KSA` to `KRPC` and `KRPC.KSA.Grpc` to `KRPC.Grpc`, with the namespace `KRPC.Grpc`: `mod.toml`'s `EntryAssembly`, the deps and runtime config files, the gRPC load by name, the release readme. Changelog: an install over an old `kRPC` folder leaves `KRPC.KSA.dll` behind |
| 1 | Problems | D4, D9-D14 | KSA gains the window and the toggle. The game chooses when to show it |
| 2 | Settings store | D5-D8 | Fixes KSP's malformed id. Both formats keep their keys, except D6 |
| 3 | Startup and one `Core` per start | D1-D3 | `Configuration.Instance` goes. Core tests of the start order |
| 4 | Main window and prompts | D15-D31 | The largest. Both games draw the models |
| 5 | Info window | | No ruling: the rows already match. Also fixes a byte rate that underflowed when a server was removed, and "1024 KB" shown for "1 MB" |
| 6 | Utilities | | Deferred actions, sweep settle, client owned overrides, `IsLoaded`. Behavior unchanged, except that a failed deferred action is logged in KSP, and `CrewMember.EVA` reports a failed spawn at once |

1 to 3 change the two games' start, so each runs both games' server tests in the game. 4 needs
the window checklist in both games.

PR 0 merged as #1453. PRs 1 to 6 go out as one pull request, from the branch `unify-mods`, one
commit or more per part. The in-game tests ran once, on the whole branch.

As built in PR 3:

 * The errors are `Core.Errors`, a `ServerErrors` keyed by server id. `Core.Start` and `Core.Stop`
   clear a server's errors, and a failed start records its message.
 * Each game starts kRPC with one call, `GameMod.Start`. It scans the services, creates the `Core`
   when kRPC can run, and builds the `ProblemsModel`. With kRPC disabled it reads no settings file,
   and the model has no Hide. KSP calls it in the loading-screen step, and KSA once its mods load.
   A failure while it creates the `Core` or patches the game disables kRPC, as a problem in the
   window with no Hide, in the same way as D4's failed scan.
 * A scan error in a service leaves out only the members it affects. An unexpected exception
   removes the whole service, with the members scanned before it (D4).
 * `Core.SetInGame` takes whether a game is loaded, and starts or stops the servers on a change.
   `Core.GameLoaded` starts them again after a save load. KSP sets the game from its game scenes
   and `onGameStatePostLoad`, and KSA from its system each frame and `DeserializeSave`.
   `onGameStatePostLoad` fires for a load from the main menu, a quickload, a revert and a mission
   restart, and not when the player flies a vessel from the tracking station or the KSC.
 * The start buttons are enabled only while a game is loaded, as KSA's window also shows at the
   main menu (D1). Leaving a game closes the prompts of the clients it drops.
 * The connection prompt stays with each game until PR 4, and takes the `Configuration` it sets.

As built in PRs 4 to 6:

 * The core owns `Prompts`, and the game sets its `IPromptView`. A new view shows the prompts still
   open, so a KSP scene change shows an unanswered connection prompt again.
 * The models are `ServerWindow`, `ServerRow`, `ClientRow`, `SettingsForm` and `InfoModel`. The core
   owns the `ServerWindow`, for its life. A prompt is opened for a client, and `Prompts` closes it
   once the client leaves.
 * PR 4 also takes the IPv6 part of D28, as its own commit.
 * `ServerWindow.AddServer` opens the new row's edit form (D20, changed during the manual check).
 * While Retry reads the settings file again, the window shows "Reading settings..." in place of
   the read error. Added during the manual check.
 * KSA's text fields stop at the setting's length and refuse a letter in a number as it is typed.
   The buffer holds `MaxLength` UTF-8 bytes, and grows to fit a longer stored value. A number field
   uses ImGui's `CharsDecimal`, which also takes '.', '+' and '-'. The models keep the text as
   typed, so these show the field's error. KSP's fields keep only digits as they are typed. A
   filter of digits alone in KSA needs an unsafe callback, which the user ruled out.
 * KSA keeps one ImGui buffer per text field, and both games' windows loop over the models by
   index, so drawing a window allocates nothing per frame.
 * A server row stays expanded while it is edited.
 * The core owns the `InfoModel`, as it owns the `ServerWindow`.
 * PR 6's core types are `DeferredActions`, `SettleDetector`, `ClientOwnedOverrides` and
   `KRPC.Mods.ModAssembly`. `GameMod.Start` gives `ModAssembly` the game's loaded assemblies. The
   core runs the deferred actions when the game ends a frame, and never from an update, which runs
   in the physics step. `GameState.Sweep` also drops the client-owned overrides of destroyed
   objects, so each game keeps only what triggers a sweep. `GameState.SweepObjects` sweeps the
   object store alone, for KSA's widget removal.
 * PR 6 moves `ClientOwnedOverrides` into core with a delegate for a destroyed object. It does not
   build it on `ClientOwnedObjects`, whose list has no key lookup. A scene load keeps its own slot
   in the shared queue, so the last one queued runs, as before. The queue's failure line reads
   "Deferred action failed" in both games, which renames KSA's "After frame action fVerified on the final branch (2026-12-03): the gates; in KSA, `test_server.py`, `test_grpc.py`,
`test_ksa.py` and `test_ui.py` (62 passed), with a save load running the deferred actions at the
frame's end; in KSP, the full in-game suite (2788 passed, and the 5 failures, none in changed code,
passed on a re-run). An earlier state also passed the user's manual check of the window, prompts,
settings, start and stop, errors and IPv6 in both games. The locked settings file was checked in KSP
only.

The windows' allocations were measured with the windows open, a row in its edit form, the advanced
settings shown and a client connected. KSA's main and problems windows allocate nothing per frame,
and its info window about 80 bytes, from its refresh five times a second. KSP's windows allocate
about 25 KB, 11 KB and 1.3 KB per frame, most likely in Unity's GUI layout. The user ruled both
acceptable.

The user's manual check in both games (2026-12-03) passed D20 and the KSA number fields, and led
to three changes, folded into PR 4 and checked again in both games:

 * Cancel on a server just added, and not yet saved, removes the server.
 * Each field of the edit form shows its error under it as it is typed, as the advanced settings
   do, and "Save" is disabled until every field is valid. `ServerEdit.ErrorText` gives the
   message, and `ServerEdit.Valid` checks every setting.
 * Both games draw errors in one red, `KRPC.UI.ErrorColor`, the red of KSA's console style. KSP
   drew them yellow, and KSA marked a field that is not valid in its yellow.

The branch is complete, waiting only for its pull request. The KSP screenshots in
`doc/src/images/getting-started/` show the old window; the user retakes them after the follow-up
[server window polish](server-window-polish.md), which builds on this branch.

 stack.

## Docs

| Page | Changes with |
| --- | --- |
| `doc/src/getting-started.rst` | D5, D14, D19, D21, D22, D25, the problems window |
| `doc/src/extending/errors.rst` | The problems window, now in both games |
| `doc/src/user-guide/server-performance.rst` | D21, D23 |
| `doc/src/extending/testing.rst` | D6, if a test settings file sets `logLevel` |
| `experimental/ksa/doc/src/getting-started.rst` | D5, D10, D13, D21, D25, the problems window in place of the "Game Versions" pop-up |
| `experimental/ksa/doc/src/grpc.rst`, `http.rst` | D18-D20, if their steps name the buttons |
| Screenshots in `doc/src/images/getting-started/` | Left out: the user retakes them after later UI changes |

