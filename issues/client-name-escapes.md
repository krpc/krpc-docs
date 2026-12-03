# Clients: escape a service or type name that meets a client's own name

**Status:** done in every client, merged with the [client reserved names](../design/protocol/client-reserved-names.md) as [PR #1413](https://github.com/krpc/krpc/pull/1413) (2026-11-24).

Some clients put public names of their own beside a service or a type. A definition with one of those names breaks the client today:

* **Python, Lua.** A service named as a client member, such as `Close` or `Stream`, replaces `conn.close` or `conn.stream`.
* **Python.** A type `SpaceCenterConnection` in service `SpaceCenter` clashes with the generated module's connection type.
* **C#.** A service `Dispose` loses to `IConnection.Dispose`. A type `Service` or `ExtensionMethods` clashes with the classes generated in each service's namespace.
* **JavaScript.** A service named as a `Connection` member, such as `close`, replaces it. A type `Service`, `Server` or `ClientService` clashes with the names the module declares.
* **C-nano.** A service named as a library or generated macro prefix, such as `Error`, `Callback` or `Type`, gives enumeration value constants that can match library names, e.g. `KRPC_ERROR_CONNECTION`.

The scanner keeps no list of these names, as each new client or client feature can add more. Each client generator escapes the definition's name with a trailing `_` instead, as it already does for keywords: `conn.close_`, `SpaceCenterConnection_`, `KRPC_ERROR__<ENUM>_<VALUE>`. The Python, Lua and JavaScript run-time clients escape a service attribute the same way.

Tests: `TestService` fixtures named after each type name above, compiled by every client build, a conformance test for the Python, Lua and JavaScript service attribute, krpctools tests for the C# and C-nano service names, and a native test of each client's list.

Design: [client-reserved-names.md](https://github.com/krpc/krpc-docs/blob/main/design/protocol/client-reserved-names.md)
