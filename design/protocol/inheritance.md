# Inheritance for remote objects (issue #905)

**Status:** in progress. Phase 1, with the runtime class folded in, is built for the server, the
schema, every client and the HTTP gateway. Phases 2 to 8 are built too, on top of it. A review on
2026-11-24 ruled on the points below, and its fixes are folded in. The UI and Drawing in-game tests passed on 2026-11-05, through the
Python client, and are due again before the pull request. Written against `krpc` at
version 0.8.0. Targets 0.9, as the release plan has it since 2026-12-04. The rulings below say
1.0, the target when they were made. Phase 1 changes how an object is encoded, a breaking change
that 0.9 allows (ruled 2026-11-24). The other phases break no client (ruled 2026-11-11).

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
| Multiple inheritance | Single class inheritance only. Interfaces are out of scope | Every OOP client supports a single base. The cases found so far fit one abstract base, see [Open points](#open-points) |
| Member placement | A member belongs to the class that declares it | One implementation per exposed member |
| Override of a KRPC member | Scanner error, with or without the attribute on the override. Ruled 2026-11-05 | Keeps inheritance simple. A subclass varies a base member through a protected member that is not exposed, as UI `Control` does with `Selectable`. No use case needs an override |
| `[KRPCMethod]` in an unexposed class whose subclass is exposed | Copied onto each exposed subclass, as before | An error would break UI `Control`, Drawing `Drawable<T>` and any mod built that way. Ruled 2026-11-05 |
| Member that hides a base member with `new` | Scanner error | A client calls the base procedure, which would not reach it |
| Static method named as a static method of a base class | Scanner error. Ruled 2026-11-25 | A Java `Bound` extends its base's, and C# warns on a hidden static, so some signatures fail to compile in a client. No service needs one |
| Game scenes and required mods of a member | The first setting found in one walk: the member, then the classes from the object's own, then their services. Ruled 2026-11-25, see [Availability](#availability) | One rule for scenes and mods, for base procedures, flattened copies and extension members alike |
| Extension member of a base class | Belongs to the base alone, and is not copied onto subclasses. A name clash with a member of an exposed subclass or base class is a scanner error, reported against the extension's mod. Ruled 2026-11-24, the base class 2026-11-25, which makes the check independent of the scan order | Copying would make a class's procedures depend on the installed mods. The error keeps a matching name a copy, so the client filter stays correct |
| Object returned as its base class | An object of its own class, which the server sends with the object. Ruled 2026-11-24, see [Runtime class](#runtime-class) | A polymorphic list, such as `Part.modules`, needs each element's own class |
| Object of a class unrelated to the declared class | An encoding error in the client. Ruled 2026-11-25 | A server never sends one, so it shows a bug, which fails loudly. A class the client does not have still gives the declared class |
| Unknown field in an `Object` message | Clients skip it, as protobuf does. The server rejects it. Ruled 2026-11-25 | A later server can add a field without breaking older clients. A client sends the id alone |
| Member a deprecated class inherits | Deprecated as a member of that class. Python, Lua and JavaScript wrap it in the derived class. C#, C++ and Java warn only at the class's name, an expected failure for now | A dynamic client calls the base's member, which carries no deprecation |
| Generic base class | Scanner error if `[KRPCClass]` | Clients have no generics for classes. Drawing drops its type parameter |
| Base in another service | Allowed. `base` is a service-qualified name. A cycle of services, each deriving classes from the next, is a scanner error, which leaves out each class whose base closes the cycle. Ruled 2026-11-26 | The #900 case: `TestFlight.FailureModule : SpaceCenter.Module`. Python and C++ stubs import a base's service before the class is defined, so a cycle fails to import. No shipped service has one |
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
  cnano and third-party clients.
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

**Downcasts need a runtime type.** An object is a bare `uint64` id on the wire, with no class. A
client builds its proxy from the declared return type, so a `FailureModule` returned as `Module`
arrives as a `Module` proxy. It has no `FailureModule` members, and a client-side type test
fails. Until 1.0 the rule is that an object is at least the class it was returned as.
JavaScript can give a more derived class, from its object cache.

### Runtime class

Ruled 2026-11-24, for 1.0. An object is a message, in place of the bare id:

```proto
message Object {
  uint64 id = 1;
  uint32 service_id = 2;  // 0 when the class is the declared one
  uint32 class_id = 3;    // the class's id within that service, 0 likewise
}
```

| Point | Decision | Reason |
| --- | --- | --- |
| Naming the class | The service id and the class id within it | Both exist already, and together they name every class. No new id space. Ids stay small, so Lua without 64-bit integers and JSON numbers keep them exact |
| When the class is set | Only when the object's class differs from the declared type. The class is the nearest `[KRPCClass]` of the object's runtime type | A client reads an unset class as the declared one. Any other object costs one byte more than today, the field tag |
| Null | Unchanged: presence bits, or the out-of-band flag | An empty value is never null, as an empty collection encodes as empty |
| Client to server | A client sends the id alone, never the class. The server ignores a class an argument carries | The server holds the object, so it knows its class |
| Ids in the API | `get_object_id`, `Expression.ConstantObject` and stream values keep the `uint64` id | The class belongs to the encoding, not the identity. Equality compares ids |
| Finding the class | Python, Lua and JavaScript map the ids through `GetServices`. C# scans the loaded assemblies for `[KRPCClass]`, which each generated class carries with its ids. Java loads a `ClassIndex` per generated service through `ServiceLoader`, from a `META-INF/services` file the build writes. C++ fills a registry as each generated header is initialized. Ruled 2026-11-25 | The static clients need a table from the ids to their generated types, and each language has its own way to find one |
| A class the client does not know | An object of the declared class | A mod's class can postdate the stubs |
| C++ | An object is a value of its declared class, and keeps the ids of its own class. `krpc::is_a<Circle>(shape)` tests them, walking up the registered bases, and `krpc::cast<Circle>(shape)` converts, throwing `std::bad_cast` for another class. Ruled 2026-11-25 | A C++ value cannot change its type |
| cnano | Parses the message, and ignores the class | C has no classes |
| Compatibility | Breaking. An old decoder reads the bytes `08 05` as the varint 8. Protocol version 3, in 1.0 | 1.0 settles the protocol |

**HTTP gateway.** A result is a JSON object, `{"id": 5, "class": "TestService.Circle"}`, with the
class always present. The class is service-qualified, as in `base`, and named as the gateway
names enumeration values, so an HTTP client needs no ids. A request body takes a bare id or the
object form, so a client can pass back what it got. The gateway uses the id. A path keeps the bare
id. The OpenAPI schema of a class becomes an object. This breaks HTTP results, in 1.0 too.

**Tests.**

* Conformance: an object whose class differs from its declared type decodes as its own class,
  such as `EchoShape(circle)` as a `Circle`. An unset class gives the declared class. A class the
  client does not know gives its nearest known base, served by a scripted server.
* Conformance: a client sends the id alone. A scripted server returns an object with its class
  set, the client passes it back, and the argument holds field 1 only.
* HTTP: a result carries the class of the object's own type, and a body takes both argument
  forms.

**Rejected.**

| Option | Why not |
| --- | --- |
| `KRPC.GetObjectClass(object)` plus an explicit client cast | A round trip per object, and the elements of a list stay their base class |
| The class id in the high 32 bits of the `uint64` id | A class id is unique only within its service, so 32 bits cannot name the service too. A value above 2^53 loses precision in Lua 5.1, LuaJIT and JSON. A global class id would be another id space |
| A class tag under a handshake flag | The message gives the same information with no flag, as 1.0 may break the wire |

## Availability

A procedure is available in a set of game scenes, and requires a set of mod integrations. Both
come from attributes: `GameScene` on `[KRPCService]`, `[KRPCClass]`, `[KRPCMethod]` and
`[KRPCProperty]`, and `[RequiresMod]` on any of those. Inheritance raises the question of whose
attributes apply when a member of a base class runs on an object of a derived class. Ruled
2026-11-25, after a review found that the first rule let a derived class drop its base's limits.

### The walk

Scenes and mods resolve the same way, independently of each other. The first setting found wins:

1. The member's own attribute, on the method or property.
2. For an extension member, the static class that declares it.
3. The object's class, then each base class up the hierarchy, unexposed classes included, while
   they belong to the same service.
4. That service's attribute.
5. If the hierarchy continues into a class of another service, steps 3 and 4 again from there,
   and so on up.
6. Nothing found: every game scene, and no mods.

"The object's class" is its nearest exposed class: the class whose ids the server sends with
it. A call with no object, a static method or a service procedure, starts at the class or
service that declares it. A flattened copy, such as `Flag_get_Label`, starts at the class it is a
copy for, so it always agrees with `Marker_get_Label` called on a `Flag`. The scanner resolves
each pair of a member and an exposed class once. A call looks the result up.

`[KRPCService]` leaves `GameScene` unset by default, as `[KRPCClass]` does, so that an unset
service lets the walk continue into a base class's service. Step 6 keeps a service with no base
classes in every scene, as before.

A `[RequiresMod]` the walk never reads is a scanner error, on a class or on a member. On a class
it takes effect only on a service, a `[KRPCClass]`, a base class of a `[KRPCClass]`, or a static
class that declares extension members. On a member it takes effect only on an RPC.

### Why

* **First setting found, not all of them.** A derived class's setting overrides its base's.
  `TestFlightDerivedClass3` makes the members it inherits from an Editor-only base available in
  Flight, which the 2026-11-05 ruling allows. Checking the base's settings as well would make
  them available in no scene.
* **Unset inherits.** A derived class that says nothing keeps its base's limits. Under the first
  rule a `Flag` with no scene of its own made `Marker`'s Flight-only members available
  everywhere, and a base's `[RequiresMod]` was skipped.
* **The member first.** The walk stops at the first setting, so the most specific comes first. A
  service's default would otherwise override every member's own scene.
* **Grouped by service.** A class's own service comes before a base class in another service. A
  member of `Flag` in a mod's service runs that mod's code, so it needs the service's
  `[RequiresMod]`, whatever `Marker` in another service sets. For #900, `Module` members on a
  `TestFlight.FailureModule` take the TestFlight service's mod.
* **One mechanism for scenes and mods.** If `Marker` requires mod M and `Flag` requires mod N, a
  call of `Marker`'s member on a `Flag` checks N alone, while it runs M's code. Accepted: N almost
  always depends on M, which the mod manager (CKAN, Borea) installs. `Flag` can also list both.
* **Starting at the nearest exposed class.** It is the class the client sees and the API pages
  document. Starting at the runtime class would read a `[RequiresMod]` on an unexposed subclass,
  which no page can show, at a lookup per runtime type. Starting at the class that declares the
  procedure is the behavior before inheritance, which bypasses a derived class's limits.
* **A `[RequiresMod]` with no effect is an error.** The walk never reads one on an unexposed
  subclass below an exposed class, or on a member that is not an RPC. An error tells the author
  at the first load, where a warning is easy to miss.

## Clients

| Client | Generated form | Notes |
| --- | --- | --- |
| Python | `class Button(Control)` in stubs and in the dynamic client | The dynamic client builds classes in dependency order |
| C# | `class Button : Control` | Checked: no generated C# name is an unqualified `Object`. `Bind` and `Bound` take `new` where a base has them too |
| C++ | `class Button : public Control` | `RemoteObject<T>` takes the root class of a hierarchy as `T`, so equality, ordering and hashing work within one hierarchy. A derived constructor sets the printed name. The conformance testee converts a held object to its base with a thrown pointer |
| Java | `class Button extends Control` | `Bound` extends the nearest base's `Bound`, as a hiding static `bind` must return a subtype. It is never final, as a class of a service generated later can derive from its class (ruled 2026-11-25). `equals` compares ids alone. C# and C++ hide the base's `Bound`, so it holds the class's own static methods, as a static method belongs to its declaring class. Documented, not aligned (ruled 2026-11-24) |
| Lua | `_base` set, and the base's instance members copied | Dynamic, so no clientgen. Penlight copies members when it creates a class, so the client derives each class once every service has its members |
| JavaScript | `interface Circle extends DerivedObject<Shape, "TestService.Circle">`. Each connection links the prototype of `Circle` to that of `Shape` | A brand maps the class's own name to `boolean` and each base's name to `true`, so a `Circle` passes as a `Shape` and not the reverse. The object cache moves an object of a base class to a derived class when one arrives as that |
| Go | `type Circle struct { Shape }`, the base embedded | Promotes the inherited members. An object keeps a pointer to its own class, which `krpc.As[T]` converts to, as C++ keeps its ids. The codec of each class registers it, linked to its base's codec. See [go-client.md](../go-client.md) |
| Rust | `struct Circle(Shape)` with `Deref<Target = Shape>` | Inherited members resolve through `Deref`. `From` upcasts, and `krpc::cast::<T>` converts to the object's own class or a base, from the ids it keeps, as C++ does. The generated code registers each class by its ids. See [rust-client.md](../rust-client.md) |
| cnano | No change | Objects are `typedef krpc_object_t`, so base functions already accept a derived handle. Keeps the flattened functions, as C has no classes to hang the base functions on |
| docgen | Base class and derived classes lines, plus an Inherited Members list | Members are listed on the declaring class. After its description, a class page has a "Base class:" line and a "Derived classes:" line naming the classes derived directly from it, in any service. An "Inherited Members" heading follows, with one bullet per base, nearest first, linking each member to its entry on that base (ruled 2026-11-25). Each language shows the base once its client derives its classes, as the docs then promise that a derived object goes where its base is expected |
| HTTP gateway | No change: a path per procedure, flattened copies included | A base path takes a derived object's id. Ruled 2026-11-23, with cnano: the API pages list every function and path, and mark each one a class has for an inherited member, so a program knows the hierarchy is there |

## SpaceCenter audit

| Candidate | Fit | Reason |
| --- | --- | --- |
| `Part` → `Engine`, `Decoupler`, … | **No** | These are composition views, not subtypes. One part can be an engine, a decoupler and a docking port at once. [#63](https://github.com/krpc/krpc/issues/63)'s question, whether a part is a solar panel, is answered by the nullable `Part.solar_panel` |
| `Module` → mod-defined module classes ([#900](https://github.com/krpc/krpc/issues/900)) | **Yes, strongest** | A mod's class inherits the `Module` members, and `Part.modules` returns it. See phase 4 |
| `RoboticHinge`, `RoboticPiston`, `RoboticRotation`, `RoboticRotor` | **Yes** | All four share `Part`, `Locked`, `MotorEngaged` and `IsMoving`. All but the rotor also share `Damping`, `Rate` and `MoveHome`. A `RoboticServo` base fits |
| `Antenna`, `Leg`, `Radiator`, `SolarPanel`, `Wheel` | **Yes**, phase 5 | They share `Part`, `State`, `Deployable` and `Deployed`, and none has another base. An abstract `DeployablePart` base holds them, named so as C# rejects a member named as its class |
| `Vessel`, `CelestialBody`, `Part`, `DockingPort`, `Node` | No | They share `Position`, `Rotation`, `Direction` and `ReferenceFrame`. This is an interface pattern for convenience, with no is-a relation |
| The `Part` back-reference on 32 classes | Marginal | A `PartComponent` base allows a mixed list, but no API returns one |

UI and Drawing hold the near-term value. In SpaceCenter the value is the #900 module story plus
robotics.

## Survey of the other services

Done 2026-11-26, after phase 4, by comparing the members each class of a service shares with the
others. Not scheduled.

| Candidate | Fit | Reason |
| --- | --- | --- |
| MechJeb `Operation` → `TimedOperation` → the `Operation*` classes | **Yes**, phase 8 | The abstract bases exist and are not exposed. `Operation` holds `ErrorMessage` and `MakeNodes`, `TimedOperation` adds `TimeSelector`, and about 20 classes derive from them. Marking both `[KRPCClass]` is the UI `Object` and `Control` move |
| MechJeb `ComputerModule` → `KRPCComputerModule` → `AutopilotModule` | **Yes**, phase 8 | The same shape over 6 classes. `KRPCComputerModule` holds `Enabled` and `AutopilotModule` adds `Status`, so a client can treat anything that can be switched on as one type |
| SpaceCenter `DeployablePart` → `Antenna`, `Leg`, `Radiator`, `SolarPanel`, `Wheel` | **Yes**, phase 5 | See the SpaceCenter audit. `Parachute`, `Experiment`, `ControlSurface` and `ResourceHarvester` have `Deployed` without `Deployable`, with other meanings such as a parachute's one-way deploy, so they stay out |
| SpaceCenter `Leg` and `Wheel` | **Yes**, phase 6 | KSP's landing leg is a `ModuleWheelBase` of wheel type `LEG`. 12 of the leg's 14 members are shared with the wheel, among them `Load`, `ContactPosition`, `ImpactTolerance` and the suspension, besides the `DeployablePart` members. The base sits under `DeployablePart` |
| UI `Toggle`, `Slider`, `InputField` and `Dropdown` | **Yes**, phase 7 | Each holds its own `bool Changed`. An intermediate class under `Control` holds it, though one member is thin |
| SpaceCenter `Vessel` and `EditorVessel`, `Flight` and `SimulatedFlight` | Weak | They share 24 and 9 members, as deliberate parallels. A base names a new concept, such as a vessel design across flight and the editor, which is a design question |
| SpaceCenter `Engine` and `RCS` | Weak | They share the thrust and specific impulse members, which mean different things per thruster and per axis |
| InfernalRobotics `ServoGroup` and `Servo` | No | They share the movement commands, but a group is not a servo |

## Phases

Each phase is mergeable on its own, in order. The runtime class is folded into phase 1, so each
client commit changes its client once (ruled 2026-11-24).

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
   * A downcast is explicit, a test or a cast. JavaScript rejects an implicit one, as TypeScript
     does (ruled 2026-11-25).
   * `Cast` downcasts a single object. A collection of a base class does not downcast element by
     element (ruled 2026-11-24), as no API needs it.
   * Conformance tests for inherited members, a derived object passed as its base, calling the
     declaring class's procedure, an unknown base, a base in another service, and equality with an
     object returned as its base. The third test needs the `inheritance` profile, which cnano does
     not have, as it calls the flattened copies. Server side function tests cover a derived object
     as an argument, `IsInstance`, and a checked cast to a derived class.
   * A TestServer hierarchy for those tests: `TestService.Shape` and `Circle`. Moved here
     from the UI and Drawing phase, as the tests need it.
   * A class named `Object`, as UI will expose, shadowed `krpc::Object<T>` in each generated C++
     constructor and `java.lang.Object` in each generated Java structure. The fix qualifies both,
     and adds `TestService.Object` so the client builds cover it. C# was not affected. It merged
     in #1413.
   * Commit order, for review (ruled 2026-11-24): the shared work first, then one client at a
     time. Only the last commit passes the gates. Each commit carries the change it causes in the
     generated code.

     | Commit | Holds |
     | --- | --- |
     | Server | `Class.base`, the scanner and its errors, the game scene and mod checks, the `Object` message and the HTTP gateway's object form |
     | Server side functions | `Expression.IsInstance` and the checked `Cast` |
     | Shared tooling | The clientgen and docgen code that finds bases and inherited members |
     | Tests | The TestServer hierarchy, every conformance test and the shared client design page |
     | One per client | Python, C#, C++, Java, Lua and JavaScript, each with its encoding of an object, and followed by its function compiler where it has one |
     | C-nano and HTTP | The C-nano encoding of an object, and the marks on their API pages |
2. **Adopt in UI and Drawing.**
   * Mark `UI.Object`, `Control` and `Container` as `[KRPCClass]`.
   * Drop the type parameter from Drawing's `Drawable<T>`. It names the GameObject and nothing
     else. Expose `Drawable`, `Path`, `FramedPath` and `SphereShape`.
     `Drawable` holds `Color`, which every drawable has. `MapMarker` and `NavballMarker` derive
     from a `Marker` base, which derives from `Drawable` and holds `ReferenceFrame` and `Image`. A marker inherits `Drawable.Material`, and
     throws on it, as the game draws a marker with its own material (ruled 2026-11-26).
   * Each base gets an API reference page. A derived class's page names its base and lists the
     members it inherits, linking to them on the base's page.
   * Each client guide shows the hierarchy through `UI.Button`, with an example. Phase 1 has no
     service hierarchy to show, so its guides gain only the server side function parts.
3. **SpaceCenter robotics.** A `RoboticServo` base holds `Part`, `Locked`, `MotorEngaged` and
   `IsMoving`, and the rotor derives from it. An intermediate `RoboticPositionServo` holds
   `Rate`, `Damping` and `MoveHome`, which the rotor lacks, and the hinge, piston and rotation
   servo derive from it (ruled 2026-11-26). The change is additive, as the flattened copies stay.
4. **Mod modules (#900).** A mod `[KRPCClass]` derives from `SpaceCenter.Module`, through a
   protected constructor taking the part and a `ModuleRef`. It inherits the members of `Module`,
   and clients reach it through the mod's extension property. Ruled 2026-11-26:
   * `Part.modules` returns a module as the mod's class (ruled 2026-11-26, later). A class
     derives from `Module<T>` for part modules of type `T`, known when it compiles. A class for a
     mod it does not reference, such as DockingCamera's, derives from `NamedModule<TNames>`, where
     `TNames` lists module type names as a part's cfg names them. No attribute: the generic
     intermediate base states the binding. SpaceCenter scans the loaded assemblies for these
     classes on first use, and matches a module's type, then each base type, by type and by name.
     Every `Module` is built through one factory, so `PartField.module` and the others agree. A
     type two classes claim, or a class without a `(Part, ModuleRef)` constructor, logs an error
     and gives a plain `Module`. Rejected: a registration attribute (module-specific), and a core
     hook refining any returned object (a new concept with one use).
   * `KRPC.Utils.Equatable` compares runtime types. Otherwise a `Module` and a `FailureModule` for
     one part module are equal, and the object store hands back the first one's id for both.
   * `DockingCamera.Camera`, `RemoteTech.Antenna` and `ScanSat.Scanner` derive from `NamedModule`, as
     each stands for one part module. `InfernalRobotics.Servo` does not, as its `Name` clashes
     with `Module.Name`, and `LiDAR.Laser` is deprecated.
   * No `modules_of_type`. A client filters `part.modules` with its own type test.
5. **SpaceCenter deployable parts.** An abstract `DeployablePart` holds `Part`, `State`,
   `Deployable` and `Deployed`, and the antenna, landing leg, radiator, solar panel and wheel
   derive from it. Each fills in protected abstract members. Ruled 2026-11-26:
   * `State` moves to the base, as all five return `DeployableState`.
   * `Deployed` is true only when `State` is `Deployed`. A radiator or solar panel that is still
     deploying used to count as deployed, as did `Control.Radiators` and `Control.SolarPanels`.
   * `Part` and `Deployable` keep their explicit flight and editor scenes. On a wheel they were
     all scenes, which no wheel object reaches outside flight and the editor. `State` and
     `Deployed` take the scenes of the object's class.
6. **SpaceCenter undercarriage.** An abstract `Undercarriage` derives from `DeployablePart`, and
   the landing leg and wheel derive from it. It holds the wheel module refs, the deployment,
   equality and the shared members: `Grounded`, `HasSuspension`, the suspension members, `Load`,
   `ContactPosition`, `ImpactTolerance` and `ExplodeMultiplier`. Ruled 2026-11-26:
   * Named `Undercarriage`, the general term for both. Rejected: names built on `Wheel`, which
     read as a wheel alone, and `GroundContact`.
   * `Leg.IsGrounded` is deprecated in favor of the base's `Grounded`, the wheel's name.
   * Legs gain `HasSuspension`, as the suspension members throw on a part without one.
   * A member keeps the scenes it had on each class. The flight-only physics members stay flight
     only, and the editor-set strengths and tolerances take flight and the editor.
7. **UI input controls.** An abstract `InputControl` derives from `Control` and holds `Changed`,
   and the dropdown, input field, slider and toggle derive from it. Each class keeps its own way
   of leaving `Changed` unset when a client sets its value. Named `InputControl` (ruled
   2026-11-26). Rejected: `ValueControl`, and `Selectable`, Unity's base that also covers buttons.
8. **MechJeb modules and operations.** `ComputerModule` holds `Enabled`, and the aircraft
   autopilot, ascent guidance, autostaging, docking autopilot, landing guidance and rendezvous
   autopilot derive from it. `Operation` holds `ErrorMessage` and `MakeNodes`, and
   `TimedOperation` adds `TimeSelector`, for the 18 maneuver planner operations. Ruled
   2026-11-26:
   * The exposed module base takes MechJeb's name, `ComputerModule`. The internal wrapper base
     it renames is `ModuleWrapper`, and the modules without a client `Enabled` derive from it.
   * `AutopilotModule` stays unexposed, as `LandingGuidance` is its only subclass, so `Status`
     stays a flattened copy.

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

* Interfaces: out of scope (ruled 2026-11-23, reasons recorded 2026-11-26). An interface lets
  classes with other bases share a role, so one function or list takes any of them. Reasons:
  * **A server-side interface gives clients nothing.** A client calls a shared member on "any
    deployable" only through a type it has for one. Without that type it calls each class's
    flattened copy, which is the API before inheritance.
  * **A shared role with no state is already an abstract base class.** The base declares the
    member and each subclass fills it in through a protected abstract member, as
    `RoboticPositionServo` and `Drawable.Color` do. The interface cases in the audit fit one base:
    the deployable parts share `DeployablePart`, and each fills in its state through a protected
    member.
  * **An interface earns its cost only for a class with two roles**, such as a `Part` that is both
    a positioned object and a deployable. No class in the KSP services needs one.
  * **The cost is a second parent.** The schema takes a repeated `interfaces` field beside
    `base`, and every implementing class flattened copies. C# and Java generate an interface and
    its implementation, and Java's `Bound` cannot extend two. C++ takes multiple inheritance under
    the `RemoteObject<T>` root. Lua and cnano have no interfaces. The type test, the checked
    `Cast`, the runtime class lookup and the availability walk each follow one chain of bases, and
    with several parents the walk needs an order.

  Revisit when a class needs a second role. The position and reference frame group (`Vessel`,
  `CelestialBody`, `Part`, `DockingPort`, `Node`) is a convenience, with no is-a relation.
* Class patterns in Python `match`. A `case Circle():` needs a run-time type test, which
  [switch.md](../server-side-functions/switch.md) left to this work. `IsInstance` now gives it,
  but the compiler still rejects class patterns. In 1.0:
  [python-match-class-patterns.md](../../issues/python-match-class-patterns.md).
