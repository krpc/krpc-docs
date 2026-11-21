# Partial loading

**Status:** done, merged as [PR #1345](https://github.com/krpc/krpc/pull/1345) for 0.8.0. Issue: [#1227](https://github.com/krpc/krpc/issues/1227).
Follows the [mod integration framework](../services/mod-integration-framework/README.md). Where the
implementation departs from this design is under [Implementation notes](#implementation-notes).

What kRPC does when a service definition breaks a
[service definition rule](../protocol/service-definition-rules.md), including a name clash. kRPC
disables as little as possible and keeps running. How the player and the mod author learn of it is
in [problem reporting](problem-reporting.md).

A mod integration that cannot bind to its mod is a separate failure, handled by
[`ModAPI`](../services/mod-integration-framework/mod-api.md). Both are reported together.

## Problem

The scanner checks every service, class, procedure, enumeration, struct and exception when the
server starts. One bad member, in any installed mod, takes all of kRPC down:

| Server | What a scanner error does today |
| --- | --- |
| KSP | `ServicesChecker` disables kRPC entirely. The popup says "plugin has been disabled. See the log for more information" and lists nothing. |
| KSA | `Services.Instance` calls `Scanner.GetServices ()` with no error list, so the first error throws out of the server's startup. |

The player sees kRPC gone, or the game failing to load. The cause is often a third-party mod the
player cannot fix. A KSP or KSA update that breaks one service member breaks every service.

The scanner already does most of the work for a gentler outcome. Given an error list, it catches each
member's error, records it and moves on, leaving the member out. Neither server uses that partial
result.

## Design

kRPC loads every member that scans cleanly, and disables the rest.
The game keeps loading.

### Errors and warnings

| Kind | Examples | Effect |
| --- | --- | --- |
| **Error** | Invalid parameter or return type, a procedure outside a service, a struct containing itself, a [clash](#clashes) | The member is disabled: absent from `KRPC.GetServices` and not callable |
| **Warning** | Extension members in a class that is not public | kRPC keeps running, and the class's extension members are skipped, as before |

`Scanner.GetServices` takes an error list and a warning list. A null warning list makes warnings
errors, and a null error list makes the first problem throw, which `tools/ServiceDefinitions` relies
on. The public `ServiceProblems` class gives the server the lists from the scan `Services` ran.

### What an error disables

The unit disabled is the smallest one that leaves a consistent service definition:

| Failure | Disabled |
| --- | --- |
| A procedure, method or property | That member |
| A class, enumeration, struct or exception | That type, and every member whose parameter, return type or struct field refers to it |
| A service (invalid attribute, not public static) | The service, its types, and extension members that target it |
| The `KRPC` service, or a scanner exception outside the per-member handlers | kRPC as a whole, as today. Clients cannot connect usefully without `KRPC`. |

**The type cascade runs to a fixed point.** `TypeUtils.IsAValidType` checks a type's attribute, not
whether the type scanned. A procedure returning a class whose scan failed would otherwise reach
clients pointing at a class that does not exist. Disabling a struct can disable a member that takes a
class, which can disable a struct field. So the pass repeats until nothing changes.

**A removed class takes its static methods with it.** They have no parameter of the class type, so
the cascade also checks each procedure's declaring `KRPCClass`.

### Clashes

Every [service definition rule](../protocol/service-definition-rules.md) that compares two names
leaves out each name of a clashing pair, exact duplicates included. Keeping the first one scanned
would make the outcome depend on assembly load order, so adding a member could remove an existing
one.

The one exception is an extension member that clashes with a member of the class itself. The
extension member is left out, and the class keeps its own. The class's members are always scanned
first, so the outcome is fixed, and a mod cannot remove a member of another service by declaring a
clashing extension.

| Clash | Left out |
| --- | --- |
| Two members of a scope that share a [member key](../protocol/service-definition-rules.md#member-keys) or a helper key | Both members |
| Two types of a service, compared case-insensitively | Both types, and the cascade |
| Two services, compared case-insensitively | Both services, their types, and extension members that target them |
| A type named as its service | That type, and the cascade |
| Two parameters of a procedure, or a parameter name that breaks the rule | That procedure |
| An enumeration value name that breaks the rule | The enumeration, and the cascade |
| A shared or 0 id | Both members, see [procedure ids](../protocol/procedure-ids.md#collisions) |

Two classes that declare one service name exactly still merge into one service, as they always have.

### Calling a disabled member

Dropped. A member that fails validation never gets a procedure name, so only the cascade and the
duplicate removals could report one. A call to a disabled member gets "procedure not found", and the
popup and the log give the reason.

## Tests

`core/test/Service/ScannerTest.cs` gains a test per row of the cascade and clash tables.

## Changes

One PR, after the [mod integration framework](../services/mod-integration-framework/README.md),
whose phase 4 adds `ServiceProblems.Mods`. [Problem reporting](problem-reporting.md#changes) lands
with it.

| Area | Change |
| --- | --- |
| `core` scanner | Errors and warnings with a severity; the type cascade; the clash removals; a whole-kRPC failure flag |
| `core` `Services` | Built from the partial scan; services without an id left out of `ServicesById`; the scan's errors and warnings in `ServiceProblems` |
| `server` (KSP) | `ServicesChecker` checks at startup and disables kRPC only on a whole-kRPC failure |
| `tools/ServiceDefinitions` | Unchanged: it passes no lists, so it fails on any error or warning |
| Changelogs | Server: a broken service member disables only that member |

## Alternatives

**Disable a whole service on any of its errors.** Simpler, with no cascade. Rejected: one bad
SpaceCenter member, e.g. after a KSP or KSA update, would take out SpaceCenter, which nearly every
script uses.

**Keep the hard failure, improve only the popup.** Rejected: it still leaves the player with no kRPC
over a mod they cannot fix.

## Implementation notes

* **A structure field clash leaves out the structure**, as an enumeration value clash leaves out
  the enumeration. Leaving out one field would change the structure's encoding.
* **A service id that is 0 or shared leaves out each service with it**, by the id row of the clash
  table. [Procedure ids](../protocol/procedure-ids.md#collisions) proposed keeping such a service
  callable by name; the [service definition rules](../protocol/service-definition-rules.md#ids)
  made it an error.
* **The checks run in a fixed order, each over the members the earlier ones kept:** services
  declared twice, service names, service ids, then per service the duplicates, types, the members
  of the classes left out, procedure ids and member keys, then the cascade. A member that clashes
  only with a member already left out stays.
* **An extension accessor clash leaves out the whole property** of each extension, so the outcome
  of a property split across two extension classes does not depend on the scan order.
* **A class keeps its own member over an extension member only when one of its own is left.** Two
  of its own members that clash both go, with the extension member.
* **A clash with the `KRPC` service removes it too, and kRPC is disabled** (user's choice,
  2026-11-13). The bundled services get no precedence, and the reserved ids 1 to 255 are not
  enforced.
* **A type or assembly that fails to load behind one member is that member's error.** The exception
  map is built from the exceptions that survive the scan, and the cref resolution skips the
  exceptions that are not valid.
* **The members of a class that was left out add no errors.** The error that left out the class
  names it. A member elsewhere that uses the class gets an error of its own.
* **Only a missing `KRPC` service disables kRPC**, after the checks, or an exception out of the
  scan. An error in one `KRPC` member, such as an extension member clash, leaves out that member.
* The scan's one warning is an extension class that is not public. It was a log line.
* **An assembly whose types fail to load is left out with an error**, such as one built against a
  mod that is missing, or loaded before kRPC. Reading an attribute of one of its types threw out of
  the scan and disabled kRPC, found in game. Its services would be partial, so the whole assembly is
  the unit.
