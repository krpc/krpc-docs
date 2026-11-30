# Transports and server base classes: defects found by the cleanup audit

Found by the audit of the transports in `core/src/Server` in the
[code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-server-transports.md)). Each is small and needs its own
fix.

## TCP and local sockets

 * **`TCPServer.Info` shows "Unknown visibility" for address 0.0.0.0.** It compares
   `ListenAddress == IPAddress.Any`, a reference comparison. A parsed `0.0.0.0` is a new
   instance, so it falls through to `GetSubnetMask`, which throws `ArgumentException`. Use
   `Equals`.
 * **`TCPServer.Info` can throw.** `NetworkInformation.GetSubnetMask` calls
   `NetworkInterface.GetAllNetworkInterfaces` directly, and its `NetworkInformationException`
   is not among the caught types.
 * **`LocalSocketServer.Listen` lets `UnauthorizedAccessException` out of `Start`.** It catches
   only `SocketException` and `IOException`, and `Core.StartAll` catches only
   `ServerException`. A failed bind also leaves its socket open until a finalizer runs.
 * **A listener thread that dies leaves the server running.** `SocketServer.ListenerThread`
   closes the socket on an unexpected exception and leaves `running` true, so `Start` logs
   "already running" and no client can connect. One failed accept does it: a client that resets
   at once can make `NoDelay` or the `NetworkStream` constructor throw.
 * **`SocketServer.Stop` throws on a join timeout with `running` still true** and the clients
   still open.
 * **One response over 16 MiB ends a socket client.** `SocketStream.Write` refuses a write that
   takes the unsent bytes over the limit, even with nothing queued, and `Message.Connection`
   writes a response in one call. Serial accepts a write while the backlog is under its limit.

## Serial IO

 * **`ByteServer.Start` throws outside `ServerException`** on .NET (KSA) for a baud rate of 0 or
   over `int.MaxValue`: the `SerialPort` is built outside the `try`.
 * **`SerialIO.Protocol.Create` treats invalid settings four ways.** Bad parity or stop bits fall
   back to the default (and `Enum.TryParse` accepts "7"), bad flow control warns and uses none,
   bad data bits fail the server, a bad baud rate becomes 0.

## Message layer

 * **A serial session ended mid-message leaves the rest for the handshake.** When the player
   removes a serial client while a message over 64 KiB arrives, the connection returns to the
   handshake with the partial message buffered. It is refused as a connection request over
   64 KiB, and its tail is read as new messages, as after any malformed message on a serial line.
   Before the 64 KiB limit, the whole message was read and refused once.

 * **A session message has no size limit.** The receive buffer grows to about 2 GiB. B5 of [core-server-http-defects.md](core-server-http-defects.md)
   bounds only the handshake.
 * **A transport failure is handled two ways.** Read on the game thread, `ReadAhead` closes at
   once. Read on the reader thread, it is held and `Poll` drains first when the write side is
   closed. A WebSockets close frame read on the game thread skips the drain.
 * **`unsent.Length` is read without the output lock** in `Flush` and `TryWrite`, while the
   WebSockets reader thread writes pong and close frames under it.

## Encoder

 * **A truncated nullable item reports the container's type.** `Encoder.Decode` wraps
   `InvalidProtocolBufferException` with the type being decoded, and `DecodeNullable` does not,
   so the error names the outer type.
