# HTTP gateway

**Status:** in progress, for 0.8. Phases 1 to 3 and 3b built (2026-11-20), reviewed and complete,
awaiting a final review before the PR. The docs were revised and the history arranged into
reviewable commits on 2026-11-20. Benchmarked against TestServer and in game, see
[Performance](#performance). Phases 1 to 3b are the 0.8 scope. Phases 4 and 5 are not scheduled. KSA gets the server once
it builds against the 0.8 core.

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

**One permanent session.** When the HTTP server starts, it registers one core client, named `HTTP`.
Two HTTP servers show as two clients of that name. Every HTTP request is a call on that client. When
the server stops, the client disconnects and its [disconnect cleanup](client-disconnect-cleanup.md)
runs. HTTP requests carry no state; all state lives in the session on the server.

This works with the core as it is:

| Need | What provides it |
| --- | --- |
| Object ids valid across requests | The object store is shared by the whole game session, not kept per client ([object-lifetime.md](../object-lifetime.md)) |
| Concurrent HTTP callers on one session | Request ids (0.8, [request-ids.md](request-ids.md)): each HTTP request takes one, and its response is routed back to its connection |
| Parsing HTTP/1.1 | A parser of its own in `core/src/Server/HTTP/`. The WebSockets one parses only the upgrade request, with no body |
| The procedures, their parameters and types | `KRPC.GetServices`, built at run time, so the HTTP layer needs no generated code |

The gateway is in `core`, so KSP and KSA both get it.

**As built.** The HTTP server implements `IMessageServer` over a `TCPServer`. The session is an
`IClient<IMessageStream>`: its stream hands the core one protobuf `Request` per HTTP request,
built from the JSON, and turns each `Response` back into JSON. So the HTTP layer is a client
inside the server, and the core is unchanged. The JSON codec works on the protobuf encoding,
driven by the `Type` messages of `GetServices`. The core runs one request of a client at a time,
so calls from every HTTP caller run one at a time, in arrival order. A connection's responses go
out in the order of its requests, so pipelining works.

**Server.** A new protocol, `JSONOverHTTP` (*JSON over HTTP* in the server window). Its default port is 50003, after
TCP/IP (50000), WebSockets (50001) and KSA's gRPC (50002). A new configuration has no HTTP server,
as the gateway is niche: the user adds one in the server window.

**Paths.** Each procedure gets a REST-style path, built from the names in its definition by the
[name case conversion](name-case-conversion.md) specification. Every segment is kebab case:
snake case with `-` in place of `_`, so words are joined by `-`. Each part of a name, such as a
class and its member, is a segment of its own. It has the same words as the Python client's names:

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
* `GET /` returns 200 with an empty body, as a health check. `GET /openapi.json` lists the paths
  ([OpenAPI](#openapi)), so the server has no index of its own.
* **No path** for an internal procedure, or one taking or returning a stream, event, procedure
  call or service definitions, as `AddStream` and `GetServices` do. Nor for one taking or
  returning a `KRPC.Expression` or `KRPC.Type`: running a function is internal (`RunFunction`),
  so expressions built over HTTP could not run. The HTTP expressions page says server side
  functions are not available.

**Responses.**

| Outcome | Status | Body |
| --- | --- | --- |
| A value | 200 | `{"value": ...}` |
| No return value | 200 | `{}` |
| kRPC exception | 400 for a `KRPC.Argument*Exception`, otherwise 500 | `{"error": {"service": ..., "name": ..., "description": ..., "stack_trace": ...}}` |
| Unknown procedure | 404 | as above |
| Malformed request or JSON, wrong types, missing or unknown parameter | 400 | as above |
| `Host` or `Origin` refused | 403 | as above |
| Wrong method | 405, with `Allow` | as above |
| Body without `application/json` | 415 | as above |
| Header over 16 KiB, body over 16 MiB, `Transfer-Encoding` | 431, 413, 501 | as above |
| HTTP version other than 1.0 and 1.1 | 505 | as above |
| Unexpected exception while handling the request | 500 | as above |
| Preflight (`OPTIONS`) | 204 | none, see [Preflights](#origins-and-cors-phase-3b) |

**Connections.** A request with `Expect: 100-continue` gets `100 Continue` once its headers
arrive, if no earlier response is still owed. After a response that closes the connection, the
server reads and discards what arrives, as a socket with unread bytes stays open. A connection
may have 64 requests waiting for responses, and its later requests stay unread until those are
sent. A CR or LF inside a header line is a 400, as a header such as `Origin` is echoed in the
response.

**Server window.** The HTTP session has no *Disconnect client* button, as only stopping the server
ends it. A session from before a restart reports itself disconnected.

**JSON types**, decoded and encoded from the type in the procedure's definition:

| kRPC type | JSON |
| --- | --- |
| integers | number, 64-bit ones included. The server reads and writes every digit |
| `float`, `double` | number, or `"NaN"`, `"Infinity"`, `"-Infinity"` |
| `bool` | `true`/`false` |
| `string` | string |
| `bytes` | base64 string |
| enumeration | the value's name in snake case, as a string. Every value has a name, so numbers are refused |
| flags enumeration | a list of value names |
| class | the object id, as a number |
| tuple, list, set | array |
| dictionary with string keys | object |
| dictionary with other keys | array of `[key, value]` pairs |
| structure | object of its fields, by snake case name |
| nullable | `null` or the value, for any of the types above |

A number is checked against the parameter's range, and an integer parameter refuses a fraction.
A string with an unpaired surrogate escape is refused, as it has no UTF-8 encoding.
A flags value is written as its single-bit values, then any value of several bits for bits they
leave.

## What the shared session changes

| Effect | Ruling |
| --- | --- |
| Client-owned state (Drawing lines, UI elements, an engaged auto-pilot, held control inputs) persists across callers until the server stops | Intended. A caller cleans up by calling the API, e.g. `AutoPilot.Disengage`, `Drawing.Clear` |
| `KRPC.GetClientID`, `GetClientName` and `KRPC.Clients` show one client for every caller | Intended: the HTTP server is one client |
| The connection prompt cannot approve each caller | The session is approved when the server starts. The server listens on `127.0.0.1` by default, as the other servers do |
| The scheduler shares one client's time between every HTTP caller | Acceptable for the target users. Batching through the HTTP API is a later phase if it matters |
| The call wait keeps one turnaround history for every HTTP caller | Acceptable for one caller, the common case. See [Performance](#performance) |

## Performance

`//tools/benchmarks:http` times the client suites' round trips over the HTTP server, with
Python's `http.client`, plus a call on a new connection each time, as curl makes. `:clients` shows
it as a column of the TCP/IP table. `tools/benchmarks/server/test_http.py` times the same calls in
game, on the Benchmark service, against the Python client from the same process.

Per call, in ms (2026-11-20, after the fixes below). The TestServer HTTP column is from after the
codec fix. The in-game columns are from before it, and were not measured again:

| Case | TestServer, Python client | TestServer, HTTP | In game, Python client | In game, HTTP |
| --- | --- | --- | --- | --- |
| Round trip | 0.019 | 0.046 | 0.051 | 0.128 |
| 3 arguments | 0.021 | 0.047 | 0.050 | 0.147 |
| List of 100 values | 0.067 | 0.091 (0.142 before the codec fix) | 0.21 | 1.04 before the codec fix |
| A game property (`active-vessel`) | | | 0.043 | 0.085 |
| New connection per call | | 0.21 | | 0.52 |

TestServer runs unpaced; the game runs its own loop with the default settings. Part of the HTTP
column is `http.client`, which is slow, so the server's share of the gap is smaller.

**Fixed, found by the benchmarks.** In game, every HTTP call took a physics tick, 20 ms, and a
list of 100 values cost 7 times TestServer's time:

| Problem | Fix |
| --- | --- |
| The servers added new connections only at the start of an update, so a request on a new connection waited out the call wait, or the rest of the tick in game. It also held a new protobuf client's handshake | The listener ends the call wait, and a wake that brings no request updates the servers before polling again. A core change, so every server gets it. Persistent clients' round trips are unchanged |
| The codec gave each list item its own `CodedOutputStream`, which allocates a 4 KiB buffer. Converting a list of 100 values from JSON took 62 µs and allocated 529 KB on .NET 10 | One buffer per nesting depth, reused, as the protobuf `Encoder` does. A nullable item writes its presence flag into the same buffer. A plain integer skips the pattern match. Now 13 µs and 9 KB. Parsing (10 µs), decoding (8 µs) and writing (3 µs) were already small |
| A request's arrival was stamped when it was parsed. A request parsed in a later update recorded the wait for that update as the session's turnaround, and the call wait then stopped waiting for any HTTP caller | Stamped with the connection's last arrival, as the protobuf servers do |

**Deferred until after 0.8**, in [http-performance.md](../../issues/http-performance.md):

* One turnaround history for every HTTP caller. A slow poller beside a fast loop could make the
  server wait less often for the loop. Timing each connection on its own would fix it.
* The server's share of a call. `--steps` does not cover HTTP parsing, decoding and encoding yet.

## Security

Any web page the user visits can send requests to `127.0.0.1`. Two attacks follow, and two checks
stop them:

| Attack | Check |
| --- | --- |
| A page on another site calls the server. A `POST` with no body, such as `activate-next-stage`, needs no preflight, so the browser sends it and the call runs, even though the page cannot read the result | The `Origin` check below |
| DNS rebinding: a page's own host name is pointed at `127.0.0.1`, so its requests are same-origin and pass any `Origin` check | The `Host` check below |

The server also requires `Content-Type: application/json` on a body, so a cross-site request with
a body always sends a preflight.

### Origins and CORS (phase 3b)

**Status:** built 2026-11-20. Lets browser tools such as Swagger UI and dashboards on other
origins call the server, for the origins the user allows.

A server setting, `http_allowed_origins`, lists the origins whose pages may call the server. It is
edited in the server window, and a new HTTP server starts with it empty.

| Setting | Allows |
| --- | --- |
| empty (default) | Same-origin requests only: the `Origin` is `http://` and the `Host`. Tools with no `Origin`, such as curl and scripts, are unaffected |
| a list, e.g. `http://localhost:8080, https://editor.swagger.io` | Those origins as well. Each entry is a scheme, a host and an optional port, compared as a browser writes an origin: lower case, with no default port |
| `*` | Any origin |

**Requests.** A request with an `Origin` that is neither same-origin nor allowed gets 403, with no
CORS headers. A response to an allowed cross-origin request, an error included, carries
`Access-Control-Allow-Origin` with the request's origin, and `Vary: Origin`. The origin is echoed
in place of `*`, so the response is the same whether the setting lists it or is `*`. No
credentials are involved, so `Access-Control-Allow-Credentials` is never sent.

**Preflights.** `OPTIONS` on a procedure's path, from an allowed origin, returns 204 with:

| Header | Value |
| --- | --- |
| `Access-Control-Allow-Origin` | The request's origin |
| `Access-Control-Allow-Methods` | The methods the path takes, as in a 405's `Allow` |
| `Access-Control-Allow-Headers` | `Content-Type` |
| `Access-Control-Max-Age` | 600, so a page does not preflight every call |

A preflight from a refused origin gets 403. `OPTIONS` on an unknown path gets 404. `GET /` and
`GET /openapi.json` take preflights too.

**`null` origin.** A page opened from a file, or a sandboxed frame, sends `Origin: null`. Any site
can create a sandboxed frame, so `null` is allowed only by `*`, never by a list.

**Host.** The `Host` check stays whatever the setting, as rebinding defeats the `Origin` check. It
accepts `localhost`, an IP address, and the machine's own name (`Dns.GetHostName ()`, and that
name with `.local`), so a LAN user can type `http://gaming-pc.local:50003`. A rebinding attack uses
the attacker's domain, so the machine's own names are as safe as an address.

**OpenAPI `servers`.** The document's server URL becomes `http://` and the request's `Host`,
filled in per request from the cached document. The URL is absolute, as a tool given the document
as a file, such as editor.swagger.io, would resolve a relative `/` against its own page.

**Browser rules outside the server.** `http://localhost` and `http://127.0.0.1` count as
potentially trustworthy, so an `https://` page may call them without a mixed content block. Chrome
asks the user's permission before a public site reaches a local address (Local Network Access).
The guide says so: Swagger UI run locally, e.g. in Docker on `localhost:8080`, needs neither.

**Storage.** KSP's `ConfigNode` parser treats `//` in a value as the start of a comment, so
`http://localhost:8080` would load as `http:`. The settings file writes `//` in a setting value as
`%2F%2F`, and reads `%2F` as `/`. Only `//` is encoded, so a serial port or socket path stays as
written. An origin holds no `%`, and no other setting holds `%2F`, so the encoding is unambiguous.

**Server window.** The HTTP server's edit form gets an *Origins* text field, a
comma-separated list or `*`, under the port. An entry that is not `*` or
`scheme://host[:port]` marks the field invalid, as an invalid port does. The server's details show
the setting as *Origins*, "Same origin only" when empty.

**As built.** As planned, with these details:

* An origin entry is stored as a browser writes it: lower case, and no port when it is the
  scheme's default. `http://localhost:80` matches `Origin: http://localhost`.
* An invalid setting in the file logs a warning and allows no other origin.
* A preflight, or any `OPTIONS`, without an `Origin` gets 204 with `Allow`.
* The server's start log line includes `http_allowed_origins`.
* `client_test` takes `server_args`, for `--http-allowed-origins` in `client/http`.

**Verified in game** with an encoded setting in the test game's settings file: the start log
showed both origins decoded, kRPC re-saved the file with them encoded, and curl against the game
got 403 for another origin, 204 preflights with the path's methods for `/openapi.json` and a
setter, CORS headers on a call and on a 404, the server URL in the document, and 200 for the
machine's `.local` name. The maintainer then set *Origins* in the server window and called the game
from Swagger UI in Docker on `localhost:8080` (2026-11-20).

**Work:**

1. `core`: the setting in `Configuration`, its parsing and validation, the `Origin` check, CORS
   headers, `OPTIONS` handling, the `Host` check's machine names, the per-request OpenAPI server
   URL. Unit tests for parsing, validation and matching.
2. `server`: the field and the details row in the server window; the `%2F` encoding in
   `ConfigurationFile`.
3. TestServer: `--http-allowed-origins`. `client/http` tests: same-origin and refused origins,
   allowed origins and `*`, `null`, preflights for each method, the headers on errors, the
   machine's host name, the OpenAPI server URL.
4. Docs: the HTTP guide's *Web Pages* section becomes how to allow an origin, with Swagger UI as
   the example; the server settings list in *Getting Started*; the changelog fragment.
5. In game: save, reload and edit the setting in the server window; Swagger UI in Docker calling
   the game.

## Documentation

HTTP sits under Clients, beside the client languages: a guide page `doc/src/http.rst` with the
curl examples, then the service API reference. The page under Communication Protocols links to the
guide, and holds the reasons for the design: the one session, the methods and paths, calls only,
and the security checks.

Other pages that name HTTP:

* The home page: an HTTP tab on the launch example (Python with `urllib`), and HTTP in the opening
  paragraph.
* The Clients page's card, and the README's table of clients.
* Getting Started: the default port, the *Origins* setting and *Going Further*.
* The TestServer page (`--type=http`, `--http-port`, `--http-allowed-origins`), the docgen page,
  and the developer pages: code structure and testing (`//client/http:test`).

`client-design.rst` and the spec's requirements leave HTTP out, as it has no client library and
no conformance tests. The spec's TestServer page covers `--type=http`. CI runs `//client/http:test` as `test-client-http` on Linux and Windows.

The reference is a docgen language, `http`, rendered with
[sphinxcontrib-httpdomain](https://pypi.org/project/sphinxcontrib-httpdomain), the standard Sphinx
domain for HTTP APIs:

* A procedure, method or property is an `http:get`, `http:put` or `http:post` directive with its
  path. `:param id:` is the object, `:reqjson:` a body field and `:resjson T value:` the result.
  httpdomain also builds a routing table page listing every path.
* httpdomain documents endpoints only. A class, enumeration, structure or exception is a label and
  text: an enumeration lists its value names, a structure its fields.
* Paths, type names and default values follow the server: kebab case paths, the type names of
  OpenAPI document, defaults as the JSON the server takes. A procedure with no path renders nothing.
* The shared templates' code examples are wrapped in `{% if domain.codeext %}`, empty for `http`,
  so the HTTP pages have none.

OpenAPI (phase 3) is a separate machine-readable output. Rendering it with sphinxcontrib-openapi
in place of docgen was rejected: it would bypass the shared templates, their prose and ordering,
and the links to classes, enumerations and structures.

## WebSockets origins

The WebSockets server has the same setting, `ws_allowed_origins`, built 2026-11-20 on the branch
`websockets-origins`, stacked on the HTTP gateway's. Browsers apply no CORS to WebSockets, so the
server checks `Origin` on the upgrade request and refuses with 403. A client with no `Origin`, such
as Node.js, always connects. The default is `localhost`, a new entry meaning a page served from this
machine on any port (`localhost`, `127.0.0.1` or `[::1]`), so a page served locally works with no
setup. On that branch the entry works for HTTP too, whose default stays empty. A page opened as a local file has
the origin `null`, which only `*` allows, as any site's sandboxed frame has it too. This breaks the
control panel tutorial's opened file, which now serves the page with esbuild's `--servedir`.
**Breaking** for a page from another site, which needs its origin added.

## OpenAPI

| Choice | Ruling |
| --- | --- |
| Version | 3.0.3. 3.1 aligns with JSON Schema, but generators such as openapi-generator support 3.0 best |
| Operations | `operationId` is the service and wire name, e.g. `SpaceCenter_Vessel_get_Name`, unique and stable. Tagged by service. Summary, description, parameter and result text come from the XML documentation, with its markup reduced to text |
| Types | A schema per class (an integer id), enumeration (a string of the value names, or an array of them for flags) and structure, in `components/schemas` as `Service.Name`. A nullable reference is `allOf` plus `nullable`, as 3.0 ignores keywords beside `$ref` |
| Tuples | One `items` schema, a `oneOf` of the item types, with `minItems` and `maxItems`. 3.0 has no `prefixItems` |
| Not modeled | A double's `"NaN"` and infinity strings |
| Cost | Built with the routes and the codec as the first HTTP server starts, which with auto-start is during the load of a save, then cached for the life of the game. The services are fixed once the game has loaded, so a restarted server reuses them |
| Testing | `client/http` validates the document with openapi-spec-validator, and checks that streams and expressions have no paths |

A browser tool such as Swagger UI fetches the document and sends requests once its origin is
allowed ([phase 3b](#origins-and-cors-phase-3b)).

## Phases

| Phase | Content |
| --- | --- |
| 1 | Built. HTTP server type in the server window and settings, the permanent session, the paths, the JSON codec and the `GET /` health check. Tested by `//client/http:client`, a standard-library Python client against the TestServer (`--type=http`). The protocol page |
| 2 | Built. The docgen HTTP reference, and HTTP under Clients |
| 3 | Built. `GET /openapi.json`, an OpenAPI 3.0.3 document built from `GetServices` and the routes as the first HTTP server starts. See [OpenAPI](#openapi) |
| 3b | Built. Allowed origins and CORS, configurable per server in the server window. See [Origins and CORS](#origins-and-cors-phase-3b) |
| 4 | Streams and events over Server-Sent Events: `GET /stream?...` holds the response open and sends each update |
| 5 | Server side functions: a JSON `POST /krpc/run-function`, taking an expression's id and its arguments, and returning its value. The server knows the function's parameter and return types, so it decodes and encodes them as it does any call's. The `Expression` and `Type` paths come back with it. Reads several values in one physics tick, as a dashboard wants |

Out of scope: batching, until a user needs it through HTTP. Phases 4 and 5 are not scheduled.

## Decisions

| Question | Ruling |
| --- | --- |
| `GET` for reads | Yes, for property getters only. A getter has no parameter besides the object, so `GET` needs no query string |
| Port | Its own default port, 50003. No HTTP server in a new configuration |
| Paths | REST-style, kebab case: the name case conversion specification's snake case with `-` for `_`, in place of wire names |
| JSON names | Snake case. A kebab case key cannot be written as `obj.key` in JavaScript or `.key` in jq |
| JSON library | A reader and writer of our own, about 350 lines. net472 has no JSON in its framework. System.Text.Json and Newtonsoft.Json would add DLLs to GameData, where another mod's copy of the same assembly can clash. The `google.protobuf.Value` parser in the shipped Google.Protobuf keeps numbers as doubles, losing 64-bit integers above 2^53 |
| HTTP library | HTTP/1.1 parsing of our own over the shared `TCPServer`, about 260 lines. `HttpListener` runs its own listener threads, while calls run on the main thread in the server update. It also needs an admin URL reservation for a non-localhost address on Windows .NET (KSA). Sharing the parser with the WebSockets server is [shared-http-parsing.md](../../issues/shared-http-parsing.md), after 0.8 |
