# Clients: the cache of each server side function's types grows for the life of a connection

To run a server side function, a client needs the function's value type, and for `RunFunction` its
parameter types. It reads them from the server once per function, and caches them on the connection
against the function's object id. Five clients keep the cache in a map and never remove an entry:

| Client | Cache |
| --- | --- |
| Python | `Connection._function_parameters` |
| C# | `Connection.functionReturnTypes` |
| C++ | `function_return_types` and `function_parameter_types` on the connection state |
| Java | `expressionReturnTypes` and `expressionParameterTypes` on `Connection` |
| Go | `Conn.functions` |

JavaScript keys a `WeakMap` on the function's object, so an entry goes when the program drops
the function.

A program that builds and runs a new function in a loop adds an entry per function. The
growth is a few types per function, so it is small beside the server's own growth, which
[function release](../design/server-side-functions/function-release.md) addresses. The tutorial
already says to compile a function once and reuse it.

Proposal:

* Drop a function's entry when the client removes the function through `KRPC.RemoveFunction`, once
  function release adds it.
* Until then, or for a function the program never removes, key the cache weakly on the function's
  object where the language allows it, as JavaScript does. Go has `weak.Pointer`, Java
  `WeakHashMap` and Python `weakref`. C# and C++ need the object to remove its entry when
  disposed or destroyed.
* Test it per client: run a new function in a loop and check that the cache stays bounded.

The Go client's review raised it on 2026-12-04. The other clients' caches predate the Go client.
