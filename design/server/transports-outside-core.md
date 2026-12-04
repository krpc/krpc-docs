# Transports Outside Core

**Status:** done. All six phases merged on `main` in five pull requests, #1429 to #1433
(2026-11-29). Rulings 2026-11-25: the gRPC server stays
in KSA, protocols take an open id, and third-party transports are supported. Ruling 2026-11-28:
all six phases go in five pull requests, before a `release/0.8` cut, which was later dropped.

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
  the [Streams](../ksa/grpc.md#streams) part of the gRPC design, and the shared call queue in
  phase 4 carries their updates.
* **Client custom transports.** [client-custom-transports.md](../../issues/client-custom-transports.md)
  is the client side: a program supplies the functions that send and receive. This doc is the
  server side.

## Phases

Phases 1a, 2 and 3 are independent. Phase 1b needs phase 1a, and phase 5 needs phase 4.

All six land on `main` before `release/0.8` is cut. KSA is the one consumer, and it releases
from `release/0.8` until 1.0, with no releases off `main` in that time. The two lines merge back
together for 1.0. A phase that lands after the cut reaches KSA only then, and the merge joins two
diverging gRPC servers. No phase changes the wire protocol, so each fits on the 0.8 line.

| Phase | Change | Removes |
| --- | --- | --- |
| 1a | Every protocol, built-in or not, as a registered descriptor | The `Protocol` enum, the protocol switches in `Configuration`, and `(Protocol)100` |
| 1b | Server windows and edit forms drawn from the descriptors | The per-protocol forms and checks in both games' server windows |
| 2 | The procedure kind on `ProcedureSignature` | Name parsing in gRPC, HTTP and the scanner's checks |
| 3 | Error categories on `Error` | Exception name lists in gRPC and HTTP |
| 4 | A shared call queue for one-shot transports | Most of `GrpcClient.cs`, and HTTP's `SessionStream` |
| 5 | A public transport API | `InternalsVisibleTo("KRPC.KSA.Grpc")` and the hand-built struct lookup |

### Pull Requests

Five pull requests, built first as a local stack in this order, then submitted one at a time:

| PR | Phases | Why this grouping and place |
| --- | --- | --- |
| 1 | 3 | The one user-visible change, new HTTP statuses and gRPC codes, with changelog entries for both games. First, to get it out early |
| 2 | 2 | Small: the scanner and its checks, HTTP's `Routes` and gRPC's `GrpcName` |
| 3 | 1a and 1b | One commit each. Phase 1a alone would key both windows' hand-written forms on the new ids, which 1b deletes. Needs in-game checks in both games |
| 4 | 4 | HTTP's `Session` and `GrpcClient` move onto `CallQueue` |
| 5 | 5 | Needs the call queue. Adds the `extending/` page and the test transport |

Only PR 5 depends on an earlier one. The stack order is the submission order, so each PR is
based on `main` once the one before it merges.

### 1. Protocols as Registered Descriptors

A protocol is named by an open id, a string, in place of the closed `Protocol` enum. Every
protocol is a descriptor, and a game registers each one it offers. The built-in protocols take
the same path as gRPC or a mod's protocol, and none is special to `core` or the server windows.

Today the protocol-specific logic sits in three places:

| Where | Switches on the protocol for |
| --- | --- |
| `core` `Configuration` | The default name, settings prefix, port and settings, the allowed origins, and building the server |
| Both games' `MainWindow` | Whether the server lists clients, whether it shows allowed origins, and the address summary |
| Both games' `EditServer` | A hand-written form per protocol |

#### 1a. Descriptors

A descriptor carries every fact the switches decide:

```csharp
public abstract class ProtocolDescriptor {
    public abstract string Id { get; }            // "ProtocolBuffersOverTCP"
    public abstract string DisplayName { get; }   // "Protobuf over TCP/IP"
    public abstract string Name { get; }          // "TCP/IP Server", the default server name
    public abstract IList<Setting> Settings { get; }
    public virtual bool ListsClients => true;     // false for HTTP
    public virtual string AllowedOriginsKey => null;  // "ws_allowed_origins"
    public virtual string NoOriginsText => null;  // "Same origin only" for HTTP
    public abstract IMessageServer Create (IDictionary<string, string> settings);
}
```

* **A `Setting` is a key, a label, a kind, a default, a validator and its error text.** It also
  has a maximum length, and a choice its values and their display names, such as `RTS/CTS` for
  `RequestToSend`. The kinds are address, integer, text and a choice from a list. A port is an
  integer setting from 0 to 65535, and a path is a text setting. Labels, validators and error texts are
  game-agnostic, so they live in `core`. Both games' forms hold copies of them today.
* **Each built-in protocol is a descriptor class beside its server**: TCP/IP, WebSockets, HTTP,
  serial IO and local socket. Each owns its setting keys and defaults. The three that listen on a
  TCP/IP port share a `PortProtocol` base, which gRPC also takes.
  `ProtocolDescriptor.AllowedOriginsText` gives the origins as both windows show them.
  `Configuration.Server.Create`, `SettingsPrefix`, `DefaultPort`, `DefaultAllowedOrigins` and `SerialDefaults` go.
* **A game registers the protocols it offers**, with `Configuration.RegisterProtocol`. `core`
  registers none itself, so a game may leave one out. Both games register the five built-ins with
  `Configuration.RegisterBuiltInProtocols`. KSA's gRPC protocol is marked `[KRPCProtocol]`, as a
  mod's protocol is (phase 5).
* **`Configuration.CreateServers`** creates the servers whose protocols are registered, and logs
  the rest, for both games.

* **The default servers are listed by id**, TCP/IP and WebSockets as today. An unregistered id is
  skipped.
* **A protocol with no descriptor is not available.** The KSP server window lists the registered
  protocols, so it does not offer gRPC.
* **Settings files name the protocol by its id.** The ids of the built-in protocols are the enum
  names today, and gRPC's id is `gRPC`, the name KSA's settings files use. The setting keys are
  unchanged, so existing settings files load with no code for older files.
* **A game registers its protocols before the settings file loads**, as a descriptor's settings
  give an entry's defaults. A settings file that names an id no game or mod registered keeps the
  entry, and the server window shows it as unavailable. Saving writes it back unchanged. Today KSP
  reads an unknown protocol as TCP/IP, and KSA drops the entry.
* **KSA registers gRPC in `Addon.OnAllModsLoaded`, before `config.Load`.** Its `Create` builds the
  `GrpcLoadContext` on first use, as `CreateGrpcServer` does today. Registering it does not load
  ASP.NET Core.
* **The `Protocol` enum goes.** `Configuration.Server.Protocol` and `Server.Protocol` become the
  id string. Each descriptor class holds its id as a constant. Every user of the enum is in this
  repository: `core`, the KSP server, the KSA server and `TestServer`. No message on the wire
  carries it.
* **Rejected: a closed enum with a `GRPC` value.** It is the smaller change, but the protocol set
  is not known at compile time, and each new protocol would need a `core` change.

In 1a the windows list the registered protocols, and keep their hand-written forms with keys and
defaults read from the descriptors. The display name moves into `core`, so KSA's "Protobuf over
TCP" becomes "Protobuf over TCP/IP", as KSP shows it.

#### 1b. Server Windows From the Descriptors

* **Each game's edit form draws a field per `Setting`**, by its kind, and checks it with the
  setting's validator. The KSP window is IMGUI and the KSA window ImGui, so each game has its own
  renderer of the kinds.
* **The main windows read `DisplayName`, `ListsClients` and `AllowedOriginsKey`** in place of
  their protocol checks. The address is the running server's `Address`, as today.
* **An entry whose protocol is unavailable** shows its name and protocol id, with a Remove button.
* **The kind renderers are the only game-specific code.** They know no protocol. `core`'s
  `AddressChoices` gives the address kind's entries of localhost, any, an interface address and
  manual entry, and `ProtocolDescriptor.Errors` and `Values` check and save a form.
* A mod's protocol then gets an edit form with no UI code of its own.

### 2. The Procedure Kind on `ProcedureSignature`

The scanner already knows each procedure's kind when it encodes the name. It keeps it:

| Property | Values |
| --- | --- |
| `Kind` | `Method`, `StaticMethod`, `Getter`, `Setter` |
| `ClassName` | The class, or null for a service member |
| `MemberName` | The procedure, method or property name |

Built: the kind leaves out whether the member is on a class, which `ClassName` gives. A seven-value
kind repeated it, and every reader paired the service and class values.

`ProcedureSignature.EncodeName` builds the name from the three, in the one place names are
encoded. HTTP's routes and gRPC's `GrpcName` switch on `Kind`. HTTP builds its routes from the
`Services` message, so it looks up each procedure's signature by name. So do three parsers in `core`: the
scanner's `CheckMemberNames` and `RemoveMembersOfMissingClasses`, and
`BrokenProcedures.DisplayName`. `protogen.py` and the client
generators parse names on their side of the service definitions, and are unchanged.

### 3. Error Categories on `Error`

Each exception declares its category, which every transport maps. Built: the category is a
parameter of `[KRPCException]`, so a service's own exception sets one. `Services.HandleException`
reads it from the mapped exception type, so `System.ArgumentException` takes the category of
`KRPC.ArgumentException`:

| Category | From | gRPC | HTTP |
| --- | --- | --- | --- |
| `InvalidArgument` | `ArgumentException` and its subclasses | `INVALID_ARGUMENT` | 400 |
| `FailedPrecondition` | `InvalidOperationException`, which mod availability errors throw, `UnsupportedSceneException` and `ObjectNotLoadedException` | `FAILED_PRECONDITION` | 409 |
| `NotFound` | `ObjectDestroyedException` | `NOT_FOUND` | 404 |
| `Internal` | Every other exception | `UNKNOWN` | 500 |

The category stays on the server's `Error`, and is not part of the protocol. The core maps
`System.ArgumentException` and the other common exceptions to `KRPC` service types, so HTTP's 400
for a `KRPC` `Argument*` error and gRPC's name list agree today. gRPC matches the name alone, so a
service exception named `ArgumentException` also maps to `INVALID_ARGUMENT`.

* **`Internal` maps to gRPC `UNKNOWN` on purpose.** `UNKNOWN` is the gRPC server's code for these
  errors today, so gRPC callers see no change. HTTP's 500 already means an internal error.
* **Most game state errors become HTTP 409.** Services throw `InvalidOperationException` for a
  call the current state does not allow, such as a maneuver node the game cannot add. gRPC maps
  it to `FAILED_PRECONDITION`, and HTTP returns 500 for it today.
* **HTTP's 409 and 404 change released behavior.** The HTTP gateway shipped in v0.8.0 and
  ksa-v0.3.0. The change goes in both changelogs, and ships in KSA 0.4.0 and KSP 1.0.0.
* **gRPC changes for three errors.** A scene error and an object not loaded become
  `FAILED_PRECONDITION`, and a destroyed object `NOT_FOUND`, where each is `UNKNOWN` today. The
  two `FAILED_PRECONDITION` errors are the ones that hold a stream, as `Services.IsHeld` gives. The gRPC server shipped in ksa-v0.3.0, so
  the KSA changelog lists them.

### 4. A Shared Call Stream for One-Shot Transports

gRPC and HTTP both turn single calls into the request stream the server core reads. A `core` class
does that once:

```csharp
public abstract class Call {
    protected Call (long arrived);
    public abstract Request Decode ();             // game thread; an exception fails the call
    public abstract void Complete (Response response);
    public abstract void Abort ();                 // the stream ended first
}

public abstract class CallQueue : IMessageStream {
    public void Enqueue (Call call);               // any thread: queue, and wake the update
    public void End ();                            // abort the queued and in-flight calls
    protected virtual void Poll ();                // read more calls when none is queued
}
```

* `Decode` runs on the game thread, as the object store requires. A decode failure completes the
  call with an invalid argument error and never reaches the core.
* Each response completes the call with its request's id, which the stream gives the request. `End` aborts the queued and in-flight calls,
  and any queued after it. Each transport's `Abort` gives the failure: gRPC's
  `PERMISSION_DENIED` for a denied client and `UNAVAILABLE` otherwise.
* `Write (StreamUpdate)` sends nothing, as a call cannot add a stream. gRPC streams make it
  overridable when they come.
* A transport subclasses `CallQueue` for its hooks: HTTP's `SessionStream` polls its connections,
  and gRPC's `GrpcStream` closes its client and counts bytes. HTTP's request ids and its table of
  running requests move into the stream.

### 5. A Public Transport API

Phase 4 removes most internal uses. The rest go through `KRPC.Server.Transport.ServerCore`, a static
class that keeps `Services`, `ObjectStore` and `Arrivals` internal:

| Need | API |
| --- | --- |
| The procedures and their types | `ServerCore.Services`, the `ServiceSignature`s, read-only |
| A call from a signature | `new ProcedureCall (ProcedureSignature)`, setting the cached signature. `ProcedureSignature.Service` names its service |
| Objects by id | `ServerCore.AddObject` and `GetObject` |
| Structs by type | `ServerCore.Struct (Type)`, or null. The fields are read through the struct type's properties |
| Waking the update | `ServerCore.Wake`, for a client that ended |
| Client events | Public constructors of the generic client event arguments |

`InternalsVisibleTo("KRPC.KSA.Grpc")` goes, and the KSA build with it removed is the check that
the API is enough.

* **The API is supported for third-party mods.** `extending/transports.rst` documents writing a
  transport, with an in-process transport as its example. The docs build compiles the example
  against `KRPC.Core`, which grants the docs no internals.
* **`core_version` carries its stability.** A breaking change to the transport API is a major bump
  of `core_version`, which a mod checks through the assembly version. The promise starts on the
  0.8 line. Tick control in 1.0 reworks the scheduler under `CallQueue`, and a break it forces is
  such a major bump.
* **A mod marks its protocol with `KRPC.Server.KRPCProtocol`.** The class needs a public
  parameterless constructor. KSA's gRPC protocol is the first user. Each game calls `Configuration.CompleteProtocolRegistration` just before it loads
  its settings, which creates and registers the marked protocols, as the scanner finds services.
  Ruling 2026-11-28: registration then ends, and `RegisterProtocol` throws, as a protocol
  registered later would leave its servers unavailable.

## Testing

| Phase | Tests |
| --- | --- |
| 1a | `//core:test`: registration, lookup, each built-in descriptor's defaults and `Create`, an unregistered id kept. KSP and KSA in game: settings files from 0.8 load unchanged. KSA in game: a gRPC server from the settings file and from the server window |
| 1b | KSP and KSA in game: add and edit a server of each protocol through the form, including invalid values. A test descriptor with every setting kind |
| 2 | `//core:test`: the kind of each name form in TestService. HTTP route tests unchanged |
| 3 | `//core:test`: each category. `client/http` tests for the new statuses. KSA `test_grpc.py` for each code |
| 4 | `//core:test`: order, decode failure, disconnect with calls queued and in flight. HTTP and KSA gRPC tests unchanged |
| 5 | `//core:test`: `ServerCore` and the signature-based call. The docs build compiles the example transport. The KSA build with the friend assembly removed |
