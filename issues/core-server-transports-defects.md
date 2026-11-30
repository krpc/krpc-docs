# Transports and server base classes: defects found by the cleanup audit

Found by the audit of the transports in `core/src/Server` in the
[code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-server-transports.md)). The audit found thirteen; eleven
are fixed on branch `cleanup-core-server-transports` (ruled 2026-11-30). These are left, each
small and needing its own fix.

 * **One response over 16 MiB ends a socket client.** `SocketStream.Write` refuses a write that
   takes the unsent bytes over the limit, even with nothing queued, and `Message.Connection`
   writes a response in one call. Serial accepts a write while the backlog is under its limit.
   For the change that shares `ByteBuffer` and the limits between the socket and serial streams
   (C8 of the findings).
 * **A session message has no size limit.** The receive buffer grows to about 2 GiB. B5 of
   [core-server-http-defects.md](core-server-http-defects.md) bounds only the handshake. The
   limit is a protocol-visible refusal, so it needs a design.
 * **A failure held behind a yielding call keeps the session open.** A transport failure read
   ahead during a session, such as a WebSockets close frame, is held until `Poll` takes it, and
   the core does not poll a client whose call is yielding. The session and its half-closed socket
   stay open until the call ends.
 * **A server whose listener fails sends no disconnect messages.** The byte server stops itself
   on its next update, past the message server's `Stop`, so each session ends with a reset and a
   warning that the client disconnected with no disconnect message.
