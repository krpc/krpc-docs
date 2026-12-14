# HTTP and WebSockets servers: defects found by the cleanup audit

Found by the audit of `core/src/Server/HTTP` and `core/src/Server/WebSockets` in the
[code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-server-http.md)). All are fixed, the handshake limit in #1441
and the rest in #1440.

 * **A WebSockets close frame with a one-byte payload gets an empty close in reply.** RFC 6455
   section 5.5.1 makes that payload a protocol error, answered with 1002. No test covers the
   close status checks: an invalid code, a code of 5000 or over, or a reason that is not UTF-8.
 * **`Frame.FromBytes` unmasks the whole partial payload again on each read.** A large masked
   frame that arrives in many pieces costs quadratic time.
 * **The HTTP server accepts a header name of only spaces.** `Connection.Next` checks
   `colon <= 0` before trimming, so `" : v"` becomes a header with the name `""`.
 * **The JSON codec takes a repeated dictionary key in the list form.** `[[1, "a"], [1, "b"]]`
   encodes both entries, and the decoder keeps the last one with no error. The object form
   rejects a repeated key. A set with a repeated element also collapses with no error.
 * **A header field name with whitespace before the colon is accepted.** `Content-Length : 5`
   is trimmed and read as the content length, where RFC 9112 section 5.1 requires a 400, as it is
   a request smuggling vector. Both servers share the parser that does this.
 * **The TCP delimited handshake has no size limit** (B5, ruled 2026-11-30 for unit 2 of the sweep), as the WebSockets upgrade request has no
   431 limit ([shared-http-parsing.md](shared-http-parsing.md)). Only the 3 s handshake timeout
   bounds the buffer. For the transports unit of the sweep.
