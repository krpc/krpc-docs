# Server: one rule for the attributes of a property's getter and setter

**Status:** in progress. Semantics and syntax ruled 2026-12-11, and built 2026-12-11 as five commits, in place of the unreleased `SetterGameScene` change at the bottom of the part classes in the editor stack. Unsubmitted. For 0.9.

A service sets each feature of a property's getter and setter in one of three ways: a `KRPCProperty` parameter, an attribute on the property, or an attribute on the accessor. Each feature follows its own rule, two features cannot be split between the accessors at all, and extension properties follow a fourth rule.

## Semantics

Ruled 2026-12-11. The syntax and the scan checks follow from these.

| Feature | Rule |
| --- | --- |
| Nullability | One setting for both accessors. The getter's return value and the setter's argument are both nullable, or neither is |
| Mod requirement, game scenes, deprecation, not streamable | Set for both accessors or for one, and each accessor's setting can differ |
| Ids | One per accessor, as each accessor is its own RPC. The two accessors cannot share an id |

Where both accessors can take the same setting, one declaration sets both. Both accessors taking the same setting is the common case, so it is written once, not once per accessor. A per-accessor setting is for the exception.

## How each feature is set today

| Feature | Both accessors | One accessor | Meets the rule |
| --- | --- | --- | --- |
| Nullability | `Nullable = true` or `[KRPCNullable]` on the property | None | Yes, but `[KRPCNullable]` on an accessor compiles and is ignored |
| Mod requirement | `[KRPCRequiresMod]` on the property | None: on an accessor it is a scan error | No |
| Game scenes | `KRPCProperty (GameScene = ...)` | `SetterGameScene`, for the setter only | Partly: a getter's own scenes are set as `GameScene`, with the setter's widened back out, as `Engine.Throttle` does |
| Deprecation | `[Obsolete]` on the property | `[Obsolete]` on the accessor | Yes |
| Not streamable | `[KRPCNotStreamable]` on the property | `[KRPCNotStreamable]` on the accessor | Yes |
| Ids | — | `GetterId`, `SetterId` on `KRPCProperty` | Yes: a shared id is a scan error (`Scanner.CheckProcedureIds`) |

Two other forms of property depart further:

* **Extension properties.** `GetX` and `SetX` are separate methods, each with its own `[KRPCProperty]`, so every feature is per accessor there:
  * Nullability can differ between `GetX` and `SetX`. `SetX` takes its value as a real parameter, which carries `[KRPCNullable]` itself, and `Nullable = true` on `SetX` is accepted and describes the void return value.
  * On `SetX`, `GameScene` and `SetterGameScene` both set the setter's scenes.
* **`KRPCPropertySetter` methods.** The operation setter takes `[KRPCNotStreamable]` and `[Obsolete]` on itself, as an accessor does, but `[KRPCRequiresMod]` on it is reported as having no effect. Its scenes come from `SetterGameScene` on the property.

## Form

Ruled 2026-12-11. A setting for both accessors goes on the property, once. A setting for one accessor goes on that accessor: a standalone attribute is placed on the accessor, and a `KRPCProperty` parameter has a `Getter` and a `Setter` variant, as the ids already do. An accessor's own setting applies in place of the property's.

| Feature | Both accessors | One accessor |
| --- | --- | --- |
| Nullability | `Nullable = true` or `[KRPCNullable]` on the property | Not allowed |
| Mod requirement | `[KRPCRequiresMod]` on the property | `[KRPCRequiresMod]` on the accessor |
| Game scenes | `GameScene` | `GetterGameScene`, `SetterGameScene` |
| Deprecation | `[Obsolete]` on the property | `[Obsolete]` on the accessor |
| Not streamable | `[KRPCNotStreamable]` on the property | `[KRPCNotStreamable]` on the accessor |
| Ids | Not allowed | `GetterId`, `SetterId` |

A `KRPCPropertySetter` method and the methods of an extension property are each one accessor, and take that accessor's settings on themselves. An extension property has no declaration of its own, so its two methods each carry their settings.

## Representation

Ruled 2026-12-11. The definitions hold each accessor's settings, and never a shared one. A shared declaration only saves a service author from writing the same setting twice. The scanner resolves it into each accessor, and nothing after the scan records whether two equal settings were written once or twice.

| Layer | Holds | Change |
| --- | --- | --- |
| Scanner | One `ProcedureSignature` per accessor, with its id, game scenes, mod requirement, deprecation and not streamable. There is no property signature | Resolve each setting in one order: the accessor's own, then the property's, then the inherited one |
| `KRPC.Services` | `PropertyInfo` holds the name, the type and the documentation, then an `AccessorInfo` for the getter and one for the setter, each with its own settings | None |
| servicedefs | The same `ServiceInfo` structures as JSON (`Definitions.ServicesJson`) | None |

The property's type and documentation are the two property-level fields, and both are one value by rule. Nullability is part of the type, which the getter's return value and the setter's argument share. `PropertyInfo` reads the type from the getter, and checks 1, 4 and 6 keep the setter's identical.

## Documentation

The API reference shows each setting once for a property. It shows one value when the two accessors agree, or the property has one accessor. When they differ it shows each accessor's value, after the accessor's name. A property whose two accessors take the same settings, the common case, reads as it does today.

| Field | Accessors agree | Accessors differ |
| --- | --- | --- |
| Game Scenes | `Flight` | `getter: Flight; setter: All` |
| Requires | `RemoteTech` | `setter: RemoteTech`, or `getter: RemoteTech; setter: RealAntennas` |
| Streamable | `No` | `Not when setting it`, as today |
| Multi-Tick | The note | `Setting it may take more than one game update to complete.`, as today |
| Deprecation warning | `Deprecated. <reason>` | `Deprecated (setter). <reason>`, one warning per deprecated accessor |

Each field leaves out an accessor whose value is the default: no mod, streamable, one tick, not deprecated. Game scenes name both accessors, as all game scenes is a value the reader needs to see. A field whose every value is the default is left out, as today. The Requires field compares each accessor with the service's own requirement, as it does for a procedure.

In `docgen/nodes.py`, `Property` takes each of these fields from both accessors through one helper. That helper replaces `_property_game_scenes` and `_property_note`. `Property` copies the mod requirement and the deprecation from the getter alone today, so a property with only its setter deprecated shows no deprecation. The templates render the value each field gives, as they do for game scenes now. The HTTP reference documents each accessor as its own endpoint, so each shows its own deprecation.

The accessor's name comes first, as a value can hold commas or "or" of its own, such as `getter: Flight, Editor; setter: All`.

## Clients

A client signals the deprecation of the accessor a program uses, with that accessor's reason. `clientgen` gives each accessor entry its own deprecation, from its procedure. It also gives the property one deprecation, set only when every accessor is deprecated for the same reason, for a language with one declaration for both accessors.

| Client | Accessors deprecated apart |
| --- | --- |
| Python, Lua, JavaScript at run time | Each accessor warns from its own procedure, as before |
| Python type stubs, C++, C-nano, Java | Each accessor is its own function, which carries its own mark |
| C# | `[Obsolete]` on the property when the accessors share it, else on each deprecated `get` or `set` |
| JavaScript modules | The property splits into `get` and `set` declarations, each with its own `@deprecated` |

The conformance tests `test_deprecated_accessor` and `test_deprecated_reason_of_accessor` cover it. A testee of a compiled client reads the accessor from the invoke's procedure name, `set_X` or `Class_set_X` for the setter.

## Changes

| | Change | Breaking for a service |
| --- | --- | --- |
| 1 | Report `[KRPCNullable]` on a property accessor as a scan error | Only for a service that has the ignored attribute |
| 2 | Allow `[KRPCRequiresMod]` on a property accessor and on a `KRPCPropertySetter` method, in place of the property's | No |
| 3 | Add `GetterGameScene`. `Engine.Throttle` then sets `GetterGameScene = GameScene.Flight` alone | No |
| 4 | Extension properties: require `GetX` and `SetX` to agree on nullability, and refuse `Nullable` on `SetX`, as its value parameter carries `[KRPCNullable]` | Only for a service whose two methods disagree |
| 5 | Extension properties: refuse `GetterGameScene` and `SetterGameScene`, as `GameScene` on the method sets that accessor's scenes | No, as no service sets them |
| 6 | Refuse `[KRPCNullable]` on the parameter of a `KRPCPropertySetter` method. The property sets the nullability, and the attribute is ignored today | Only for a service that has it |
| 7 | Deprecation: an accessor's `[Obsolete]` message applies in place of the property's. Today the property's applies | No |
| 8 | docgen: show the mod requirement and the deprecation per accessor when the two differ, through one helper for every field | No |
| 9 | clientgen: mark each deprecated accessor with its own reason | No |
| 10 | Report `[KRPCRequiresMod]` and `[KRPCNotStreamable]` on a `KRPCStruct` field or its accessors as having no effect, as a field is data and no RPC | Only for a service that has the ignored attribute |

`SetterGameScene` is not yet released, so items 3 and 5 are free to settle before it ships, in the pull request that adds it.

The general form goes in `doc/src/extending/attributes.rst`, in one place that the per-attribute entries link to.
