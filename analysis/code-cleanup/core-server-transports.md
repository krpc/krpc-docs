# Cleanup: transports and the server base classes

Unit 2 of the [code cleanup sweep](../../design/code-cleanup.md). It also takes in two items: B5
of [core-server-http-defects.md](../../issues/core-server-http-defects.md) (the handshake size
limit, ruled for this unit) and D7 of [unit 1](core-server-http.md) (one `HalfClose` fallback).

**Status:** built and reviewed on branch `cleanup-core-server-transports`, 17 commits on
`cleanup-core-server-http` (unmerged), not pushed. Ruled 2026-11-30. After the cleanup, gates
passed on 7163951842 and 710 in-game tests on 12 games. With the eleven bug fixes, 24 commits:
gates pass on 76795970bc, and the same 710 in-game tests pass (every client's non-slow doc
examples, over TCP/IP and WebSockets, 2026-11-30).

## Scope

| In | Out |
| --- | --- |
| `core/src/Server/{Delimited,LocalSocket,Message,ProtocolBuffers,SerialIO,TCP,Transport}` (4.6k lines), the top-level `core/src/Server/*.cs` (2.0k, without `AllowedOrigins.cs`) | `HTTP/`, `WebSockets/`, `HttpProtocol/`: unit 1. `core/src/IO/Ports`: imported Mono source |

**Overlapping work.**

 * `inheritance` (and the two branches above it) changes `Encoder.cs` (+46), `MessageExtensions.cs`
   and `ProtocolVersion.cs`. It rebases onto the cleanup (rule 8).
 * `macos` (shelved) rewrites `SocketServer.Start`, `ListenerThread` and `Arrivals`.
 * `nullable-keys-and-set-elements` (parked, 1322 commits behind) changes `Encoder.cs`.
 * Planned designs: tick control (`synchronization/scheduling/`) rewrites the update loop above
   this unit; serial streams (`protocol/serial-streams.md`) adds send pacing to SerialIO. Neither
   is affected by the findings below. `server/transports-outside-core.md` is done (#1428-#1433),
   and its status line still says "proposal".

**Invariants.** `//core:test`, the conformance suite of every client over TCP/IP and the local
socket (`//client/{cnano,cpp,csharp,java,js,lua,python}:conformance`, `//client/conformance:test`),
`//client/http:client`, and the 14 service definition files byte-identical. All pass on the
baseline (6206cab3e4).

## Rulings

Ruled 2026-11-30, every recommendation taken:

 * **API.** The undocumented server classes become internal, with `PortProtocol.CreateTCPServer`
   and the `Listen*` setters; `Core.OnClientConnected` and the implicit conversion are deleted.
 * **HalfClose.** `HalfClose` joins `IByteStream`, and `IHalfClosableStream` and its casts go.
 * **Sharing.** Encoder buffers per depth with `HTTP.Codec`, one `ReceiveBuffer`, a byte server
   base. `ByteBuffer` in `SocketStream` (C8) is left for a measured change of its own.
 * **Structure.** All four: held errors in `Poll`, `OutputStream`, the `TypeSpec.Kind` switch, the
   start event.

**Bugs.** Ruled 2026-11-30, after the reviews: eleven of the thirteen recorded bugs are fixed in
this branch, each in its own commit with a test, after the cleanup commits. The 16 MiB response
cliff (with C8) and the session message limit (a design) stay in the issue.

## Findings

Ids are those of the six reviewers: A (Message, Delimited, Transport), B (ProtocolBuffers),
C (SerialIO), D (sockets, TCP, LocalSocket), E (top-level files), F (cross-file). Duplicates
merged.

### Mechanical

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| A4 | `Message.Connection.ReadAhead`, `ReadAheadOnReader` | Dead code | `MalformedRequestException` catches: `ReadAvailable` with a limit at or under the buffer size cannot throw it, and `ParseAhead` catches `Decode`'s | Fix |
| A7 | `Message.Connection.Refuse`, `End` | Duplication | The stalled-buffer drop written twice; a timeout comes only from the stall check | Fix: once, where the stall is found |
| A8 | `Message.Connection` | Duplication | `state != State.Session \|\| client != session` four times; that is `client != Session` | Fix |
| A9, F13 | `Delimited.Connection.Read` | Indirection | `InvalidOperationException` thrown to be rewrapped; `Min (length, 5)` is always 5; fully qualified names | Fix: throw `MalformedRequestException` |
| A10, F13 | `Message.Connection.Read` | Dead code | `offset` always 0 | Fix |
| A11, E6 | `MalformedRequestException`, `NoRequestException`, `ClientDisconnectedException (string, Exception)` | Dead code | Unused exception constructors | Fix, under unit 1's D6 rule. `ClientDisconnectedException (string)` stays: WebSockets uses it |
| A12 | `Message.Connection`, `Message.Server` | Inconsistency | Five `SCREAMING_CASE` constants beside PascalCase ones in one file; `Reset (); Start ()` for `Restart ()`; `InboxDepth` wider than its users; unused `using` | Fix |
| F11 | `Message.Connection.TakeRequest`, `NoRequestException` | Inconsistency | Two `IMessageStream.Read` implementations throw different exceptions for "no request"; the exception's other job is an incomplete WebSockets frame header | Fix: `InvalidOperationException`, as `CallQueue`; the exception moves to `WebSockets` under a name for its job |
| F12 | `Message.Connection` | Duplication | Paired failure blocks: log then close, in `ReceiveHandshake`/`ReadAhead` and `TryWrite`/`TrySend`; the "Failed to parse a message" prefix four times | Fix, log texts kept |
| F10, C3 | `SerialIO.Connection` | Wrong altitude | `StallTimeout` override where `Message.Server.StallTimeout` exists; `TimesHandshake` and `EndsByClosing` always equal | Fix: set in `SerialIO.Server`; one flag |
| B1 | `StreamUpdateMessage.Set`, `MessageExtensions` | Duplication | The `ProcedureResult` conversion twice | Fix: one `Fill` |
| B4 | `MessageExtensions` | Duplication | `new ProcedureCall (...)` from a schema call three times | Rejected: each site sets other fields, so a helper saves nothing |
| B5 | `MessageExtensions.ToMessage` | Indirection | A public overload forwarding `false` | Fix: optional parameter |
| B6 | `MessageExtensions.ToProtobufMessage (IMessage)` | Indirection | A one-branch dispatcher with one caller | Fix |
| B7 | `Encoder` | Duplication | The null-at-position check before each `EncodeItem` | Rejected: passing each position's text parts costs more than the two lines it saves |
| B8 | `Encoder.EncodeObject` | Defensive noise | Null check on every nested call; only the top level needs it | Fix |
| B9 | `Encoder`, `StreamUpdateMessage` | Inconsistency | Tags written as shifts and a literal size; elsewhere `WireFormat` | Fix |
| B10 | `Encoder` decoders | Inconsistency | `GetConstructor (...).Invoke` beside `Activator.CreateInstance` | Fix |
| B13 | `MessageExtensions` | Comment smell | A five-line summary over a 12-line helper | Fix |
| C1, F9 | `IPort.BytesToRead` | Dead code | No reader | Fix |
| C4, F14 | `SerialIO.ByteStream`, `ByteServer.Update` | Defensive noise | Catches of `TimeoutException` and `ObjectDisposedException`, which `BufferedPort` cannot throw | Fix |
| C5, D4, F15 | `ByteClient`, `SocketClient` | Inconsistency | Hand Guid equality and operators where every Guid is new: reference equality, as `Message.Client` | Fix |
| C6 | `ByteServer.DisconnectClient` | Dead code | `noEvent` never passed; `flowControl` default never used | Fix |
| C9, D11, E8 | XML docs | Comment smell | Wrong ("Number of parity bits", "server started" on Stopped, "Abstract base class"), typos, question summaries, restated base docs | Fix |
| D1, D2, D3 | `SocketStream` | Duplication | The write guard twice; one exception set written five ways; a constructor whose first argument is always made from the second | Fix |
| D6, F18 | `TCPServer.Listen`, `LocalSocketServer.Listen` | Duplication | The socket error text and log line built in each | Fix: once in `SocketServer.Start`, log text kept |
| D10 | `TCPServer.Info` | Indirection | Four one-use lowerCamel constants | Fix |
| D12, D13 | `UnixSocket` | Defensive noise | Four null checks of fresh sockets; public members of an internal class with no outside user | Fix |
| D14, D15, F16 | `UnixEndPoint` | Dead code, inconsistency | `Path` read only by tests; `PathLength` names a field size and, in `LocalSocketServer`, a byte count; the family size a bare `2` | Fix |
| D16 | `UnixSocket`, `UnixEndPoint`, `LocalSocketServer` | Comment smell | Anthropomorphism, "nothing"/"rather than", a second paragraph restating the docs page | Fix, against `localsocket.rst` |
| D17 | `LocalSocket.Protocol`, `SerialIO.Protocol` | Inconsistency | `Create (values)` where the base says `settings` | Fix |
| E3 | `Setting.Port` | Duplication | `Setting.Integer` with fixed bounds | Fix, error text kept |
| E4, E12, E13 | `ProtocolDescriptor`, `ProtocolVersion`, `CallQueue` | Duplication | Value-or-default three times; one message built twice; `System.Exception` | Fix; `System.Exception` stays, as `KRPC.Service.Messages.Exception` makes `Exception` ambiguous there |
| E7 | `DisconnectReason` | Comment smell | Cast by ordinal to the wire enum, with no comment | Fix: explicit values |

### Rulings needed

| Id | Where | Category | Finding | Risk |
| --- | --- | --- | --- | --- |
| A1, C2, F1 | `HalfClose` in Delimited, SerialIO, WebSockets, HTTP | Duplication | D7: three casts to `IHalfClosableStream`, an unreachable SerialIO override, and an HTTP fallback no stream reaches | structural |
| A2, F2 | `Message.Connection.ReceiveHandshake` | Missing bound | B5: a 64 KiB limit on the handshake, refused as malformed, the buffer dropped | ruled 2026-11-30 |
| A3 | `Message.Connection.Poll` | Duplication | 72 lines; `heldError` and `heldFailure` handled as copies of the two catches | structural |
| A5 | `Message.Connection.OutputStream` | Indirection | A 55-line `Stream` that only takes a lock | structural |
| A6, F5 | `Message.Connection`, `HTTP.Connection` | Duplication | Two growable receive buffers | structural |
| B2 | `Encoder` | Inconsistency | A swapped static buffer and five `using` streams, where `HTTP.Codec` keeps one buffer per depth | structural |
| B3 | `MessageExtensions.ToProtobufMessage (TypeSpec)` | Bypassed mechanism | Works out the type again by reflection; `TypeSpec.Kind` holds it | structural |
| C7, F3 | `SocketServer`, `ByteServer` | Duplication | Events, stats and `DisconnectClient` copied | structural |
| C8, F4 | `SocketStream`, `SerialIO.ByteBuffer` | Inconsistency | Two byte FIFOs and two pairs of limits | structural, deferred |
| D5 | `SocketServer.Start` | Defensive noise | A 500 ms wait on an event the thread sets first thing; the event leaks | structural |
| C11, D7, D8, E5, F8 | Server classes | Build smell | Public, undocumented, used by core and its friends | api |
| E1 | `Core.OnClientConnected`, `ClientConnectedEventArgs` | Dead code | No subscriber | api |
| E2 | `ClientRequestingConnectionEventArgs` | Indirection | A public implicit conversion with one user | api |

## Deferred

| Id | To |
| --- | --- |
| B11, B12, C10, D18-D21, E10, E11, A14 | Test smell (phase 4): duplicate and library tests, copied `WaitFor` helpers, wall-clock sleeps on constant timeouts, dead `TestStream` members |
| C8, F4 | `ByteBuffer` in `SocketStream`: ruled out of the sweep, as a measured change to the socket hot path |
| E14 | `IClient<T> : IEquatable` makes every transport write `Equals`: documented transport API, for a major `KRPC.Core` version |
| `core/BUILD.bazel` | Its `internals_visible_to` list copies `InternalsVisibleTo.cs`: the tooling unit |
| `TypeUtils.SerializeType` | Same chain as B3, for the Service unit |

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on the branch diff.

| Finding | Outcome |
| --- | --- |
| The 64 KiB limit counted buffered bytes, and a WebSockets request sent in fragments collected outside the buffer | Fixed: the fragment check takes the handshake limit, with a test; status 1009, documented |
| `ReadAvailable`'s capacity check could throw in read-ahead, which the old loop never reached | Fixed: checked only for an unlimited read |
| A duplicate test assertion, two unused usings, a leftover `volatile`, the base's event docs, callers restating the buffer capacity | Fixed |
| A serial session ended mid-message leaves the tail for the 64 KiB handshake check | Recorded as a defect: clearing the buffer at a session end drops a queued connection request |
| A disconnect before the handshake through `EndWith`; the stall drop on every transport | Rejected: a drain in place of a close on sockets; WebSockets' drain parses frames from the buffer |
| `EncodeBuffers` owning the push and pop | Rejected: needs a state tuple or a closure on the hot path |
| `Disconnect`'s `raise` flag split in two | Rejected: reorders log lines |
| Equality overrides that restate `object` | Rejected: match `Message.Client` and `HTTP.Session` |
| `static readonly` tags; resets on a new result; doubling peak memory | Negligible, left |
| A changelog entry for the internal server classes | Rejected: undocumented members (ruled 2026-11-30) |
| A listener ended by one failed accept; a local socket left open on a failed bind | Pre-existing, recorded |

## Result

68 files, +1045 -1135 lines: source +867 -1106, tests +166 -27. One test commit came first: no
test reached the reader thread's read-ahead or every wire type code. The one user-facing change,
the 64 KiB connection request limit, has changelog entries for both mods.

## Bug fixes

Eleven bugs fixed after the cleanup, each with a test that fails before it: `TCPServer.Info` (two),
a listener ended by one failed accept, start and stop failures of a socket server (three), the
serial session leftover (folded into the 64 KiB commit, which added it), the game-thread failure
path, the unlocked unsent length (no test: a race), the serial start and invalid settings (with
stop bits None), and the nullable item decode error. `/code-review` at high on them found a
restart race after a timed-out stop and an accept failure outside the caught types, both fixed,
and two new defects, recorded. The fixes add changelog entries for both mods.

## Bugs

Recorded in [core-server-transports-defects.md](../../issues/core-server-transports-defects.md),
not fixed here.

## Rejected

| Finding | Why |
| --- | --- |
| A13: two timers for one stop deadline | A stop that blocks the game keeps a bound of its own |
| F6: a base for `Message.Server` and `HTTP.Server`; `Server.Server` forwarding | Rejected in unit 1 (one session per server, not per connection); `Server.Server` implements `IServer` |
| F7: log `ProtocolDescriptor.Values` in `Core.SettingsText` | Changes logged text; `Core.cs` is unit 6 |
| D9, F17: `GetSubnetMask` over `Interfaces` | Changes the exception `TCPServer.Info` sees: part of a recorded bug |
| Merging `SocketStream` and `BufferedPort` | Close order, timed reads and port lifetime differ; only the buffer is shared (C8) |
| `IPort` with one implementation | The test seam of `BufferedPortTest` |
| `ByteStream` over `BufferedPort` | Carries stats and exception mapping; the port outlives each session |
| `ByteServer` constructor validation beside the settings' | TestServer's command line reaches the constructor directly |
| `UnixEndPoint`, `UnixSocket` | net472 on Mono has no unix endpoint; Mono on Windows binds through winsock (commented) |
| Three path length checks | Each is a boundary: settings, `Listen` for TestServer, the fixed copy in `Serialize` |
| Splitting `Message.Connection` by state or read-ahead | One user each (rule 5); A6 is the split with two |
| Merging `Message.Stream` into `Message.Client` | `IClient.Close` and `IMessageStream.Close` mean different things |
| Generic and non-generic event args | Server windows get clients with no stream; documented API uses the generic ones |
| Empty event args subclasses | Per-event types used by `server/` and KSA; a merge is a rename for taste |
| The `updating` copy in `Message.Server.Update` | Disconnect handlers change `connections` during the loop |
| `DecodeSet` invoking `Add` by reflection | `HashSet<T>` has no non-generic add |
| `ToMessage (Request)` beside `ToMessageOffGameThread` | Differ in decode failure handling, as documented |
| `StreamUpdateMessage`, `MessageEnvelope` | Allocation-free `IMessage` writers, one user each |
| Collections decoded from item declared types | `TypeSpec.DeclaredType` documents it, for nullable items |
| The `read > bufferSize` guard in `Decode` | A cheap check of a subclass contract |
| Factory-only `Delimited.Server`, `SerialIO.Server` | TestServer uses them by name |
