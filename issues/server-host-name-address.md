# Host names and IPv6 for server and client addresses

A TCP/IP, WebSockets, HTTP or gRPC server listens on an IP address: `127.0.0.1`, `0.0.0.0`, an
interface's address, or one typed by hand. The address setting (`Setting.Address`) accepts an
IPv4 or, after the [mod unification](../design/server/mod-unification.md) (ruling D28), an IPv6
address. A host name such as `my-pc.local` is rejected on Save.

To accept one, the server resolves the name to the address it listens on. Open points:

* **Blocking.** `Dns.GetHostAddresses` blocks, and a server starts on the game's main thread. A
  slow lookup freezes the game. The lookup needs to run off the main thread, which changes how a
  server starts and reports a failure.
* **Several addresses.** A name can resolve to several, as `localhost` does to `127.0.0.1` and
  `::1`. The server listens on the first, on the first of a family, or on each, which takes
  several listeners per server.
* **When to resolve.** At each start, so a changed name takes effect, with an unresolvable name
  as a start error in the server window.
* **What the window shows.** The name, the resolved address, or both.
* **Little demand so far.** `localhost` is already the first choice in the address list, and a
  remote name works only when it resolves to an address of the machine itself.

## IPv6 in the clients

A server listens on an IPv6 address after ruling D28, but three clients cannot connect to one:

* **Python.** `TCPIPTransport` opens an `AF_INET` socket (`client/python/krpc/transport.py`), so
  `krpc.connect(address="::1")` fails with "Address family for hostname not supported". Found in
  the manual check of the mod unification, where a server on `[::1]:50010` accepted a client
  only once the socket family was patched.
* **Lua.** `TCPIPTransport` opens `socket.tcp4()` (`client/lua/krpc/tcpiptransport.lua`).
* **JavaScript.** `connect` builds `ws://${address}:${port}/` (`client/js/src/connection.ts`),
  which needs brackets around an IPv6 address.

C++ (asio resolver), C-nano (`getaddrinfo` with `AF_UNSPEC`), C# (the address's own family) and
Java (`InetAddress`) connect over either family. Resolving a name in the Python and Lua clients
picks the family, which ties this to the host name work above. The fix comes with a conformance
test that connects to a server on `::1`.
