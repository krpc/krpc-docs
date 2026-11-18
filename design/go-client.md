# Go client

**Status:** proposal, 2026-11-18. Not started.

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
| Tag | `go-v0.8.0`, the client's train ([releases.md](releases.md)) | `v0.8.0`, the form the Go proxy reads |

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
- **The client starts at `v0.8.0` and moves to `v1.0.0` with the other clients.** Go needs no
  path suffix for `v0` and `v1`, so both releases keep `github.com/krpc/krpc-go`. `v0` makes no
  compatibility promise, so a breaking change before `v1.0.0` needs no new path.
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

| Phase | Adds | Conformance profiles |
| --- | --- | --- |
| 1 | TCP and local socket, unary calls, the runtime, a Go target in `clientgen` | `core`, `defaults`, `skipped-arguments`, `connections`, `concurrency`, `bound-classes`, `tcpip`, `localsocket` |
| 2 | Error types | `error-types` |
| 3 | Stubs for every bundled service, client guide, design page, docs API reference | — |
| 4 | Streams, events, update channels | `streams`, `events` |
| 5 | Server side functions built with the `KRPC.Expression` API | `functions`, `function-types` |
| 6 | Release: `krpc/krpc-go`, the release script, a Windows CI run, phases 1 to 6 submitted as PRs | — |
| later | WebSockets transport, not planned yet | `websockets` |
| later | Serial IO transport | `serialio` |
| later | Benchmarks: a Go client in `//tools/benchmarks` | — |

Compared with the JavaScript phases:

| JavaScript phase | Go |
| --- | --- |
| 1: dynamic stubs | Stubs are generated from phase 1. Go cannot build types at run time, so `dynamic`, `definitions` and `declarations` stay out |
| 2: named arguments | Out: Go has none |
| 3: generated stubs and declarations | Phase 3 covers the docs and the remaining services only |
| 3b: importable types | Out: Go types exist without a connection by construction |
| 6: function compiler | Out: Go has no runtime access to a function's source. A `go generate` tool reading annotated functions is possible later |

`ordering` stays out unless a Go idiom calls for it: Go has no comparison operator for structs. A
`races` decision comes with phase 4.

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

## Open items

None. The transports are TCP/IP and local sockets. WebSockets, and its library, are left until
that transport is planned.
