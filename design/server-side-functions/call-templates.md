# Call templates

**Status:** in progress. All five phases are implemented, one commit each, plus a sixth that
requires a template in `CallWithArguments`. They wait for review before a PR. [As Built](#as-built) lists where the implementation departs from the proposal below.
Issue: [call-with-arguments-template.md](../../issues/call-with-arguments-template.md). A follow-up
to [server side functions](server-side-functions.md#calls).

A program using the expression API names a member through its class, with no instance and no
arguments. The client builds a `ProcedureCall` that carries only the procedure. Every argument
then comes from `CallWithArguments`:

```python
Engine = conn.space_center.Engine
engine = expression.parameter("engine", types.class_type("SpaceCenter", "Engine"))
has_fuel = conn.get_call_template(getattr, Engine, "has_fuel")
out_of_fuel = expression.lambda_(
    [engine],
    expression.not_(expression.call_with_arguments(has_fuel, {0: engine})),
)
```

The issue lists what the instance costs today. A program needs an element before it can build
the function, the element costs RPCs and is decoded on the server, and the code reads as though
the function concerns that element. The template removes the instance, so each of these goes.

## Decisions

| Question | Decision |
| --- | --- |
| Option from the issue | Option 2: a way to build a call with no arguments, in every client |
| Server change | None. `BuildCall` already takes a call with no arguments, and a template is an ordinary `ProcedureCall` |
| What a template holds | The service and the procedure, by name, or by id in C-nano. No arguments, not even fixed ones |
| A fixed argument | An expression constant in `args`, or no entry, which takes the parameter's default |
| The API shape | Each client's `get_call` form, with a class in place of the instance and no arguments |
| Name | "call template": `get_call_template`, `GetCallTemplate`, `getCallTemplate`, `<member>_call_template()` |
| Setters | A template for each setter, in every client. C++ and C# have no setter call today, and a per-element function sets a property of each element |
| Round trips | None. A template is built on the client from the stubs |
| Deprecated members | A template warns, as `get_call` does |
| `get_call` with an instance | Kept as it is. It is still the way to embed a call with fixed arguments in `Expression.Call`, and to stream a call |
| Overlap of `args` and an encoded argument | Kept, `args` take priority (option 3 rejected, see below) |

### A Separate Function

`get_call` could build a template when it is given a class. That reads well for a class member,
and is ambiguous elsewhere:

* A static method or a service procedure has no instance to leave out. A missing required
  argument would then mean a template, and the error it raises today for `add_stream` is lost.
* Java already has `getCall(Class<?>, String, Object...)`, for static methods and service
  procedures.
* C++ and C-nano generate the call per member, and the `_call` signature takes the arguments.

A separate function states the intent, and each client has one rule for it.

### The Overlap Stays

Reversed in review: `CallWithArguments` takes only a template. See [As Built](#as-built).

Option 3 makes a position given in both the call and `args` an error. It is rejected:

* With templates in every guide example, a program meets the overlap only by building a call from
  an instance on purpose.
* Overriding an encoded argument is documented behavior. `test_call_with_arguments` and
  `test_call_with_a_call_argument` rely on it, and rejecting it breaks programs for little gain.

## Per Client

Each client's form, for a getter, a setter, a method, a static method and a service procedure:

| Client | Forms |
| --- | --- |
| Python | `conn.get_call_template(getattr, Engine, "has_fuel")`, `(setattr, Engine, "throttle")`, `(Engine.toggle_mode)`, `(Vessel.static_method)`, `(conn.space_center.launch_vessel)`, `(getattr, conn.space_center, "active_vessel")` |
| C# | `Connection.GetCallTemplate((Engine e) => e.HasFuel)`, `GetSetCallTemplate<Engine>(nameof(Engine.Throttle))`, `GetCallTemplate((Engine e) => e.ToggleMode())`, `GetCallTemplate(() => connection.SpaceCenter().LaunchVessel(default, default, default))` |
| Java | `connection.getCallTemplate(SpaceCenter.Engine.class, "getHasFuel")`, `"setThrottle"`, `"toggleMode"`, and `(SpaceCenter.class, "launchVessel")` |
| C++ | `SpaceCenter::Engine::has_fuel_call_template()`, `set_throttle_call_template()`, `toggle_mode_call_template()`, `SpaceCenter::launch_vessel_call_template()`. Static, with no connection |
| C-nano | `krpc_SpaceCenter_Engine_HasFuel_call_template(&call)`, `..._set_Throttle_call_template`, `..._ToggleMode_call_template` |
| Lua | `conn:get_call_template(Engine.get_has_fuel)`, `(Engine.set_throttle)`, `(Engine.toggle_mode)`, `(conn.space_center.launch_vessel)` |
| JavaScript | `conn.getCallTemplate(Engine.prototype.getHasFuel)`, `(Engine.prototype.setThrottle)`, `(Engine.staticMethod)`, `(conn.spaceCenter.launchVessel)` |

### Python

* `get_call_template` takes the forms of `get_call`, with the class in place of the instance and no
  arguments. A static method or a service procedure is passed as for `get_call`, with no arguments.
* Each generated function records its service and procedure name, as Lua does in
  `Service.procedures`. The template reads that record, so it needs no `_build_call__` function.
  An unbound method has no `__self__`, which `get_call` relies on.
* A `@staticmethod` on `Connection`, as `get_call` is, and declared in the typed stubs.

### C#

* `GetCallTemplate<T, TResult> (Expression<Func<T, TResult>>)` and
  `GetCallTemplate<T> (Expression<Action<T>>)` for a class member. The body is one member access or
  call, and its instance is the lambda's parameter.
* `GetCallTemplate<TResult> (Expression<Func<TResult>>)` and `(Expression<Action>)` for a static
  method or a service procedure.
* `GetSetCallTemplate<T> (string property)` for a setter, named as `nameof (Engine.Throttle)`. An
  expression tree cannot hold an assignment, and cannot read a property with no getter, such as
  `Part.Glow`. A generated property carries its setter's procedure in a new `RPCSetterAttribute`.
* The template reads the member's `RPCAttribute` and evaluates nothing. Argument expressions in the
  body are never run, so a program writes `default` for them.

### Java

* `getCallTemplate(Class<?> clazz, String method)` takes the stub method's name, so a getter is
  `getHasFuel` and a setter `setThrottle`. The class is a service class or a class of one.
* The methods of that name with an `RPCInfo` give the procedure. Every overload of one name has the
  same procedure. A name with no `RPCInfo` method throws `IllegalArgumentException`.

### C++

* clientgen emits a static `<member>_call_template()` for each method, static method, getter and
  setter (`set_<name>_call_template()`), and one for each service procedure on the service class.
* It returns a `ProcedureCall` with the service and procedure names, and needs no connection.
* A member named `<x>_call_template` would clash with the template of `<x>`. No check covers the
  `_stream` and `_call` helpers yet. The [helper keys](../protocol/service-definition-rules.md#helper-keys)
  proposal gains `FooCallTemplate` and `SetFooCallTemplate`.

### C-nano

* clientgen emits a `static inline` `<function>_call_template(krpc_schema_ProcedureCall *)` beside
  each `_call` function. It calls `krpc_procedure_call` with no arguments, and carries the member's
  `KRPC_DEPRECATED`. An unused one costs no code.
* `krpc_procedure_call` with no arguments allocates nothing and sets no encode callback, so a
  template has nothing on the heap. `krpc_free_procedure_call` on it is a no-op, and the guide calls
  it anyway, to keep one rule for every call.

```c
krpc_schema_ProcedureCall has_fuel;
krpc_SpaceCenter_Engine_HasFuel_call_template(&has_fuel);
```

### Lua

* `Connection:get_call_template(procedure)` takes a function of a class or a service, as
  `get_call` does, and no other argument. The class is `conn.space_center.Engine`.
* It reads `Service.procedures`, as `get_call` does, and skips the argument encoding.

### JavaScript

* `getCallTemplate(member)` takes the member function itself: `Engine.prototype.getHasFuel`,
  `Engine.staticMethod` or `conn.spaceCenter.launchVessel`. A `WeakMap` holds the procedure and
  deprecation message of each member function the connection builds.
* The declarations give each class value its `prototype`, so TypeScript checks the member's name.
* The client is still a draft PR (#1346), so this work is built on it. Its CHANGELOG is unreleased,
  so the template gets no entry of its own.

## Members as Calls

A later phase, built on the templates. In Python, Lua and JavaScript, a member passed where a
`ProcedureCall` is expected is converted to its template:

```python
out_of_fuel = expression.lambda_(
    [engine],
    expression.not_(expression.call_with_arguments(Engine.has_fuel, {0: engine})),
)
```

| Client | Member passed | Converted by |
| --- | --- | --- |
| Python | A property gives its getter's template. A generated function gives its procedure's: `Engine.toggle_mode`, `Vessel.static_method`, `conn.space_center.launch_vessel` | `Types.coerce_to`, for a parameter of type `ProcedureCall` |
| Lua | A generated function: `Engine.get_has_fuel`, `Engine.set_throttle`, `Engine.toggle_mode` | The encoder, through `Service.procedures` |
| JavaScript | A stub method: `Engine.prototype.getHasFuel` | The encoder, through a `WeakMap` from stub function to procedure, filled as the stubs are built |

* **The conversion happens where the call is used.** `Engine.has_fuel` stays a `property`. A class
  attribute that returned a template would break three things. The typed stubs would declare the
  wrong type, the unbound call `Engine.toggle_mode(engine)` would fail, and `help` and `inspect`
  would show the template.
* **A Python setter keeps the explicit form**, `get_call_template(setattr, Engine, "throttle")`. A
  property names a getter and a setter at once, and the getter is the common case. Lua and
  JavaScript name the setter function itself, so they need no exception.
* **Any `ProcedureCall` parameter converts**, so `expression.call(Vessel.static_method)` works for
  a procedure whose every parameter has a default.
* **The Python declarations** widen a `ProcedureCall` parameter to
  `ProcedureCall | property | Callable[..., object]`.
* **A value that is not a member** keeps today's type error.
* **The JavaScript declarations** widen a `ProcedureCall` argument to
  `ProcedureCall | ((...args: never[]) => unknown)`, outside the `Server` namespace.
* **No other client gets the conversion.** `Engine.HasFuel` is not valid C# for an instance member.
  A Java method reference such as `Engine::getHasFuel` carries no name. A C++ member pointer
  carries no name either. A C-nano `_call_template` function is already the shortest form.
* **Native tests**, as the conversion is a language idiom of three clients. Each client tests a
  getter, a method, a static method and a service procedure, and a value that is not a member.

## Conformance

`CallWithArguments` in `client/conformance/testee.proto` gains `bool template = 3`. With it set,
the testee builds the call with its call template for `invoke`'s service and procedure, and
`invoke` carries no arguments. The dispatch generators emit a template case per member, beside the
`get_call` case.

Requirements, in `client/conformance/tests/test_functions.py`, at MUST, for every client:

| Requirement | Test |
| --- | --- |
| A call template of a service procedure, a service property's getter and setter, a method, a static method, and a class property's getter and setter runs, with each argument from `args` | `test_call_template`, over the seven kinds |
| A call template names the procedure, carries no arguments, and sends no request | `test_call_template_message`, on the scripted server |
| A position neither `args` nor the template gives takes the parameter's default | `test_call_template_default`, over `TestClass.OptionalArguments` |
| A required position `args` leaves out, the instance included, fails as the function is built | `test_call_template_missing_argument`, the argument error |
| A call template of a deprecated member warns | `test_deprecated_call_template`, at SHOULD, a `DeprecationSignals` use of `"template"` |

Java lists the deprecation test as unsupported, as for `get_call`: the member is named in a
string. C# reads the `[Obsolete]` attribute, so it passes with no change.

Native tests cover only each client's own form: C# lambda shapes, the Java name lookup, and the
generated C++ and C-nano members in the krpctools goldens.

## Docs

* The server side functions guide switches every per-element example (`CollectionEvent.*`,
  `OutOfFuelCheck.lua`, `SwitchModes.cs`) to a template. The paragraph on positions says a template
  carries no arguments.
* Each client guide shows its template beside `get_call`.
* `client-design.rst` adds a row for the template to the comparison table. A client's design page
  records its form where the shared rule does not fit, as for C# setters.
* The XML summary of `CallWithArguments` names call templates in its `<remarks>`.
* `client-design.rst` gains a Call Templates section with the comparison table, and the C# and
  JavaScript design pages record their forms.

## Phases

| Phase | Work | Clients |
| --- | --- | --- |
| 1 | `testee.proto` field, the conformance tests, Python and Lua. Other clients list the tests in `expected-failures.txt` | Python, Lua |
| 2 | Runtime reflection forms | C#, Java, JavaScript |
| 3 | clientgen `_call_template` functions, goldens | C++, C-nano |
| 4 | Guide examples switch to templates, `client-design.rst` row | All |
| 5 | [Members as calls](#members-as-calls). The Python, Lua and JavaScript guide examples switch to members | Python, Lua, JavaScript |

Each phase takes the next `ksp-v0.8.0` milestone, as a client change, with a changelog entry per
client it changes, such as "Add `get_call_template`, a call with no arguments for
`Expression.call_with_arguments`".

## As Built

| Proposed | Built | Why |
| --- | --- | --- |
| C# `GetSetCallTemplate((Engine e) => e.Throttle)` | `GetSetCallTemplate<Engine>(nameof(Engine.Throttle))`, read from a new `RPCSetterAttribute` | A lambda cannot read a write-only property. `Part.Glow`, `PartAction.Activated`, `Servo.Highlight` and `RectTransform.Anchor` are write-only |
| C-nano `KRPC_PROCEDURE_*` macros | A generated `_call_template` function per member | A macro carries no deprecation attribute, so a deprecated member's template could not warn |
| JavaScript capture over a placeholder of the class | The member function itself, through a `WeakMap` | A capture calls the member, which needs an object and encodes the arguments. A missing required argument fails the capture |
| C++ reserved-name check gains the suffix | The helper keys proposal gains it | No check covers the C++ helpers yet |
| Conformance over five kinds of member | Seven: a service property's getter and setter too | They go through a different path in every client |
| Changelog entry per client | None for JavaScript | The JavaScript client is unreleased |
| No server change, and `args` override an encoded argument | `CallWithArguments` throws for a call that carries any argument. Breaking, with a `core` changelog entry | One path per use: a template and `args` for a function, and a call with its arguments for a stream or `Expression.Call`. Each argument has one source |
| The compilers unchanged | The Python, C# and JavaScript compilers pass a null argument as `ConstantNull` of the parameter's type, in place of an encoded null | A compiled call is a template too |

## Rejected Alternatives

| Alternative | Why not |
| --- | --- |
| A server procedure that names the procedure by string, such as `Expression.CallByName` | A program would write the internal name, such as `Engine_get_HasFuel`, which no guide describes and the client naming rules hide |
| A null instance as the placeholder | Undocumented and untested in every client, and C++ has only a default-constructed object for it. The code still reads as though it concerns an instance |
| `get_call` given a class | Ambiguous for static methods and service procedures, and clashes with Java's `getCall(Class<?>, ...)`. See [A Separate Function](#a-separate-function) |
| A template that keeps the fixed arguments it is given | Positions given to the template could only be trailing ones in a positional language, and C-nano rejects an unfilled position. One rule, no arguments, holds in every client |
| `Engine.has_fuel` on the class returns the template | Breaks the typed stubs, unbound method calls and introspection. See [Members as Calls](#members-as-calls) |
| Reject the overlap on the server | Breaking, for a mistake the templates make rare. See [The Overlap Stays](#the-overlap-stays) |
