# Reach a parallel game from the doc examples without the connect shim

With `-n`, game K's server listens at `127.0.0.(K+1)` and on the local socket `krpc-K.sock`. The doc
examples connect to the defaults, so the harness moves their connections:

* `doc/test/redirect_connect.c`, loaded with `LD_PRELOAD`, rewrites libc `connect()`. It hard
  codes ports 50000 and 50001 and handles IPv4 and v4-mapped IPv6 by hand.
* A Go program never calls libc `connect`, so the Go client carries a second copy of the redirect,
  under a `krpc_test_redirect` build tag. That is test code in a shipped client.
* A runtime that makes its own system calls or links statically needs a third copy.

## Proposal

* **Local socket.** Give game K's server the path `<runtime>/krpc-K/krpc.sock`, and run each
  example with `XDG_RUNTIME_DIR=<runtime>/krpc-K`. Every client derives its default path from
  `XDG_RUNTIME_DIR`, so this half needs no shim.
* **TCP/IP**, one of:
  * Run each game and its examples in their own network namespace, so every server is at
    `127.0.0.1:50000`. Needs unprivileged user namespaces.
  * An address override that every client reads from the environment. This is a public feature
    in each client, and needs conformance tests and a spec change.
* Then remove `redirect_connect.c` and the Go build tag.
