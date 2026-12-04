# Go client

**Status:** in progress. Phases 1 to 5 and the deprecation signals are implemented and reviewed,
on one branch that goes up as one PR (ruled 2026-12-04). The branch builds on the
[inheritance](protocol/inheritance.md) work, and each phase has class hierarchies from the start
(2026-12-04, not yet re-reviewed). Phase 5 lacks its user guide examples, and phase 6 is not
started.
[Open items](#open-items) lists what is left before the PR.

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

- `rules_go` with the hermetic Go SDK, and `go_deps` from a root `go.work` naming `client/go` and
  `tools/build/go`, the module of the build's Go tools. The pins go in `tools/deps/deps.toml`.
- **The build uses the oldest Go that Go supports**, which is also the `go` line of `go.mod`: 1.26
  now, held by `below` in `deps.toml`. Go supports its latest two releases, so the client works on
  both, and CI checks the oldest. Both move to 1.27 when 1.26 goes out of support (decided
  2026-12-04).
- Lint: `gofmt` as a Bazel test in `//client/go`, and `go vet` through `nogo` as each package
  compiles.
- The Bazel `clientgen` rule runs its Go output through a small `//tools/build/go:gofmt` tool, as
  a template cannot align fields as gofmt does. A user of the standalone `krpc-clientgen` runs
  `gofmt` on its output.
- The `KRPC` stubs are in the runtime's package, and the protobuf messages in `schema`.
- Native tests sit beside the code, as `_test.go` files of the package. The stream tests run under
  the race detector.
- `go.sum` regenerates with `go mod tidy -e` in `client/go`, which passes over the generated
  packages missing from the directory.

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
- **An object** is a comparable value type embedding `krpc.Object`, through its base classes.
  `krpc.Object` holds the connection, the id and the object's own class. `==` compares two
  objects, an object is a map key, and the zero value is null. Two objects from two connections
  are not equal, so `test_equality_across_connections` and
  `test_equality_as_base_class_across_connections` are expected failures.
- **An enumeration** is a named integer type with constants: `spacecenter.VesselSituationOrbiting`.
- **A structure** is a Go struct. **A tuple** is a generic `krpc.Tuple3[A, B, C]` in the runtime.
- **Collections**: a list is a slice, a dictionary a map, a set a `map[T]struct{}`. A nil slice or
  map encodes as empty, so the null-for-a-collection tests are unsupported.
- **A nullable value** is a pointer, apart from an object, whose zero value is null.
- **Errors** implement the interface `krpc.RemoteError`, as `KRPC` has an exception named `Error`.
  `errors.As(err, &invalidOp)` matches `*krpc.InvalidOperationException`. Go has no native type
  for a mapped .NET exception, so each raises its `KRPC` type. A service's own exceptions are
  generated types wrapping `*krpc.ServerError`, registered as the package initializes. A failure
  the client finds before a call is a `*krpc.ArgumentError`, which is not a `RemoteError`.
- **A static method** is a package function named after the class, with the connection after the
  context: `spacecenter.OrbitReferencePlaneDirection(ctx, conn, frame)`. `BindOrbit(conn)` gives
  the bound form, as C#, Java and C++ have.
- **Timeouts** in `Options`, `HandshakeTimeout` and `StallTimeout`, follow Go's network settings:
  zero is the default and negative is no limit. The zero, negative and NaN timeout tests are
  unsupported.
- **A deprecated member** has a `Deprecated:` paragraph, which `gopls` and `staticcheck` report and
  the compiler does not. A deprecated service puts it on `Service` and `New`. The testee reports
  staticcheck's SA1019 messages, which the build records from a file of uses with a small driver
  in `tools/build/go`, as nogo fails the build on a report. The deprecation tests pass (decided
  2026-12-04, in place of listing them unsupported).
- **A connection is safe for concurrent use.** Calls from several goroutines go out over the one
  connection and wait for their own responses.
- **A class embeds its base class**, as in `type SolarPanel struct { DeployablePart }`, and a class
  with no base embeds `krpc.Object`. See [Class hierarchies](#class-hierarchies).

Ruled out for the context:

- **A timeout per connection, with `conn.WithContext(ctx)`.** The context sits in a struct, which Go
  guidance advises against, and objects returned through the handle carry a stale context. Adding
  per-call contexts later would change every signature.
- **Both forms, `Name()` and `NameContext(ctx)`, as `database/sql` has.** It doubles the generated
  API and its reference for little gain.

### Class hierarchies

A class embeds its base, which promotes the members the class inherits, as the
[inheritance](protocol/inheritance.md) design has the other static clients derive theirs:

```go
deployables := []spacecenter.DeployablePart{panel.DeployablePart, antenna.DeployablePart}
deployed, err := deployables[0].Deployed(ctx) // DeployablePart_get_Deployed
if panel, ok := krpc.As[spacecenter.SolarPanel](deployables[0]); ok {
	flow, err := panel.EnergyFlow(ctx)
}
```

| Point | Decision | Reason |
| --- | --- | --- |
| Inherited members | Left out of the class, promoted from the embedded base, so a call uses the declaring class's procedure | The rule every client with inheritance follows |
| Upcast | The embedded field, `panel.DeployablePart` | Go converts no struct type to another. An interface per class would double the generated API |
| Runtime class | `krpc.Object` holds a pointer to its own class. `krpc.As[T]` converts to that class or a base, comma-ok like a type assertion, and `krpc.ClassOf` names it | A Go value cannot change its type, as in C++. `==` stays a plain comparison, as the server gives an id one class |
| Class registry | `krpc.Class` takes the class's names, ids and the codec of its base, and registers the class by its ids and its Go type. Phase 1 keeps the Go types in a table of its own, which phase 5's type registry takes over | The base's codec orders Go's package initialization, so a base links before the class |
| Object path | A codec reaches the `krpc.Object` through each base's field, as in `x.DeployablePart.Object` | The `UI` service has a base class named `Object`, which `x.Object` would name |
| `Call` forms | Named apart from the members of the class's bases and of its service's derived classes | A promoted method of the same name hides the form or is hidden by it |
| Deprecated class | Only the class's name warns, as in C#, C++ and Java | The inherited member is the base's method |
| Making an object | Only a codec makes one | An object made without its class compares unequal to the same object decoded |

Profiles: `inheritance` passes. `test_deprecated_class_inherited_member` and
`test_extension_member_of_a_base_class` are expected failures, as in C#, C++ and Java.
`test_equality_as_base_class_across_connections` fails for the reason
`test_equality_across_connections` does.

Not handled: a member named as its class's base class, which would clash with the embedded field.
No bundled service has one.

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
  qualified by the procedure, such as `WithReferenceFrameCreateHybridRotation`. `clientgen` and
  `docgen` share the rule.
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
  one in `krpc`, `doc/sphinx_go`, with only the directives and roles `docgen` emits, and a Go
  target in `docgen`. It moves to a `sphinx-go` package on PyPI later, as `sphinx-java` did.
- The in-game doc tests move an example's connection with `LD_PRELOAD` over libc's `connect`,
  which Go never calls. The Go examples run in game from a build with the `krpc_test_redirect`
  tag, which compiles the same move into the client.

## Phases

Each phase builds on the one before and passes its tests on its own. The phases go up together
as one PR.

| | Phase | Adds | Conformance profiles |
| --- | --- | --- | --- |
| ✅ | 1 | TCP and local socket, unary calls, the runtime, a Go target in `clientgen` | `core`, `defaults`, `skipped-arguments`, `connections`, `inheritance`, `concurrency`, `bound-classes`, `tcpip`, `localsocket` |
| ✅ | 2 | Error types | `error-types` |
| ✅ | 3 | Stubs for every bundled service, client guide, design page, docs API reference | — |
| ✅ | 4 | Streams, events, update channels | `streams`, `events` |
| 🚧 | 5 | Server side functions built with the `KRPC.Expression` API | `functions`, `function-types` |
| ✅ | 5b | Deprecation signals: the testee reports staticcheck's SA1019 messages | — (the deprecation tests in `core`) |
| ⬜ | 6 | Release: `krpc/krpc-go`, the release script, a Windows CI run, then the PR | — |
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
`races` stays out too: the client has no hooks to pause its reading goroutine, and the race
detector runs over its native tests.

### Phase 1: TCP, local socket, unary calls

- `client/go/` with the runtime: handshake, the single connection, request ids, the value codec,
  objects, `Close` with a disconnect. Protocol 3 from the start: an object is an `Object` message,
  keeps its own class, and converts with `krpc.As`.
- `clientgen go`: one package per service, objects, enumerations, structures, exceptions. Each
  class embeds its base, as under [Class hierarchies](#class-hierarchies).
  `ConformanceService` and `TestService` stubs for the tests. `--include` takes another
  service's import path, or the path of its generated file in the module, as Python takes a
  module or a `.py` path.
- `client/go/conformance/`: the testee, implementing `client/conformance/testee.proto`, with
  `expected-failures.txt` and `unsupported.txt`.
- Native tests for the codec and the client's own API only.
- `test_skipped_arguments` splits, so skipping a required argument is
  `test_skipped_required_argument`. Go lists only that one as unsupported.
- `CHANGELOG.md` for the new component, an entry in `COMPONENTS` and in `//doc:changelog`.
- Linux CI, and `go` in the language labels of the `krpc` `CLAUDE.md`.

### Phase 2: error types

Typed errors for the server's exception types and the client's own failures, matched with
`errors.Is` and `errors.As`.

### Phase 3: services and docs

- The KSP service stubs in the module, from `tools/krpctools/services.bzl`.
- The client guide, with a getting-started example, and the design page.
- The minimal Go domain and the `docgen` target, then a Go tab on each API page. A class's page
  lists its base classes and the members it inherits.
- The guide's class hierarchy section, with `ClassHierarchy.go`.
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
- **A stream comes from a `Call`.** Each member that returns a value has a generated
  `<Member>Call` form returning a `krpc.Call[T]`, which `krpc.AddStream(ctx, call)` takes.
- **A `Call` form is named apart from the members of the class's bases and derived classes**,
  as under [Class hierarchies](#class-hierarchies).
- **A wait compares counts.** A stream counts its values and an event its firings. Each wait
  compares with the count when it began, so several waits all return on one value.
- **Shared conformance changes.** Two driver helpers that watch a stream with a callback read the
  stream when the client has no callbacks, as Go is the first client with streams and none. New
  tests check that an abandoned `AddStream` removes its stream, and that a close discards a firing
  no wait has seen. C# and Java list the first as an expected failure.

The testee turns a wait timeout into `context.WithTimeout`. A wait checks for a pending update
before the context, so a zero timeout returns true at once when one is pending. Go has no infinite
timeout to reject, so `test_wait_timeout_values` with an infinite timeout goes in
`unsupported.txt`.

### Phase 5: server side functions

The `KRPC.Expression` API as typed builders, as the C++ and Java clients have it, with runs,
streams and events of a function:

```go
x, err := krpc.Run[float64](ctx, fn)
n, err := krpc.Run[int32](ctx, f, 6, 2)
s, err := krpc.AddFunctionStream[[]spacecenter.Part](ctx, fn)
e, err := krpc.AddEvent(ctx, fn)
err = krpc.Compile(ctx, fn)
```

- **Package functions with a type parameter**, as Go has no generic methods. `T` is the Go type
  of the function's value, and `struct{}` for a function with no value.
- **The codec of `T` comes by reflection.** Each service package registers its classes,
  enumerations and structures with the runtime at init.
- **The server's types check `T`.** The client fetches a function's value and parameter types
  once, and caches them on the connection. A `T` that does not describe the value is an
  `*krpc.ArgumentError`. The cache grows for the life of the connection, as in Python, C#, C++
  and Java ([client-function-type-caches.md](../issues/client-function-type-caches.md)).
- **`Run` takes `...any` arguments**, encoded at the parameter types the server reports. A Go
  number of a built-in type converts to the parameter's number type when the value fits.
- **A call template is a generated package function**, `<Class><Member>Template()`, such as
  `spacecenter.EngineHasFuelTemplate()`.
- A Go class value holds null, so the tests of a null for a class type the server reports as not
  nullable are unsupported.
- The guide gets a Server Side Functions section, and the user guide and tutorial examples that
  use server side functions get Go tabs, as does the home page's launch example.

### Phase 5b: deprecation signals

The deprecation tests pass, in place of listing them unsupported (ruled 2026-12-04). The design is
under [API](#api). The phase uses exception types, `Call` forms and call templates, so it comes
after phase 5. `test_deprecated_class_inherited_member` moves from `unsupported.txt` to the
expected failures.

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
- A first Windows CI run, then the PR.

### Phase 7: kRPC for KSA

A `clientgen_go` target for the `KSA` service in its stubs archive,
`experimental/ksa/doc/src/go.rst`, a Go launch example and its in-game run. KSA ships stubs for
the released clients, so this waits for the first Go release, in 0.9.

## Open items

- Re-review each phase with `/simplify` and `/code-review`, now that class hierarchies are in
  them.
- Run the phase 4 and 5 doc examples, and `ClassHierarchy.go`, in game. The other phase 1 to 3
  examples pass.
- The Go tabs of the server side function examples in the user guide and tutorials, and the home
  page's launch example.
- Phase 6, then the PR, one for the whole branch.
- WebSockets, and its library, are left until that transport is planned.
