# Stop server side function loops that run too long

A server side function runs on the game's main thread, within one tick. A `while` loop that never ends, or a `ForEach` over a list the body appends to, freezes the game until it is force quit. No static check can catch this.

Instrument the loops the server builds (`While` and both `ForEach` forms in `core/src/Service/KRPC/Expression.Statements.cs`) with a deadline check:

- Set a deadline when a run, stream update or event check starts evaluating a function.
- Each loop pass increments a counter, and every few thousand passes compares a `Stopwatch` against the deadline. Past it, throw a timeout exception.
- The exception passes through every handler in the function, including a catch-all, as `YieldException` does (`Expression.Exceptions.cs`). It reaches the client by the normal error path: `Run` fails, a stream or event ends.
- Default limit 5 seconds, long enough that no reasonable function hits it. Configurable as a server setting in `core/src/Configuration.cs`, shown in the server window.
- Effects made before the timeout stay, as for any other error in a function.

A separate thread with a watchdog does not work: service calls must run on the main thread, and `Thread.Abort` can leave game state half changed.

Docs: replace the "Loops run to completion" warning and its note in `doc/src/user-guide/server-side-functions.rst` with the limit and the exception, and document the setting in `doc/src/user-guide/server-performance.rst`.
