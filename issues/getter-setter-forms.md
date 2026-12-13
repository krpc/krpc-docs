# Getter and setter forms in every client

Status: Python and C# done, by [PR #1465](https://github.com/krpc/krpc/pull/1465), merged 2026-12-06. Python and C# land before the synchronization work, so `submit` and reverse streams adopt the forms as they arrive. Java's method references come after it. Go and Rust, merged 2026-12-13 as #1504 and #1505, settle their forms in their own designs; Go's setter call form waits for tick control (gap 5).

Each client takes a getter or setter call in one preferred form, used in the docs, and at most one alternative form. The same form works in every construct that takes a call: `add_stream`, `add_event`, `get_call`, `submit`, `batch.submit` and `add_reverse_stream`, as each client spells them.

## Summary

The clients fall into three families, set by what the language can read at run time:

| Family | Clients | A call is |
| --- | --- | --- |
| Lambda | Python, C#, JavaScript | A lambda of one call, read by the client and never run remotely |
| Generated call form | C++, C-nano, Go, Rust | A generated `_call` function per procedure, taking the arguments. Go names it `<Member>Call` |
| Stub and arguments | Lua, Java | The procedure, or its name, then the object and the arguments |

**Preferred forms, the target of this issue.** Bold cells are new work here.

| Client | Getter | Setter call, with a value | Reverse stream of a setter | Call template |
| --- | --- | --- | --- | --- |
| Python | **`lambda: flight.mean_altitude`** | **`def` of one assignment** | **`def` of one assignment** | `Engine.has_fuel` |
| C# | `() => flight.MeanAltitude` | **`GetSetCall (() => control.Pitch, 0.1f)`** | `() => control.Pitch` | `(Engine e) => e.HasFuel` |
| JavaScript | `() => flight.getMeanAltitude()` | `() => control.setPitch(0.1)` | `(p) => control.setPitch(p)` | `Engine.prototype.getHasFuel` |
| C++ | `flight.mean_altitude_call()` | `control.set_pitch_call(0.1f)` | `Control::set_pitch_call_template(), control` | `Engine::has_fuel_call_template()` |
| C-nano | `krpc_SpaceCenter_Flight_MeanAltitude_call(&call, flight)` | `krpc_SpaceCenter_Control_set_Pitch_call(&call, control, 0.1f)` | None, no reverse streams | `_call_template` |
| Lua | `Flight.get_mean_altitude, flight` | `Control.set_pitch, control, 0.1` | None, no streams | `Engine.get_has_fuel` |
| Java | `flight, "getMeanAltitude"`; **`flight::getMeanAltitude`** later | `control, "setPitch", 0.1f`; **`control::setPitch, 0.1f`** later | `control, "setPitch"`; **`control::setPitch`** later | `Engine.class, "getHasFuel"` |
| Go | `flight.MeanAltitudeCall()` | None: setters have no `Call` form (gap 5) | Decided with tick control (gap 6) | `spacecenter.EngineHasFuelTemplate()` |
| Rust | `flight.mean_altitude_call()` | `control.set_pitch_call(0.1)` | Decided with tick control (gap 6) | `Engine::has_fuel_call_template()` |

**Alternatives that stay supported**, each sending the same procedure call:

| Client | Getter | Setter | Template |
| --- | --- | --- | --- |
| Python | `getattr, flight, "mean_altitude"` | `setattr, control, "pitch", 0.1` | `getattr, Engine, "has_fuel"` |
| C# | **`flight, nameof (Flight.MeanAltitude)`** | **`control, nameof (Control.Pitch), 0.1f`** | `GetSetCallTemplate<Control> (nameof (Control.Pitch))` |
| Java | The string form, once references land | The string form | The string form |

The other clients have one form each.

**Consistency rules**, which every client follows:

* A property and a method take the same form. A setter is the getter's form plus a value, or the client's own setter stub.
* The form names the property in code where the language allows it. A string name is the alternative, never the preferred form, except in Java until references land.
* A form that cannot be read as one call falls back to a server side function, or fails with an error that names the preferred form. It never silently makes a different call.
* No client generates a function per construct, such as `pitch_submit` or `SetPitchReverseStream`. The call form is the one generated helper. Rust ruled out a `_stream` form on these grounds, and streams a call with `.stream()`. Go adds a stream with `krpc.AddStream(ctx, call)`. C++ is the one client that still generates a `_stream` per member, about 2,200 across the bundled services. [cpp-stream-on-call.md](cpp-stream-on-call.md) replaces it with a typed `Call<T>` and `.stream()`. The other clients generate no stream function.

## Gaps found

1. **C# setter templates take only a string.** `GetSetCallTemplate<T> (nameof (...))` is the only form, while the getter template takes `(Engine e) => e.HasFuel`. Add `GetSetCallTemplate ((Control c) => c.Pitch)`, so a setter template matches the setter call.
2. **C#'s setter call is `GetSetCall`** (ruled 2026-12-05). `GetCall (() => control.Pitch, 0.1f)` would differ from the getter only by the value. `GetSetCall (() => control.Pitch, 0.1f)` matches `GetSetCallTemplate`. `Submit` and `batch.Submit` keep the plain overload, as the construct says it is a set.
3. **Python setter templates take only `setattr`.** A template has no instance to assign to, so neither a lambda nor a `def` applies. Leave it as the one string form.
4. **The docs use the old Python form.** `python.rst` shows `getattr` in its streaming section and in the reference for `add_stream` and `get_call_template`. Ten examples use it, among them `Streaming4.py`, `Event.py`, `Callbacks.py` and the server side function and streams user guide scripts. The Python work below switches them.
5. **Go setters have no `Call` form** (ruled 2026-12-04, for streams). A setter has only `SetPitch(ctx, v)` and its template. `Submit` and reverse streams will need a setter call, so the Go page of the tick control work adds `SetPitchCall(v)`, a `krpc.Call[struct{}]`, as Rust's `set_pitch_call(v)`.
6. **Go and Rust have no page in [scheduling/clients/](../design/synchronization/scheduling/clients/README.md).** Their `submit` and reverse stream forms are decided there. `rust-client.md` already lists `scheduling/clients/rust.md` as tick control work.

## Python: a lambda of one call is a procedure call

Streaming a property in Python takes `conn.add_stream(getattr, flight, "mean_altitude")`. The form has been a pain point for a long time, and reads oddly to Python programmers. Server side functions allow `conn.add_stream(lambda: flight.mean_altitude)`, but a lambda costs more:

| | `getattr` form | `lambda` |
| --- | --- | --- |
| Adding | One `AddStream` call | Compiling, a round trip per expression node, then `AddFunctionStream` |
| Each evaluation | One procedure call | The function interpreter, then the same procedure call |
| Sharing | Identical call streams share one server stream (#902) | Each function stream is its own |

Make a lambda that is one remote call compile on the client into the same `ProcedureCall` as the `getattr` form, with no round trip. Then the lambda costs nothing extra, and the docs can drop the `getattr` form from `add_stream`, `submit`, `get_call` and `add_reverse_stream` before the scheduling work adds the last two ([scheduling/clients/python.md](../design/synchronization/scheduling/clients/python.md)).

**Recognized**, from the lambda's AST, which `functioncompiler.py` already parses:

* `<name>.<property>`, where `<name>` is a captured remote object or service: `lambda: flight.mean_altitude`. A service read through a captured connection counts as one name: `lambda: conn.space_center.ut`.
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
* A parameter fills the setter's value argument, from the arguments after the `def` or each reverse stream update (ruled 2026-12-05). `get_call(set_pitch, 0.1)`, `add_stream(set_pitch, 0.1)` and `submit(set_pitch, 0.1)` take it as the `setattr` form and methods take theirs. A `def` with no parameter, assigning a constant or a captured name, takes no arguments.
* A wrong number of arguments for a recognized setter raises `TypeError`, as calling the `def` would. Arguments for a function that is not recognized raise `ValueError`, whose message says that only a `def` of one assignment takes a value.
* A `def` that does more stays a compiled function, so a setter that then waits is the same syntax grown.
* `getattr` and `setattr` stay supported in every construct. Each form sends the same procedure call.
* The docs and examples always use the lambda and `def` forms.

Rejected: generated `set_<property>` methods, which double each settable property in the stubs, the docs and autocomplete, and `lambda v: setattr(...)`, which keeps the property name in a string.

**Python work:**

1. A benchmark of adding a stream and of server evaluation, `getattr` against lambda, before and after.
2. The recognizers, for lambdas and one-assignment `def`s, in `functioncompiler.py`, used by `add_stream`, `get_call` and so `submit`, with native tests of what is and is not recognized.
3. The docs and examples switch to lambdas and one-assignment `def`s. The `getattr` and `setattr` forms stay supported, with tests in each construct.
4. Done 2026-11-24: the synchronization design docs switched their Python examples to the chosen forms, for getters and setters: [scheduling/clients/python.md](../design/synchronization/scheduling/clients/python.md) and the rest of [design/synchronization/](../design/synchronization/README.md).

## C#

The lambda forms exist today for getters. Decided 2026-11-24 ([scheduling/clients/csharp.md](../design/synchronization/scheduling/clients/csharp.md)):

| | Preferred, and used in the docs | Also accepted |
| --- | --- | --- |
| Getter | `() => flight.MeanAltitude` | `flight, nameof (Flight.MeanAltitude)` |
| Setter | `() => vessel.Control.Pitch`, then the value | `vessel.Control, nameof (Control.Pitch)`, then the value |
| Setter template | `(Control c) => c.Pitch` | `nameof (Control.Pitch)`, as today |

```csharp
var call = Connection.GetSetCall (() => vessel.Control.Pitch, 0.1f);
```

* An expression tree cannot hold an assignment (CS0832), and an `Action<float>` body cannot be read. So a setter names its property with the getter's lambda.
* The setter call comes from the property's `RPCSetterAttribute`. A property with no setter RPC throws `ArgumentException`, as `GetSetCallTemplate` does today.
* The value is an extra argument, so the setter overload differs from the getter's. A reverse stream takes no value, and calls the setter wherever the property has one.
* The `nameof` forms are checked at run time only. The setter one matches `GetSetCallTemplate<T> (nameof (...))`. The getter one is new.
* The setter call is `GetSetCall`, named apart from `GetCall` (gap 2).
* Rejected: generated `SetPitch` methods or setter objects, which double each settable property in the stubs, the docs and autocomplete, and hand-built `Expression.Assign` trees.

**C# work:**

1. The `nameof` getter form in `AddStream`, `AddEvent` and `GetCall`.
2. `GetSetCall`, lambda and `nameof`, through `RPCSetterAttribute`.
3. The lambda form of `GetSetCallTemplate`.
4. Native tests of each form in each construct, and of a property with no setter RPC.
5. `Submit`, `batch.Submit` and `AddReverseStream` take the same forms when the synchronization work adds them.

## Go and Rust: generated call forms

Both clients merged on 2026-12-13, as #1504 and #1505, and their designs settle the forms: [go-client.md](../design/go-client.md#phase-4-streams-events-update-channels) and [rust-client.md](../design/rust-client.md#forms-and-arguments). Each generates a typed call per member, as C++ does, since neither language can read a closure's body.

| | Go | Rust |
| --- | --- | --- |
| Getter call | `flight.MeanAltitudeCall()`, a `krpc.Call[float64]` | `flight.mean_altitude_call()`, a `krpc::Call<f64>` |
| Stream | `krpc.AddStream(ctx, call)` | `call.stream()`, or `stream_async()` |
| Setter call | None (gap 5) | `control.set_pitch_call(0.1)`, a `krpc::Call<()>` |
| Template | `spacecenter.ControlSetPitchTemplate()`, for getters and setters | `Control::set_pitch_call_template()`, a `krpc::CallTemplate<()>` |
| A member that returns an event | No `Call` form | `EventCall`, with `.event()` |

* An instance member's call form takes the member's arguments, with no context. The call carries the object's connection.
* A static method's call form takes the connection first, as the method does: `Orbit::reference_plane_direction_call(&client, &frame)`, `spacecenter.OrbitReferencePlaneDirectionCall(conn, frame)`.
* Neither has a second form, so neither has an alternative to keep.

## JavaScript, C++, C-nano and Lua: no work

Each already has one form that covers getters, setters and templates, as the summary shows. The synchronization design docs use it: [js.md](../design/synchronization/scheduling/clients/js.md), [cpp.md](../design/synchronization/scheduling/clients/cpp.md), [cnano.md](../design/synchronization/scheduling/clients/cnano.md) and [lua.md](../design/synchronization/scheduling/clients/lua.md).

* JavaScript properties are `getX()` and `setX(value)` methods, so an arrow function of one call covers both.
* C++ has no reflection on a lambda's body, so a lambda form is not possible.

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
* An unbound reference, `Engine::getHasFuel`, could give a call template the same way. It is out of scope until references land.
* A lambda's body compiles to a synthetic method and cannot be read. Fixed arguments and chains stay on the string form. A lambda passed as a `Getter` throws `IllegalArgumentException`, naming the reference form.
* A program in a named module may need to open its package to the client.

**Java work, later:**

1. `Getter` and `Setter` overloads of `addStream`, `addEvent`, `getCall`, `submit` and `addReverseStream`, with a benchmark of the reflective read.
2. Native tests of each form, of a lambda passed in its place, and of an overloaded stub method.
3. The docs switch to references for plain properties. The string form stays supported.
