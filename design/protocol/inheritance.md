# Inheritance for remote objects (issue #905)

**Status:** in progress. Phase 1 is built for the server, the schema, every client and the HTTP
gateway's docs, with phase 2 on top. A review on 2026-11-24 ruled on the points below, and its
fixes are being folded in. The UI and Drawing in-game tests passed on 2026-11-05, through the
Python client, and are due again before the pull request. Written against `krpc` at
version 0.8.0. Targets 1.0, as no part of it breaks a client (ruled 2026-11-11).

[Issue #905](https://github.com/krpc/krpc/issues/905) asks for service class hierarchies to reach
the clients. Today the scanner flattens them, so each class carries a copy of every inherited
member. The issue thread settled on three things:

* explicit `[KRPCClass]` on every exposed class
* the parent's name stored in the class definition
* C# rules, meaning single class inheritance, with base class instances allowed

It left multiple inheritance and the wire format open. This doc closes both.

## Why

UI and Drawing already have C# hierarchies. Duplicated procedures, counted by member name in the
generated service definitions:

| Service | Classes | Procedures | Duplicated | C# hierarchy |
| --- | --- | --- | --- | --- |
| UI | 15 | 234 | ~90 (38%) | `Object` → `Control`, `Container` → `Button`, `Panel`, … |
| Drawing | 13 | 294 | ~186 (63%) | `Drawable<T>` → `Path<T>`, `SphereShape<T>` → `Line`, `Box`, … |
| SpaceCenter | 64 | 1464 | ~248 | None among `[KRPCClass]` types |

With a hierarchy, `List<UI.Object>` and `List<Drawing.Drawable>` become typeable. One
`remove_all(drawables)` then covers every drawing type, and the generated clients and API docs
shrink.

Inheritance also unblocks two follow-ups that
[extension-members.md](extension-members.md) deferred: a polymorphic `Module` bridge and typed
module discovery (`Part.modules_of_type`).

## Decisions

| Question | Decision | Reason |
| --- | --- | --- |
| Which classes are exposed | Only those marked `[KRPCClass]`, as today | The author controls the hierarchy, e.g. exposing `A`, `B`, `C` and hiding `D` |
| Base of an exposed class | The nearest `[KRPCClass]` ancestor, or none | Skips internal helper classes |
| Multiple inheritance | Single class inheritance only. Interfaces are out of scope | Every OOP client supports a single base. The interface cases below are weak |
| Member placement | A member belongs to the class that declares it | One implementation per exposed member |
| Override of a KRPC member | Scanner error, with or without the attribute on the override. Ruled 2026-11-05 | Keeps inheritance simple. A subclass varies a base member through a protected member that is not exposed, as UI `Control` does with `Selectable`. No use case needs an override |
| `[KRPCMethod]` in an unexposed class whose subclass is exposed | Copied onto each exposed subclass, as before | An error would break UI `Control`, Drawing `Drawable<T>` and any mod built that way. Ruled 2026-11-05 |
| Member that hides a base member with `new` | Scanner error | A client calls the base procedure, which would not reach it |
| Game scenes and required mod of a base member called on a subclass | Those of the instance's own class | A base procedure would otherwise bypass a subclass's narrower scenes, or the mod a subclass needs. Ruled 2026-11-05, the mod 2026-11-24 |
| Extension member of a base class | Belongs to the base alone, and is not copied onto subclasses. A name clash with a member of an exposed subclass is a scanner error, reported against the extension's mod. Ruled 2026-11-24 | Copying would make a class's procedures depend on the installed mods. The error keeps a matching name a copy, so the client filter stays correct |
| Object returned as its base class | At least the class it was returned as. A client may know a more derived class, as the JavaScript object cache does. Ruled 2026-11-24 as an interim. To revisit, see the open points | Every client but JavaScript builds the proxy from the static type. The real class needs the server to report it |
| Generic base class | Scanner error if `[KRPCClass]` | Clients have no generics for classes. Drawing drops its type parameter |
| Base in another service | Allowed. `base` is a service-qualified name | The #900 case: `TestFlight.FailureModule : SpaceCenter.Module` |
| Abstract base class | Exposed like any other class | The server never returns an instance whose runtime type is abstract |
| Base class with no members | Allowed. Ruled 2026-11-23 | It describes a purely logical hierarchy, such as one that only types a list |
| Inheritance in server side functions | As in a program. An object passes where its base class is expected, `KRPC.Expression.IsInstance` tests an object's class, and `Cast` to a derived class is checked when the function runs. Ruled 2026-11-23 | A function is written like a program, so it must accept what a program accepts |

## Wire and schema

**The schema change is additive.** `Class` gains a field:

```proto
message Class {
  ...
  string base = 6;  // "Service.Class", empty for none
}
```

The service definition JSON from `servicedefs` gains the same key. Under proto3, an older client
ignores the unknown field.

**The flattened procedures stay, permanently.** The scanner emits `Object_get_Visible` for the
declaring class and keeps `Button_get_Visible`. Each client picks the form it uses. Ruled
2026-11-11.

* A client without class inheritance calls the flattened copies and ignores `base`. This covers
  cnano and third-party clients in languages such as Rust or Go.
* A client with inheritance reads `base` and filters out each member already declared on an
  exposed ancestor, in its stubs and its docs. The match is by member name. It is unambiguous
  because overriding and hiding are scanner errors, so a matching name is always a copy.
* A client that does not read `base` yet keeps working, so the clients move over one at a time.
* Adding a base later stays additive. A stub generated before `RoboticServo` existed still calls
  `RoboticHinge_get_Locked`. The same holds for a mod that exposes a base in a later version.

The cost is the size of `GetServices` for UI and Drawing, sent once per connection, and two
procedures for one value. Each client uses one form, so its streams stay consistent. Dropping the
copies was rejected: it would need every client ported first, and would make each new base a
breaking change for generated stubs.

**Upcasts need no wire change.** Object ids carry no type. The server checks an argument with
`Type.IsInstanceOfType` (`core/src/Service/Services.cs`), so a `Button` passed to
`Object_get_Visible` already decodes.

**Downcasts need a runtime type.** A client builds a proxy from the static return type. A
`FailureModule` returned as `Module` therefore arrives as a `Module` proxy. The options:

| Option | Wire change | Cost |
| --- | --- | --- |
| A. `KRPC.GetObjectClass(object) -> string`, used by an explicit client-side cast | One new RPC | A round trip per cast |
| B. Class tag on every object value, under a handshake flag | Object encoding changes for clients that opt in | Bytes on every object, and every client's decoder changes |

**Recommendation: A.** No procedure in today's services returns a base-typed value. A cast is
rare, and the RPC is additive. Revisit B if a polymorphic collection turns out to be hot.

## Clients

| Client | Generated form | Notes |
| --- | --- | --- |
| Python | `class Button(Control)` in stubs and in the dynamic client | The dynamic client builds classes in dependency order |
| C# | `class Button : Control` | Checked: no generated C# name is an unqualified `Object`. `Bind` and `Bound` take `new` where a base has them too |
| C++ | `class Button : public Control` | `RemoteObject<T>` takes the root class of a hierarchy as `T`, so equality, ordering and hashing work within one hierarchy. A derived constructor sets the printed name. The conformance testee converts a held object to its base with a thrown pointer |
| Java | `class Button extends Control` | `Bound` extends the nearest base's `Bound`, as a hiding static `bind` must return a subtype. `equals` compares ids alone. C# and C++ hide the base's `Bound`, so it holds the class's own static methods, as a static method belongs to its declaring class. Documented, not aligned (ruled 2026-11-24) |
| Lua | `_base` set, and the base's instance members copied | Dynamic, so no clientgen. Penlight copies members when it creates a class, so the client derives each class once every service has its members |
| JavaScript | `interface Circle extends DerivedObject<Shape, "TestService.Circle">`. Each connection links the prototype of `Circle` to that of `Shape` | A brand maps the class's own name to `boolean` and each base's name to `true`, so a `Circle` passes as a `Shape` and not the reverse. The object cache moves an object of a base class to a derived class when one arrives as that |
| cnano | No change | Objects are `typedef krpc_object_t`, so base functions already accept a derived handle. Keeps the flattened functions, as C has no classes to hang the base functions on |
| docgen | Base class line plus "inherited from" links | Members are listed on the declaring class. Each language shows the base once its client derives its classes, as the docs then promise that a derived object goes where its base is expected. Python has a `Bases:` line and one "Inherited from" line per ancestor |
| HTTP gateway | No change: a path per procedure, flattened copies included | A base path takes a derived object's id. Ruled 2026-11-23, with cnano: the API pages list every function and path, and mark each one a class has for an inherited member, so a program knows the hierarchy is there |

Option A adds a cast helper per client: `conn.cast(obj, FailureModule)`, `obj.as<FailureModule>()`,
and similar. The cast throws an exception if the runtime class is not a subclass of the requested
one.

## SpaceCenter audit

| Candidate | Fit | Reason |
| --- | --- | --- |
| `Part` → `Engine`, `Decoupler`, … | **No** | These are composition views, not subtypes. One part can be an engine, a decoupler and a docking port at once. [#63](https://github.com/krpc/krpc/issues/63)'s question, whether a part is a solar panel, is answered by the nullable `Part.solar_panel` |
| `Module` → mod-defined module classes ([#900](https://github.com/krpc/krpc/issues/900)) | **Yes, strongest** | Gives a polymorphic `Part.modules` and `modules_of_type`. Needs a cross-service base and option A |
| `RoboticHinge`, `RoboticPiston`, `RoboticRotation`, `RoboticRotor` | **Yes** | All four share `Part`, `Locked`, `MotorEngaged` and `IsMoving`. All but the rotor also share `Damping`, `Rate` and `MoveHome`. A `RoboticServo` base fits |
| `Antenna`, `Leg`, `Radiator`, `SolarPanel`, `Wheel` | Weak | They share `Deployable` and `Deployed`, but each `State` returns its own enum. This needs an interface |
| `Vessel`, `CelestialBody`, `Part`, `DockingPort`, `Node` | No | They share `Position`, `Rotation`, `Direction` and `ReferenceFrame`. This is an interface pattern for convenience, with no is-a relation |
| The `Part` back-reference on 32 classes | Marginal | A `PartComponent` base allows a mixed list, but no API returns one |

UI and Drawing hold the near-term value. In SpaceCenter the value is the #900 module story plus
robotics.

## Phases

Each phase is mergeable on its own.

1. **Schema, scanner and clients.**
   * `Class.base` and the JSON key.
   * The scanner places each member on its declaring class, keeps the flattened copies, and
     reports the new errors.
   * clientgen for Python, C#, C++, Java and JavaScript, the dynamic Python, Lua and JavaScript
     clients, and docgen. The HTTP gateway's docs come after the clients.
   * Server side functions. `KRPC.Expression.IsInstance(value, type)`, and `Cast` to a derived
     class checked when the function runs, failing with `KRPC.InvalidOperationException`. The
     compilers accept an object where its base class is expected, and compile the language's type
     test and cast: `isinstance` and `typing.cast` in Python, `instanceof` and
     `types.nullable(cls).cast` in JavaScript, `is` and `(Circle)shape` in C#. The other clients
     build the functions through the expression API.
   * Each compiler tests and casts a captured object on the server, as the client knows its class
     only as the class it was returned as. Python and JavaScript first cast it to that class, as
     the server types a constant by its own class. A captured object of an unrelated class tests
     false, as the test does on the client. Any other value of an unrelated class is a compile
     error.
   * Narrowing (ruled 2026-11-23): Python and JavaScript type a name as the tested class where an
     `isinstance` or `instanceof` test of it is true, by casting each read. It covers `if`,
     `while`, conditional expressions, `and`/`&&`, and the false side of `not`/`!` and `or`/`||`.
     A name the test, the region or a local function assigns is not narrowed, and a local
     function's body is never narrowed by its call site. Early exits and `assert` do not narrow,
     though a type checker narrows after them (ruled 2026-11-24): that needs the rest of a block
     compiled as the false branch. C# has no narrowing to follow, as an expression tree holds no
     pattern variables. C# compiles `as` to a test and a checked cast, giving null for an object
     of another class.
   * `Cast` downcasts a single object. A collection of a base class does not downcast element by
     element (ruled 2026-11-24), as no API needs it.
   * Conformance tests for inherited members, a derived object passed as its base, calling the
     declaring class's procedure, an unknown base, a base in another service, and equality with an
     object returned as its base. The third test needs the `inheritance` profile, which cnano does
     not have, as it calls the flattened copies. Server side function tests cover a derived object
     as an argument, `IsInstance`, and a checked cast to a derived class.
   * A TestServer hierarchy for those tests: `TestService.Shape` and `Circle`. Moved here
     from phase 2, as the tests need it.
   * Built in order: a class named `Object` in the generated code, then the server and schema,
     then the Python client as the proof of concept, then the other clients and their docgen.
   * A class named `Object`, as UI will expose, shadowed `krpc::Object<T>` in each generated C++
     constructor and `java.lang.Object` in each generated Java structure. The fix qualifies both,
     and adds `TestService.Object` so the client builds cover it. C# was not affected.
2. **Adopt in UI and Drawing.**
   * Mark `UI.Object`, `Control` and `Container` as `[KRPCClass]`.
   * Drop the type parameter from Drawing's `Drawable<T>`. It names the GameObject and nothing
     else. Expose `Drawable`, `Path`, `FramedPath` and `SphereShape`.
     `MapMarker` and `NavballMarker` implement `IDrawable` and do not derive from `Drawable<T>`,
     so they stay outside the hierarchy unless they are rebased.
   * Each base gets an API reference page. A derived class's page names its base and lists the
     members it inherits, linking to them on the base's page.
3. **SpaceCenter robotics.** Add a `RoboticServo` base. The change is additive, as the flattened
   copies stay.
4. **Runtime type and casts.** `KRPC.GetObjectClass` plus the client cast helpers. Then the #900
   follow-ups: a mod `[KRPCClass]` deriving from `SpaceCenter.Module`, and `Part.modules`
   returning it.

## Constructors

[#898](https://github.com/krpc/krpc/issues/898) asked for `[KRPCConstructor]`, called from the
client as `Vessel("foo")`. It is closed. A `public static` `[KRPCMethod]` on a `[KRPCClass]` is the
supported factory, e.g. `Orbit.CreateFromOrbitalElements`, `ReferenceFrame.CreateRelative` and
`ResourceTransfer.Start`.

| Constructor drawback | Detail |
| --- | --- |
| One per class | Procedure names are unique, so `Orbit`'s two factories cannot both be constructors |
| Clashes with decoding | Each OOP client's class constructor wraps a returned object id |
| Weaker semantics | A constructor cannot be streamed or return null |
| Few objects to construct | The game creates vessels, parts and bodies. kRPC-created objects need a parent, e.g. `Container.AddButton` |

Inheritance needs no constructor support. A C# constructor is not inherited.

## Open points

* Interfaces: out of scope for now (ruled 2026-11-23). They would let unrelated classes share a
  role, such as the deployable parts (`Antenna`, `Leg`, `Radiator`, `SolarPanel`, `Wheel`) or the
  objects with a position and a reference frame (`Vessel`, `CelestialBody`, `Part`,
  `DockingPort`, `Node`), so one function or list takes any of them. They would need a repeated
  `interfaces` field, flattened copies for each implementing class, and a mapping in every client.
  cnano and Lua have no interfaces, and a class can implement several, so the client forms differ
  more than for a single base.
* The class of an object returned as its base class. The interim rule, at least the returned
  class, leaves a program unable to rely on the derived class, and lets JavaScript differ from
  the other clients by cache history. The user wants a better long-term answer (2026-11-24). The
  candidates are option B's class tag, option A's `GetObjectClass` with an automatic cast, or a
  rule that a client always uses the static type. Revisit with phase 4.
* Class patterns in Python `match`. A `case Circle():` needs a run-time type test, which
  [switch.md](../server-side-functions/switch.md) left to this work. `IsInstance` now gives it,
  but the compiler still rejects class patterns. Not scheduled.
