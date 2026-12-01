# Code Coverage

**Status:** in progress. Phase 0 is done, not yet in a PR. Needed before the test phase of the
[code cleanup sweep](../code-cleanup.md) (phase 4), which checks that coverage does not drop.

## Problem

kRPC has no code coverage reports. Nothing tells a contributor, or an agent working on a feature,
whether the tests reach the code a change touches. The tests span seven languages and three ways of
running code:

 * **Direct tests.** The test binary is the code under test: `cc_test`, `py_test`,
   `csharp_nunit_test`, the Java and Lua unit tests.
 * **Harness tests.** `client_test` and `conformance_test` are a Python `py_test` harness. It starts
   the C# `TestServer` and a client's test executable or testee as subprocesses. Most client code,
   and most of `core`, is reached this way.
 * **In-game tests.** The KSP server plugin and every service run only inside the game, under
   Unity's Mono. The KSA server and services run inside KSA, under .NET.

## Goals

| Goal | Meaning |
| --- | --- |
| Every component | Each component in the changelog list, plus `core` and the other Python tools. In-game code comes last |
| Whole-project report | One HTML summary and one machine-readable file for the whole repo, with per-file drill-down |
| Per-language drill-down | The native report of each language's tool, kept for detail the summary lacks |
| Agent friendly | One command prints a per-component table and a verdict line, and reports the coverage of the lines a branch changed |
| Choosable test set | The server's coverage from its unit tests alone, or from one client's conformance tests, and so on |
| Local first | An informational dev tool to start with. A CI job, and later a gate, come after |
| Incremental | Each language is added on its own, and the tool is useful from the first one |

## Terms

 * **Component.** A set of source files reported together, such as `client/python` or `core`.
 * **Test set.** A set of Bazel test targets whose coverage is counted. `core:unit` is `//core:test`
   alone. `client/python:conformance` is the Python conformance targets. A report is one or more
   components, measured by one or more test sets.

"Test set" avoids "source", which a coverage report uses for source files.

## Design

### Driver

`tools/coverage.py`, a script run outside Bazel, as `tools/gates.py` is. It runs `bazel coverage`
on the test sets asked for, then builds the report from the results:

```
tools/coverage.py                                  # every component, every test set
tools/coverage.py client/python                    # one component, every test set that reaches it
tools/coverage.py core --tests core:unit           # core from its unit tests alone
tools/coverage.py core --tests client/python:conformance
tools/coverage.py client/python --diff main        # the lines changed since main
tools/coverage.py --report-only ...                # re-slice the last run without running tests
```

 * `--config=coverage` in `.bazelrc` holds the flags: `--instrumentation_filter` for product code,
   and `--test_env` for the tools below.
 * Bazel keeps a coverage file per test target in `bazel-testlogs/<target>/`. The report tool merges
   those files itself, so a test set is a choice of targets made at report time. One full run serves
   any slicing after it, through `--report-only`.
 * `bazel coverage` caches its results as `bazel test` does. A second run of the same test set
   re-runs only what changed.

### Collection per language

Every tool's output is converted to LCOV per test target. LCOV is the one format all the tools emit
or convert to, and Bazel merges it natively.

| Language | Tool | Direct tests | Harness tests | Native drill-down |
| --- | --- | --- | --- | --- |
| C++, C-nano | LLVM source-based coverage, from the `toolchains_llvm` toolchain | Native `bazel coverage` | The child inherits `LLVM_PROFILE_FILE`. Bazel's collector exports every `cc_binary` in the test's `data`, so the harness needs no adapter (phase 0) | `llvm-cov show -format=html` |
| Python | coverage.py | Native in `rules_python` (`configure_coverage_tool`) | `patch = subprocess` (coverage.py 7.10+) measures child Python processes | `coverage html` |
| C# | coverlet, static instrumentation of the assemblies on disk | `csharp_nunit_test` in `tools/build/csharp.bzl` wraps the rules_dotnet test, and runs it under `coverlet.console` (phase 0) | A C# test run as a harness child is measured by its own wrapper (phase 0). `TestServer` needs an adapter. Hits are written at `ProcessExit`, so `TestServer` handles `SIGTERM` and returns from `Main` (phase 0) | ReportGenerator |
| Java | JaCoCo | Native in `rules_java` | Check whether the `java_binary` launcher picks up coverage from the environment. Otherwise the harness adds `-javaagent` | JaCoCo HTML |
| JavaScript | c8, over V8's built-in coverage | Not needed: every JS test is a harness test | The child inherits `NODE_V8_COVERAGE`. c8 maps the result to the TypeScript through source maps | c8 HTML |
| Lua | luacov | Load luacov through `LUA_INIT` | `LUA_INIT` reaches the child | `luacov-html` |

**The harness is the one place that knows a child is a client.** `run_client_test.py` and the
conformance runner get one coverage adapter per language that needs one. C++, C-nano and a C# test
need none, as phase 0 found. Each adapter sets the child's environment,
then converts its raw output to LCOV in the test's coverage output. The harness itself, the
`TestServer` and the test code are outside the instrumentation filter. `TestServer` is the exception
in the C# row: it hosts `core`.

The in-game tests are a separate phase, below.

### Components

A manifest, `tools/coverage/components.toml`, maps each component to its source globs and language.
It starts from `COMPONENTS` in `tools/release/changelog.py`, and adds `core` and the Python tools
outside `krpctools`. A test checks that every source file under a covered tree belongs to exactly one
component.

 * **Generated code** goes in its own category per component. This covers client stubs from
   `clientgen` and code generated from the `.proto` files. A component's figure leaves it out by
   default, as the tests reach only the `TestService` stubs.
 * **Targets built twice.** `core` ships as `net472` and is tested as `net10.0`, from the same
   sources. The `net10.0` build is the one measured, so `#if` branches for `net472` show as
   unreached.

### Test sets

Test sets come from `bazel query`, never from a hand-kept list. A new test joins its set when it is
added.

| Test set | Targets |
| --- | --- |
| `all` (default) | Every target in `//:test` that reaches the component |
| `<component>:unit` | The component's own tests, minus harness tests |
| `<client>:client` | The client's `client_test` targets (`attr(generator_function, client_test, ...)`) |
| `<client>:conformance` | The client's `conformance_test` targets, every protocol |
| `<client>:conformance-<protocol>` | One protocol |
| `ingame:<service>` | A later phase: an in-game run's results |
| A Bazel label | Any target or pattern, for a set the names do not cover |

### Metrics

 * **Line coverage** is the headline figure, as every tool reports it.
 * **Function and branch coverage** are shown where the tool reports them. They are not compared
   across languages, as each tool counts branches its own way.
 * **Diff coverage.** With `--diff <ref>`, the report counts only the lines changed since `<ref>`.
   It lists the changed lines no test reached, by file and line range. This is the figure an agent
   checks.

### Output

Every run writes to `coverage/` at the repo root, which `.gitignore` lists:

| File | Contents |
| --- | --- |
| `summary.json` | Per component and per file: lines, functions and branches found and hit, the test sets used, the commit, and diff coverage when asked for. Versioned schema |
| `lcov.info` | The merged LCOV for everything reported |
| `index.html` | A summary table per component, linking to the per-file pages |
| `files/` | An annotated source page per file, from the merged LCOV |
| `native/<language>/` | Each tool's own HTML report, when `--native` asks for it |

The summary pages are rendered by the report tool, in Python, from the merged LCOV. It needs no
`genhtml` or Perl, which keeps the build hermetic. The native reports are optional, as each costs a
second pass over the raw data.

Stdout is a table and a last-line verdict, in the shape of `gates.py`:

```
component       test sets   lines  hit    line %  diff
core            core:unit   9120   7012   76.9
client/python   all         3120   2741   87.9    46/52
  client/python/krpc/client.py: 212-215, 240
coverage: core 76.9%, client/python 87.9% (diff 46/52)
```

## Phase 0 Results

| Finding | Consequence |
| --- | --- |
| With `--experimental_generate_llvm_lcov`, Bazel's C++ collector exports each binary whose `runtime_objects_list.txt` is in the test's coverage manifest. A `cc_binary` in a `py_test`'s `data` is one. Without the flag, `coverage.dat` is raw profile data | `.bazelrc` sets the flag for `bazel coverage`. The C++ `client_test` and `conformance_test` targets report the client's sources with no harness change |
| A Starlark test rule runs Bazel's LCOV merger only if it declares `_lcov_merger`. The merger keeps only the sources listed in the test's coverage manifest | The C# wrapper declares the attribute, and lists the `.cs` sources of each instrumented assembly through `InstrumentedFilesInfo` |
| Coverlet rewrites the assemblies in place, and runfiles are read-only links to build outputs | The wrapper runs the test from a link copy of its runfiles tree, with real copies of the instrumented assemblies and their PDBs. The PDBs are not in rules_dotnet's runfiles, so the wrapper adds them |
| An aspect over `deps` asks `ctx.coverage_instrumented()` of each assembly | `--instrumentation_filter` chooses the C# assemblies, as it does for the other languages |
| The .NET runtime ends a process on an unhandled `SIGTERM` without raising `ProcessExit`. Coverlet found no hits file for `TestServer` | `TestServer` handles `SIGTERM` with `PosixSignalRegistration`, stops its servers and returns. A `SIGTERM` then leaves the hits, 13.7% of `KRPC.Core` lines from start-up alone |
| The PDBs name sources as `./core/src/...`, and generated code as `bazel-out/k8-fastbuild/bin/...` | The wrapper strips the `./`. The component manifest matches generated code by its `bazel-out` path |

First figures, for scale: `//core:test-KRPC.Core` covers 77.9% of `KRPC.Core` lines, generated
protobuf code included. `//client/cpp:client-tcpip` covers 1315 of 1927 lines in
`client/cpp/src`, and `//client/cpp:conformance-tcpip` 1696 of 1937.

## In-game Coverage

The KSP server plugin and the services are reached only in game. "Every component" needs this phase.

 * **KSA** runs on .NET. Assemblies instrumented by coverlet should work as they do under
   `TestServer`. Hits are written at process exit, so the game must exit cleanly at the end of a
   run.
 * **KSP** runs on Unity's Mono. Whether the tracker coverlet injects loads under that runtime is
   unknown. Static instrumentation is the only route, as Unity's Mono has no coverage profiler.
 * `krpc-game` gets a `--coverage` flag. It installs the instrumented assemblies, and collects the
   hit files after the game stops, under the `ingame:<service>` test set.
 * A failed experiment on KSP ends as a negative result for KSP alone. KSA can go ahead either way.

## CI

First an informational job: a scheduled run of everything, with the `coverage/` folder as an
artifact. A gate comes later, and is a separate decision. The two candidates:

 * **Diff coverage** above a threshold for the lines a pull request changes. It does not punish old
   code, and matches how the tool is used locally.
 * **A per-component floor**, ratcheted up as coverage grows.

A gate needs every language in place first, and the harness tests' coverage to be stable across
runs.

## Phases

Each phase merges on its own and leaves the tool useful.

| Phase | Work |
| --- | --- |
| 0 | Done. Spike: a C++ `client_test` (subprocess, LLVM) and `//core:test` under coverlet. Settles the harness adapter and a language with no Bazel coverage support, before the driver is built |
| 1 | Driver, `--config=coverage`, component manifest, test sets from `bazel query`, report tool (LCOV merge, JSON, HTML, stdout table, `--diff`). Python first: `krpctools`, the tools, the Python client |
| 2 | C++ and C-nano |
| 3 | C#: `core`, the C# client, `TestServer` as a source of `core` coverage, the KSA unit tests |
| 4 | Java, JavaScript, Lua |
| 5 | Agent use: a section in `krpc/CLAUDE.md` and the developer docs (`doc/src/krpc-development/`) |
| 6 | In game: KSA, then the KSP experiment |
| 7 | CI: the informational job, then a gate as its own decision |

## Open Questions

| Question | Settled by |
| --- | --- |
| Does the LLVM profile from a harness child reach the report, or does Bazel's collector drop it? | Phase 0: it reaches the report, with `--experimental_generate_llvm_lcov` |
| Does coverlet's exit hook run when `serverprocess.stop` terminates `TestServer`? | Phase 0: not on an unhandled `SIGTERM`. It runs once `TestServer` handles the signal |
| Does the `java_binary` launcher started by the harness run with JaCoCo? | Phase 4 |
| Instrumented builds use a separate output configuration from `bazel test`. How much does a first coverage run rebuild in a pool slot? | Phase 1, measured |
| Does each game exit cleanly enough at the end of a run for the hit files to be written? | Phase 6 |
| Does coverlet's injected tracker load under Unity's Mono? | Phase 6 |
