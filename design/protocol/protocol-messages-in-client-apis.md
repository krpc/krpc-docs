# Protocol messages out of the client APIs

Status: in progress, 2026-12-10. Phases 1 to 22 and follow-ups F1 to F4 are built, one branch each
stacked off `main` in that order, and not yet pushed. They group into PRs as [Phases](#phases)
lists, with the follow-ups in PR F. The Go and Rust client stacks are rebased onto F4, with
phases 23 and 24 built into their commits, also unpushed. [As built](#as-built) and
[Follow-ups as built](#follow-ups-as-built) list where the implementation diverged.

## Problem

The clients hand protocol messages, the types generated from `krpc.proto`, to user code. A user
then depends on the protobuf runtime's types, and the client's major version on the runtime's:

- **Rust**: `krpc::schema` types implement `prost::Message`, and `krpc` re-exports `prost`. prost is
  0.x, so each of its minor releases is a semver-major change of the crate.
- **Java and JS** have each had a protobuf major release recently (protobuf-java 4, protobuf-es 2),
  which changes the types the public API returns.
- **C#, Python, C++ and Go** are exposed in the same way, with rarer runtime majors.

The aim:

1. No client's public API returns a protocol message that user code reads.
2. Where user code passes a call around, the value is a client-owned type with no accessors. The
   message inside it is an implementation detail.
3. A protobuf runtime bump, such as a prost minor, forces no client version bump.

This reverses the 2026-12-08 ruling that Go's `schema` package and Rust's `krpc::schema` module are
part of each client's API ([go-client.md](../go-client.md), [rust-client.md](../rust-client.md)).

## Where messages reach user code

The `KRPC` service has three public RPCs with a message in their signature. The rest that take or
return one are internal: `AddStream`, `AddFunctionStream` and `AddEvent`. `GetStatus` returns a structure.

| RPC | Message | What user code does with it |
| --- | --- | --- |
| `GetServices` | returns `Services` | Reads it: whether a service exists, its members, their documentation |
| `Expression.Call` | takes `ProcedureCall` | Passes it on |
| `Expression.CallWithArguments` | takes `ProcedureCall` | Passes it on |

The clients add exposure of their own:

| Client | `GetServices` | Call passed to `Expression.call` | Connection error status and reason | Other public API with messages |
| --- | --- | --- | --- | --- |
| Python | message | `get_call`, `get_call_template` return the message | strings | none |
| C# | message | `Connection.GetCall`, `GetSetCall`, `GetCallTemplate` and `GetSetCallTemplate` return the message | protobuf enums | `Connection.Invoke` (`ProcedureResult`, `TypeCode`), `StreamManager.AddStream` |
| Java | message | `getCall`, `getCallTemplate` return the message | protobuf enums | `invoke`, `Encoder.encode` and `Decoder.decode` (`KRPC.Type`) |
| C++ | message | `Call<T>` converts to the message implicitly; `_call_template()` returns it | strings | `Connection::invoke`, `build_call`, function type helpers |
| JS | message | `getCall`, `getCallTemplate` return the message type; `index.ts` exports `schema` types | strings | none |
| Lua | message table | `get_call`, `get_call_template` return the message table | none | none |
| C-nano | nanopb struct | nanopb struct | none | the nanopb encoder, by design |
| Go | message | `<Class><Member>CallTemplate()` and `Call.ProcedureCall()` return the message | own string types | runtime exports for generated code |
| Rust | `schema::Services`, plus `pub use prost` | opaque `Call`, `CallTemplate`, `Procedure` | own enums | `#[doc(hidden)] __private` only |

## Design

### D0. Recursive structures

A structure may contain itself, directly or through other structures, if every such cycle passes
through a list. The list holds the structure as its element type, or through lists only, as in
`List(List(Self))`. A dictionary or tuple between the list and the structure would bring back the
C++ cases below. D1 needs this for `TypeInfo`, whose element types are a list of `TypeInfo`. Trees
of values, such as a KSP `ConfigNode`, need it too.

Any collection ends a cycle, as a value ends wherever a collection is empty. A nullable value ends
one too. A tuple does not, as it always holds each of its elements. Only lists are allowed, for the
reasons below:

| Path of the cycle | Allowed | Why |
| --- | --- | --- |
| A field, or a tuple element | No | No finite value exists |
| A nullable value | No | C# structures are value types, so `Self?` inside `Self` is a layout cycle (CS0523). C++ and Rust would need a box, and C-nano stores a nullable inline |
| A list | Yes | `std::vector` of an incomplete type is standard since C++17. Every other client holds a list by reference |
| A dictionary value | No | `std::map` of an incomplete mapped type is not guaranteed by the C++ standard. libstdc++, libc++ and MSVC accept it, but a user's toolchain may not. Allowing it later relaxes the rule, so no service breaks |
| A set element or a dictionary key | No | The element must be hashable while it holds a collection. A Python `namedtuple` holding a list is unhashable, and a Go struct holding a slice is not comparable, so it cannot be a map key |

A nullable self-reference can be written as a list of zero or one.

What changes:

| Where | Change |
| --- | --- |
| Server | `CheckStructIsNotRecursive` rejects a cycle unless it passes through a list as above. The error names the path, as now. `TypeSpec.HoldsOnlyValues`, which argument decoding calls, recurses through structure fields and ends on a cycle |
| `topological_order` callers | The Python client's `register_all`, clientgen's `_ordered_structs` and C-nano's `collection_types` raise on any cycle. Each leaves out the dependencies through a list. The Python client creates every structure type before it sets any fields, as `StructType.set_fields` already allows |
| C++ | Each structure's `encode` and `decode`, and each collection codec, reuses one `static thread_local` message. A recursive value re-enters the same function, and the inner call clears the outer call's message. The codecs take a message per call, or one per nesting depth. The comparison operators move out of the class, after every structure is defined, so that mutual recursion compiles |
| C-nano | A forward `typedef` of each structure precedes the collection types, so a list type can point at a structure defined later |
| clientgen | `Dispatch._struct` records a structure before it converts the fields, so the conformance dispatch ends on a cycle |
| KSA gRPC | `ProtoCodec.IsSupported` ends on a cycle. The KSA server loads the `KRPC` service, so `TypeInfo` reaches it |
| JS | Check only: `Struct` is registered before its fields are set, and `StructDeclaration.same` compares field names |
| Lua | Check that `is_a_known_type` resolves a structure whose fields are not yet set |
| C#, Java, Go, Rust | No change expected. The fixture checks it, including that C# `TypeInfo.For` builds its codecs lazily |
| Docs | `extending/attributes.rst` states the new rule in place of "must not contain itself" |

### D1. One service definitions tree, three formats

The server builds one tree of service definitions from the scanner's signatures. Three formats
carry it, each for its own reader:

| Format | Reader | Use |
| --- | --- | --- |
| The `Services` message, from the internal `KRPC.GetServices` | Python, Lua and JS build their services from it as they connect. C++ and Java check signatures | Bootstrapping a client from protobuf generated code |
| The `servicedefs` JSON, the HTTP encoding of `KRPC.Services` | clientgen, docgen and tools outside the repo | Reading the definitions without a connection |
| `KRPC.Services`, a public property beside `KRPC.Clients` (ruled 2026-12-09), a list of `ServiceInfo` | User code, through any client, and HTTP as `GET /krpc/services` | Introspecting the API |

The three carry the same tree, with the same fields and the same meaning. A field added to the tree
is added to all three. The message and JSON fields are `snake_case`, and the structure fields
`PascalCase`.

**The JSON is the HTTP encoding.** `servicedefs` encodes the `KRPC.Services` value of the services
it scans with the HTTP server's JSON codec. The file is the reply of `GET /krpc/services` for those
services, and the Values section of `communication-protocols/http.rst` is its specification. This
changes the file's form, which the grouping changes anyway:

| | `servicedefs` today | Unified, the HTTP form |
| --- | --- | --- |
| Bytes | base64 | base64, unchanged |
| Null and empty fields | left out | every field written, `null` for a null value |
| Enumeration values | protobuf names, such as `"CLASS"` | value names in snake case, such as `"class"` |
| Named members | an object keyed by name | a list of objects, each with its `name` |
| Top level | an object keyed by service name | a list of services |

The HTTP codec keeps its form, for four reasons. It encodes every structure the same way, so
omitting empty fields would change every HTTP reply. `openapi.json` marks every field required,
and an omitted field would make each caller supply the default. An omitted nullable field reads
the same as a field the reader does not know. A list keeps the order the server gives.

**HTTP.** The HTTP server builds its routes, its JSON codec and its OpenAPI document from the
`Services` message as it starts. It has no route for an internal procedure, or for one whose
signature holds a message, a stream or an event, so `GetServices` has none today. `KRPC.Services`
is a getter of structures, so it gets `GET /krpc/services` with no HTTP code. The codec encodes a
structure value by value, and the OpenAPI document names a structure by `$ref`, so a recursive
`TypeInfo` works in both. `DefaultValue` is a base64 string there, as every `bytes` value is.

**The tree groups members as the API reference does.** Today the message holds one flat procedure
list. Python, Lua, JS, clientgen and docgen each regroup it by parsing names such as
`Vessel_get_Name`. C++ and Java look procedures up by name for their stream and event return types.
The server already holds each procedure's `ProcedureKind`, class and member name, so the grouping
moves there, and the name parsing leaves every reader.

The structures are `[KRPCStruct]` types of the `KRPC` service, so clientgen generates a native type
for each in every client. The messages keep their names, and the structures add `Info`, as
`ClientInfo` does:

| Structure | Fields |
| --- | --- |
| `ServiceInfo` | `Name`, `Id`, `Procedures`, `Properties`, `Classes`, `Enumerations`, `Structs`, `Exceptions`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `ProcedureInfo` | `Name`, `Procedure`, `Id`, `Parameters`, `ReturnType`, `GameScenes`, `Documentation`, `Deprecated`, `DeprecatedReason`, `Internal`, `MultiTick`, `RequiredMods` |
| `PropertyInfo` | `Name`, `Type`, `Documentation`, `Getter`, `Setter` |
| `AccessorInfo` | `Procedure`, `Id`, `GameScenes`, `Deprecated`, `DeprecatedReason`, `MultiTick`, `RequiredMods` |
| `ParameterInfo` | `Name`, `Type`, `HasDefaultValue`, `DefaultValue`, `DefaultValueIsNull` |
| `ClassInfo` | `Name`, `Id`, `Base`, `Methods`, `StaticMethods`, `Properties`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `EnumerationInfo` | `Name`, `Id`, `Values`, `Flags`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `EnumerationValueInfo` | `Name`, `Value`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `StructInfo` | `Name`, `Id`, `Fields`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `StructFieldInfo` | `Name`, `Type`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `ExceptionInfo` | `Name`, `Id`, `MappedType`, `Documentation`, `Deprecated`, `DeprecatedReason` |
| `TypeInfo` | `Kind`, `Service`, `Name`, `ServiceId`, `Id`, `Nullable`, `Types` |
| `ModRequirementInfo` | `Mods` |

- **Members by kind.** A `ProcedureInfo` is a service procedure, a method or a static method.
  `Name` is the member's name, and `Procedure` the name a call uses, such as `Name` and
  `Vessel_get_Name`. A method's parameters leave out the instance. A class lists every member the
  server gives it, inherited ones included, as now.
- **Properties keep each accessor's attributes.** `Getter` and `Setter` are `AccessorInfo?`, null
  for an accessor the property lacks. Deprecation, game scenes, required mods and multi-tick are
  set per accessor (`GetPropertyDeprecated`, `KRPCPropertySetter`), so they stay per accessor.
- **Order.** Services, procedures, properties, classes and their members, enumerations, structures
  and exceptions are sorted by name, as `servicedefs` sorts them now. Parameters, structure fields
  and enumeration values keep their declared order, which the wire and the API reference follow.
  The three formats then hold one order, and the `servicedefs` file is deterministic.
- **Types are `TypeInfo` structures**, field for field the `Type` message. `Types` is a
  `List(TypeInfo)` of the element types, which D0 allows. `Kind` is the existing `KRPC.TypeCode`,
  which server side functions use. It gains the members it lacks, `Event`, `ProcedureCall`,
  `Stream` and `Services`, with their wire values. `ProcedureInfo.ReturnType` is a
  `TypeInfo?`, null for a procedure with no return value. `ClassInfo.Base` is a `TypeInfo?` of
  kind class, null for a class with no base.
- **Wire details are included**: the ids, the procedure names, the encoded `DefaultValue`,
  `Internal` and `MappedType`. A client or tool written outside the repo then reads everything it
  needs from a documented API. User code skips the internal procedures by their flag.
- **Names.** The C# client's internal `TypeInfo` class takes another name, so that code in the
  client resolves `TypeInfo` to the structure (ruled 2026-12-09). `System.Reflection`
  also defines `TypeInfo`, `PropertyInfo` and `ParameterInfo`. A script that imports both
  namespaces qualifies the names.
- **Game scenes** reuse the existing `KRPC.GameScene` enumeration.
- **Required mods** are a list of `ModRequirementInfo`, each holding the names of the mods of which
  one must be installed, as the message does.

#### Why `GetServices` stays

A client needs the layout of `ServiceInfo`, `TypeInfo` and the rest before it can decode a
`KRPC.Services` reply. Python, Lua and JS build every service at runtime, `KRPC` included, so each
would carry a hand-written copy of that layout. The protobuf message gives them generated code
instead. `GetServices` is the bootstrap, and `KRPC.Services` the API.

#### Wire details at 1.0

With the wire details in `KRPC.Services`, a change to the id scheme, the default value encoding or
the internal procedures is a breaking change of a public API after 1.0. Before 1.0 that costs
nothing. Leaving them out would need a second, filtered tree, and the three formats would differ.

### D2. Calls are opaque client types

Each client returns a client-owned type for a call, with no accessors, and takes it where the
message was taken. clientgen maps the `ProcedureCall` parameter of `Expression.Call` and
`CallWithArguments` to that type.

| Client | Change |
| --- | --- |
| C++ | `_call_template()` returns a `CallTemplate` type. `Call<T>` loses the implicit conversion to the message |
| C# | `GetCall`, `GetSetCall`, `GetCallTemplate` and `GetSetCallTemplate` return a client type |
| Java | `getCall` and `getCallTemplate` return a client type |
| JS | `getCall` and `getCallTemplate` return a client type; `index.ts` stops exporting `schema` |
| Python | `get_call` and `get_call_template` return a client type, a thin wrapper, so annotations name no message |
| Lua | `get_call` and `get_call_template` return a client table with the message in a private field |
| C-nano | No change: nanopb structs are its natural C form, and nanopb ships inside the library |
| Go, Rust | On their stacks, see phases 23 and 24 |

The names are those of C++, Go and Rust: `Call` for an unsent call, `CallTemplate` for a call
with no arguments bound. `Future` stays the name of what `submit` returns.

### D3. Connection errors carry client enums

C# `ConnectionException.Status` and `Reason`, and Java `getStatus` and `getReason`, return
client-owned enums in place of the protobuf ones, with the same members. Python and C++ already use
strings, Go its own string types and Rust its own enums.

### D4. The generated code's runtime API is outside the guarantee

Generated stubs in other packages call a public runtime API that names messages: C#
`Connection.Invoke`, Java `invoke` and the `Encoder` and `Decoder` classes, C++ `Connection::invoke`
and `build_call`, Go's runtime exports. It stays public, and each language marks it as not for user
code. This is `[EditorBrowsable(Never)]` and a doc comment in C#, a doc comment in Java and C++, and
Go's existing comments. Rust already hides it in `#[doc(hidden)] __private`. The API reference
leaves it out.

### D5. Service code names no message type

The service API takes the same approach as the clients: a service handles a client-owned wrapper,
and the message is an implementation detail. The server's message types in `KRPC.Service.Messages`
are hand-written classes, so no service depends on the protobuf runtime. They are protocol types
all the same, and a service that returns one exposes it in every client.

| Message | Service code today | Service code after |
| --- | --- | --- |
| `Event` | A procedure returns `Messages.Event`, through `KRPC.Service.Event.Message` | A procedure returns `KRPC.Service.Event`. `Message` becomes internal |
| `ProcedureCall` | `Expression.Call` and `CallWithArguments` take `Messages.ProcedureCall` | They take a new `KRPC.Service.Call`, which wraps the message. The name matches the clients' `Call` (D2) |
| `Stream`, `Services` | Internal procedures only | Unchanged |

The scanner then allows a message type, any type in `TypeUtils.IsAMessageType`, only in an internal
procedure. The check covers return values and parameters, inside collections too. A structure field
holds no message type. Only the `KRPC` service can mark a procedure internal (`ProcedureSignature`),
so another service names no message type at all.

- **The wire is unchanged.** `Event` and `Call` encode as the `Event` and `ProcedureCall`
  messages, with type codes `EVENT` and `PROCEDURE_CALL`.
- **Core code that names the message types** takes the wrappers too: `TypeUtils.IsAMessageType`
  and `HoldsAStream`, `TypeUtils.SerializeType`, `TypeSpec`, `ProcedureSignature`, `Encoder`,
  `MessageExtensions` and `ProcedureCallStream`.
- **`Messages.ProcedureCall` stays public** for the transports outside core, such as the KSA gRPC
  server, which build requests from it.
- **`KRPC.Service.Call` shares its name with `KRPC.Server.Call`**, a transport's call. The two
  namespaces rarely meet in one file.
- **Breaking for services.** A service that returns `Messages.Event` returns `Event` instead.
  In the repo: RasterPropMonitor, `TestService`, `ConformanceService` and the two events examples
  in `doc/src/scripts/extending/events/`.

## Phases

Small, independent changes come first, and the larger work follows in pieces. Each phase is one
branch, and passes the gates on its own. PRs group neighboring phases:

| Phase | Work | Size | PR |
| --- | --- | --- | --- |
| 1 | The C# client's internal `TypeInfo` takes another name | Small | A |
| 2 | D3: the C# and Java connection errors carry client enums | Small | A |
| 3 | D4: the generated code's runtime API is marked not for user code in each client, and the API reference leaves it out | Small | A |
| 4 | D5: procedures return `KRPC.Service.Event`, and `Event.Message` becomes internal. The core readers of the message type, RasterPropMonitor, the test services and the events examples and page | Small | B |
| 5 | D5: `Expression.Call` and `CallWithArguments` take a new `KRPC.Service.Call`, and the core readers of `ProcedureCall` accept it | Small | B |
| 6 to 11 | D2: the call types, one phase per client: C++, C#, Java, JS, Python, Lua. Each with its guide, its design page and the doc examples that name the message, which the docs build compiles: 15 in Java, 2 in C++ and 2 in TypeScript | Small each | C |
| 12 | The C++ struct and collection codecs take a message per call, so a recursive value cannot clobber the outer call's message | Small | D |
| 13 | D0: the server rule and `TypeSpec.HoldsOnlyValues`, the shared ordering in `definitions.py`, clientgen's `Dispatch._struct`, KSA gRPC's `ProtoCodec.IsSupported`, C-nano forward typedefs, the C++ comparison operators out of line, the recursive fixture and its conformance tests, `extending/attributes.rst` | Medium | D |
| 14 | D1: the server builds the tree, and `KRPC.Services` returns it with its structures and the new `KRPC.TypeCode` members. `GetServices` becomes internal, as both generate `getServices()` in Java and JS. Python's `expressionutils.py` and the conformance tests that call `get_services()` invoke the internal procedure. `KRPC.cs` qualifies the `Services` class, which the property shadows. clientgen and docgen goldens, conformance tests through a testee command, the HTTP route and the server test comparing the tree with the scanner's signatures | Medium | E |
| 15 | D1: `servicedefs` writes the HTTP encoding of `KRPC.Services`, through the HTTP `Codec`, which is internal to core, so `ServiceDefinitions` joins `InternalsVisibleTo`. clientgen, docgen and KSA's `protogen.py` read it without parsing names, and the krpctools unit tests' inline fixtures take the new form. The goldens do not change, which shows the two readings agree | Medium | E |
| 16 | D1: the `Services` message gains the grouped tree beside the flat procedure list, and the server fills both. The HTTP server reads the tree. The scripted servers in the conformance tests (`test_calls.py`) send both shapes | Medium | F |
| 17 | The Python client builds its services from the tree | Small | F |
| 18 | The Lua client builds its services from the tree | Small | F |
| 19 | The JS client builds its services from the tree | Small | F |
| 20 | The C++ and Java signature checks read the tree | Small | F |
| 21 | The flat procedure list leaves the `Services` message, and the scripted servers send the tree only. `communication-protocols/messages.rst` | Small | F |
| 22 | D5: the scanner allows message types only in internal procedures | Small | F |
| 23 | Go, on its stack: a `CallTemplate` type, `Call.ProcedureCall()` gone, `schema` out of the user API, the services read from the tree | Medium | G |
| 24 | Rust, on its stack: `schema` under `__private`, `pub use prost` gone, `get_services` internal, the services read from the tree | Medium | H |

- **Phase 16 sends both shapes** for the length of PR F, so that each client moves on its own
  branch with the gates passing. Phase 21 removes the flat list. The message is about twice its
  size in between, on development builds only.
- **`GetServices` becomes internal in phase 14**, with `KRPC.Services`. Both generate
  `getServices()` in Java and JS, so they cannot both be public, and `KRPC.Services` replaces it in
  the same branch.
- **Phase 22 follows phases 4, 5 and 14**, which take `Event`, `ProcedureCall` and `Services` out
  of the public signatures.
- **PRs land one at a time**, in the order A to F. G and H rebase onto F.

## Tests

| Phase | Tests |
| --- | --- |
| 2 | The C# and Java native tests of a connection error's status and reason |
| 4 | In game: the RasterPropMonitor event tests |
| 6 to 11 | Conformance: a call from each client's call form runs through `Expression.Call`, as the call template tests do now |
| 12 | Phase 13's conformance tests. No recursive value exists before then |
| 13 | Conformance: `TestService` structures that contain themselves through a list, through a list of lists and through another structure. Each round-trips in every client, as an argument and as a return value, nested several levels deep. Server: a cycle through a field, a tuple, a nullable value, a set or a dictionary is rejected, and so is a list of dictionaries or tuples holding the structure. A cycle through a list is accepted |
| 14 | `test_message_result` keeps invoking `GetServices` by name, and its requirement names an internal procedure. Conformance: `KRPC.Services` returns a service's members, types and documentation, in every client. `TestService` fixtures cover each kind of member, a read-only and a write-only property, accessors that differ in deprecation and multi-tick, an inherited member and a base class in another service. HTTP: `GET /krpc/services` returns the tree, and `openapi.json` describes it |
| 15 | The clientgen and docgen goldens are unchanged. HTTP: the `servicedefs` file for the test services equals the reply of `GET /krpc/services` for them |
| 16 | Server: the tree in the `Services` message and `KRPC.Services` agree, field by field, for every service the test server loads |
| 17 to 21 | The existing tests that read `GetServices` through each testee, on the tree |
| 22 | Server: the scanner rejects a message type in a public procedure's return value and parameters, inside a collection too, and in a structure field. It accepts `Event` and `Call` |

## Pages to update

Each phase updates the pages its change makes false. The ones known now:

| Phase | Pages |
| --- | --- |
| 2, 3 | The C# and Java guides and design pages |
| 4, 5 | The events page under `extending/` and its examples; the server side functions guide; the server changelog, for the service API break |
| 6 to 11 | Each client's guide and design page that mentions `get_call` or `get_call_template`; `client-design.rst`; each client's changelog |
| 13 | `extending/attributes.rst`; the server changelog, as a service may now define a recursive structure |
| 14 | Each page that names `GetServices` for user code points to `KRPC.Services`: `extending/deprecation.rst`, `user-guide/server-side-functions.rst` (for ids), `client-spec/testserver.rst` and each client guide. The `KRPC` service's API page is generated |
| 15 | `krpctools.rst`, `extending/clientgen.rst` and `extending/docgen.rst`, which describe the JSON. `krpctools.rst` links the HTTP Values section for its format |
| 21 | `communication-protocols/messages.rst`; the server and client changelogs, as the `Services` message is breaking, which is acceptable before 1.0 |

## As built

Where phases 1 to 22 differ from the design above:

| Phase | Divergence |
| --- | --- |
| 4 | `Messages.Event` is removed. `Event` holds the stream it signals, and the server writes it as the stream's id |
| 5 | `Call` is a parameter type only. The scanner rejects a call in a return value or a structure field, as the server has no encoding for one. So no client decodes a call |
| 10 | Python's `CallType` gives `Procedure` as its Python type and keeps the `ProcedureCall` message type for the generators. A stream carries the `Call` down to the internal `add_stream` |
| 14 | The scanner's name check skips internal procedures, as clients generate no member for them. The JS client stops exporting the protobuf schema types |
| 14 | The HTTP page writes a structure field's type as a literal, as the spelling check rejects names such as `list<KRPC.ProcedureInfo>` |
| 15 | krpctools converts the JSON to its old keyed model, with each procedure's `kind`, `class` and `member` recorded. The generators read those fields in place of parsing names |
| 15 | The HTTP test compares the `servicedefs` files of `ConformanceService` and `DeprecatedService` with `GET /krpc/services`. `TestService` gets extension members from the `TestServer` executable, so its file differs |
| 16 | The server builds the message tree from the `Info` structures. The tree used the temporary names `service_procedures` and `base_type` until phase 21 |
| 16 | The HTTP routes build each property accessor's procedure from the tree, with its deprecation |
| 16 | The scripted servers built the tree, and derived the flat list from it until phase 21 |
| 17 to 19 | Python, Lua and JS each gain one `members` helper that gives every member of a service with its call, built from the tree. The service builder and the function compiler share it |
| 21 | `Service.procedures` and `Class.base` keep the field numbers of the tree fields (12 and 10). The numbers of the removed flat list and string base (2 and 6) are reserved |
| 21 | The conformance driver walks the tree through one `calls` helper, for the scripted servers' return types and the `KRPC.Services` test |
| 22 | A public procedure that returns a stream fails the general message type check. The function compiler checks a called procedure for an event only, as the KRPC service is the one with internal procedures |
| 22 | The generated Python code drops its `KRPC_pb2` import, as only a call reaches a procedure that is not internal. The server's message paths stay, for the internal procedures |
| 13 | Go and Rust did need changes, found as their stacks were rebased. Go's package variables cannot form a cycle, so a structure's codec gets its fields from `SetFields` in the package's `init`. Rust's checks of the traits a structure derives recursed without end, and now treat a structure that holds itself as having the trait |
| 23 | Go's call types are built into the Go client's own commits, as that client is unreleased. `Expression.Call` and `CallWithArguments` take a `krpc.Procedure`, an interface with an unexported method that `Call[T]` and `CallTemplate` implement. `CallTemplate` is not generic. The messages move to `internal/schema`, and the `Message` codec goes |
| 24 | Built into the Rust client's own commits. `schema` is a private module, which `__private::schema` re-exports for the testee and the macros of the generated code. `enc_message` and `dec_message` become crate-private. `get_services` needed no change, as the stubs leave out internal procedures |

## Follow-ups

Found in the review of phases 1 to 22. All four are built. Each is one branch, stacked on phase
22 in the order F1 to F4, and passes the gates on its own:

- F1 removes the message types that F3's readers would otherwise handle.
- F2 caches the bytes F1 makes `GetServices` return.
- F4 is what remains of the repeated walks once F3 is in.

Protocol version 3 is unreleased, so F1's wire changes need no version bump. The stack's
changelog fragments are edited where they name `Messages.Stream`, `Services` or the removed type
codes. F2 to F4 change no behavior and add no entries.

### F1. No message types in procedures

Phase 22 allows a protobuf message type in an internal procedure. Three uses remain:

| Procedure | Message type | Replacement |
| --- | --- | --- |
| `AddStream` parameter | `ProcedureCall` | `Call`, as `Expression.Call` takes. The wire is unchanged |
| `AddStream` and `AddFunctionStream` return | `Messages.Stream` | `ulong`, the stream id, as `SetStreamRate` and `RemoveStream` take it. The wire is unchanged |
| `GetServices` return | `Messages.Services` | `bytes`, the encoded `Services` message |

**Rulings.**

- **A stream id is a `ulong` both ways.** A stream is an int handle, as ruled for #1178.
  `Messages.Stream`, the `STREAM` type code and the stream type kind go. The rule that an event
  is returned only as the whole value stays.
- **An event keeps its type.** A public procedure returns `Event`, the `EVENT` code tells the
  generated code to build an event from the id, and service code triggers it through the `Event`
  class. It is still sent as the id.
- **`GetServices` returns `bytes`.** It stays the bootstrap, as under D1. Each client parses the
  bytes with its generated `Services` message, as Java's `listServices` does today. The
  definitions then show `bytes` for an internal procedure, and `messages.rst` says what they hold.
- **No procedure takes or returns a message type.** This replaces phase 22's rule. A
  `ProcedureCall` appears only as the encoding of the `Call` wrapper.

**Work.**

| Area | Change |
| --- | --- |
| Server | `AddStream (Call)`, `AddStream` and `AddFunctionStream` return `ulong`, `GetServices` returns `byte[]`. `Messages.Stream` and `Messages.Services` go, and the message type kind with them: `IsAMessageType`, `HoldsAMessage`, the encoder's message paths, the message and stream cases of `Type.cs`, `TypeSpec` and the HTTP `Codec`, and the function compiler's message checks. `HoldsAStream` checks for an event only, and takes that name. `KRPC.TypeCode` loses `Stream` and `Services`. The `Call` case of the decoder parses its message itself |
| Protocol | `krpc.proto` reserves the `STREAM` and `SERVICES` type codes (202 and 204) |
| Clients | Each client marks its internal add calls as adding a stream itself, as C++ does. C# `Invoke` and Java read the `STREAM` code today. The stream type goes from each client's type model. The Python, Lua and JS bootstraps decode `bytes` and parse the message. C++ and Java parse the result value as `bytes`. Python and Lua lose `MessageType`, and `CallType` stands alone |
| krpctools | The message type branches go, and those serving calls name `CallType`. The generators' `returns` loses `stream` |
| Conformance | The scripted servers answer `GetServices` with the message's bytes. The driver's `raw.py` reads them |
| Go and Rust | Phases 23 and 24 read `GetServices` as bytes and drop the stream type |

**Tests.** Every conformance suite connects through `GetServices`, so each client's bootstrap is
covered. Server: the scanner rejects a message type in any procedure, internal ones included, and in a
structure field. `AddStream` takes a `Call` and returns the id, and `GetServices` returns bytes that
parse as the `Services` message. The goldens change where `KRPC.TypeCode` loses members.

**Pages.** `communication-protocols/messages.rst`: the `GetServices` reply, the type code table, the
stream procedures. `extending/types.rst`: the serializable types lose the message types. The
client design pages where they describe the bootstrap or stream registration. In krpc-docs, the
1.0 synchronization design's `AddStream`, `AddFunctionStream` and `AddReverseStream` return
`ulong`.

### F2. Build the definitions once on the server

`GetServices` builds the `Info` tree for every service and encodes it on each client connect. The
signatures do not change once the scanner has run.

**Work.** `Services` builds the encoded `Services` message on first use and keeps the bytes.
A new `Services` instance, as the tests make, starts without them. `GetServices` returns the kept
bytes. `KRPC.Services` builds its structures per call, as its value is a list the caller can hold.

**Tests.** Core: two `GetServices` calls return the same bytes, built once, and a new `Services`
instance builds its own.

**Pages.** None.

### F3. Read the tree directly

The readers of the tree convert it back into flat procedures, and their builders regroup them by
class and member kind. Each reader walks the tree's groups directly: service procedures and
properties, then each class's methods, static methods and properties. The C++ and Java checks
already do.

**Work.**

| Reader | Today | Change |
| --- | --- | --- |
| Python, Lua and JS clients | `members` makes a flat `Procedure` per member, with the instance parameter copied in and the call name as its name. The service builders and the function compilers sort them by class and kind | The builders take each method, static method and property from its group. The instance parameter comes from the class, and the call name from the method or accessor. `members` goes |
| krpctools | `definitions.py` turns the JSON into a keyed model of procedures with `kind`, `class` and `member`. `generator.py`, `dispatch.py`, the language generators, docgen's `nodes.py` and KSA's `protogen.py` and `docgen.py` regroup it | The model keeps the tree's groups, and the generators and docgen read them. `_classify` and the regrouping go |
| HTTP | `Routes.cs` builds a flat `Procedure` message per method and accessor from the `Services` message, and `OpenApi.cs` reads it | The routes come from the server's `Info` tree, and a route holds the method or accessor it serves. No protobuf message is built |
| Conformance testees | Python and Lua resolve a procedure by parsing its name with `attributes` | The testees look the member up in the tree. `krpc/attributes.py` and `krpc/attributes.lua` are deleted |

**Tests.** The clientgen and docgen goldens do not change, which shows the new reading agrees with the
old. The conformance suites and the HTTP tests do not change.

**Pages.** The Python, Lua and JS client design pages where they describe `members`.
`krpctools.rst` and `extending/` if they describe the definitions model.

### F4. One walk at connect

After F3, check what the Python and Lua clients still walk more than once at connect: the
deprecation pass, the class hierarchy, type registration and the builders.

**Work.** Each client walks the tree once at connect, or keeps the result of one walk for the
passes that follow. Nothing is copied per member.

**Tests.** A native test in each client counts the walks of each service's groups during connect,
and expects one. The conformance suites do not change.

**Pages.** The Python and Lua client design pages where they describe the connect.

### Follow-ups as built

| Follow-up | Divergence |
| --- | --- |
| F1 | `doc/order.txt` drops the two removed `KRPC.TypeCode` values, which `//doc:check-documented` expects |
| F1 | Definitions whose bytes do not parse as a `Services` message raise the connection error in Python, Lua and JS, as a malformed tree does. A new conformance test, `test_unparseable_definitions`, covers it. The JS client's changelog fragment gains an entry, as it raised a protobuf error before |
| F1 | C# marks `AddStream`, `AddFunctionStream` and `AddEvent` as adding a stream in its internal procedure table |
| F2 | The core test checks that two `GetServices` calls return the same array, and a new `Services` instance builds another. A check that the bytes match a second build was dropped, as a second scan orders the services differently |
| F3 | The Python and Lua testees keep a name parser of their own. A test can name a member the server has no procedure for, such as an extension member of a base class reached through a derived class, so the tree cannot resolve every name. The `attributes` modules go from both clients |
| F3 | HTTP is left as it is. Its `Codec` and OpenAPI document are built from the protobuf `Services` message, and the routes keep the flat `Procedure` per method and accessor |
| F3 | krpctools keeps the tree's groups, and `calls()` gives the procedures by call name for the readers that work per call: the dispatch generator, the C# procedure specs and the gRPC protos. The C# stubs number their type specifications in call-name order, so the context is still built in that order. The goldens and every generated stub, dispatch file, API page and proto are unchanged |
| F4 | Each client lists a service's members in one walk, as its class, kind and definition. The deprecation pass, the class hierarchy and the builders read the list. The native test wraps the definitions to count each read of a group |

## Open questions

None.
