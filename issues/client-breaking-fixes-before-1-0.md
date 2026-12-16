# Clients: breaking fixes before the 1.0 split

After the release trains split, a change to the interface between generated stubs and a client runtime is a major release of that client. It breaks the client's stubs for both games, so each game releases new stubs with no game change ([releases.md](https://github.com/krpc/krpc-docs/blob/main/design/releases.md#client-major-versions)). 1.0 is the last release where such a change costs one coordinated release.

Sweep the open client issues for fixes that change generated names, the runtime's public API or behavior programs rely on. Each one is done in 1.0, or ruled out as never breaking. Candidates found so far:

| Fix | Issue | Break |
| --- | --- | --- |
| C#: exception types looked up per process in place of a per-connection registry | [client-csharp-defects.md](client-csharp-defects.md) | Removes `AddExceptionType` from `IConnection` |
| Escape a service or type name that meets a client's own name | [client-name-escapes.md](client-name-escapes.md) | Renames generated members of a third-party service that collides; no bundled service does |
| C++ and C-nano: drop the call builders a server side function rejects | [calls-a-function-cannot-make.md](calls-a-function-cannot-make.md) | Ruled a clean break, 2026-11-13 |
| Spec rulings on what clients differ on, such as one callback thread per connection | [conformance-spec-rulings.md](conformance-spec-rulings.md) | A ruling changes behavior in the clients it rules against |
| Timeout values: zero no longer waits forever in C++ and Java | [../design/client-timeouts.md](../design/client-timeouts.md) | Done in #1525: a zero timeout throws an argument error |
| Dropped handles and unclosed clients in C#, Java and Python | [client-design-shared-defects.md](client-design-shared-defects.md) | A stream or connection kept alive only by the client stops running |

Also read the other per-client defect issues (`client-*-defects.md`) for the same kind of fix.
