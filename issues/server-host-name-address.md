# A host name as a server's listen address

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
