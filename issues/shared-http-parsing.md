# Share the HTTP code of the WebSockets and HTTP servers

**Status:** done, merged with the cleanup of the HTTP and WebSockets servers as [PR #1440](https://github.com/krpc/krpc/pull/1440) (2026-11-30).

The WebSockets server (`KRPC.Server.WebSockets`) and the JSON over HTTP server
(`KRPC.Server.HTTP`) each parse HTTP requests and write HTTP responses with their own code. Move
the common parts into one HTTP layer that both servers use. Only `AllowedOrigins` is shared today,
in `KRPC.Server`.

| Part | WebSockets | HTTP |
| --- | --- | --- |
| Request | `HttpRequest`: method, `Uri`, protocol, headers as lists | `HttpRequest`: method, target, headers joined with `, `, body, keep-alive |
| Parsing | `HttpRequest.FromString`, `ConnectionRequest.Length` for the end of the headers | `Connection.Next` and `HeaderEnd`, with the 16 KB header limit (431) |
| Response | `HttpResponse`, with a factory per status | `Server` builds the status line and headers, with `Reason (status)` |
| Errors | `MalformedHttpRequestException`, `HandshakeException` holding a response | `RequestException` holding a status |

* **One request type and one parser.** Use them for the WebSockets upgrade request and for each
  HTTP request. The HTTP parser is the stricter one: it handles CR/LF in headers, the header size
  limit, HTTP/1.0 and the body.
* **One response writer.** It writes the status line, reason phrase, headers and body for the 101,
  403 and 4xx handshake responses and the HTTP server's responses.
* **Check the WebSockets handshake against the HTTP limits.** Find out whether an upgrade request
  with no blank line is buffered without limit. If it is, apply the 431 limit.
* **Keep the behavior the same.** Keep the status codes and messages the clients and the core
  tests check. `core/test/Server/WebSockets/ServerTest.cs` covers the WebSockets server, and
  `client/http` the HTTP server.
* **Namespace.** The shared layer gets its own namespace, such as `KRPC.Server.HttpProtocol`. It
  does not go in `KRPC.Server.HTTP`, which is the JSON server, and neither protocol server
  depends on the other. `AllowedOrigins` can move into it.

**Found by the cleanup audit (2026-11-30).** An upgrade request with no blank line is buffered
with no limit, and rescanned on each update, until the 3 s handshake timeout. The differences
between the two parsers are tabled in
[core-server-http.md](../analysis/code-cleanup/core-server-http.md).
