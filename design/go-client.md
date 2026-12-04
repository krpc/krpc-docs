# Go client

**Status:** in progress. Phases 1 to 4 are implemented, but not yet submitted as PRs. Phases 5
and 6 are not started. A review on 2026-12-04, after a rebase onto main, found the work behind
main and some defects in streams and `Close`: [Review 2026-12-04](#review-2026-12-04) lists what
to fix before phase 5. [Implementation notes](#implementation-notes) lists where the code
diverged from this plan.

## Goal

An official Go client, released as the module `github.com/krpc/krpc-go`. Its targets are command
line tools, ground station services and anything else that runs as a native binary. Go builds one
static binary per platform, so a tool built on the client ships without a runtime to install.

The phases follow the order of the [JavaScript client](javascript-client.md), adapted where Go
differs: Go is statically typed, so the stubs come first, and Go has no runtime view of a
function's source, so there is no function compiler.

## Prior art

Third-party Go clients exist. None speaks the 0.8 protocol, which replaced separate RPC and stream
connections with one connection (#1174). The client guide links none of them once the official
client ships.

## Decisions

### Release from a separate repository

The Arduino library sets the pattern: `krpc` builds it, and the release script pushes the result
to `krpc/krpc-arduino` and tags it there (`tools/release/63-release-arduino.py`). The Go client does
the same with `krpc/krpc-go`.

| | `krpc/krpc` | `krpc/krpc-go` |
| --- | --- | --- |
| Holds | `client/go/` sources, tests, testee, Bazel targets | the module tree only, one commit per release |
| Generated code | built by Bazel, never committed | committed: `krpc.pb.go` and the service stubs |
| Module path | none of its own; Bazel builds the package | `github.com/krpc/krpc-go` at the root |
| Tag | `go-v1.0.0`, the client's train ([releases.md](releases.md)) | `v1.0.0`, the form the Go proxy reads |

Why a separate repository:

- **A Go module is a repository path plus a tag.** In `krpc`, the module would be
  `github.com/krpc/krpc/client/go`, tagged `client/go/v0.1.0`. A user's `go get` would then fetch
  the whole `krpc` repository through the proxy.
- **`go get` runs no generator.** The stubs and `krpc.pb.go` must be committed where the module
  lives. `krpc` commits no generated code, and keeps that rule.
- **The import path stays short**: `github.com/krpc/krpc-go` and
  `github.com/krpc/krpc-go/spacecenter`.

Consequences:

- `client/go/` in `krpc` follows Bazel conventions, with a `go.mod` only to pin dependencies for
  `rules_go`.
- The release script assembles the tree and runs a check on it before it pushes. The check is also
  a Bazel test in `//:test`, so a change that breaks the assembled module fails on the pull
  request, not at release time.
- `pkg.go.dev` renders the API from the doc comments `clientgen` writes into the stubs. It is a
  second reference beside the docs site, at no cost.
- **The client starts at `v1.0.0`, with the other clients.** Its train is `go` in `config.bzl`,
  and a `vx.y.z` release takes it until the trains split. Go needs no path suffix for `v1`, so
  the module is `github.com/krpc/krpc-go`.
- **A `v2` changes the module path** to `github.com/krpc/krpc-go/v2`, and every user edits their
  imports. A breaking protocol change bumps every client's major ([releases.md](releases.md)), so
  this comes only with the next protocol break after 1.0. The release script and the generated
  imports then take the suffix from the version.

### Stub packages

Each service is one Go package, named in lower case: `krpc`, `spacecenter`, `drawing`, `ui`. The
`KRPC` and `StdLib` stubs ship in the runtime, as for every client
([releases.md](releases.md#client-packages)).

Until the release trains split, the KSP stubs sit in the root module, as other clients bundle them
(`tools/krpctools/services.bzl`). After the split, each game's stubs become a nested module in the
same repository, `github.com/krpc/krpc-go/ksp`, tagged `ksp/v1.0.3` on the game's train. Go
supports a nested module tagged by path prefix, so no second repository is needed.

### Protobuf library

`google.golang.org/protobuf`, the one maintained Go implementation:

- `protoc-gen-go` generates the `krpc.proto` messages, through `go_proto_library` in Bazel.
- `encoding/protowire` encodes and decodes argument and result values as wire scalars. The client
  has no hand-written varint code.
- Go has `uint64` and `int64`, so 64-bit values round-trip with no special type.

It is the client's one dependency until the WebSockets transport.

### Build

- `rules_go` with the hermetic Go SDK, and `go_deps` from `client/go/go.mod`. The pins go in
  `tools/deps/deps.toml`.
- Lint: `gofmt` and `go vet` as Bazel tests in `//client/go`. `staticcheck` if it runs offline under
  Bazel.
- The `go` directive in `go.mod` names the oldest Go release still supported upstream. Go supports
  the two newest releases, so the client follows that.

### API

Every call takes a `context.Context` and returns an `error`, as Go network libraries do:

```go
conn, err := krpc.Connect(ctx, krpc.Options{Name: "Example"})
if err != nil {
	return err
}
defer conn.Close()

sc := spacecenter.New(conn)
vessel, err := sc.ActiveVessel(ctx)
if err != nil {
	return err
}
name, err := vessel.Name(ctx)
```

- **Every generated method takes a context first.** The Go network libraries (`net/http`,
  `database/sql`, `grpc-go`) do the same, so a caller passes its own context down, and
  `context.WithTimeout` gives a per-call timeout with no timeout parameters.
- **The context bounds the wait.** A cancelled context returns at once, and the server still runs
  the call. Once the protocol has [call cancellation](../issues/call-cancellation-and-deadlines.md),
  the client sends a `Cancel` and a deadline from the same context, with no API change.
- **`krpc.Connect(ctx, ...)` uses the context for the dial and the handshake only.** The
  connection outlives it.
- **A stream's `Get()` reads the local value** and takes no context. `Stream.Wait(ctx)` and
  `Event.Wait(ctx)` take a context in place of a timeout.
- **A property** is a getter `Name(ctx)` and a setter `SetName(ctx, v)`.
- **An object** is a comparable value type holding the connection and the id. `==` compares two
  objects, an object is a map key, and the zero value is null.
- **An enumeration** is a named integer type with constants: `spacecenter.VesselSituationOrbiting`.
- **A structure** is a Go struct. **A tuple** is a generic `krpc.Tuple3[A, B, C]` in the runtime.
- **Collections**: a list is a slice, a dictionary a map, a set a `map[T]struct{}`.
- **A nullable value** is a pointer, apart from an object, whose zero value is null.
- **Errors** from the server are typed: `errors.As(err, &invalidOp)` matches
  `*krpc.InvalidOperationError`, and a service's own exceptions are generated types.
- **A connection is safe for concurrent use.** Calls from several goroutines go out over the one
  connection and wait for their own responses.

Ruled out for the context:

- **A timeout per connection, with `conn.WithContext(ctx)`.** The context sits in a struct, which Go
  guidance advises against, and objects returned through the handle carry a stale context. Adding
  per-call contexts later would change every signature.
- **Both forms, `Name()` and `NameContext(ctx)`, as `database/sql` has.** It doubles the generated
  API and its reference for little gain.

### Optional arguments: typed functional options

A parameter with a default moves into a trailing `...Option` argument. The required parameters
stay positional:

```go
flight, err := vessel.Flight(ctx)
flight, err = vessel.Flight(ctx, spacecenter.WithReferenceFrame(rf))
err = sc.WarpTo(ctx, ut, spacecenter.WithMaxRailsRate(1000))
line, err := d.AddLine(ctx, a, b, rf, drawing.WithVisible(false))
```

- **One option per parameter name and type in a service.** `WithReferenceFrame` serves every
  procedure with that parameter. A name used with two types in one service falls back to a name
  qualified by the procedure.
- **Each procedure has its own option interface**, such as `VesselFlightOption`, implemented by the
  options it takes. An option a procedure lacks fails to compile. OpenTelemetry's Go API shares
  options across interfaces the same way.
- **An unset option leaves the argument out of the call**, and the server fills in the default.
- **Adding a defaulted parameter breaks no code.** Services add parameters this way, and with
  every argument required each addition would be a major version of the stubs.
- **Profiles:** `defaults` passes, as does `skipped-arguments`, since any subset of options can be
  given. Skipping an argument with no default cannot be written in Go, so that case goes in
  `unsupported.txt`. Go has no named arguments, so `named-arguments` stays out.

Ruled out for optional arguments, in a survey of the bundled services (140 parameters with
defaults, 74 of them not Go's zero value):

- **Every argument required, as in Java.** A null object argument is an empty value such as
  `spacecenter.ReferenceFrame{}`, and each new defaulted parameter breaks user code.
- **An options struct per procedure.** A field with a non-zero default needs a pointer to tell
  unset from `false` or `0`, as in `MaxRailsRate: krpc.Ptr(1000.0)`.
- **Zero-value defaults positional, the rest as options.** A later parameter addition still breaks
  code, and procedures follow two rules.

### Docs

- A client guide `doc/src/go.rst`, a design page `doc/src/client-design/go.rst` and a row in the
  table on `doc/src/client-design.rst`.
- Doc examples in Go under `doc/src/scripts/`, built by Bazel, formatted by `gofmt` and run in game
  by `doc/test` with the other languages.
- The API reference needs a Sphinx domain for Go, and none is maintained. Phase 3 writes a minimal
  one in `krpc`, with only the directives and roles `docgen` emits, and a Go target in `docgen`.
  It moves to a `sphinx-go` package on PyPI later, as `sphinx-java` did.

## Phases

Each phase is implementable and mergeable on its own. None is scheduled yet.

| | Phase | Adds | Conformance profiles |
| --- | --- | --- | --- |
| ✅ | 1 | TCP and local socket, unary calls, the runtime, a Go target in `clientgen` | `core`, `defaults`, `skipped-arguments`, `connections`, `concurrency`, `bound-classes`, `tcpip`, `localsocket` |
| ✅ | 2 | Error types | `error-types` |
| ✅ | 3 | Stubs for every bundled service, client guide, design page, docs API reference | — |
| 🚧 | 4 | Streams, events, update channels. Its doc examples are not yet run in game | `streams`, `events` |
| ⬜ | 5 | Server side functions built with the `KRPC.Expression` API | `functions`, `function-types` |
| ⬜ | 6 | Release: `krpc/krpc-go`, the release script, a Windows CI run, phases 1 to 6 submitted as PRs | — |
| ⬜ | 7 | kRPC for KSA: `KSA` stubs, guide page, launch example | — |
| ⬜ | later | WebSockets transport, not planned yet | `websockets` |
| ⬜ | later | Serial IO transport | `serialio` |
| ⬜ | later | Benchmarks: a Go client in `//tools/benchmarks` | — |

✅ implemented, not yet submitted · 🚧 in progress · ⬜ not started

Compared with the JavaScript phases:

| JavaScript phase | Go |
| --- | --- |
| 1: dynamic stubs | Stubs are generated from phase 1. Go cannot build types at run time, so `dynamic`, `definitions` and `declarations` stay out |
| 2: named arguments | Out: Go has none |
| 3: generated stubs and declarations | Phase 3 covers the docs and the remaining services only |
| 3b: importable types | Out: Go types exist without a connection by construction |
| 6: function compiler | Out: Go has no runtime access to a function's source. A `go generate` tool reading annotated functions is possible later |

`ordering` stays out unless a Go idiom calls for it: Go has no comparison operator for structs.
`races` stays out too, decided in phase 4: the client has no hooks to pause its reading goroutine,
and the race detector runs over its native tests.

### Phase 1: TCP, local socket, unary calls

- `client/go/` with the runtime: handshake, the single connection, request ids, the value codec,
  objects, `Close` with a disconnect.
- `clientgen go`: one package per service, objects, enumerations, structures, exceptions.
  `ConformanceService` and `TestService` stubs for the tests.
- `client/go/conformance/`: the testee, implementing `client/conformance/testee.proto`, with
  `expected-failures.txt` and `unsupported.txt`.
- Native tests in `client/go/test/` for the codec and the client's own API only.
- `CHANGELOG.md` for the new component, an entry in `COMPONENTS` and in `//doc:changelog`.
- Linux CI, and `go` in the language labels of the `krpc` `CLAUDE.md`.

### Phase 2: error types

Typed errors for the server's exception types and the client's own failures, matched with
`errors.Is` and `errors.As`.

### Phase 3: services and docs

- The KSP service stubs in the module, from `tools/krpctools/services.bzl`.
- The client guide, with a getting-started example, and the design page.
- The minimal Go domain and the `docgen` target, then a Go tab on each API page.
- Go doc examples and tutorials, in step with the other languages.

### Phase 4: streams, events, update channels

A `krpc.Stream[T]` with `Get` and a wait under a context. An event is a `krpc.Event`. There are
no stream conditions: the `conditions` profile tests a lock held across a wait, the monitor idiom
of Python, Java and C#. A Go program uses the channel or `Wait`, and the JavaScript client also
leaves the profile out.

Both also offer `Updates() <-chan T`, so a `select` waits on a stream beside timers, other streams
and `ctx.Done()`:

```go
for {
	select {
	case a := <-alt.Updates():
		...
	case <-ctx.Done():
		return
	}
}
```

- **The channel holds the latest value.** It has one slot, and a new update replaces an unread one.
  A slow reader never blocks the receive loop, and reads what `Get()` would. `time.Ticker` drops
  ticks for a slow receiver in the same way, and `signal.Notify` never blocks on its channel.
- **No callbacks.** A Go program follows updates through a channel, and a callback API would be a
  second way to do the same. The `callbacks` profile is optional, as C-nano and Lua leave it out.
- **The testee covers `Get` and `Wait`.** The channel has native tests until a conformance profile
  covers it.

The testee turns a wait timeout into `context.WithTimeout`. A wait checks for a pending update
before the context, so a zero timeout returns true at once when one is pending. Go has no infinite
timeout to reject, so `test_wait_timeout_values` with an infinite timeout goes in
`unsupported.txt`.

### Phase 5: server side functions

The `KRPC.Expression` API as typed builders, as the C++ and Java clients have it. Streams, events
and runs of a function.

### Phase 6: release

- Create `krpc/krpc-go` with a README, the license and nothing else. Its history is release commits.
- `tools/release/6x-release-go.py`, following the Arduino script:
  1. Build `//client/go:module`, the assembled tree: runtime, `krpc.pb.go`, stubs, `go.mod`,
     `go.sum`, `LICENSE`, `README.md`.
  2. Keep a working copy of `krpc-go` beside the build outputs, and replace its tree with the
     assembled one.
  3. Commit `Updated from https://github.com/krpc/krpc commit <sha>`, push, tag `v<version>`, push
     the tag.
  4. Request the version from `proxy.golang.org`, so `pkg.go.dev` indexes it at once.
- `//client/go:module-test` in `//:test`: build and vet the assembled tree as a user's
  `go build` would, offline, with the hermetic SDK.
- `Release-Guide.md` and `design/releases.md` gain the Go train and channel.
- A first Windows CI run, then the PRs.

## Implementation notes

Where the code, as of phase 4, diverged from or added to this plan.

### Client API

| Area | As built |
| --- | --- |
| Static methods | A package function named after the class, with the connection after the context: `spacecenter.OrbitReferencePlaneDirection(ctx, conn, frame)`. `BindOrbit(conn)` gives the bound form, as C#, Java and C++ have |
| Object equality | An object embeds `krpc.Object`, holding its connection and id, so `==` across two connections is false. `test_equality_across_connections` is an expected failure |
| Timeouts | `Options.HandshakeTimeout` and `StallTimeout` follow Go's network settings: zero is the default, negative is no limit. The zero, negative and NaN timeout tests are unsupported |
| Collections | A nil slice or map encodes as empty. The null-for-a-collection tests are unsupported |
| Errors | The base is the interface `krpc.RemoteError`, as `KRPC` has an exception named `Error`. Each service exception is a generated type wrapping `*krpc.ServerError`, registered as its package initializes. Go has no native type for any mapped .NET exception, so each raises its `KRPC` type. `*krpc.ArgumentError` is not a `RemoteError` |
| Option names | An option takes its procedure's name too when the service uses the parameter name with two types, such as `WithReferenceFrameCreateHybridRotation`. `clientgen` and `docgen` share the rule |
| Streams | Each member that returns a value has a generated `<Member>Call` form returning a `krpc.Call[T]`, which `krpc.AddStream(ctx, call)` takes. Phase 5 reuses the `Call` for `Expression.Call` |
| Stream waits | A stream counts its values and an event its firings. Each wait compares with the count when it began, so several waits all return on one value |
| Deprecation | The tests of deprecation signals are unsupported: a `Deprecated:` paragraph is reported by `gopls` and `staticcheck`, not the compiler |

### Build and tests

- **Generated code is formatted.** `clientgen` runs its Go output through `go/format`, by a small
  `//tools/build/go:gofmt` tool, as a template cannot align fields as gofmt does. `go vet` runs
  through `nogo` as each Go package compiles. The KRPC stubs are in the runtime's package, and the
  protobuf messages in `schema`.
- **Native tests sit beside the code**, as `_test.go` files of the package, not in
  `client/go/test/`. The stream tests run under the race detector.
- **`go.sum` regenerates** with `go mod tidy -e` in `client/go`, which passes over the generated
  packages missing from the directory. A Bazel target for the assembled module comes in phase 6.
- **The Sphinx domain** is a local library in `doc/sphinx_go`, loaded by `sphinx-build`.

### Shared changes

- **Conformance:** `test_skipped_arguments` is split, so skipping a required argument is
  `test_skipped_required_argument`. Go lists only that one as unsupported. Two driver helpers that
  watched a stream with a callback read the stream when the client has no callbacks, as Go is the
  first client with streams and none.
- **In-game doc tests:** the parallel runner moves an example's connection with `LD_PRELOAD` over
  libc's `connect`, which Go never calls. The Go examples run in game from a build with the
  `krpc_test_redirect` tag, which compiles the same move into the client.

## Review 2026-12-04

The branch was rebased onto main after the server and UI cleanups (#1450 to #1457). Of these,
only #1450 changes what clients do. The Go conformance run passes 423 tests and fails one. The
other clients' features and docs were compared with Go's, and the runtime was reviewed against
[the shared client design](https://krpc.github.io/krpc/client-design.html).

### Behind main

| Item | Fix |
| --- | --- |
| `test_enum_declared_values` (#1450) fails on both transports. The testee ignores `Enum.member` and sends 0, which `SparseEnum` does not declare | `go-dispatch.tmpl` emits a member table per enumeration from the `enums` context `DispatchGenerator` now gives, as for C++, C-nano and Java. `argEnum` in `conformance/values.go` builds the value from `member` when it is set |
| The Go clientgen and docgen goldens lack the `SparseEnum` fixtures, so `//tools/krpctools:test` and the gates fail | `bazel run //:update-goldens`, folded into the commits that add the Go goldens |
| The gates have not run on the rebased branch | `tools/gates.py` once the two items above are in |

Main's other client changes since the branch began are already matched: a refused stream rate
is kept (Go stores the rate after the call succeeds), the call that throws after a yield, the
reserved-name escapes, the train versions and the guide's Values section.

### Runtime defects

| # | Defect | Shared design |
| --- | --- | --- |
| 1 | An `AddStream` whose context ends leaves the stream on the server. If the response comes later, `deliver` drops it as abandoned and sends no `RemoveStream`. If the response and the cancel are ready at once, `onDone` registers the stream and `invoke` can still return `ctx.Err()`, so the stream is registered with no handle | An abandoned call that added a stream removes it |
| 2 | `Event.Updates()` sends nothing for a firing received before the call. An event whose condition is already true never fires again, so the receive blocks forever | A late callback runs once for an unseen firing (`test_callback_after_unseen_firing`) |
| 3 | `Close` ends the streams with `removed` false, so `Event.Wait` returns nil for a firing seen before the close | A remove or a close discards an unseen firing |
| 4 | `Close` writes the disconnect under `writeMu` with no timeout. A write blocked on a full send buffer blocks `Close` forever (plausible, not reproduced) | `Close` skips the disconnect when the write lock stays held past a fixed timeout |
| 5 | `fail` writes the disconnect from the reading goroutine. A caller blocked in a write then stops the reads too, and a server blocked on its own send deadlocks with it (plausible) | A thread handling a message makes no writes |
| 6 | A stream the server ends with an error stays in `c.streams` until its id is reused | The registry drops a stream the server has removed |

The `Options.StallTimeout` comment says a message must arrive in full within the timeout. The
code, correctly, resets the deadline on each read, so the comment is the fix.

Each defect gets a conformance test where the suite has none: 1 by cancelling a wait on
`AddStream` and counting the server's streams, 3 by a close after a firing. 2 is Go's own API, so
it gets a native test, until a profile covers update channels. Each fix goes in the commit that
added the code.

### Parity

| Area | Other clients | Go | Plan |
| --- | --- | --- | --- |
| Conformance profiles | C++, C#: all but the dynamic ones | `functions`, `function-types` missing; `callbacks`, `conditions`, `ordering`, `races` out by decision | Phase 5 |
| Server side function examples | 40 user guide and tutorial examples, the home page's launch example, `Event` in the streams guide | none | Phase 5 |
| Guide sections | Java, Python: Server Side Functions | missing | Phase 5 |
| Windows CI | every client in the Windows matrix | Linux only | Phase 6 |
| kRPC for KSA | every other client has stubs, a guide page and a launch example in `experimental/ksa/doc` | none | New phase 7, below. KSA releases from `release/0.8`, so it waits until a Go train ships with KSA |
| Benchmarks | C++, C-nano, C#, Java and Lua in `//tools/benchmarks:clients`, Python and HTTP in process | none | Later, as planned |
| Phase 4 doc examples in game | the others run in `doc/test` | not yet run | Before the PRs |

Phase 7, kRPC for KSA: a `clientgen_go` target for the `KSA` service in its stubs archive,
`experimental/ksa/doc/src/go.rst`, a Go launch example and its in-game run.

## Open items

- Fix the items in [Review 2026-12-04](#review-2026-12-04).
- Run the phase 4 doc examples in game. The phase 1 to 3 examples pass.
- The examples that use server side functions, including the home page's launch example, wait
  for phase 5.
- Phases 5 and 6, then the PRs. The parallel in-game test runner merged as #1427, so the work
  stacks on main.
- WebSockets, and its library, are left until that transport is planned.
