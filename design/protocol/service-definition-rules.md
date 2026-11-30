# Service definition rules

**Status:** partly done. The identifier, shape, duplicate and id rules are implemented. The service
and type name rules are done, [PR #1324](https://github.com/krpc/krpc/pull/1324) and
[PR #1325](https://github.com/krpc/krpc/pull/1325). The member key rule
([#1237](https://github.com/krpc/krpc/issues/1237)) and the rules for parameters and enumeration
values are done, [PR #1338](https://github.com/krpc/krpc/pull/1338). The scanner is the only
check, and the C++ client keeps its helpers apart in place of helper keys (user rulings,
2026-11-24).

What the scanner accepts in a service definition, and why. Clients name things after these rules and
may assume them, see [client naming](client-naming.md). A definition that breaks a rule is left out
as [partial loading](../server/partial-loading.md) describes. The problem is reported as
[problem reporting](../server/problem-reporting.md) describes.

| Rule | State |
| --- | --- |
| [Identifiers](#identifiers) for services, types, members and fields | Implemented |
| [Shapes](#shapes): visibility, nesting, types | Implemented |
| [Exact duplicates](#exact-duplicates) within a kind | Implemented |
| [Ids](#ids), hashed or set by hand | Implemented, [PR #1265](https://github.com/krpc/krpc/pull/1265) |
| [Member keys](#member-keys): case-insensitive, with accessor keys | Implemented, #1237, [PR #1338](https://github.com/krpc/krpc/pull/1338). The `ConfigNode` clashes are removed ([PR #1261](https://github.com/krpc/krpc/pull/1261), [PR #1273](https://github.com/krpc/krpc/pull/1273)), and the `Antenna` ones in PR #1338 |
| [Helper keys](#helper-keys) for the C++ helper functions | Not a rule. The C++ client renames a helper that meets a member, [PR #1414](https://github.com/krpc/krpc/pull/1414) |
| [Service and type names](#service-and-type-names) unique case-insensitively | Implemented. Type names with type ids, phase E0 of [client-errors.md](../client-errors.md#type-ids), [PR #1324](https://github.com/krpc/krpc/pull/1324). Service names, types named as their service, and one class per service, [PR #1325](https://github.com/krpc/krpc/pull/1325) |
| [Type ids](#ids), hashed or set by hand | Implemented, phase E0 of [client-errors.md](../client-errors.md#type-ids), [PR #1324](https://github.com/krpc/krpc/pull/1324) |
| [Parameters and enumeration values](#parameters-and-enumeration-values) | Implemented, [PR #1338](https://github.com/krpc/krpc/pull/1338) |

## What the rules guarantee

A clash between a service and a client can't be ruled out entirely. A new client, or a new feature
of an existing one, brings names that can't be predicted today. The rules therefore rule out one
kind of clash, and leave the other to the clients:

| Clash | Example | Kept apart by |
| --- | --- | --- |
| Two names of one definition merge under the [contract](client-naming.md#the-contract)'s conversions | `RCSEnabled` and `RcsEnabled`, `GetValues` and `Values` | These rules. The contract bounds what a generator may do, so the scanner can rule these out |
| A name of a definition meets a client's own name | A type `SpaceCenterConnection`, a service `Close`, a member `Bind` | The client, as [client reserved names](client-reserved-names.md) describes. The scanner keeps no list of client names |

Client names use a form a definition can't produce, such as a leading `_`, or the client escapes the
definition's name. An escape depends on the client release alone, never on another member, unlike
the rejected [renaming on a clash](#rejected). A clash that neither covers is a documented limitation
of that client.

## Identifiers

A service, class, enumeration, structure, exception, procedure, property, method and structure field
name matches `^[A-Z][A-Za-z0-9]*$` (`ValidationUtils.ValidateIdentifier`). Parameter names and enumeration
value names are not checked today.

**The rules below rest on this.** A name with no `_` keeps every case conversion reversible up to
case. Folding case is then enough to tell when two names convert to one client name. A procedure name
uses `_` to join its parts, e.g. `Vessel_get_Name`, so a part never contains one.

## Shapes

`TypeUtils` checks each kind on its own terms:

| Kind | Rule |
| --- | --- |
| Service | A public static class with `KRPCService`, not nested in another service. One class declares each service |
| Procedure, property | Public static, declared in a service |
| Class, exception | A public non-static class, nested in its service unless it names the service in its attribute |
| Enumeration | A public enum over `int`, placed as a class is |
| Structure | A public non-generic value type, placed as a class is, with at least one field. It does not contain itself |
| Method, class property | Public, declared in the class or a base of it |
| Extension member | A public static extension method of a kRPC class, see [extension members](extension-members.md) |
| Parameter, return value | A valid kRPC type. A stream or event only where [internal members](internal-members-and-handles.md) allow |

## Exact duplicates

Two procedures, classes, enumerations, structures or exceptions of one service with the same name
are an error. The check runs within each kind, so a class and an enumeration of one name pass it.
[Service and type names](#service-and-type-names) closes that gap.

## Ids

A service or procedure id that is 0, or shared by two of them, is a scanner error. Explicit service
ids 1 to 255 are reserved for the services that ship with kRPC. See
[procedure ids](procedure-ids.md#collisions).

The classes, enumerations, structures and exceptions of a service share a second id space, by the
same rule, with the same error. See [type ids](../client-errors.md#type-ids).

## Member keys

From #1237. Each member reserves keys, and two members of one scope that share a key clash:

* A method, static method, enumeration value or structure field reserves its name.
* A property `Foo` reserves `Foo`, `GetFoo` and `SetFoo`.
* Keys compare case-insensitively.

| Scope | Members |
| --- | --- |
| Service | Its procedures and properties |
| Class | Its methods, static methods and properties, together |
| Enumeration | Its values |
| Structure | Its fields |

This closes every case merge, e.g. `RCSEnabled` and `RcsEnabled` both becoming `rcs_enabled`, and
every accessor clash, e.g. a method `GetValues` beside a property `Values` both becoming Java's
`getValues`. The keys cover the accessors of the clients that ship. A future client with Java bean
boolean getters, `isFoo`, escapes a clash with a method `IsFoo`.

Types are outside this rule. A property `Camera` beside a class `Camera` is common, with 12 pairs in
the bundled services, and every client keeps types and members apart.

**`ConfigNode`.** The one clash in the bundled services was `GetValues(name)` and `GetNodes(name)`
beside the properties `Values` and `Nodes`. `FindValues` and `FindNodes` replace them
([PR #1261](https://github.com/krpc/krpc/pull/1261)), and the old methods are removed with no
deprecation cycle ([PR #1273](https://github.com/krpc/krpc/pull/1273)).

**`Antenna`.** The RealAntennas support (PR #1320, unreleased) added methods `SetTargetVessel` and
`SetTargetBody` beside read-only properties `TargetVessel` and `TargetBody`. The properties gain
setters in their place, in PR #1338 (user's choice, 2026-11-13).

## Helper keys

Not a scanner rule (user ruling, 2026-11-24). C++ generates helpers beside each member `foo`:
`foo_stream`, `foo_call` and `foo_call_template`, and `set_foo_call` and `set_foo_call_template`
beside a property setter. A member `FooStream` beside a member `Foo` would clash in C++.

The C++ client keeps them apart instead (user ruling, 2026-11-24). A helper named as another member
of its scope takes `__` before its suffix: `foo__stream` beside a method `foo_stream`, which keeps
its own `foo_stream_stream`. Source names contain no `_`, so the `__` form meets no member. Such a
pair is rare, and only the test service has one.

This is renaming on a clash, which the [rejected options](#rejected) rule out for members. It
renames only a helper, and only in C++. Adding a member `FooStream` renames the existing
`foo_stream` helper of `Foo`, a cost the user accepted.

| Other option | Why not |
| --- | --- |
| A scanner rule: `Foo` also reserves `FooStream`, `FooCall` and `FooCallTemplate` | A C++ rule in every service definition, and the list grows with each new helper |
| clientgen suffixes the member that clashes | Renames a member, `foo_stream`, in place of a helper |
| clientgen suffixes every member ending in a helper suffix | Renames a member such as `AddStream` that clashes with nothing |
| A helper name no member can take | Renames the public `_stream` and `_call` functions |

A later client name is kept apart by the client, see
[what the rules guarantee](#what-the-rules-guarantee). For example,
[static method binding](../static-method-binding.md) (#1195) adds a static method `Bind` and a nested
class `Bound` in C++, C# and Java, and those clients escape a member of either name.

## Service and type names

* **Service names are unique, compared case-insensitively.** `Foo` and `FOO` would share the Python
  module `krpc.services.foo`, the C++ and C-nano header name, the C-nano `KRPC_FOO_` constants, and
  the Python and Lua attribute `conn.foo`.
* **One class declares each service.** Merging the classes that declared one name has failed since
  service ids became a hash of the name, as both classes take one id and the scan reports a clash.
  With different ids, the service took the id and game scene of the class scanned first.
* **The classes, enumerations, structures and exceptions of a service are unique together, compared
  case-insensitively.** Enumerations `Mode` and `MODE` would share the C-nano `KRPC_S_MODE_`
  constants, and a class and an enumeration of one name would share a C# namespace.
* **No type is named as its service.** C++ and Java reject a nested class named as the class that
  holds it, and Python replaces the type with the service class.

## Parameters and enumeration values

* **A parameter name matches `^[A-Za-z][A-Za-z0-9]*$`**, as the user ruled 2026-11-13: ASCII only,
  starting with a letter of either case. The parameters of a procedure are unique,
  compared case-insensitively. `fooBar` and `FooBar` would both become C++, Python and Lua
  `foo_bar`, and Java `fooBar`. The instance parameter of a class member keeps the
  name `this`, which the scanner gives it.
* **An enumeration value name matches `^[A-Za-z][A-Za-z0-9]*$`**, as a parameter name does. A
  value `Foo_` would become Java `FOO` beside a value `Foo`, as the Java client strips the `_` it
  adds to a keyword.

Every parameter and value in the bundled and test services already meets both. Identifiers are
ASCII only too: the scanner's patterns end in `\z`, as `$` also matches before a final newline.

## Checks

| Where | Check | Result |
| --- | --- | --- |
| Scanner (`core`) | Every rule, extension members included | Left out, see [partial loading](../server/partial-loading.md) |
| `tools/ServiceDefinitions` | Every rule, as the scanner with no error list | Build failure, naming both members |
| clientgen test | `TestService` members named after the names the clients escape, and the clashes the rules allow, e.g. a property `Foo` beside a type `Foo` | Generates and compiles in every client |

**No deprecation exemption, and no warning period.** A clash is a bug that should never ship. A
third-party mod with one loses those members at once. A clash with a client's own name is the
client's to fix, in a client release. Every bundled and test service meets every
rule above, checked 2026-11-05 against the service definitions.

## Phases

Each phase merges on its own.

1. **`ConfigNode`.** Done, PR #1261 and PR #1273.
2. **Member keys** (#1237): the scanner check, the rule in `doc/src/extending/types.rst`, and the
   [client contract](client-naming.md#the-contract) in the client specification.
3. **Service and type names, parameters and enumeration values.** Scanner checks and extending
   docs. Done, PR #1324, PR #1325 and PR #1338.

clientgen has no check of its own (user ruling, 2026-11-24). It reads the definitions the scanner
accepted, and `ServiceDefinitions` fails the build on a clash.

The escapes for client names are client work, in
[client name escapes](../../issues/client-name-escapes.md).

## Rejected

| Option | Why not |
| --- | --- |
| Renaming per client, on a clash | Adding a member renames an existing one, e.g. a new property `Foo` renames Java's `getFoo()` |
| Reserving each name a client uses, in the scanner | No bound: each new client or client feature adds names, and each addition rejects a service that loaded before. Python's `<Service>Client`, `Bind` and `Bound`, and `IsFoo` were already queued |
| Per-language name overrides on the attributes | Services would carry knowledge of every client, and a new client would need edits to existing services |
| Types and members in one scope | Rejects 12 existing property and type pairs, for no client that needs it |
| A uniqueness check in clientgen | The scanner already rejects every clash the rules cover |
| A warning in 0.8, an error from 1.0, with deprecated members exempt | Each client needs a rule for the exempt pairs, for a bug that should never ship |
