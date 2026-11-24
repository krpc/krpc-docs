# Getter and setter forms: Python, C# and Java

Each client takes a getter or setter call in one preferred form, used in the docs, and one alternative form, in every construct that takes a call. Python is first, then C#. Both land before the synchronization work, so `submit` and reverse streams adopt the forms as they arrive. Java's method references come later, after the synchronization work.

## Python: a lambda of one call is a procedure call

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

**Python work:**

1. A benchmark of adding a stream and of server evaluation, `getattr` against lambda, before and after.
2. The recognizers, for lambdas and one-assignment `def`s, in `functioncompiler.py`, used by `add_stream`, `get_call` and so `submit`, with native tests of what is and is not recognized.
3. The docs and examples switch to lambdas and one-assignment `def`s. The `getattr` and `setattr` forms stay supported, with tests in each construct.
4. Done 2026-11-24: the synchronization design docs switched their Python examples to the chosen forms, for getters and setters: [scheduling/clients/python.md](../design/synchronization/scheduling/clients/python.md) and the rest of [design/synchronization/](../design/synchronization/README.md).

The C# and JavaScript clients already build a procedure call from a lambda or arrow function of one call. Java and C++ have no lambda form to match.

## C#

The lambda forms exist today for getters. Decided 2026-11-24 ([scheduling/clients/csharp.md](../design/synchronization/scheduling/clients/csharp.md)):

| | Preferred, and used in the docs | Also accepted |
| --- | --- | --- |
| Getter | `() => flight.MeanAltitude` | `flight, nameof (Flight.MeanAltitude)` |
| Setter | `() => vessel.Control.Pitch`, then the value | `vessel.Control, nameof (Control.Pitch)`, then the value |

```csharp
var call = Connection.GetCall (() => vessel.Control.Pitch, 0.1f);
```

* An expression tree cannot hold an assignment (CS0832), and an `Action<float>` body cannot be read. So a setter names its property with the getter's lambda.
* The setter call comes from the property's `RPCSetterAttribute`. A property with no setter RPC throws `ArgumentException`, as `GetSetCallTemplate` does today.
* The value is an extra argument, so the setter overload differs from the getter's. A reverse stream takes no value, and calls the setter wherever the property has one.
* The `nameof` forms are checked at run time only. The setter one matches `GetSetCallTemplate<T> (nameof (...))`. The getter one is new.
* Rejected: generated `SetPitch` methods or setter objects, which double each settable property in the stubs, the docs and autocomplete, and hand-built `Expression.Assign` trees.

**C# work:**

1. The `nameof` getter form in `AddStream`, `AddEvent` and `GetCall`.
2. The setter forms in `GetCall`, lambda and `nameof`, through `RPCSetterAttribute`.
3. Native tests of each form in each construct, and of a property with no setter RPC.
4. `Submit`, `batch.Submit` and `AddReverseStream` take the same forms when the synchronization work adds them.


## Java: method references, later

Later work, as Python's asyncio and C#'s `Async` twins are. Java keeps its string form, an object, a method name and its arguments, and the docs use it. Decided 2026-11-24 ([scheduling/clients/java.md](../design/synchronization/scheduling/clients/java.md)).

A method reference adds a form checked at compile time:

```java
Stream<Double> alt = connection.addStream(flight::getMeanAltitude);
connection.submit(control::setPitch, 0.1f);
ReverseStream<Float> pitch = connection.addReverseStream(control::setPitch);
```

* The client takes `Getter<T>` and `Setter<T>`, which extend `Supplier<T>` or `Consumer<T>` and `Serializable`. The compiler gives such a reference a `writeReplace` returning a `SerializedLambda`, which names the method and holds the bound receiver. The client reads it by reflection, once per lambda class.
* A misspelled method or a wrong value type is a compile error, `T` is inferred, and an IDE rename updates the reference.
* A reference to a method of two parameters, through `BiConsumer`, is a typed reverse stream whose update gives both.
* A lambda's body compiles to a synthetic method and cannot be read. Fixed arguments and chains stay on the string form. A lambda passed as a `Getter` throws `IllegalArgumentException`, naming the reference form.
* A program in a named module may need to open its package to the client.

**Java work, later:**

1. `Getter` and `Setter` overloads of `addStream`, `addEvent`, `getCall`, `submit` and `addReverseStream`, with a benchmark of the reflective read.
2. Native tests of each form, of a lambda passed in its place, and of an overloaded stub method.
3. The docs switch to references for plain properties. The string form stays supported.
