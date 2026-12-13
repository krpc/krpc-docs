# Go client

**Status:** in progress. Phases 1 to 5 and the deprecation signals are implemented, on one branch
that goes up as one PR (ruled 2026-12-04). The branch builds on the
[inheritance](protocol/inheritance.md) work, and each phase has class hierarchies from the start.
The branch has the changes of the Go conventions review and the general review, and each phase,
then the whole branch, had a `/simplify` and `/code-review` pass (2026-12-04). The release tooling
of phase 6 is built (2026-12-13). [Open items](#open-items) lists what is left before the PR and
the release.

## Goal

An official Go client, released as the module `github.com/krpc/krpc-go`. Its targets are command
line tools, ground station services and anything else that runs as a native binary. Go builds one
static binary per platform, so a tool built on the client ships without a runtime to install.

Go is statically typed, so the stubs come first. Go has no runtime view of a function's source,
so there is no function compiler.

## Prior art

Third-party Go clients exist. None speaks the 0.8 protocol, which replaced separate RPC and stream
connections with one connection (#1174).

## Decisions

### Release from a separate repository

The Arduino library sets the pattern: `krpc` builds it, and the release script pushes the result
to `krpc/krpc-arduino` and tags it there (`tools/release/63-release-arduino.py`). The Go client does
the same with `krpc/krpc-go`.

| | `krpc/krpc` | `krpc/krpc-go` |
| --- | --- | --- |
| Holds | `client/go/` sources, tests, testee, Bazel targets | the module tree only, one commit per release |
| Generated code | built by Bazel, never committed | committed: `krpc.pb.go` and the service stubs |
| Module path | `client/go/go.mod` declares `github.com/krpc/krpc-go`, so the sources import what users import and the release rewrites no import | `github.com/krpc/krpc-go` at the root |
| Tag | `vX.Y.Z` with the other trains until the split, then `go-vX.Y.Z` ([releases.md](releases.md)) | `v0.9.0`, the form the Go proxy reads |

Why a separate repository:

- **A Go module is a repository path plus a tag.** In `krpc`, the module would be
  `github.com/krpc/krpc/client/go`, tagged `client/go/v0.1.0`. A user's `go get` would then fetch
  the whole `krpc` repository through the proxy.
- **`go get` runs no generator.** The stubs and `krpc.pb.go` must be committed where the module
  lives. `krpc` commits no generated code, and keeps that rule.
- **The import path stays short**: `github.com/krpc/krpc-go` and
  `github.com/krpc/krpc-go/ksp/spacecenter`. The root package is named `krpc`, as a name cannot
  hold the hyphen, and `nats.go` and `go-redis` do the same. The README and every example show
  the import with no alias (ruled 2026-12-04).

Consequences:

- `client/go/` in `krpc` follows Bazel conventions. Its `go.mod` pins dependencies for `rules_go`
  and declares the released module path. After the split, the stub targets use the stubs
  modules' paths, such as `github.com/krpc/krpc-go-ksp`.
- The release script assembles the tree and runs a check on it before it pushes. The check is also
  a Bazel test in `//:test`, so a change that breaks the assembled module fails on the pull
  request, not at release time.
- `pkg.go.dev` renders the API from the doc comments `clientgen` writes into the stubs. It is a
  second reference beside the docs site, at no cost. The module has no `Example` functions: the
  examples live in the docs, as for every other client, and the runtime's package comment links
  the guide (ruled 2026-12-04).
- **MIT license**, as the plain text pkg.go.dev detects, for `krpc-go` and the stubs repositories
  at 1.0. Go links every package into one static binary, so the LGPL's relinking requirement would
  bind every program that ships one. Rust, C++ and C-nano use MIT for the same reason (ruled
  2026-12-04).
- **The client starts at `v0.9.0`, with the other clients.** Its train is `go` in `config.bzl`,
  and a `vx.y.z` release takes it until the trains split. Go needs no path suffix for `v0` or
  `v1`, so the module is `github.com/krpc/krpc-go`, and 1.0 keeps that path.
- **A `v2` changes the module path** to `github.com/krpc/krpc-go/v2`, and every user edits their
  imports. A breaking protocol change bumps every client's major ([releases.md](releases.md)), so
  this comes only with the next protocol break after 1.0. The release script and the generated
  imports then take the suffix from the version.

### Stub packages

Each service is one Go package, named in lower case: `krpc`, `spacecenter`, `drawing`, `ui`. The
`KRPC` and `StdLib` stubs ship in the runtime, as for every client
([releases.md](releases.md#client-packages)). `krpc.New(conn)` and `krpc.Service` follow the
rule of every service package, so `clientgen` and `docgen` have no special case. Their doc
comments name them the `KRPC` service, as `krpc.New` reads as the package's constructor
(ruled 2026-12-04). The `StdLib` stubs are the package `github.com/krpc/krpc-go/stdlib`, in the
runtime's module, as their `New` and `Service` would clash with `KRPC`'s in `krpc`.

The KSP stubs sit under `ksp/` in the one repository until 1.0, as
`github.com/krpc/krpc-go/ksp/spacecenter` and so on, as other clients bundle the stubs
(`tools/krpctools/services.bzl`). At 1.0, when the release trains split, the client becomes three
repositories, one module each, as the per-game packages of
[releases.md](releases.md#client-packages):

| Repository | Holds | Train |
| --- | --- | --- |
| `krpc/krpc-go` | the runtime, with the `KRPC` and `StdLib` stubs | the client's |
| `krpc/krpc-go-ksp` | the KSP stubs, requiring `krpc-go` | KSP's |
| `krpc/krpc-go-ksa` | the KSA stubs, requiring `krpc-go` | KSA's |

- **The KSP import paths change once, at 1.0**, from `krpc-go/ksp/...` to `krpc-go-ksp/...`. A 0.9
  user expects breaks at 1.0 (ruled 2026-12-04, over nested modules in one repository).
- **Each repository holds one module**, with plain `vX.Y.Z` tags, and each release replaces its
  whole tree, as phase 6 does.
- **The stubs modules have new paths**, so no package is in two modules and Go reports no
  ambiguous import. The 1.0 runtime drops `ksp/`.

Until 1.0, the KSA stubs ship only in KSA's stubs archive, and a user copies them into their own
module. KSA is experimental, so it gets no module path before `krpc-go-ksa`.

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
- The `KRPC` stubs are in the runtime's package, and the protobuf messages in `internal/schema`,
  outside the user API. A call template is a `CallTemplate`, and `Call.ProcedureCall` is gone,
  as in [protocol-messages-in-client-apis.md](protocol/protocol-messages-in-client-apis.md)
  (built 2026-12-10).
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
- **The errors follow the standard library** (ruled 2026-12-04):

  | Failure | Error | Matched with |
  | --- | --- | --- |
  | The context ends | `ctx.Err()` itself, as `net/http` and `database/sql` return it | `errors.Is(err, context.DeadlineExceeded)` |
  | A call, `Get` or wait after `Close` | `*krpc.ConnectionError` with no cause, whose `Is` method matches the sentinel `krpc.ErrClosed`, as `net.ErrClosed` | `errors.Is(err, krpc.ErrClosed)` |
  | The connection is lost | `*krpc.ConnectionError`, wrapping the I/O error, for every call waiting | `errors.As`, or `errors.Is(err, io.EOF)` |
  | A stream or event removed, or not added | `*krpc.StreamError` | `errors.As` |
  | A value of the right type that fails to encode, or a value that fails to decode | `*krpc.EncodingError` | `errors.As` |
  | An argument the client rejects before a call | `*krpc.UsageError`, the spec's argument error | `errors.As` |

  `ConnectionError`, `StreamError` and `EncodingError` are `RemoteError`s, as the shared design
  and `test_remote_error` require. `UsageError` and the context's error are not. A second `Close`
  of a connection, stream or event does nothing and returns nil, as `test_close_twice` and
  `test_remove_twice` require (ruled 2026-12-04, after the general review).
- **`krpc.Connect(ctx, ...)` uses the context for the dial and the handshake only.** The
  connection outlives it.
- **A stream's `Get(ctx)` reads the local value.** Its context bounds only the wait for the
  first value. `Stream.Wait(ctx)` and `Event.Wait(ctx)` take a context in place of a timeout.
- **A property** is a getter `Name(ctx)` and a setter `SetName(ctx, v)`.
- **An object** is a comparable value type embedding `krpc.Object`, through its base classes.
  `krpc.Object` holds the connection, the id and the object's own class. `==` compares two
  objects, an object is a map key, and the zero value is null. Two objects from two connections
  are not equal, so `test_equality_across_connections` and
  `test_equality_as_base_class_across_connections` are expected failures.
- **`krpc.Object` exports four methods**, promoted to every class: `ID() uint64`, `Connection() *Connection`,
  and (ruled 2026-12-04) `IsNull() bool` and `String()` for `%v`, such as
  `spacecenter.Vessel#42`. `clientgen` rejects an instance method or property of any of these
  names, as it would hide the method on its class. A static
  method is a package function and hides nothing, as `KRPC`'s `Expression.IsNull` and
  `Type.String` (ruled 2026-12-04).
- **An enumeration** is a named integer type with constants: `spacecenter.VesselSituationOrbiting`.
  Its generated `String()` gives the member's name, `Orbiting`, and an unknown value from a newer
  server as `VesselSituation(42)`, as the `stringer` tool prints it (ruled 2026-12-04).
- **A structure** is a Go struct, with a generated `Equal(other T) bool`, as `time.Time.Equal`,
  which `go-cmp` also uses. A structure with a slice or map field has no `==`. Go has no hash of
  a value, so `test_structure_hash` goes in `unsupported.txt` (ruled 2026-12-04).
- **A tuple of one element type is a Go array**, such as `[3]float64` for a vector and
  `[2][3]float64` for a bounding box. An array indexes, compares with `==`, is a map key and
  converts to a vector library's type, such as `mgl64.Vec3(pos)`. A tuple of mixed element types
  is a generic `krpc.Tuple3[A, B, C]` in the runtime, with fields `V0`, `V1` and `V2` (ruled
  2026-12-04). `clientgen` and `docgen` share the rule, so the API reference names the type the
  stubs have.
- **Collections**: a list is a slice, a dictionary a map, a set a `map[T]struct{}`. A nil slice or
  map encodes as empty, so the null-for-a-collection tests are unsupported.
- **A null where a parameter cannot hold one.** A null object for a parameter, element or field
  that is not nullable returns a `UsageError` before the request is sent. The generated code
  knows each position's nullability. No other Go type can hold a null at such a position, so the
  other `test_null_for_non_nullable` and `test_null_in_non_nullable_slot` cases are unsupported
  (ruled 2026-12-04).
- **A nullable value** is a pointer, apart from an object, whose zero value is null. An argument
  is written with Go 1.26's `new(expr)`, as in `new(int32(5))`, so the client has no `Ptr`
  helper (ruled 2026-12-04).
- **The type mapping**, shared by `clientgen` and `docgen`. Integers keep their exact size, as
  `protoc-gen-go` generates them, so a value round-trips with no range check (ruled 2026-12-04):

  | kRPC | Go |
  | --- | --- |
  | `double`, `float` | `float64`, `float32` |
  | `sint32`, `sint64`, `uint32`, `uint64` | `int32`, `int64`, `uint32`, `uint64` |
  | `bool`, `string`, `bytes` | `bool`, `string`, `[]byte` |
  | class | its struct type, a value whose zero is null |
  | enumeration | its named `int32` type |
  | structure | its Go struct |
  | tuple | an array for one element type, else `krpc.TupleN` |
  | list, dictionary, set | `[]T`, `map[K]V`, `map[T]struct{}` |
  | nullable | `*T`, apart from a class |
- **Errors** implement the interface `krpc.RemoteError`, as `KRPC` has an exception named `Error`.
  `errors.As(err, &invalidOp)` matches `*krpc.InvalidOperationError`. Go has no native type
  for a mapped .NET exception, so each raises its `KRPC` type. A service's own exceptions are
  generated types wrapping `*krpc.ServerError`, registered as the package initializes. A failure
  the client finds before a call is a `*krpc.UsageError`, which is not a `RemoteError`.
- **An exception type's name ends in `Error`**, as Go error types do (`*os.PathError`,
  `*net.OpError`). A trailing `Exception` becomes `Error`, as in `ArgumentOutOfRangeError`, and
  a name that does not end in `Error` gains it. C# and Java keep `Exception` by their own
  conventions (ruled 2026-12-04).
- **A static method** is a package function named after the class, with the connection after the
  context: `spacecenter.OrbitReferencePlaneDirection(ctx, conn, frame)`. `BindOrbit(conn)` gives
  the bound form, as C#, Java and C++ have. Go has no static methods, and a prefixed package
  function is its idiom, as in `time.Unix`. `docgen` lists the function on its class's page, so
  the reference keeps the layout of the other languages (ruled 2026-12-04, over a method on the
  service and a per-class value).
- **Timeouts** in `Options`, `HandshakeTimeout` and `StallTimeout`, follow Go's network settings:
  zero is the default and negative is no limit, as `net.Dialer.KeepAlive` has it. The handshake
  ends at the earlier of `HandshakeTimeout` and the deadline of `Connect`'s context, as
  `net.Dialer.DialContext` treats its `Timeout`. The default protects a program that passes
  `context.Background()` (ruled 2026-12-04). The zero, negative and NaN timeout tests are
  unsupported.
- **A deprecated member** has a `Deprecated:` paragraph, which `gopls` and `staticcheck` report and
  the compiler does not. A deprecated service puts it on `Service` and `New`. The testee reports
  staticcheck's SA1019 messages, which the build records from a file of uses with a small driver
  in `tools/build/go`, as nogo fails the build on a report. The driver prints the reports, and
  `tools/build/deprecation_signals.py` records them by the same rules as the C++ compiler's. The deprecation tests pass (decided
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
| Making an object | Only a codec makes one. Go cannot stop `spacecenter.Vessel{Object: part.Object}`, as the embedded `krpc.Object` is exported, so `krpc.Object`'s doc comment says to get an object from a call or `krpc.As` only (ruled 2026-12-04) | An object made without its class compares unequal to the same object decoded |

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
- **The doc comments list the options**, as pkg.go.dev cannot list a marker interface's
  implementations (ruled 2026-12-04). A method's comment ends with its options and their defaults,
  as `[WithReferenceFrame]` doc links. The option interface's comment lists the same options, and
  each `With…` function's comment the procedures that take it. `docgen` gives the reference the
  same lists.
- **Adding a defaulted parameter breaks no code**, unless it gives an existing option's name a
  second type in the service. The fallback then renames that option, and its callers update to
  the new stubs. Services add parameters this way, and with every argument required each addition
  would break every call (ruled 2026-12-04).
- **Profiles:** `defaults` passes, as does `skipped-arguments`, since any subset of options can be
  given. Skipping an argument with no default cannot be written in Go, so that case goes in
  `unsupported.txt`. Go has no named arguments, so `named-arguments` stays out.

Ruled out for optional arguments, in a survey of the bundled services (140 parameters with
defaults, 74 of them not Go's zero value):

- **Every argument required, as in Java.** A null object argument is an empty value such as
  `spacecenter.ReferenceFrame{}`, and each new defaulted parameter breaks user code.
- **An options struct per procedure.** A field with a non-zero default needs a pointer to tell
  unset from `false` or `0`. Go 1.26's `new(1000.0)` makes that easy to write, but each procedure
  needs a struct type of its own, and a call with no options passes `nil`.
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
  Done 2026-12-10: `sphinx-go` 0.1.0 replaces `doc/sphinx_go`.
- **`docgen` names each type and member as the stubs do.** The Go type mapping and naming rules
  are written once and shared by `clientgen` and `docgen`, so the reference cannot drift from the
  generated code.
- The in-game doc tests move an example's connection with `LD_PRELOAD` over libc's `connect`,
  which Go never calls. The Go examples run in game from a build with the `krpc_test_redirect`
  tag, which compiles the same move into the client. The assembled module leaves out the file of
  that tag.
- Go examples keep to the 76-column limit, counting gofmt's tabs as the rendered width, with a
  check in `//doc:lint`.
- **The examples exit on an error through two helpers** (ruled 2026-12-04). Each program defines
  `must`, which returns a call's value, and `check`, for a call that returns only an error. The
  longhand `if err != nil` check made each call four lines. The listings stop before the
  helpers, and the guide shows them once. The examples about error handling, and functions that
  return their errors, keep the longhand form.

## Phases

Each phase builds on the one before and passes its tests on its own. The phases go up together
as one PR.

| | Phase | Adds | Conformance profiles |
| --- | --- | --- | --- |
| ✅ | 1 | TCP and local socket, unary calls, the runtime, a Go target in `clientgen` | `core`, `defaults`, `skipped-arguments`, `connections`, `inheritance`, `concurrency`, `bound-classes`, `tcpip`, `localsocket` |
| ✅ | 2 | Error types | `error-types` |
| ✅ | 3 | Stubs for every bundled service, client guide, design page, docs API reference | — |
| ✅ | 4 | Streams, events, update channels | `streams`, `events` |
| ✅ | 5 | Server side functions built with the `KRPC.Expression` API | `functions`, `function-types` |
| ✅ | 5b | Deprecation signals: the testee reports staticcheck's SA1019 messages | — (the deprecation tests in `core`) |
| 🚧 | 6 | Release: `krpc/krpc-go`, the release script, a Windows CI run, then the PR | — |
| ⬜ | 7 | kRPC for KSA: `KSA` stubs, guide page, launch example | — |
| ⬜ | later | WebSockets transport, not planned yet | `websockets` |
| ⬜ | later | Serial IO transport | `serialio` |
| ⬜ | later | Benchmarks: a Go client in `//tools/benchmarks` | — |

✅ implemented, not yet submitted · 🚧 in progress · ⬜ not started

What Go leaves out:

| Feature | Go |
| --- | --- |
| Dynamic stubs | Stubs are generated from phase 1. Go cannot build types at run time, so `dynamic`, `definitions` and `declarations` stay out |
| Named arguments | Out: Go has none |
| Importable types | Out: Go types exist without a connection by construction |
| Function compiler | Out: Go has no runtime access to a function's source. A `go generate` tool reading annotated functions is possible later |

Tests outside those profiles that Go leaves out (ruled 2026-12-04):

| Test | List | Reason |
| --- | --- | --- |
| `test_static_method_through_an_object_connection` | unsupported | A static method is a package function, called through no object |
| `test_hash`, `test_hash_across_connections`, `test_structure_hash` | unsupported | Go has no hash of a value |

`ordering` stays out unless a Go idiom calls for it: Go has no ordering operators for structs.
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
- Linux CI, recorded in `CI-Guide.md`, and `go` in the language labels of the `krpc` `CLAUDE.md`.
- Go `clientgen` and `docgen` goldens, written by `//:update-goldens`, and a `tools/krpctools`
  changelog entry for `clientgen go`.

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
- Go on each page that lists the clients: `clients.rst`, `client-cards.inc` with a logo,
  `index.rst` and the `README.md`.

### Phase 4: streams, events, update channels

A `krpc.Stream[T]` with `Get` and a wait under a context. An event is a `krpc.Event`. There are
no stream conditions: the `conditions` profile tests a lock held across a wait, the monitor idiom
of Python, Java and C#. A Go program uses the channel or `Wait`.

Both also offer `Updates() <-chan krpc.Update[T]`, so a `select` waits on a stream beside timers,
other streams and `ctx.Done()`. An event's channel carries `krpc.Update[struct{}]`:

```go
for {
	select {
	case u := <-alt.Updates():
		if u.Err != nil {
			return u.Err
		}
		...
	case <-ctx.Done():
		return ctx.Err()
	}
}
```

Ruled 2026-12-04:

- **`Get(ctx)` returns `(T, error)`**: the latest value, or the error that ended the stream.
  `AddStream` returns once the server has added the stream. Before the first value, `Get`
  blocks until it arrives or `ctx` ends, as `test_first_value` requires. After it, `Get` returns
  at once and checks no context (ruled 2026-12-04).
- **An `Update[T]` holds `Value T` and `Err error`**, so the channel carries both kinds of
  update a `Get` can see.
- **`Updates()` returns the same channel on every call**, as `ctx.Done()` does, so a loop that
  calls it in each `select` registers nothing new. A stream has one reader of its channel. The
  channel closes when the stream ends, so a `range` over it ends.
- **`Close() error` removes a stream or an event**, so each is an `io.Closer`.
- **`Wait(ctx)` returns an `error`**: nil on an update, `ctx.Err()` when the context ends, and
  the stream's end error once it has ended. An end wakes a waiting `Wait`.
- **How a stream ends** (ruled 2026-12-04, from the conformance tests):

  | End | `Get` and `Wait` from then on | `Updates()` channel |
  | --- | --- | --- |
  | An error result (`test_error_ends_the_stream`) | that error, the server error or mapped type, even after a `Close` | a final `Update{Err}`, then closes |
  | `Close` on the stream | `*StreamError` | closes |
  | `Close` on the connection | `*ConnectionError` with no cause, matching `ErrClosed`, unless an error ended the stream first (`test_read_after_close`) | closes |
  | Connection failure | `*ConnectionError`, whose `Unwrap` gives the cause (`test_connection_failure_cause`) | a final `Update{Err}`, then closes |
- **The channel holds the latest value.** It has one slot, and a new update replaces an unread one.
  A slow reader never blocks the receive loop, and reads what `Get` would. `time.Ticker` drops
  ticks for a slow receiver in the same way, and `signal.Notify` never blocks on its channel.
- **No callbacks.** A Go program follows updates through a channel, and a callback API would be a
  second way to do the same. The `callbacks` profile is optional, as C-nano and Lua leave it out.
  Its tests include `test_drop_last_handle`, so Go lists it nowhere.
- **The testee covers `Get` and `Wait`.** The channel has native tests until a conformance profile
  covers it.
- **A stream comes from a `Call`.** Each method and property getter has a generated
  `<Member>Call` form returning a `krpc.Call[T]`, which `krpc.AddStream(ctx, call)` takes. A
  procedure with no return value gives a `Call[struct{}]`, so its stream runs the call on each
  update, as the `test_no_value` tests require. Setters have none (ruled 2026-12-04).
- **A `Call` form is named apart from the members of the class's bases and derived classes**,
  as under [Class hierarchies](#class-hierarchies).
- **A wait compares counts.** A stream counts its values and an event its firings. Each wait
  compares with the count when it began, so several waits all return on one value.
- **Shared conformance changes.** Two driver helpers that watch a stream with a callback read the
  stream when the client has no callbacks, as Go is the first client with streams and none. New
  tests check that an abandoned `AddStream` removes its stream, and that a close discards a firing
  no wait has seen. C# and Java list the first as an expected failure.

The testee turns a wait timeout into `context.WithTimeout`. A wait checks for a pending update
before the context, so a zero timeout returns true at once when one is pending. An infinite
timeout is a context with no deadline. A wait takes no timeout to reject, so the `negative` and
`nan` cases of `test_wait_timeout_values`, for streams and events, go in `unsupported.txt`
(ruled 2026-12-04).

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
- **The codec of `T` comes by reflection.** Each codec constructor, `krpc.Class`, `Enum`, `Flags`
  and `Struct`, takes the type's service and name, and registers the type with the runtime.
- **The server's types check `T`.** The client fetches a function's value and parameter types
  once, and caches them on the connection. A `T` that does not describe the value is a
  `*krpc.UsageError`. The cache grows for the life of the connection, as in Python, C#, C++
  and Java ([client-function-type-caches.md](../issues/client-function-type-caches.md)).
- **`Run` takes `...any` arguments**, encoded at the parameter types the server reports. A Go
  number of a built-in type converts to the parameter's number type when the value fits. An
  object of a derived class passes for a parameter of its base class.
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
  Done 2026-12-13.
- `tools/release/66-release-go.py`, following the Arduino script. The scripts after it are
  renumbered, as the Rust client's script will be, so `73-announcements.py` stays last:
  1. Build `//client/go`, the assembled tree, as a zip: runtime, `krpc.pb.go`, stubs, `go.mod`,
     `go.sum`, `CHANGELOG.md`, `LICENSE`, `README.md` and `VERSION.txt`, which names the `krpc` commit.
  2. Keep a working copy of `krpc-go` beside the build outputs, and replace its tree with the
     assembled one.
  3. Commit `Updated from https://github.com/krpc/krpc commit <sha>`, push, tag `v<version>`, push
     the tag. The script shares this with the Arduino script, in `mirror.py`. It refuses a tag that
     exists on another commit, and pushes one at the same commit again, so it can be re-run.
  4. Request the version from `proxy.golang.org`, so `pkg.go.dev` indexes it at once.
- **A published tag never moves.** The checksum database records it for good, so a moved tag
  fails every later `go get`. A bad release takes a `retract` in `go.mod` and a new patch, as
  the Release Guide says.
- `//client/go:module-test` in `//:test`: build and vet the assembled tree as a user's
  `go build` would, offline, with the hermetic SDK. Its dependencies are the sources
  `go_deps` fetched, through `replace` directives. It takes the files without `VERSION.txt`, so
  its result stays cached from one commit to the next.
- Every release file that names `krpc-arduino` or lists the release packages gains a Go entry:
  the preflight checks, the credentials template, the release assets and the GitHub release notes
  among them.
- `Release-Guide.md` and `design/releases.md` gain the Go train and channel.
- The `go` label on GitHub. Done 2026-12-13.
- A first Windows CI run, then the PR.

### Phase 7: kRPC for KSA

A `clientgen_go` target for the `KSA` service in its stubs archive,
`experimental/ksa/doc/src/go.rst`, a Go launch example and its in-game run. KSA ships stubs for
the released clients, so this waits for the first Go release, in 0.9.

## Rulings after the review

- **The connection type is `krpc.Connection`** (ruled 2026-12-10), as in the six other clients.
  It was `Conn`, after `net.Conn`. The accessor every class promotes is `Connection()`, and a
  class member named `Connection` takes a trailing underscore. Variables stay `conn`.

## Open items

- The PR for the whole branch, #1504, is open. Its full CI run passed, macOS and Windows included.
- WebSockets, and its library, are left until that transport is planned.

## Skipped review findings

The 2026-12-04 `/simplify` and `/code-review` passes, per phase and over the whole branch, left
these as they are. Each is a candidate to revisit, with the reason it was left.

Runtime (`client/go`):

- `readMessage` reads each message with a syscall per read and four allocations, with no
  buffered reader. Small next to a round trip.
- A nullable nested value is copied a second time, to prefix its null flag.
- A stream boxes each value into `any`, and `deliver` builds a scratch slice of listeners.
  Removing either is a generic refactor of `streamState`.
- `deliver` could hold the stream lock for less time. A restructure of the locking was judged
  riskier than the gain.
- `Stream.Close` and `Event.Close` wait for `KRPC.RemoveStream` with no time limit, as the doc
  states. `Connection.Close` waits at most a second.
- `krpc.Run` rebuilds the codec of each argument by reflection on every run. The value codec is
  cached.
- `krpc.AddEvent` fetches the function's value type, only to check that the function has no
  parameters.
- The list, set and dictionary decodes are written twice, in `codec.go` and `typecodec.go`. The
  encodes share `encodeItems` and `encodeEntries`.
- `errors.As` with `*ArgumentError` does not match an `ArgumentOutOfRangeError`, as the exception
  types form no hierarchy. A design question.
- The default host and port are literals, not named constants.

Generator (`tools/krpctools`):

- The module's package layout is encoded in three places, including `ROOT_SERVICES` in
  `lang/go.py`, a copy of the game-less services in `tools/krpctools/services.bzl`. External
  clientgen users need `ROOT_SERVICES`.
- `GoLanguage.check_class_member` and `check_struct_field` live in `lang/go.py`, while
  `_check_names` is in `clientgen/go.py`.
- The generator writes gofmt's indentation by hand before gofmt runs.
- `GO_MODULE` is defined twice, and the lists of services with events are kept by hand.
- The C++ and Go generators each have their own name helpers.
- C++, Java and C# each override `exception_alias` with the same native-exception fallback.
- `clientgen_dispatch` takes a `services` flag that only Go sets. The formatter is looked up in
  two places in `clientgen.bzl`.

Testee (`client/go/conformance`):

- The testee keeps two type tables, `codecs` and `functionTypes`, over one set of conversions.
- The generated dispatch has two switches, `addStream<Svc>` and `call<Svc>`, that build the same
  stream call.
- `values.go` lists TestService's structures and enumerations by hand.
- `deprecations/uses.go` is hand-written, where the dispatch generator could emit the procedure
  lines.
- The codecs have no native tests of their own beyond the conformance tests.

Build and docs:

- `testredirect.go` is compiled through `gotags`, which builds the Go SDK, the runtime and every
  service package a second time for the doc examples. It also copies the LD_PRELOAD shim's port
  list.
- The deprecations driver type-checks the standard library and protobuf from source, where
  export data would do for the packages outside kRPC.
- A member a deprecated class inherits is the base class's member, so its use carries no
  deprecation (an expected failure). A generated forwarder on the derived class would carry it.

### 2026-12-10 review

The `/simplify` and `/code-review` passes after the rebase onto the protocol messages work. The
client is judged fine for 0.9, so these wait for a later refinement. Items already listed above
are not repeated.

Runtime and generated code:

- Each streamable member builds its argument list twice, in `Name` and in `NameCall`. The method
  could call its `Call` form, with only events invoking directly.
- A structure's generated `Equal` compares a field holding a set of objects, or a dictionary
  keyed by objects, with `maps.Equal`, whose `==` compares the connection too. A list of objects
  compares by id.
- The option docs give a nullable parameter's default as a value, such as `Foo{1, 2}`, where
  the option function takes a `*Foo`.
- Each package that orders structures generates its own `compareBool` and `compareNullable`.
  They could be in the runtime, as new exported API.
- `Class` encodes and decodes `schema.Object` with `proto.Marshal`, where `protowire` would avoid
  an allocation per object.
- An argument of a server side function is copied about four times before the frame. An
  append form of the internal encoders would write it once.
- The comments, error text and guide say the server "refused" a connection. Every client uses
  the word.

Generator:

- docgen works out the option and stub names again from its own model, where the dispatch
  reads them from `GoGenerator`. A drift shows only as a broken doc link.
- The generator records imports as a side effect of building expressions, so `_orderable` saves
  and restores them around its probe.
- `_package_names` lists the template's top-level declarations by hand.
- `go.tmpl` writes each member three times, for service, class and static members.
- The testee reaches an object through a generated field path, `object_field`, and two
  hand-written lambdas. An interface over the promoted methods would remove them.
- `GoDispatchGenerator._convert_member` repeats the base method's parameter and result
  conversion.
- docgen's `exception_alias` rebuilds the runtime name with string surgery.
- `protobuf_go` is nearly a copy of `protobuf_es`.

Testee:

- The object and stream handle tables are the same code twice.
- An `Interrupt` for a task whose command is still queued is dropped, as the cancel is set only
  once the command starts.
