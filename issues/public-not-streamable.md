# Server: a service can mark a procedure as not streamable

**Status:** done by PRs #1494 and #1495, merged 2026-12-11. Ruled 2026-12-11. For 0.9.

A stream runs every operation and starts it again once it ends ([getter-operations.md](getter-operations.md)). A stream of an operation that acts on the game, such as `SpaceCenter.WarpTo`, repeats the action after each run. A stream of a plain procedure with side effects already repeats them in every update.

The core marks its own such procedures with `NotStreamableAttribute`, and a stream of one is refused when it is added: `KRPC.ReleaseTick`, `HoldTick`, `NextTick` and `Expression.StateVariable`. The attribute is internal to the core, so a third-party service has no way to do the same.

## What a client cannot stream

`ProcedureCallStream` refuses three kinds of procedure when the stream is added:

| Refused | Why | In the API reference |
| --- | --- | --- |
| Internal procedures (`AddStream`, `AddEvent`, `RunFunction`, ...) | The client libraries call them to build streams and functions | No, they are left out of it |
| Procedures that return an `Event` | Each run would create an event | Yes, through the new flag |
| `NotStreamable` procedures | A repeat is wrong | Yes, through the new flag |

Every other procedure can be streamed: operations, setters and void procedures included. A function stream or an event may call any procedure, these included (ruled 2026-12-06 in [yielding-procedures.md](../design/server-side-functions/yielding-procedures.md#rulings)).

## Rulings

| # | Ruling | Reason |
| --- | --- | --- |
| 1 | `KRPCNotStreamableAttribute`, public, in `KRPC.Service.Attributes` | Every public attribute takes the `KRPC` prefix. The internal one has no users outside the core, so the rename needs no alias |
| 2 | On a method, marks that procedure. On a property, marks its getter and its setter. On one accessor (`[KRPCNotStreamable] get`), a `KRPCPropertySetter` method or an extension property's method, marks that procedure | A repeated setter operation is the same repeated act as a getter one. C# accessor attributes give the one-accessor case for free |
| 3 | The scanner reports the attribute on a member that is no `KRPCProcedure`, `KRPCMethod` or `KRPCProperty`, or accessor of one | As for `RequiresMod` and `KRPCPropertySetter` |
| 4 | `ProcedureSignature.Streamable` holds every refusal: internal, returns an event, the attribute. `ProcedureCallStream` reads it alone | One place for the rule, and the flag below reports exactly what the server refuses |
| 5 | `not_streamable` in the service definitions: `ProcedureInfo`, `AccessorInfo`, `krpc.proto`, `MessageExtensions`, `definitions.py`, `messages.rst` | docgen reads the servicedefs JSON, which is built from these. Copies `multi_tick`. False is the usual value, as for `deprecated`, `internal` and `multi_tick`, so a server without the field reads as streamable |
| 6 | docgen shows "Not Streamable" on each procedure that has it, beside the game scenes and required mods | A client otherwise finds out only from the error |
| 7 | Clients do not act on the flag. The server's refusal is enough | Clients do not repeat server checks |
| 8 | The built-in services mark only the calls whose repeats would break the game, in a commit of their own, each with a `**Breaking:**` changelog entry: the scene loads and launches (`SpaceCenter.LaunchVessel`, `LaunchVesselFromVAB`, `LaunchVesselFromSPH`, `Load`, `Quickload`, `RevertToLaunch`, `Editor.LoadVessel`, `Editor.LaunchVessel`, `KSA.LaunchVehicle`, `KSA.Load`). Other acts stay streamable, such as `WarpTo`, `ActivateNextStage`, `EVA`, the `Debug.Set*` operations and button presses (revised 2026-12-11) | A repeated load or launch leaves the game unusable while the stream exists. Another repeated act is pointless but harmless, and most fail once their first run has taken effect |
| 9 | One attribute covers both directions. `AddReverseStream` refuses it as it refuses operations ([reverse-streams.md](../design/synchronization/scheduling/reverse-streams.md)) | A forward stream repeats a call with the same arguments, and a reverse stream drops the calls a later update supersedes. Both are safe for the same procedures: those for which a run with the latest arguments gives the same result. A procedure where each call counts goes wrong in both. A getter in a reverse stream is pointless but harmless. A direction argument can be added later without a break |

## Docs

* `extending/attributes.rst`: `KRPCNotStreamable`, with an example.
* `user-guide/streams-and-events.rst`: a "What Can Be Streamed" section, the table above in user terms, linking the API reference.
* `communication-protocols/messages.rst`: the `not_streamable` field.
* `extending/multi-tick.rst`: an operation that acts on the game takes the attribute.

## Plan

1. **Branch `krpc-requires-mod`, off main.** Rename `RequiresModAttribute` to `KRPCRequiresModAttribute` across core, the services, KSA, the docs and docgen. `RequiresModAttribute` stays as an `[Obsolete]` subclass of it, so a third-party service built against 0.8 still builds and its attributes are still found. `**Deprecated:**` changelog entries under `server` and `experimental/ksa`. `KRPCRequiresModAttribute` is unsealed for the alias. In 1.0 the alias is removed and the attribute sealed again.
2. **Branch `not-streamable`, off main.** Rulings 1 to 7, the docs, and conformance or core tests of the refusal through a `TestService` fixture. Then ruling 8 in its own commit. Changelog entries under `server` and `experimental/ksa`, as `core` has none, and under each service that marks acts.
