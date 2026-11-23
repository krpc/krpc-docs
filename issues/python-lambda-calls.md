# Python: a lambda of one call is a procedure call

Streaming a property in Python takes `conn.add_stream(getattr, flight, "mean_altitude")`. The form has been a pain point for a long time, and reads oddly to Python programmers. Server side functions allow `conn.add_stream(lambda: flight.mean_altitude)`, but a lambda costs more:

| | `getattr` form | `lambda` |
| --- | --- | --- |
| Adding | One `AddStream` call | Compiling, a round trip per expression node, then `AddFunctionStream` |
| Each evaluation | One procedure call | The function interpreter, then the same procedure call |
| Sharing | Identical call streams share one server stream (#902) | Each function stream is its own |

Make a lambda that is one remote call compile on the client into the same `ProcedureCall` as the `getattr` form, with no round trip. Then the lambda costs nothing extra, and the docs can drop the `getattr` form from `add_stream`, `submit`, `get_call` and `add_reverse_stream` before the scheduling work adds the last two ([scheduling/clients/python.md](../design/synchronization/scheduling/clients/python.md)).

**Recognized**, from the lambda's AST, which `functioncompiler.py` already parses:

* `<name>.<property>`, where `<name>` is a captured remote object or service: `lambda: flight.mean_altitude`, `lambda: conn.space_center.ut`.
* `<name>.<method>(<args>)`, each argument a plain read, a constant or a captured name. `_is_a_plain_read` already checks for one.

Anything else stays a compiled function. `lambda: vessel.flight().mean_altitude` makes two calls, and keeps running `flight()` on every evaluation.

**Behavior is unchanged.** A compiled function reads captured names once, when compiled, as the `getattr` form does when called. Errors, stream settings and events take the procedure call path, which the lambda then shares.

**Setters** have no lambda form, as an assignment is not an expression. To decide:

* A `def` whose body is one assignment, `vessel.control.pitch = value`, recognized the same way. For a reverse stream the assigned value is the function's parameter, which each update gives.
* Keeping `setattr` for setters only.
* Generated `set_<property>` methods on the stubs, usable as bound methods.

**Work:**

1. A benchmark of adding a stream and of server evaluation, `getattr` against lambda, before and after.
2. The recognizer in `functioncompiler.py`, used by `add_stream`, `get_call` and so `submit`, with native tests of what is and is not recognized.
3. The docs and examples switch to lambdas. The `getattr` form stays supported.
4. The synchronization design docs switch their Python examples to the chosen forms, for getters and setters: [scheduling/clients/python.md](../design/synchronization/scheduling/clients/python.md) and the rest of [design/synchronization/](../design/synchronization/README.md).

The C# and JavaScript clients already build a procedure call from a lambda or arrow function of one call. Java and C++ have no lambda form to match.
