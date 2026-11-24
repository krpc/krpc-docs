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

**Setters** have no lambda form, as an assignment is not an expression. Decided 2026-11-24: a `def` whose body is one assignment is a setter call, recognized the same way:

```python
def set_pitch(value):
    vessel.control.pitch = value

conn.add_reverse_stream(set_pitch)
conn.submit(set_pitch, 0.1)
```

* The target is `<name>.<property>`, as for a getter. The value is a parameter, a constant or a captured name.
* A parameter fills the setter's value argument, from `submit`'s arguments or each reverse stream update.
* A `def` that does more stays a compiled function, so a setter that then waits is the same syntax grown.
* `getattr` and `setattr` stay supported, alike in every construct that takes a getter or setter: `add_stream`, `add_event`, `get_call`, `submit`, `batch.submit` and `add_reverse_stream`. Each form sends the same procedure call.
* The docs and examples always use the lambda and `def` forms.

Rejected: generated `set_<property>` methods, which double each settable property in the stubs, the docs and autocomplete, and `lambda v: setattr(...)`, which keeps the property name in a string.

**Work:**

1. A benchmark of adding a stream and of server evaluation, `getattr` against lambda, before and after.
2. The recognizers, for lambdas and one-assignment `def`s, in `functioncompiler.py`, used by `add_stream`, `get_call` and so `submit`, with native tests of what is and is not recognized.
3. The docs and examples switch to lambdas and one-assignment `def`s. The `getattr` and `setattr` forms stay supported, with tests in each construct.
4. Done 2026-11-24: the synchronization design docs switched their Python examples to the chosen forms, for getters and setters: [scheduling/clients/python.md](../design/synchronization/scheduling/clients/python.md) and the rest of [design/synchronization/](../design/synchronization/README.md).

The C# and JavaScript clients already build a procedure call from a lambda or arrow function of one call. Java and C++ have no lambda form to match.
