# Build and test tools

**Status:** in progress. Part of [kRPC for KSA](README.md). The `--reference-dir` option of
`krpc-servicedefs` merged in PR #1271, and the shared harness core in PR #1299. The KSA harness
backend and the Bazel targets are built, not yet in a PR (see *As built*).

Most tools are already game-agnostic. The in-game test harness and the service lists are the two
that assume KSP.

| Tool | Game coupling now | Change |
| --- | --- | --- |
| `tools/krpctest` | Installs mods into GameData, launches KSP, loads a save | Split into a shared core and a backend per game. Done for KSP as `krpctools.game` (PR #1299) |
| `//tools/game:test-ksp` (was `//:test-ingame`) | KSP | Plus a KSA target |
| `//tools/game:run-ksp` (was `//:run-ksp`) | KSP | Stays, plus a KSA target |
| `krpc-servicedefs` | Copies the KSP assemblies | Takes the game's reference directory. Done in PR #1271 |
| `tools/krpctools/services.bzl` | One list, KSP services included | A shared list plus one list per game |
| clientgen, docgen | none | none |
| `experimental/ksa/grpc/protogen.py` | KSA | A Bazel target writing the `.proto` from the service definitions |
| `TestServer`, conformance suite | none | none |
| `experimental/ksa/*.sh`, `*.bat` | KSA | Replaced by Bazel targets and the release scripts |

## In-game test harness

`krpctest` today mixes three things: pytest integration, assertions and waits, and KSP launch and
install. The KSA prototype has its own `ksatest.py` with the same shape.

| Layer | Contents | Shared |
| --- | --- | --- |
| Core | pytest plugin, connection fixture, assertions, `wait_for` helpers, stage logging | yes |
| Backend | install, launch, load a save, stop, log path | one per game |
| Fixtures | saves, craft, test vehicles, `TestingTools` service | one per game |

| Backend | Install | Launch | Notes |
| --- | --- | --- | --- |
| KSP | GameData reconciled to the declared `mods` | `KSP.x86_64` / `KSP_x64.exe` | As now |
| KSA | the mod folder and its `manifest.toml` entry | StarMap under `dotnet` (Linux), StarMap (Windows) | The game shows a "Configuration" window unless "Always Show" is unticked |

* **`--no-launch` and test selection work the same** for both games.
* **KSA has no mod sets yet.** Its backend installs StarMap and kRPC only.
* **The harness is `krpctools.game`**, a game-agnostic core with one extension per game, moved out
  of `krpctest` by PR #1299. See [krpctest-in-krpctools.md](../build-tools/krpctest-in-krpctools.md).

## As built

Everything sits in `experimental/ksa`, ahead of the `ksp/` and `ksa/` layout move.

| Script | Bazel target |
| --- | --- |
| `build.sh`, `build.bat` | `//experimental/ksa:mod`, `:mod-testing`, `:install`, `//experimental/ksa/stubs` |
| `test.sh`, `test.bat` | `//experimental/ksa:test-ksa` |
| `run-ksa.sh`, `run-ksa.bat`, `install-starmap.*` | `//experimental/ksa:run-ksa`, with StarMap pinned as `@starmap` |
| `docs.sh` | `//experimental/ksa/doc:html`, `:serve` |
| `release.sh` | `//experimental/ksa:release` |
| `publish-docs.sh` | stays a Linux script on the Bazel docs output, until CI publishes the docs |

* **The KSA backend is `BazelKSA`** in `experimental/ksa/game`, a `krpctools.game.game.Game`.
  The `krpctools` package gains no KSA code. The tests keep `ksatest.TestCase`, now a subclass of
  the shared `TestCase`.
* **StarMap runs from `../StarMap`**, refreshed from `@starmap` when it holds another release.
  StarMap writes its config beside itself, so it cannot run from the read-only runfiles.
* **The game's output goes to `experimental/ksa/bin/ksa.log`**, which `run-ksa` follows. KSA names
  its own log by the launch time.
* **The KSA docs build without `-n`.** The generated API pages hold references with no target,
  such as the C-nano client's types.

## Service lists

`services.bzl` lists every service the clients are generated for, SpaceCenter and the KSP mod
services included.

| List | Services | Used by |
| --- | --- | --- |
| Shared | `KRPC`, `StdLib`, `TestService` | every client, the client tests |
| KSP | `SpaceCenter`, `Drawing`, `UI`, mod services | the KSP stub packages, KSP docs |
| KSA | `KSA` | the KSA stub packages, KSA docs |

See [releases.md](../releases.md) for where each list's stubs ship.

## Service definitions

`krpc-servicedefs` loads a service assembly by reflection and needs the game assemblies to resolve
its types. Stub assemblies are enough, since nothing runs. A repeatable `--reference-dir` option
replaced the KSP directory argument in PR #1271 (#1228). The KSA build still calls the 0.7.0
`ServiceDefinitions` binary with `--reference-dir`, and moves to `krpc-servicedefs` when it builds
against krpctools 0.8.
