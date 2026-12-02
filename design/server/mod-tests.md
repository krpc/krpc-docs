# Tests of the mod itself

**Status:** proposal, not started.

The server window, the connection prompt and the settings file have no automated tests in either
game. The KSA server cleanup checked them by hand, which took about twenty rounds with the user.
It found one defect that only a game run showed: KSP added its servers before reading the
settings, so every server failed to start
([findings](../../analysis/code-cleanup/ksa-server.md)).

The defect was in the startup sequence, which each game's `Addon` carries in its own code. This
design first makes the two mods work the same way, with each behavior written once in `core`.
It then moves the startup sequence, and the rest of the state a start creates, into one `Core`
instance. Core unit tests then cover the logic once for both games. A `test_mod.py` per game covers what
is left: each game's wiring, driven as a player would and read from what the windows show.

```
bazel test //core:test
bazel run //experimental/ksa/tools/game:test-ksa -- experimental/ksa/server/test/test_mod.py
bazel run //tools/game:test-ksp -- server/test/test_mod.py
```

## Decisions

| Question | Decision |
| --- | --- |
| The two mods | One behavior, written once in `core`, for each feature both games have: the windows' content, the dialogs, the settings, the startup. Each game keeps only its drawing and its adapters. Where the games differ, the user rules which behavior wins |
| Where the logic lives | One `Core` instance owns the state of one start: the configuration, the settings file, the servers, the connection prompt, and the startup sequence. Each game gives it adapters |
| Where the logic is tested | Core unit tests, against real temporary files and ports, with no game |
| What the game tests cover | Each game's adapters and windows. One path per behavior |
| Reload | Dispose the `Core` and create a new one, through the constructor the game calls at startup. No reset path, and no game restarts |
| The window's content | A model in `core`, as `ServerEdit` is for the edit form. Each game draws it |
| How the test controls the game | A side channel to TestingTools, independent of kRPC's core. The controller is never a kRPC client |
| What kRPC connections are for | They are what the tests examine: a client that raises a prompt, a port that answers or not |
| Where the hooks live | `internal` members of `core` and of each game's server assembly, reached by TestingTools as a friend assembly. No public API, and nothing in the docs |
| Reading a window | A recorder in each game's window code. It records the text and controls of each drawn frame while a test asks for it, and costs nothing in play |
| Settings files and ports | The Python test manipulates them directly: it writes or locks the settings file and binds a port itself |
| Screenshots | None. Every check is on text and state |

## Unifying the two mods

The cleanup sweep moved six pieces of shared logic into `core`: `SettingsFile`,
`StatisticsText`, `ServerEdit`, `ClientOwnedObjects`, `ConnectionPrompt` and the server
operations. The rest of each mod is its own code, about 2.4k lines in KSP's `server/src` and 1.9k
in KSA's, with behavior that differs between the games and logic written twice. A test written once against `core`
covers only what the games share, so the unification comes first (phase 0).

Known differences, to rule on, and duplicates, to move into `core`:

| Area | KSP | KSA |
| --- | --- | --- |
| Service problems | `ProblemsWindow` at the first main menu, Hide by digest, a "Show problems" toggle | The log only |
| A game update breaking RPCs | A problems category, `CheckMissingMembers` | `CompatibilityPopup`, ignored per game version |
| Services failed to load | Each `Addon` does nothing, and the problems window gives the failure | No separate handling |
| Logging setting | `logLevel` | `debug_logging`, a checkbox |
| Info window | Its own rows | Its own rows, over `StatisticsText` |
| Confirming a client's disconnect | `ClientDisconnectDialog`, with the same three answers | A `PromptPopup` from `Addon.ConfirmDisconnect` |
| The connection prompt | A `PopupDialog`, other windows usable | A modal popup |
| Per-server errors | `MainWindow.Errors`, by server id | `Addon.Errors`, by server id |

* **The ruling covers each user-visible difference** that phase 0's audit finds, with the table
  above as its start. The user rules which game's behavior wins, as in the cleanup sweep.
* **The service problems dialog is one implementation.** Its content and the decision to show it
  move into `core`, and KSA gains the window. The `CompatibilityPopup` and KSP's game update
  category become one mechanism, by the ruling above.
* **What stays per game**: the drawing toolkit (IMGUI or ImGui), the settings file format
  (`settings.cfg` or `settings.toml`, with each format's key names), and the game hooks.
* **The behavior changes take changelog entries**, under `## server` and `## experimental/ksa`.

## One `Core` per start

Today each game's `Addon` runs the startup sequence itself: create `Core` and the
`ConnectionPrompt`, register the protocols, read the settings file, load the servers when the
file was readable, attach the events, and start the servers. The per-start state is held in
statics: `Core.instance`, `Configuration.instance`, KSP's `ConfigurationFile.Instance` and the KSP
`Addon`'s statics.

`Core` already owns the servers, the clients and the update loop. An instance takes over the
rest of a start:

| Owns | Notes |
| --- | --- |
| The startup sequence | The read with retries, the servers loaded only from a readable file, auto-start. Its order is tested in core |
| `Configuration` and `SettingsFile` | Retry, Use defaults, the read and save errors. `Configuration.Instance` goes: its 16 uses, 11 of them in `core`, read `Core.Configuration` |
| The servers | Add, replace, remove, start and stop, as now |
| The `ConnectionPrompt` | The game's dialog stays an adapter |
| The clock | Injectable, so the one-second Retry hold is tested |

Each game passes in adapters:

| Adapter | KSP | KSA |
| --- | --- | --- |
| Settings storage | `settings.cfg`, through `ConfigNode` | `settings.toml` |
| The prompt's dialog | `ClientConnectingDialog` | `PromptPopup` |
| Showing the server window | The toolbar window | The ImGui window |

* **The game creates the `Core` at startup and disposes it at unload.** Dispose stops every
  server and closes the prompt.
* **`Core.Instance` is the current instance.** The game sets it by creating one, and it is no
  longer created on first use. Its uses, about 35, keep working unchanged.
* **TestServer creates a `Core` with no settings storage.** It configures its servers from its
  command line, as now.
* **Core tests create a `Core` per test.** Today they share one singleton with no reset.
* **The constructor's `Services.Init` moves out**, to a once-per-process call: the service scan
  is not per start.
* **Process-wide state stays static**: the service registry (`Services`), `ServiceProblems`, the
  HTTP definitions, the registered protocols and the object store, which is per client.
* **Once-per-process work stays in each `Addon`**: the service scan, the mod bindings, KSA's
  assembly resolver and its Mods menu item, the Harmony patches.
* **`Core.Instance` is undocumented.** The transport API on the docs site is `ServerCore`, which
  is unchanged.

### The window model

A `ServerWindow` model in `core` gives what the main window shows: the read or save error, which
buttons show and whether each is enabled, the server rows with their state and errors, and the
start and stop label. Each game draws the model and passes clicks back to it.

* The model exposes properties the window reads each frame, so drawing allocates nothing.
* Core tests check the model through every case below. A game test checks only that its window
  draws the model.

### Service problems

The core tests cover finding the problems: `ScannerTest`, `BrokenProceduresTest`, `ModAPITest`,
and `ServiceProblemsTest` for the categories and the digest. No test covers how they are shown.

| Shown today | KSP | KSA |
| --- | --- | --- |
| Scan errors, warnings, failed mod integrations | `ProblemsWindow`, opened at the first main menu by `ServicesProblemsAddon`, unless the player hid these problems | The log only |
| Hiding | Stores the problems' digest as `HiddenServiceProblems`. A change of the problems shows the window again | None |
| The main window | A "Show problems" toggle, while there are problems | None |
| RPCs a game update broke | A problems category, from `CheckMissingMembers` | `CompatibilityPopup`, with its own ignored game version |
| The services failed to load | Each `Addon` checks `ServicesChecker.OK` and does nothing; the problems window gives the failure | No separate handling |

The scan runs once per process, over assemblies that cannot change within it, so no test reruns
it. The tests inject its result in its place:

* **An injection hook.** An internal member of `ServiceProblems` replaces the scan's result: the
  failure, the errors, the warnings, the failed mod integrations and the added categories. It
  resets the cached categories and digest. Both windows read only `Categories` and `Digest`, so
  everything after the scan sees the injected problems.
* **The decision to show moves into the start of a `Core`.** The window model gains the problems
  state: whether the problems window opens at the start (the digest against the hidden digest in
  the configuration), whether the main window shows its toggle, and Hide storing the digest. Today
  the decision sits in `ServicesProblemsAddon`, which runs once per process, so a reload would not
  reach it.
* **The disabled state moves into core too.** A `Core` that starts with failed services starts no
  servers, and its model gives the failure. KSP's `ServicesChecker.OK` checks in each `Addon` read
  it from the `Core`.
* **KSA gains the problems window** in phase 0, so the rest of this section holds for both games.
* **Process-wide state stays as it is.** The scan, the mod bindings and KSP's
  `CheckMissingMembers` still run once per process, and feed `ServiceProblems` as now.

## Reload

A reload disposes the `Core` and creates a new one, through the code the game runs at startup.

| Game | Reload |
| --- | --- |
| KSP | Dispose the `Core`, create a new one, and rebuild the scene's windows from it. The `Addon` component stays |
| KSA | Dispose the `Core`, create a new one, and rebind the windows to it |

No static is cleared by hand, so a reload cannot miss one.

### What only a game restart would test

| Behavior | Why no restart is needed |
| --- | --- |
| Once-per-process work: the service scan, the mod bindings, protocol registration, KSA's menu item and patches | It runs at every launch of every suite, and none of it reads the settings |
| The order in which the game calls the `Addon`'s entry points | It runs at every launch, and the start of a `Core` depends on no entry point but its own |
| The scan itself finding problems in a real assembly | The core tests find them, and the display is tested with injected problems |
| Files and sockets released at process exit | A reload tests the release harder: it binds the ports again in the same process |
| KSA's game-version popup shown once when the settings file is unreadable | It depends on the first frames after a start. Left untested, as an open question |

## The side channel

TestingTools listens on its own TCP port, from an entry point outside kRPC's core:

| Game | Entry point | Notes |
| --- | --- | --- |
| KSP | A `KSPAddon` (`Startup.Instantly`, once), as `AutoLoadGame` and `FrameCounter` already are | The TestingTools assembly loads with the game, so it outlives a reload |
| KSA | To settle in phase 3: a `[StarMapMod]` class in TestingTools, installed as its own mod folder, or a static started when kRPC loads its service assemblies | The assembly is never unloaded, so either outlives a reload |

### Why the controller is not a kRPC client

* **The tests remove its transport.** A locked settings file starts no server, a reload stops
  every server, and an empty server list leaves none.
* **A client would change the state the tests examine.** It shows in the client list and the
  statistics. With auto-accept off, it raises the prompt it is meant to answer.

The existing TestingTools services stay as they are, for the service tests.

### Protocol

* **Messages.** One JSON object per line each way: `{"command": ..., ...}` and
  `{"result": ...}` or `{"error": ...}`.
* **Threading.** The socket is read on a background thread. Each command runs on the main thread,
  and its reply goes out once it has run.
* **Address.** `127.0.0.1:50100` by default, settable from the test launcher. KSP game K under
  `-n` uses `127.0.0.(K+1)`, as its server does.
* **Installed only for tests**, with the rest of TestingTools.

| Command | Does |
| --- | --- |
| `frames n` | Replies after n more frames have been drawn |
| `reload` | Disposes the `Core` and creates a new one, and replies once it has started |
| `snapshot window` | The recorded content of a window from its last drawn frame, or null when it is not drawn |
| `click window control` | Queues a click on a control, applied at its next draw |
| `type window control text` | Queues a text field's new value, applied at its next draw |
| `log_mark`, `log_since mark` | The kRPC log lines written after a mark, captured by chaining `Logger.Writer` |
| `state` | The `Core`'s state with no window: the servers and whether each runs, the clients, the read and save errors, and whether the prompt is open |
| `set_problems problems`, `clear_problems` | Replaces the service problems through the injection hook, or restores the scan's, for the next `reload` |

The Python side is a small client in `tools/krpctools/krpctools/game/`, shared by both games. It
also has `wait_until (predicate, timeout)`, which polls a snapshot or the state frame by frame.

## Recorder

Both server windows are immediate mode, IMGUI in KSP and ImGui in KSA. No control tree survives a
frame for a test to read, so the windows report what they draw.

* **A thin helper per game** in front of the label, button, toggle and text field calls the
  windows make. KSP's `GUILayoutExtensions` already wraps part of them; KSA's `MainWindow` calls
  ImGui directly about 45 times.
* **Recording is off in play.** It switches on for a window while a test has asked for a snapshot
  within the last few seconds. Off, the helper is one branch on a static bool, with no allocation.
* **A record entry** holds the kind, the control's id, its text, whether it is enabled, and a
  field's value.
* **Control ids** are the window's own names: the label text, scoped by the server's name for a
  server row (`servers/Default Server/Edit`). The recorder rejects a duplicate id within a frame.
* **Clicks.** A queued click makes the helper return true for that control at its next draw, as a
  real click would. In KSP the click goes in the event pass where IMGUI delivers a mouse up, so the
  layout pass and the repaint pass of one frame see the same controls.
* **KSP's dialogs** (`ClientConnectingDialog`, `OptionDialog`) are stock `PopupDialog`s, built on
  KSP's retained UI. TestingTools reads and clicks them through that UI, as its `ClickButton` and
  `TypeText` procedures do for the UI service tests, with no recorder.
* **Checks read text**, not layout: the error line, the server rows, button labels and their
  enabled state. A layout change breaks no test.

## Settings files and ports

The test owns the files and ports, and the game needs no help with either.

| Case | How the test sets it up |
| --- | --- |
| Unreadable settings | Linux: mode 000 on the file. Windows: the file held open with no sharing. Then `reload` |
| Unreadable `.bak` target | A directory named `settings.toml.bak` (KSA) or `settings.cfg.bak` (KSP) |
| A failed save | The settings file's folder made read-only while the window edits a server |
| Empty server list | A settings file with no servers, then `reload` |
| A port in use | A socket bound to the port before `reload` or a start |

* The launchers already copy the test settings into place before each launch. A test restores
  them after it changes them.
* The KSA settings live in the player's documents folder, and the launcher replaces them with
  the test settings today. These tests write that file far more, so phase 3 sets the player's
  copy aside and restores it, as KSP's game settings are.
* The core tests set up the same cases on temporary files, with the clock and the retry wait
  injected.

## Test cases

The first suites turn the hand checks of the KSA server cleanup into tests. Core tests cover
every case. The game tests take one path per area, in both games unless marked.

| Area | Core tests | Game tests |
| --- | --- | --- |
| Startup | Auto-start, on and off. An empty server list starts none, and stays empty in the next `Core`. A port in use fails that server, with its error in the model, and the rest start | Auto-start starts the test servers. A port in use shows its error in the window |
| Unreadable settings | No servers and both buttons in the model. Retry with the file still locked keeps the error, and disables the buttons for a second. Retry after unlocking loads and starts the servers. Use defaults with a backup, and with the backup failing. Each logs its line | The window opens itself with the error and both buttons. Retry after unlocking starts the servers. Use defaults starts the default servers |
| Saving | A failed save shows its error until a save succeeds | A failed save shows in the window, and clears |
| Edit form | Each invalid value, its error and the blocked save. A valid edit saves, and holds in the next `Core`. Add, remove and clear | One invalid value shows its error. One valid edit saves and survives a reload |
| Connection prompt | Allow, Deny, a client leaving while asked, a second client queued behind the first, Allow with "don't ask again", the answer kept when another client connects, a stop of the prompt's own server and of another | Allow and Deny through each game's dialog. A client leaving closes the dialog |
| Service problems | Problems the player has not hidden open the window at the start, and hidden ones do not. Changed problems open it again. Hide stores the digest. The toggle shows only while there are problems. A failure gives the disabled state, with no servers | Injected problems open the window with their categories and lines after a reload. Hide keeps it closed after the next reload, and changed problems bring it back. Injected failed services start no servers, and the window gives the failure |
| Info window | The statistics text with a connected client | The client list shows a connected client |
| KSP scenes | None | The window and the prompt survive a scene change |

## Phases

Each phase merges on its own.

| Phase | Work |
| --- | --- |
| 0 | Unify the two mods: an audit of each mod's behavior against the other's, the user's rulings, then each shared behavior moved into `core` with its core tests. KSA gains the problems window. Several PRs, one per area |
| 1 | `Core` as one instance per start, owning the configuration, the settings file, the prompt and the startup sequence, with both games moved onto it. Core tests of the startup sequence, the settings file and the prompt through a `Core`. Behavior unchanged |
| 2 | The `ServerWindow` model in `core`, drawn by both games' main windows, with its core tests. The problems state and the disabled state in it, and the injection hook |
| 3 | The side channel and its Python client, with `frames`, `state`, `reload` and the log commands, in both games. The KSA entry point decision |
| 4 | The recorder in KSA's windows, and `snapshot`, `click` and `type` |
| 5 | KSA `test_mod.py`, the game cases above |
| 6 | The recorder in KSP's windows, and the `PopupDialog` driving |
| 7 | KSP `test_mod.py` |

Phases 0 to 2 are the main gain. They hold the logic once, and catch a startup-order defect
without a game. KSA's game phases go first, as no tool drives its windows today.

## Open questions

* The rulings on the differences between the mods (phase 0).
* The KSA entry point for the side channel (phase 3).
* The IMGUI event pass that carries a queued click in KSP (phase 6).
* What a reload does to KSP's stock toolbar button, which the `Addon` adds per scene.
* KSA's game-version popup shown once when the settings file is unreadable, which only a game
  restart reaches.
