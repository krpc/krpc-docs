# Transports Outside Core

**Status:** proposal. Phase 3 is in 1.0, as it settles what the HTTP gateway returns. The other
phases follow the split. Rulings 2026-11-25: the gRPC server stays in KSA, protocols take an open
id, and third-party transports are supported.

Related: [ksa/grpc.md](../ksa/grpc.md) (the KSA gRPC server, the transport this is for),
[protocol/http-gateway.md](../protocol/http-gateway.md) (the HTTP server, which has the same shape
inside `core`), [protocol/grpc-in-process.md](../protocol/grpc-in-process.md) (the negative result
that planned `Protocol.Grpc` in `core`).

The kRPC for KSA gRPC server (PR #1222) is the one transport built outside `core`. It needs
ASP.NET Core on .NET 10, which KSP's Mono runtime cannot load, so it cannot move into `core`. It
reaches the server core through internals and stand-ins:

| Workaround | Where | Cause |
| --- | --- | --- |
| A fake protocol, `(Protocol)100` | `ConfigurationFile.GrpcProtocol`, checked in `Addon.CreateServer`, `ConfigurationFile`, `EditServer` and `MainWindow` | `Protocol` is a closed enum, and `Configuration.Server` switches on it for the settings prefix, default port, name and server creation |
| `InternalsVisibleTo("KRPC.KSA.Grpc")` | `core/InternalsVisibleTo.cs` | The calls go through `ProcedureCall.CachedSignature`, `Request.Arrived`, `Services.Instance.Signatures`, `TypeSpec`, `ObjectStore` and `Arrivals.Set`, all internal |
| A struct lookup built by hand | `ProtoCodec.structs`, with fields found by `GetProperty` | No lookup from a type to its `StructSignature` |
| An `IMessageStream` for one-shot calls | `GrpcStream` and `GrpcClient`, about 270 lines | The server core speaks streams of requests. HTTP's `SessionStream` adapts the same way, inside `core` |
| Procedure kinds parsed from names | `ProcedureMethods.GrpcName`, HTTP's `Routes.cs`, `protogen.py` | `ProcedureSignature` carries only the encoded name, e.g. `Vehicle_get_Name` |
| Error codes from exception name strings | `ProcedureMethods.ErrorStatus`, HTTP's `Server.Render` | An `Error` holds the exception's name, and each transport classifies it its own way |

## Goal

A transport outside `core` builds against public `core` API only, and plugs into a game's server
configuration as a protocol. The KSA gRPC server drops its friend assembly and the fake protocol.
HTTP moves onto the same pieces, so the two transports share one path. A third-party mod adds its
own protocol the same way.

## Out of Scope

* **The gRPC server in `core`.** ASP.NET Core runs on .NET 10 only, and
  [grpc-in-process.md](../protocol/grpc-in-process.md) rejected a hand-written HTTP/2 server.
  `KRPC.Core.dll` loads into both games, so a flag cannot keep gRPC out of KSP. The server stays
  in KSA until a second .NET 10 host needs it.
* **`GrpcLoadContext`.** It isolates ASP.NET Core from the game's own `Microsoft.Extensions`
  assemblies, which is a KSA concern.
* **The `KRPC` service over gRPC.** Its streams and events have no unary form. gRPC streams are
  the [Streams](../ksa/grpc.md#streams) part of the gRPC design, and the shared call stream in
  phase 4 carries their updates.

## Phases

Each phase merges on its own. Phases 1 to 3 are independent. Phase 5 needs phase 4. Phase 3 is in
1.0: after the split, a change to the HTTP statuses is a major release of both games. The other
phases change only `core` API, and follow the split.

| Phase | Change | Removes |
| --- | --- | --- |
| 1 | Protocols as registered descriptors | `(Protocol)100` and its checks in KSA |
| 2 | The procedure kind on `ProcedureSignature` | Name parsing in gRPC and HTTP |
| 3 | Error categories on `Error` | Exception name lists in gRPC and HTTP |
| 4 | A shared call stream for one-shot transports | Most of `GrpcClient.cs`, and HTTP's `SessionStream` |
| 5 | A public transport API | `InternalsVisibleTo("KRPC.KSA.Grpc")` and the hand-built struct lookup |

### 1. Protocols as Registered Descriptors

A protocol is named by an open id, a string, in place of the closed `Protocol` enum. `core` does
not build a gRPC server. It holds a descriptor per protocol, and a game or mod registers the
descriptor for each protocol it adds:

```csharp
Configuration.RegisterProtocol (new ProtocolDescriptor ("grpc") {
    Name = "gRPC",
    SettingsPrefix = "grpc_",
    DefaultPort = 50002,
    Create = server => GrpcServer.Create (server),
});
```

* `SettingsPrefix`, `DefaultPort`, the default server name and `Create` read the descriptor in
  place of their switches. The built-in protocols register their own descriptors.
* A protocol with no descriptor is not available. The KSP server window lists only the registered
  protocols, so it does not offer gRPC.
* Settings files name the protocol by its id. The ids of the built-in protocols are their enum
  names today, so existing settings files still load. KSA's `gRPC` spelling stays as an alias read
  by KSA's `ConfigurationFile`.
* A mod registers its protocol before the server starts. A settings file that names an id no mod
  registered keeps the entry, and the server window shows it as unavailable.
* **Rejected: a closed enum with a `GRPC` value.** It is the smaller change, but each new protocol
  would need a `core` change.

### 2. The Procedure Kind on `ProcedureSignature`

The scanner already knows each procedure's kind when it encodes the name. It keeps it:

| Property | Values |
| --- | --- |
| `Kind` | `Procedure`, `PropertyGetter`, `PropertySetter`, `ClassMethod`, `ClassStaticMethod`, `ClassPropertyGetter`, `ClassPropertySetter` |
| `ClassName` | The class, or null for a service member |
| `MemberName` | The procedure, method or property name |

HTTP's `Routes.Build` and gRPC's `GrpcName` switch on `Kind`. `protogen.py` and the client
generators parse names on their side of the service definitions, and are unchanged.

### 3. Error Categories on `Error`

`Services.HandleException` classifies the exception once, into a category every transport maps:

| Category | From | gRPC | HTTP |
| --- | --- | --- | --- |
| `InvalidArgument` | `ArgumentException` and its subclasses | `INVALID_ARGUMENT` | 400 |
| `FailedPrecondition` | `InvalidOperationException`, scene and mod availability errors | `FAILED_PRECONDITION` | 409 |
| `NotFound` | `ObjectDestroyedException` | `NOT_FOUND` | 404 |
| `Internal` | Every other exception | `UNKNOWN` | 500 |

The category stays on the server's `Error`, and is not part of the protocol. The core maps
`System.ArgumentException` and the other common exceptions to `KRPC` service types, so HTTP's 400
for a `KRPC` `Argument*` error and gRPC's name list agree today. gRPC matches the name alone, so a
service exception named `ArgumentException` also maps to `INVALID_ARGUMENT`. HTTP's 409 and 404
are new, and a change for HTTP callers that goes in the changelog.

### 4. A Shared Call Stream for One-Shot Transports

gRPC and HTTP both turn single calls into the request stream the server core reads. A `core` class
does that once:

```csharp
public sealed class CallStream : IMessageStream {
    // Any thread: queue a call, and wake the server's update
    public void Enqueue (ProcedureSignature procedure, Func<Request> decode, Action<Response> complete);
    // Game thread, through the server core: decode, read, write in request order
}
```

* `decode` runs on the game thread, as the object store requires. A decode failure completes the
  call with an error and never reaches the core.
* The stream stamps the arrival time, and sets the arrival signal.
* Responses complete their calls in request order. Ending the stream fails the queued and in-flight
  calls with a `ClientDisconnected` error.
* Stream updates go to an optional callback, which gRPC streams use later. HTTP passes none.

`GrpcClient` keeps its connection state and approval. HTTP's `Session` holds one `CallStream`.

### 5. A Public Transport API

Phase 4 removes most internal uses. The rest become public, in a `KRPC.Server.Transport` namespace:

| Need | API |
| --- | --- |
| The procedures and their types | `Services.Instance.Signatures`, `ProcedureSignature`, `TypeSpec`, read-only |
| A call from a signature and decoded arguments | `ProcedureCall.For (ProcedureSignature, IList<Argument>)`, setting the cached signature |
| Objects by id | `ObjectStore.Instance.AddInstance` and `GetInstance` |
| Structs by type | `Services.Instance.Struct (Type)`, returning the `StructSignature` with its fields' getters |

`InternalsVisibleTo("KRPC.KSA.Grpc")` goes. `//core:test` covers the API through a test transport
built against it alone.

* **The API is supported for third-party mods.** A page under `extending/` documents writing a
  transport, with the test transport as its example.
* **`core_version` carries its stability.** A breaking change to the transport API is a major bump
  of `core_version`, which a mod checks through the assembly version.

## Testing

| Phase | Tests |
| --- | --- |
| 1 | `//core:test`: descriptor lookup and settings defaults. KSA in game: a gRPC server from the settings file and from the server window |
| 2 | `//core:test`: the kind of each name form in TestService. HTTP route tests unchanged |
| 3 | `//core:test`: each category. `client/http` tests for the new statuses. KSA `test_grpc.py` for each code |
| 4 | `//core:test`: order, decode failure, disconnect with calls queued and in flight. HTTP and KSA gRPC tests unchanged |
| 5 | `//core:test`: the test transport. The KSA build with the friend assembly removed |
