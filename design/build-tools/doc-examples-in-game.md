# Run the documentation examples in game

**Status:** in progress. Phases 1 to 6 are built, and every language runs, see [As built](#as-built). Not yet in a pull request. Phase 7 is open.

The examples in `doc/src/scripts/` are compiled, type-checked and linted, but never run against a
game. About 600 runnable programs in seven languages can drift from the API, or fail at run time,
with no test noticing. The only runs so far are a one-off over the Python client guide examples
([test_doc_examples.py](../client-conformance/test_doc_examples.py)) and the KSA
`experimental/ksa/test/test_examples.py`.

This design adds an in-game suite, run like the service tests:

```
bazel run //tools/game:test-ksp -- doc/test -m "python and not slow"
```

## Decisions

| Question | Decision |
| --- | --- |
| What a pass proves | Every example runs without error. Selected examples also check the game state afterward, such as an orbit reached or parachutes deployed |
| Languages | All seven, one phase each, Python first |
| C examples, which open a serial port | The test build redirects the serial connect to TCP. The published sources stay unchanged |
| JavaScript, which needs a WebSockets server | A second server on port 50001 in the test settings. A test-only runner rewrites the examples' port |

## Layout

`doc/test/`, a new package:

| File | Holds |
| --- | --- |
| `spec.py` | The dataclasses: `Setup`, the run modes, `Example`. No `krpc` imports, so a non-game test can load it |
| `examples.py` | The manifest: `SETUPS`, and one `Example` per key |
| `unsupported.txt`, `expected-failures.txt` | The exclusions, in the conformance listing format |
| `coverage_test.py` | The non-game check, in `//doc:test` |
| `test_examples.py` | Generates the test classes from the manifest |
| `setups.py` | Brings the game to a setup, and restores it between tests |
| `runner.py` | Starts an example, applies its run mode, stops it |
| `checks.py` | Post-run checks and during-run hooks |
| `conftest.py` | Builds the selected examples' Bazel targets once per session |

## The manifest

An example's **key** is its path under `doc/src/scripts`, without the extension. The client guide
folders (`python/`, `cpp/`, ...) fold into one `client/` namespace, so `python/Streaming1.py` and
`cpp/Streaming1.cpp` share the key `client/Streaming1`. One `Example` covers every language that
has the file, which makes about 170 entries for about 600 files.

```python
Example("client/Streaming1", "orbit", run=Loop())
Example("client/Callbacks", "orbit",
        run=Interactive(checks.toggle_abort, then=Loop(8)),
        expect_output=(r"Abort 1 called with a value of True",))
Example("tutorials/launch-into-orbit/LaunchIntoOrbit", "launch-into-orbit",
        run=Exit(timeout=1200), slow=True, check=checks.in_orbit(periapsis=70_000))
```

| Field | Meaning |
| --- | --- |
| `setup` | A named `Setup`: craft and its folder, placement (pad, orbit, flight, landed), scene, a target vessel, a quicksave, mods. `fresh` relaunches before each test, for examples that stage or crash |
| `run` | `Exit(timeout)`: exits 0 in time. `Loop(seconds)`: still running and printing after `seconds`. `Interactive(during, then)`: a hook acts on the game mid-run, such as toggling abort or raising the altitude, then `Exit` or `Loop` applies |
| `expect_output` | Regexes stdout must match |
| `check` | A function run against the game afterward |
| `slow` | Marks a long flight, deselected with `-m "not slow"` |
| `per_language` | Field overrides for one language |

Every mode also requires an empty stderr. A deprecation warning from an example is a defect.

### Exclusions and coverage

`unsupported.txt` lists what this harness cannot run, and `expected-failures.txt` what runs but
fails today. Each line is `<language|*> <key>  # reason`, as in the conformance listings. An
expected failure is a strict xfail, so a fix fails the run until its line goes.

Unsupported to start with:
- `Connecting2`, which connects to a fixed remote address.
- The JavaScript examples that need a browser DOM.
- The CommonJS WebSockets protocol scripts.
- The serial IO protocol script.
- Docking guidance, which needs curses and numpy.
- The RasterPropMonitor camera video, which needs Pillow and a display.
- The `extending/` clients, which need the example service installed.

`coverage_test.py` runs in `//:test`. It fails when an example file is neither in the manifest nor
listed, and on a manifest key or listing line that matches no file. A new example in any language
fails `//:test` until it is declared.

## Test generation and game state

`krpctools.game.TestCase` is a `unittest.TestCase`, so pytest parametrization is out. The
generator builds one class per (setup, mods) pair with `type()`, and one test method per example
and language, marked `example`, `<language>` and `slow` where it applies. The class's `mods` makes
the existing plugin group mod sets, one game restart each.

| Step | Does |
| --- | --- |
| `setUpClass` | Establishes the setup: launches the craft with `launch(directory=...)`, places it with the Debug service, sets the scene and target |
| `setUp` | Verify and repair: relaunches only if the scene, the active vessel or its part count changed. Otherwise resets the throttle, SAS, RCS, abort and the placement |

The cheap, shared setups come first and the scene-changing ones last, so `orbit` is set up once for
about 200 tests.

## Running each language

`conftest.py` collects the targets of the selected tests, runs one `bazel build`, and finds the
outputs with `bazel cquery`, as `tools/game/bazel_ksp.py` does. A compile error fails before the
game launches. Each example starts in its own process group, with its output in temporary
files, and the harness kills the whole group.

| Phase | Language | Runnable as |
| --- | --- | --- |
| 1 | Python | The test process's interpreter and `sys.path`. No build step |
| 2 | C++, Java | The existing `//doc:compile-scripts-{cpp,java}/<path>` binaries |
| 3 | C-nano | New test-only binaries built with `-Dkrpc_open_serial=krpc_example_open_serial`, linked with a shim that opens TCP to `127.0.0.1:50000` |
| 4 | Lua | New `lua_binary` targets, one per example |
| 5 | C# | `csharp_binary` targets, replacing the compile-only libraries |
| 6 | JavaScript | One `js_binary` runner: wraps the global `WebSocket` to rewrite port 50000 to 50001, maps `@krpc-org/krpc` with a loader hook, and exits once the module's top level finishes, as most examples leave the connection open |
| 7 | `extending/` clients | Optional: install the example service as a test add-on |

The test `settings.cfg` gains a LocalSocket server, so `ConnectingLocal` runs unchanged, and in
phase 6 the WebSockets server.

Each phase is one pull request. Phases 2 to 7 enable a language and fill in its listings, as the
manifest and setups are shared.

## Rejected options

| Option | Why not |
| --- | --- |
| An address override environment variable in every client | A public feature in seven clients, with conformance requirements. Its own issue if wanted |
| WebSockets on port 50000, TCP moved | Breaks every other client's default |
| Changing the C examples to TCP | C-nano users are mostly on microcontrollers, where serial is the right example |
| A data file for the manifest | Setups, hooks and checks are code |

## Runtime

Rough estimates, replaced by measurements as each phase lands:

| Subset | Time |
| --- | --- |
| Python, not slow | 15 to 20 min |
| One compiled language, not slow | 10 to 15 min |
| Slow tutorials, all languages | 1 to 1.5 h |
| Mod sets | 45 to 60 min |
| Everything | 3 to 4 h |

## As built

### Phase 1: Python

All 143 Python examples pass, but for one skipped. Measured:

| Subset | Examples | Time |
| --- | --- | --- |
| Stock, not slow | 120 | 25.5 min |
| Slow: the home page launch, sub-orbital flight | 2 | 16 min |
| Mods, one game per mod set | 10 | 14.6 min |

Changes from the design:

| Change | Why |
| --- | --- |
| `Example.prepare`, a hook run before the example | Some examples assume a game state the setup cannot express: a servo group named `MyGroup`, a camera switched on, engines firing |
| `Interactive.ready`, a pattern the output must match before the hook acts | An example that has connected may not have opened its stream yet. Replacing the vessel then left `StreamEnd` streaming the new one |
| `@skip` after the key in `expected-failures.txt` | A strict expected failure still runs. The launch into orbit tutorial chases its node at 5% throttle without end |
| The restore between examples calls `AutoPilot.Reset` | `ManualUpdate` leaves the vessel's auto-pilot in manual mode, and the next example's `wait` throws |

Found by the run:
- `ManualUpdate` called `AutoPilot.Update` without engaging the auto-pilot. Its preamble now engages it.
- The launch into orbit tutorial never finishes its burn. Its fine tuning at 5% throttle turns the
  vessel end over end chasing the node. Listed with `@skip` at first, now being fixed.
- Infernal Robotics builds a vessel's servo groups again shortly after launch, which undoes a
  rename made before then.

### Phases 2 to 6: the other languages

Every example passes in every language, but for the listed ones. Measured, stock and slow
examples against one game:

| Language | Examples | Time |
| --- | --- | --- |
| C++ and Java | 118 stock, 4 slow | 10.4 min, 13.6 min |
| C-nano | 48 | 9.5 min |
| Lua | 50 | 13.8 min |
| C# | 82 | 16.2 min |
| JavaScript | 58 | 6.5 min |
| Mods, C++ and Java | 18 | 18.4 min |
| Mods, the other four | 35 | 26 min |

Changes from the design:

| Change | Why |
| --- | --- |
| Binaries run under `stdbuf -oL` | C's standard output to a file is flushed a block at a time, so a looping C-nano or Lua example stopped after five seconds had printed nothing |
| A C# example runs in its runfiles, not an empty folder | The .NET runtime finds the assemblies by paths relative to the working directory |
| The JavaScript runner gets `KRPC_EXAMPLE_MODE` | It ends an example that runs to completion, and must not end one waiting on callbacks |
| `Setup.reload`: a quicksave and quickload once set up | The save's record of its vessels still holds the vessels a launch removed, so an example launching without clearing the pad found it occupied |
| `Setup.vessels`: further vessels launched from the runway | The target examples need a vessel other than the active one |
| No local socket redirect for C-nano | `ConnectingLocal.c` names the default path on Linux for user 1000, so it runs as is on the test machine only |

Found by the run:
- The Lua launcher from `//tools/build:lua.bzl` resolved its runfiles by the package depth, so it
  failed for a target whose name holds a slash.
- The Lua MechJeb example used the deprecated `krpc.platform.sleep`.
- `js/StreamScope.js` uses `await using`, which needs Node.js 24, and the build runs Node.js 22.
  Listed as unsupported; the guide states the requirement.
- Craft staged into the save's `Ships/VAB` folder stay there, so a game without their mods shows
  a loading error for each. The framework's issue, not the harness's.

### Expected failures dropped

`expected-failures.txt` and its `@skip` flag are gone. A failing example is fixed rather than
listed, so `unsupported.txt`, for the examples the harness cannot run, is the only listing.
