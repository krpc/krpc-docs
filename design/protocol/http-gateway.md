# HTTP gateway

**Status:** proposal (2026-11-19), open questions ruled the same day. Not scheduled.

Related: [grpc-support.md](grpc-support.md) and [grpc-in-process.md](grpc-in-process.md) (the
typed interop layer KSP does not get), [request-ids.md](request-ids.md),
[client-disconnect-cleanup.md](client-disconnect-cleanup.md), [object-lifetime.md](../object-lifetime.md),
[javascript-client.md](../javascript-client.md) (static files and `wss://` on the WebSockets port).

## Why

The four transports (TCP, WebSockets, local socket, serial) all need a kRPC client, or a
hand-written one speaking the protobuf protocol. An HTTP/JSON server reaches the rest:

* `curl` and shell scripts.
* Node-RED, Home Assistant, LabVIEW, Excel, Grafana JSON data sources: tools that make HTTP calls
  but cannot load a client library.
* Languages with no kRPC client, with no code generation, as every language has HTTP and JSON.

Telemachus, an HTTP/JSON telemetry mod for KSP, shows the demand: mission control screens and
simpits.

## Example

```console
$ curl -s http://127.0.0.1:50003/space-center/active-vessel
{"value": 12}
$ curl -s http://127.0.0.1:50003/space-center/vessel/12/name
{"value": "Kerbal X"}
$ curl -s http://127.0.0.1:50003/space-center/vessel/12/control
{"value": 15}
$ curl -s -X PUT http://127.0.0.1:50003/space-center/control/15/throttle \
    -H 'Content-Type: application/json' -d '{"value": 0.5}'
{}
$ curl -s -X POST http://127.0.0.1:50003/space-center/control/15/activate-next-stage
{"value": [16, 17]}
```

## Design

**One permanent session.** When the HTTP server starts, it registers one core client named after
the server. Every HTTP request is a call on that client. When the server stops, the client
disconnects and its [disconnect cleanup](client-disconnect-cleanup.md) runs. HTTP requests carry no
state; all state lives in the session on the server.

This works with the core as it is:

| Need | What provides it |
| --- | --- |
| Object ids valid across requests | The object store is shared by the whole game session, not kept per client ([object-lifetime.md](../object-lifetime.md)) |
| Concurrent HTTP callers on one session | Request ids (0.8, [request-ids.md](request-ids.md)): each HTTP request takes one, and its response is routed back to its connection |
| Parsing HTTP/1.1 | `core/src/Server/WebSockets/HttpRequest.cs` and `HttpResponse.cs` already parse the upgrade request |
| The procedures, their parameters and types | `KRPC.GetServices`, built at run time, so the HTTP layer needs no generated code |

The gateway is in `core`, so KSP and KSA both get it.

**Server.** A new protocol, *HTTP*, in the server window. Its default port is 50003, after
TCP/IP (50000), WebSockets (50001) and KSA's gRPC (50002). A new configuration has no HTTP server,
as the gateway is niche: the user adds one in the server window.

**Paths.** Each procedure gets a REST-style path, built from the names in its definition by the
[name case conversion](name-case-conversion.md) specification. Every segment is kebab case: snake case with `-` in place of `_`, so words are
joined by `-` and parts by `--`. It has the same words as the Python client's names:

| Procedure | Wire name | Request |
| --- | --- | --- |
| Service procedure | `LaunchVessel` | `POST /space-center/launch-vessel` |
| Service property, get | `get_ActiveVessel` | `GET /space-center/active-vessel` |
| Service property, set | `set_ActiveVessel` | `PUT /space-center/active-vessel` |
| Class method | `Vessel_Recover` | `POST /space-center/vessel/<id>/recover` |
| Class property, get | `Vessel_get_Name` | `GET /space-center/vessel/<id>/name` |
| Class property, set | `Vessel_set_Name` | `PUT /space-center/vessel/<id>/name` |
| Static method | `Vessel_static_X` | `POST /space-center/vessel/x` |

* **The method follows the procedure kind.** `GET` calls a getter only, so a browser, a link
  preview or Grafana never changes the game. `PUT` calls a setter and `POST` a procedure or method.
  A mismatch is 405.
* **The object id is a path segment,** so a class member's path has one more segment than a static
  method's. Paths cannot collide beyond the names snake case already merges, which the Python
  client shares, as kebab case only swaps the separator.
* **Extension members** belong to the service that declares them, so their path starts with that
  service.
* **Bodies.** A setter's body is `{"value": ...}`. A procedure's is a JSON object of its
  parameters by snake case name, omitted when it has none. A parameter with a default value can be
  left out.
* `GET /` returns the service definitions as JSON, with each procedure's path.

**Responses.**

| Outcome | Status | Body |
| --- | --- | --- |
| A value | 200 | `{"value": ...}` |
| No return value | 200 | `{}` |
| kRPC exception | 400 for an argument error, otherwise 500 | `{"error": {"service": ..., "name": ..., "description": ..., "stackTrace": ...}}` |
| Unknown procedure | 404 | as above |
| Malformed JSON, wrong types | 400 | as above |

**JSON types**, decoded and encoded from the type in the procedure's definition:

| kRPC type | JSON |
| --- | --- |
| integers, `float`, `double` | number |
| `bool` | `true`/`false` |
| `string` | string |
| `bytes` | base64 string |
| enumeration | the value's name in snake case, as a string |
| class | the object id, as a number; `null` for no object |
| tuple, list, set | array |
| dictionary with string keys | object |
| dictionary with other keys | array of `[key, value]` pairs |
| structure | object of its fields, by snake case name |
| nullable | `null` or the value |

A number is checked against the parameter's range. An integer that does not fit in a double
(`uint64` above 2^53) is accepted as a string as well. Phase 1 decides this with the type table.

## What the shared session changes

| Effect | Ruling |
| --- | --- |
| Client-owned state (Drawing lines, UI elements, an engaged auto-pilot, held control inputs) persists across callers until the server stops | Intended. A caller cleans up by calling the API, e.g. `AutoPilot.Disengage`, `Drawing.Clear` |
| `KRPC.GetClientID`, `GetClientName` and `KRPC.Clients` show one client for every caller | Intended: the HTTP server is one client |
| The connection prompt cannot approve each caller | The session is approved when the server starts. The server listens on `127.0.0.1` by default, as the other servers do |
| The scheduler shares one client's time between every HTTP caller | Acceptable for the target users. Batching through the HTTP API is a later phase if it matters |

## Security

Any web page the user visits can send requests to `127.0.0.1`. The server:

* Rejects a request whose `Host` is not the listening address or `localhost`, which stops DNS
  rebinding.
* Requires `Content-Type: application/json` on a body, so a cross-site `POST` needs a CORS
  preflight.
* Sends no CORS headers by default, so preflights fail. A setting lists allowed origins for a
  browser dashboard.

The WebSockets server has the same exposure and checks neither `Origin` nor `Host`. It needs the
same fix whatever happens here.

## Documentation

* `doc/src/communication-protocols/http.rst`: the protocol, the type table, the example.
* docgen renders an HTTP reference per service: each procedure as its path, parameters and JSON
  types. A new docgen domain, alongside the client languages.

## Phases

| Phase | Content |
| --- | --- |
| 1 | HTTP server type in the server window and settings, the permanent session, the paths, the JSON codec and `GET /`. Tested on the TestServer with Python `urllib`. The protocol page |
| 2 | The docgen HTTP reference |
| 3 | `GET /openapi.json`, an OpenAPI 3 document built from `GetServices`. Gives Swagger UI and Postman, and generated clients through `openapi-generator` for teams that want them |
| 4 | Streams and events over Server-Sent Events: `GET /stream?...` holds the response open and sends each update |

Out of scope: server-side functions and batching, until a user needs them through HTTP.

## Decisions

| Question | Ruling |
| --- | --- |
| `GET` for reads | Yes, for property getters only. A getter has no parameter besides the object, so `GET` needs no query string |
| Port | Its own default port, 50003. No HTTP server in a new configuration |
| Paths | REST-style, kebab case: the name case conversion specification's snake case with `-` for `_`, in place of wire names |
| JSON names | Snake case. A kebab case key cannot be written as `obj.key` in JavaScript or `.key` in jq |
