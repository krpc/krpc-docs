# gRPC in the KSP Server

**Status:** negative result (2026-11-15). Not pursued. An alternative to the external bridge in
[grpc-support.md](grpc-support.md) (issue [#1187](https://github.com/krpc/krpc/issues/1187)).

Related: [ksa/grpc.md](../ksa/grpc.md) (the KSA gRPC server, which this reuses),
[local-transports.md](local-transports.md), [single-connection.md](single-connection.md).

kRPC hosts a gRPC server inside KSP, on the game's Mono runtime. Mono has no HTTP/2 server, so
`core` gets a minimal one of its own on `TcpListener`. It serves h2c, plaintext HTTP/2 with prior
knowledge, which is the mode every gRPC library uses for an insecure channel. The default port is
50002, as on KSA. The kRPC mapping is the one KSA already ships.

## Decision

kRPC does not support gRPC on KSP, by this design or by the bridge:

 * The native clients cover the languages KSP users script in.
 * gRPC gives a flat, id-based API with no remote objects, batching or expression builders. The
   native clients serve flight scripts better.
 * The HTTP/2 layer is a lot of code to write, harden and maintain for an old game.
 * KSA has gRPC, on Kestrel ([ksa/grpc.md](../ksa/grpc.md)), and it works well. Kestrel stays there.

The design below is kept as a record.

## Example

The client side is the same as on KSA:

```python
import grpc
import SpaceCenter_pb2 as pb
import SpaceCenter_pb2_grpc

channel = grpc.insecure_channel("127.0.0.1:50002")
sc = SpaceCenter_pb2_grpc.SpaceCenterStub(channel)
vessel = sc.get_ActiveVessel(pb.get_ActiveVesselRequest()).value
name = sc.Vessel_get_Name(pb.Vessel_get_NameRequest(this=vessel)).value
```

## Why Not the Bridge

| | Bridge | In-process |
| --- | --- | --- |
| User installs | Mod plus a separate process | Mod only |
| Call path | gRPC, then the kRPC protocol | gRPC straight into the server core |
| Sessions | Modeled by a `Session` call | One kRPC client per HTTP/2 connection, as on KSA |
| Mapping code | A second implementation | Shared with KSA |
| Cost | An ordinary .NET 8 app | An HTTP/2 implementation to write and keep correct |

The cost is the HTTP/2 layer, so the design keeps it to the subset gRPC uses and tests it against
external suites.

## What We Build

| Part | Where | Size |
| --- | --- | --- |
| HTTP/2 server: frames, HPACK, connection, flow control | `core/src/Server/Grpc/Http2/` | Most of the work |
| gRPC layer: request checks, message framing, status and trailers | `core/src/Server/Grpc/` | Small |
| kRPC mapping: `ProtoCodec`, the method table, the client and its queues | `core/src/Server/Grpc/`, moved from `experimental/ksa/grpc/src/` | Ported, minus Kestrel |
| `.proto` generator | `protogen.py` moved into `krpctools` | Ported |
| `Protocol.Grpc`, server settings and the server window | `core`, `server/` | Small |

### HTTP/2 Subset

| Feature | Decision |
| --- | --- |
| Connection setup | h2c with prior knowledge: the client preface, then `SETTINGS`. No TLS, no ALPN, no `Upgrade: h2c` |
| Frames | `DATA`, `HEADERS`, `CONTINUATION`, `SETTINGS`, `PING`, `RST_STREAM`, `WINDOW_UPDATE`, `GOAWAY`. `PRIORITY` is parsed and ignored. A client `PUSH_PROMISE` is a connection error. Unknown types are ignored, as RFC 9113 requires |
| HPACK decoder | Full: static table, dynamic table, Huffman, table size updates |
| HPACK encoder | Literals without indexing and without Huffman. Valid, and response headers are a handful of short fields |
| Flow control | Receive: a `WINDOW_UPDATE` once half the window is consumed. Send: `DATA` waits for the peer's connection and stream windows |
| Our settings | `MAX_CONCURRENT_STREAMS` 100, `INITIAL_WINDOW_SIZE` 1 MiB, `MAX_HEADER_LIST_SIZE` 16 KiB, the rest at defaults |
| Errors | A connection error sends `GOAWAY` and closes. A stream error sends `RST_STREAM` |
| Server stop | `GOAWAY` with the last stream id, then close |
| Server push, priorities, TLS | Not built |

### gRPC Subset

 * **Request.** `POST`, `:path` `/<package>.<Service>/<Method>`, `content-type` `application/grpc`
   or `application/grpc+proto`. Another content type gets HTTP 415. Another method gets 405.
 * **Messages.** A 1-byte compressed flag, a 4-byte big-endian length, then the bytes. A unary
   request carries exactly one message.
 * **Compression.** Identity only, advertised in `grpc-accept-encoding`. A compressed message is
   `UNIMPLEMENTED`.
 * **Response.** `HEADERS` with `:status 200`, the message in `DATA`, then trailers with
   `grpc-status` and a percent-encoded `grpc-message`. An error is a trailers-only response.
 * **Unknown method or service.** `UNIMPLEMENTED`.
 * **Errors from procedures.** As on KSA: the status codes and `krpc-error-*` trailers in
   [ksa/grpc.md](../ksa/grpc.md#mapping).
 * **Cancellation.** A client `RST_STREAM` drops the call's response. The call still runs in game,
   as on KSA.
 * **`grpc-timeout`.** Parsed and ignored until `core` has deadlines.

### Threading

The whole HTTP/2 connection runs on the game thread, as the TCP server's clients do:

 * The accept loop stays on the listener thread, as in `TCPServer`.
 * Each update reads the bytes a socket has available, parses whole frames, and buffers a partial
   one.
 * Calls go into the server core's queue for that client directly. No locks or completion sources
   are needed, unlike the Kestrel version.
 * Responses are encoded and written in the same update. `DATA` blocked on a window is buffered
   until a `WINDOW_UPDATE` arrives.
 * `PING` answers wait for the next update, a few milliseconds. gRPC keepalive timeouts are
   seconds.

This also makes the connection testable as a state machine over an in-memory stream, with no sockets.

### Sessions

As on KSA: one kRPC client per HTTP/2 connection, named by `krpc-client-name` metadata on its first
call. When the connection closes, the core's disconnect cleanup runs.

## Testing

Each layer has its own suite. The external suites check our reading of the RFCs, which our own
tests cannot.

| Layer | Suite | Runs in |
| --- | --- | --- |
| HPACK | NUnit, with the examples in RFC 7541 Appendix C (C.2 to C.6, with and without Huffman) as test vectors | `//core:test` |
| Frames and connection | NUnit: scripted frame sequences over an in-memory stream. Preface, settings ack, flow control, `CONTINUATION`, `RST_STREAM`, `GOAWAY`, malformed frames | `//core:test` |
| HTTP/2 conformance | [h2spec](https://github.com/summerwind/h2spec) against `TestServer`, in h2c mode. Its `generic`, `http2` and `hpack` sections, about 150 cases from RFC 9113 and RFC 7541 | `//:test` |
| gRPC transport | The [gRPC interop test cases](https://github.com/grpc/grpc/blob/master/doc/interop-test-descriptions.md) that apply, run with `grpcio` against `grpc.testing.TestService`, served by `TestServer` | `//:test` |
| Second gRPC stack | `grpcurl`, built on grpc-go, calling and listing through the `.proto` files | `//:test` |
| kRPC mapping | `experimental/ksa/test/test_grpc.py` ported to `TestServer`'s `TestService`: calls, classes, enums, defaults, errors, sessions | `//:test` |
| Mono and the game | One in-game test file calling SpaceCenter over gRPC | `//tools/game:test-ksp` |

 * **h2spec** is a Go binary on GitHub releases, downloaded with `http_file` in `MODULE.bazel`.
   A case we decide not to pass goes in an expected failures list with its reason, as for
   conformance.
 * **Interop cases**, from the upstream descriptions: `empty_unary`, `large_unary`,
   `server_streaming`, `custom_metadata`, `status_code_and_message`, `special_status_message`,
   `unimplemented_method`, `unimplemented_service`, `cancel_after_first_response`,
   `timeout_on_sleeping_server`. The client-streaming and bidirectional cases are left out, as kRPC
   has no such calls. `TestService` is test-only code in `TestServer`, written on the gRPC layer.
 * **Python packages.** `grpcio` and `grpcio-tools` join `requirements_lock.txt`.
 * **Two stacks.** `grpcio` is C-core, the stack under Python, C++, Ruby and PHP. `grpcurl` is
   grpc-go. A Java (grpc-netty) client is a later addition if the two disagree with Java users.
 * `TestServer` runs on .NET 10, so only the in-game test runs the server on Mono.

## Phases

1. **Transport.** The HTTP/2 and gRPC layers in `core`, with the NUnit tests, h2spec, the interop
   cases and `grpcurl`. `TestServer` serves the interop service only. No user-facing change.
2. **kRPC over gRPC.** The mapping moved into `core` and `krpctools`, `Protocol.Grpc`, the server
   settings and window, the mapping and in-game tests, the generated `.proto` files in the release
   and the docs. Unary calls only, as on KSA.
3. **Streams.** Server-streaming methods, as designed in [ksa/grpc.md](../ksa/grpc.md#streams).
   KSP is on the 0.8 core, so nothing waits.

## Not Built

 * TLS, server reflection, gRPC-web, compression.
 * Client-streaming and bidirectional calls.
 * Cancellation and deadlines inside the game, which wait for `core` support.

## Open Questions

 * **KSA.** Once KSA builds on the 0.8 core, it could use this server in place of Kestrel, dropping
   the 55 MB `grpc/` folder and the per-platform packs. Worth doing if phase 1 holds up.
 * **Off by default.** Whether a gRPC server is in the default settings, or added by the user.
