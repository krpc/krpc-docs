# Server: a server side function's scene check throws a plain error, not `UnsupportedSceneException`

**Status:** done by #1508, merged 2026-12-15 for 0.9.

A procedure called outside its game scene throws a different exception depending on how it is called:

| Called from | Exception | Client sees |
| --- | --- | --- |
| An RPC or an ordinary stream (`Services.ExecuteCallInto`) | `KRPC.UnsupportedSceneException` | The typed exception |
| A server side function (`Services.CheckExpressionAvailable`) | A plain `RPCException` | An error with no exception type |

The mismatch has no purpose. A function never pauses on any exception. `FunctionStream` ends on every exception, and `KRPC.AddEvent` builds its `EventStream` with `canBeHeld` false. An `ObjectNotLoadedException` inside a function is already the typed exception, and the guides show a function catching it by name.

The plain error has two costs:

* **A function cannot catch it by name.** A named catch matches only the kRPC exception type (`BuildCatchBlock`, `ExpressionExceptionIsNamed`). Only a catch-all, such as a bare `except`, catches the scene error.
* **A client cannot tell it apart from other errors.** A stream or event that ends on it raises a generic error, where the same call made directly raises `UnsupportedSceneException`.

The transports stack sets the error's category to `FailedPrecondition`, matching the typed exception's, so the category is already consistent.

## Proposal

* `CheckExpressionAvailable` throws `KRPC.UnsupportedSceneException`, with the same message.
* A function stream and a function event still end on it. Holding stays limited to ordinary streams.
* Tests: `FunctionStreamTest.ErrorsAreCaptured` checks the exception name. A function test catches the scene error by name, in Python and C#.
* Changelog: a **Breaking:** entry under `server` and `experimental/ksa`, as a stream or event that ends on the error now raises `UnsupportedSceneException`.
* Docs: the function sections of the client guides say a function stream ends on `UnsupportedSceneException` as well as on `ObjectNotLoadedException`, and can catch either.
