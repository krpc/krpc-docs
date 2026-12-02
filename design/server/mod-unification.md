# One mod for both games

**Status:** proposal, awaiting the rulings below. Phase 0 of the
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
| Packaging | | The gRPC load context and its runtime folder |

## What moves into `core`

| Unit | `core` gains | Replaces |
| --- | --- | --- |
| Problems | A problems model: the categories from the scan, the mod bindings and the game's checks; the digest of the whole content; open at start against `HiddenProblems`; Hide; the toggle. A game version check given the game's name and both versions, and extra broken RPCs. One entry point that runs the checks, catching a failed scan | `ServicesChecker`, `ServicesProblemsAddon`, `ProblemsWindow`'s logic, `GameCompatibility`, `CompatibilityPopup`, `ignored_ksa_version` |
| Settings | A settings store: the startup read with retries, Retry, Use defaults, the defaults when there is no file, clamps, tolerant server entries, the missing file and invalid setting log lines, save. The game passes a format with `Parse` and `Write` | Each `ConfigurationFile`'s sequence |
| Startup | The start of a `Core`: check the services, read the settings, apply the log level, register the protocols, load the servers, auto-start, own the connection prompt. Leaving a game. Dispose stops the servers and closes the prompt | Each `Addon`'s startup, `NoGameAddon`'s body |
| Main window | `ServerWindow`, `ServerRow`, `ClientRow` and `SettingsForm` models, with the per-server errors, the open edits, the number fields' validation, start and stop all, add, remove, Cancel. `ServerEdit` gains its labels, the name length and the character filters | Both `MainWindow`s and `EditServer`s, less the drawing |
| Prompts | A prompt model: a message and its answers. The connection prompt and the disconnect confirmation both give one | The prompt text in each game, `ClientDisconnectDialog`'s logic, `Addon.ConfirmDisconnect` |
| Info window | An info model: sections, rows, the 0.2 s refresh on an injectable clock | Both `InfoWindow`s' rows and refresh |
| Utilities | Deferred main thread actions (one queue for the three copies), the sweep settle detector, client owned overrides over `ClientOwnedObjects`, `IsLoaded` for mod assemblies | `GameSceneSwitcher.QueueLoad`, SpaceCenter's `RunInUpdate`, KSA's `AfterFrame`, `SweepObjectStore`'s counting, `ClientOwnedOverrides`, `ModAssembly` |
| gRPC | `ProtoCodec` in `core`, sharing `Encoder`'s helpers. The server in a net10 assembly beside `core`, with unit tests | `experimental/ksa/server/grpc/src` |

The models go in a new `core/src/Windows/` folder, namespace `KRPC.Windows`. `KRPC.UI` is the UI
service's.

The startup unit is phase 1 of the [mod tests design](mod-tests.md), one `Core` per start, and the
main window unit is its phase 2. This design takes both into phase 0, as the start and the window
are where the games differ most.

## Rulings

Each difference the [audit](../../analysis/mod-unification.md#differences-between-the-games)
found, with a recommendation.

### Lifecycle

| # | Difference | Recommendation |
| --- | --- | --- |
| D1 | KSP stops the servers at the main menu; KSA runs them always | Per game: `core` gives "leave the game", and KSP calls it at the main menu. A KSP main menu has no game for the RPCs |
| D2 | KSP auto-starts at every scene; KSA once | Auto-start once per start of a `Core`, and when entering a game after leaving one. A server stopped by hand stays stopped across scenes |
| D3 | Start errors replace or append, kept or lost | Start all clears every error, a failure appends. The errors live in the model, so they last the session |
| D4 | Services that fail to load | Both disable kRPC and show the failure in the problems window. KSA stops failing silently |
| D31 | KSP loses the window's state at a scene change | Follows from the models: the errors, open edits and the advanced section last the session |

### Settings

| # | Difference | Recommendation |
| --- | --- | --- |
| D5 | Main window open on a new install: KSP yes, KSA no | Open in both, as the window is how a new player finds the servers |
| D6 | `logLevel` against `debug_logging` | A bool in both, `debugLogging` and `debug_logging`. KSP's checkbox already turns Warning into Info. A KSP file's `logLevel` is dropped at the next save |
| D7 | An invalid server entry | KSA's rules: drop an entry with no protocol, with a warning; a new id for a bad one; "Server N" for no name |
| D8 | Missing file and invalid setting log lines | KSA's lines in both |

### Problems

| # | Difference | Recommendation |
| --- | --- | --- |
| D9 | What is shown | Everything in one window in both: scan errors and warnings, failed mod integrations, broken RPCs, failed patches (KSA) |
| D10 | A game version change with nothing broken | A category only when the game is newer than the build, as every KSA update is. An older game within the supported range only logs, as KSP does now for 1.12.x |
| D11 | When the broken RPC check runs | Always, as KSP does |
| D12 | Broken RPC lines | KSP's: `Service.Class.Member: missing member`. A failed patch gives `RPC: needs the patch of X` |
| D13 | Hiding | KSP's digest. The version is in the content, so a hide holds until the game updates, as KSA's does. `ignored_ksa_version` goes |
| D14 | "Show problems" toggle | In both |

### Main window

| # | Difference | Recommendation |
| --- | --- | --- |
| D15 | Title | "kRPC v0.8.x" in both |
| D16 | Unavailable server | The model's status is Running, Stopped or Unavailable. KSP draws Unavailable as its unlit lamp; KSA keeps "ERROR" |
| D17 | Address row | Labeled "Address" in both, which fixes KSA's |
| D18 | Edit | KSA's: clear the errors and expand the row |
| D19 | Cancel | KSA's: a "Cancel" button in both |
| D20 | Add server | KSA's: the new row expanded |
| D21 | Advanced settings | KSP's "Show advanced settings" toggle in KSP and KSA's header in KSA are toolkit forms. One label, "Advanced settings" |
| D22 | Pause label | KSP's "Pause the server when the game pauses", which the docs use |
| D23 | Number fields | A digit filter and KSA's message in both, parsed in the invariant culture |
| D24 | Unit placement | Per toolkit: the model gives the label and the unit apart |
| D25 | "Show info" | KSP's: always shown, as the docs describe |
| D26 | Server name | 30 characters in both. Its place is per toolkit |
| D27 | Field labels | No colon, as KSA |
| D28 | Manual address | KSA's: any text, so a host name or an IPv6 address can be typed. `ServerEdit` validates it on Save |
| D29 | Field length | `Setting.MaxLength` in both. KSA's text fields size their buffer from it |
| D30 | Disconnect confirmation | KSP's: the address in the text, one confirmation at a time |
| D32 | KSA's repeated log prefix | KSA's writer drops the prefix its log category already gives |

## Pull requests

Each merges on its own, with its core tests, changelog entries under `## server` and
`## experimental/ksa`, and the docs pages it changes. The order puts the problems window first, as
the user asked, then builds the start and the window on the settings store.

| # | Unit | Rulings | Notes |
| --- | --- | --- | --- |
| 1 | Problems | D4, D9-D14 | KSA gains the window and the toggle. The game chooses when to show it |
| 2 | Settings store | D5-D8 | Fixes KSP's malformed id. Both formats keep their keys, except D6 |
| 3 | Startup and one `Core` per start | D1-D3 | `Configuration.Instance` goes. Core tests of the start order |
| 4 | Main window and prompts | D15-D31 | The largest. Both games draw the models |
| 5 | Info window | | No ruling: the rows already match |
| 6 | Utilities | | Deferred actions, sweep settle, client owned overrides, `IsLoaded`. Behavior unchanged, except that a failed deferred action is logged in KSP |
| 7 | gRPC | | `ProtoCodec` into `core`, the server beside it, its unit tests and its three defects. Ruling: whether gRPC serves the KRPC service |

1 to 3 change the two games' start, so each runs both games' server tests in the game. 4 needs
the window checklist in both games.

## Docs

| Page | Changes with |
| --- | --- |
| `doc/src/getting-started.rst` | D5, D14, D19, D21, D22, D25, the problems window |
| `doc/src/extending/errors.rst` | The problems window, now in both games |
| `doc/src/user-guide/server-performance.rst` | D21, D23 |
| `doc/src/extending/testing.rst` | D6, if a test settings file sets `logLevel` |
| `experimental/ksa/doc/src/getting-started.rst` | D5, D10, D13, D21, D25, the problems window in place of the "Game Versions" pop-up |
| `experimental/ksa/doc/src/grpc.rst`, `http.rst` | D18-D20, if their steps name the buttons |
| Screenshots in `doc/src/images/getting-started/` | 4, if the KSP window's look changes |

## Open questions

* The rulings above.
* Whether gRPC serves the KRPC service (unit 7).
* Whether kRPC's IMGUI windows stay usable while KSP's modal connection prompt is open. Checked in
  the game in unit 4.
