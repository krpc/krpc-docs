# Client reserved names

**Status:** done. The per-client techniques below and the
[service and type escapes](#service-and-type-escapes)
([client name escapes](../../issues/client-name-escapes.md)) merged in every client as
[PR #1413](https://github.com/krpc/krpc/pull/1413) (2026-11-24), and the C++ helpers kept clear of
the members beside them as [PR #1414](https://github.com/krpc/krpc/pull/1414). Keyword escaping
predates them.

How each client keeps a name from a service definition clear of the names the client itself uses:
its language's keywords, the library and standard types it names, the members of its base classes,
and the locals of its generated code. Names from two parts of a service definition are kept apart by
[client naming](client-naming.md).

## Approach

Two techniques, chosen per name:

* **Qualify the client's names.** A library, standard or runtime type is written from a root no
  service name can shadow, e.g. C++ `::std::string`. This changes no name a user sees.
* **Escape the service's name.** A service, type, member or parameter whose converted name the
  client cannot qualify, such as a keyword, a base class method or a local, takes a trailing `_`,
  e.g. `class_`.
  No source name ends in `_`, so an escaped name never meets another
  ([identifiers](service-definition-rules.md#identifiers)).

The scanner keeps no list of client names, as a new client or client feature can always add one.
See [what the rules guarantee](service-definition-rules.md#what-the-rules-guarantee). A new client
name takes a leading `_` where it can, and otherwise the client escapes the definition's name. A clash
that neither covers is a documented limitation, as [platform macros](#platform-macros) are.

Qualifying is preferred, as escaping renames a member. Parameters escape against the locals and
helper parameters of a generated function, and members against the client's base classes. C++, C#
and Java escape their reserved member names in every scope, so a name that worked in one scope is
renamed there too, such as a C++ procedure `Bind`. No bundled service has any of them.

The docs name an escaped member as the code does, through the same `Language` method. Parameter
names in docgen are not escaped yet, so the docs show `from` where Python takes `from_`.

## Per client

### C++

| Name | Technique |
| --- | --- |
| Library and standard types | Written from the global namespace: `::krpc::Connection`, `::krpc::RemoteService`, `::krpc::RemoteObject`, `::krpc::encoder::`, `::krpc::decoder::`, `::std::string`, `::std::int32_t` |
| Another service's type, and the current one's | In full, `::krpc::services::SpaceCenter::Vessel`, so a nested class named after a service cannot shadow it |
| Keywords | Escaped |
| Members named `bind` | Escaped, in every scope. A class with static methods has a static `bind` and a nested `Bound` class. A member name is snake case, so none is `Bound` |
| Types named `Bound` | Escaped, as `Bound_`, so a class `Bound` with static methods does not hold a class of its own name |
| Parameters named `connection` | Escaped, as the connection a static method takes. The locals `_args`, `_data`, `_result` and `_connection` are escaped too, though no parameter can take them since #1338 |
| A structure field named `other` | Compared through `this->`, so it does not read as the argument |

The docs keep the short spellings, `std::string`, through an unqualified `CppLanguage`. The generated
headers grow by 10 to 17%.

The helpers of an escaped member, such as `bind__stream` and `class__stream`, contain `__`, which
C++ reserves for the implementation. Keyword members have had such helpers since before these
escapes, and renaming them would rename shipped API, so they stay as they are.

### C-nano

Every generated function and type starts `krpc_<Service>_`, so of those only a function's own names
are at risk. A parameter name has no `_`, so none meets a library or nanopb name such as `krpc_`
or `pb_`. The generated macros start `KRPC_`, and an enumeration value macro names its service
first, so a service named as a macro prefix is escaped, see
[service and type escapes](#service-and-type-escapes).

| Name | Technique |
| --- | --- |
| Keywords of C and C++ | Escaped |
| Parameters named `connection`, `instance`, `procedureCall`, `returnValue`, `returnValueIsNull`, `NULL` | Escaped. The added parameters of a generated function, and the standard names it uses. The locals `_call`, `_arguments`, `_result`, `_stream` and the names `size_t`, `int32_t` and the like are escaped too, though no parameter can take them since #1338 |

### C#

| Name | Technique |
| --- | --- |
| Library and `System` types | `global::` throughout. The only `using` directives are the aliases `systemAlias` and `genericCollectionsAlias`, which a service name cannot shadow |
| The type specifications class | `_TypeSpecs`, a name no service type can take |
| Keywords | Escaped |
| Members named `Equals`, `GetHashCode`, `GetType`, `ToString`, `MemberwiseClone`, `Finalize`, `ReferenceEquals`, `CompareTo`, `GetObjectId`, `AddExceptionTypes` | Escaped, as members of `object`, `RemoteObject`, a structure or the service class |
| Members named `Bind`, `Bound` | Escaped, in every scope, as the static method and nested class of a class with static methods |
| A member named as the type that holds it, e.g. a procedure `Service` | Escaped, as C# allows no such member |
| Parameters named `connection`, `nameof` | Escaped. `_args` and `_result` are escaped too, though no parameter can take them since #1338 |
| Members in the conformance dispatch | Named through the same escape as the stubs |
| Structure fields in a server side function | The function compiler drops the trailing `_` of an escaped field, such as `Bound_`, before it names the field to the server |
| Structure constructor parameters | The field name in lower camel case, escaped, so a field `Class` gives `class_` |
| Types named `Service`, `ExtensionMethods`, `Bound` | Escaped, see [service and type escapes](#service-and-type-escapes). `Bound` as in C++ |

### Java

| Name | Technique |
| --- | --- |
| Library and `java.lang` types | In full: `krpc.client.Connection`, `com.google.protobuf.ByteString`, `java.lang.String`, `@java.lang.Override`. No imports |
| Keywords, and the literals `null`, `true` and `false` | Escaped. A parameter `NULL` converts to `null` |
| Members named `clone`, `compareTo`, `equals`, `finalize`, `getClass`, `getObjectId`, `hashCode`, `notify`, `notifyAll`, `toString`, `wait` | Escaped, as methods of `java.lang.Object` and the client's base classes |
| Members named `bind` | Escaped, as the static method of a class with static methods. A member name is lower camel case, so none is `Bound` |
| Types named `Bound` | Escaped, as in C++. The decoder maps `Bound_` back to the server's name |
| Getters and setters named after a method above | Escaped, so a structure field or property `Class` gives `getClass_()`. The same name in the docs and the conformance dispatch |
| Any name `com`, `java`, `krpc`, `org` | Escaped. A variable of a package's name obscures the package in every qualified name |
| Parameters named `connection` | Escaped. `_args` and `_data` are escaped too, though no parameter can take them since #1338 |
| Structure fields named `other`, `result` | Compared through `this.` |

### Python

The declaration stubs and the client's run-time service objects use the same names.

| Name | Technique |
| --- | --- |
| Imported names: `List`, `Optional`, `NamedTuple`, `Union`, `Callable`, `Event`, `RemoteEnum`, `RemoteFlags`, `DeclaredClass`, `DeclaredObject`, `deprecated` and the rest | Imported under private aliases, `_List`, `_Event`, `_DeclaredClass` |
| The type-checking aliases of the service's own types | `_type_<Name>`, apart from the import aliases |
| Builtins evaluated in a class body: annotations, `property`, `staticmethod`, `float("nan")`, `set()`, exception bases | Through `_builtins`, e.g. `@_builtins.property`, `_builtins.ValueError` |
| `krpc.limits` in default arguments | Through the alias `_limits` |
| Keywords | Escaped, for a service attribute and a type too, e.g. `conn.global_` and a class `None_` |
| Parameters named `self`, `cls` | Escaped, in the stubs and in the functions the client builds at run time |
| The names a run-time function is evaluated with | `Invoke`, `ParamTypes`, `ReturnType`, `DefaultArgument`. A snake case parameter has no upper case letter |

Members are not escaped. `KRPC.Type.int()`, `float()`, `bool()` and `Expression.set()` are shipped
names, and qualifying the builtins keeps them working.

An enumeration value named `mro` is escaped, in the stubs, the run-time client and the docs, as
`Enum` rejects the name. The other names `Enum` rejects start with `_`, which no value name can.

### Lua

| Name | Technique |
| --- | --- |
| Members named `is_a`, `class_of` | Escaped. The client checks argument types through these Penlight class methods |
| Parameters | Every parameter takes a trailing `_`, so none meets a name the generated function uses |

A member named `cast` or `catch` replaces those Penlight methods on its class. The client calls
neither, and `KRPC.Expression.cast` is a shipped name, so they are not escaped.

### JavaScript

The module declares the service for TypeScript, and the client builds the service at run time. Both
name members the same way.

| Name | Technique |
| --- | --- |
| The client's types the module imports: `Event`, `RemoteObject`, `RemoteEnum`, `RemoteService`, `ServerError` and the rest | Imported under an alias, `Event as _Event`, where the service defines a type of that name. A module with no such type is unchanged |
| A native error a mapped exception extends, `TypeError` or `RangeError` | Through `globalThis` where the service defines a type of that name |
| Another service's namespace | Aliased in the same way where the service defines a type of its name |
| Members named after a member of `Object.prototype`: `constructor`, `hasOwnProperty`, `isPrototypeOf`, `propertyIsEnumerable`, `toLocaleString`, `toString`, `valueOf` | Escaped, for service members, class members, enumeration values and structure fields, in the declarations, the run-time client and the docs |
| Static methods named `name`, `length` or `prototype` | Escaped as well, as properties of the class |
| Parameters | Not escaped, as a named argument takes the parameter's name |

`call`, `bind` and `apply` on a class are not escaped. `KRPC.Expression.call` is a shipped name,
and the client calls none of them on a class.

## Service and type escapes

Names a client puts beside a service or a type, where the client's name is public and fixed. Each
escape gives the definition's name a trailing `_`. Each client keeps a fixed list of the names, and
a native test checks the list against the class it comes from, so a new member of the connection
fails the test until it is listed. A list with more than one copy, in clientgen, a run-time client,
a native test or a conformance conventions file, is checked copy against copy by
`tools/krpctools/client_names_test.py`.

| Client | Name | Clash | Escaped as |
| --- | --- | --- | --- |
| Python | A service named as a public member of `Connection`: `close`, `stream`, `add_stream`, `add_event`, `run`, `compile`, `get_call`, `get_call_template`, `stream_update_condition`, `wait_for_stream_update`, `add_stream_update_callback`, `remove_stream_update_callback` | The service replaces the member on the connection | `conn.close_` |
| Python | A type `<Service>Connection` in its own service, e.g. `SpaceCenterConnection` | The generated module's connection type | `SpaceCenterConnection_`, in the module, on the service and in the docs |
| Lua | A service named as a connection method: `close`, `compile`, `get_call`, `get_call_template`, `run`, and Penlight's `is_a`, `class_of`, `cast`, `catch` | The service replaces the method on the connection | `conn.close_` |
| JavaScript | A service named as a member of `Connection` or `Object.prototype`, such as `close`, `addStream` or `toString` | The service replaces the member on the connection | `conn.close_` |
| JavaScript | A type named `Service`, `Server` or `ClientService` | The interfaces and namespace the module declares | `Service_` |
| C# | A service named as a member of `Connection` callable with no arguments: `Dispose`, `ConnectLocal`, `GetHashCode`, `GetType`, `ToString` | The member wins over the extension method | `conn.Dispose_()` |
| C# | A service named `ExtensionMethods` | Its accessor is a method of the generated class `ExtensionMethods` | `conn.ExtensionMethods_()` |
| C# | A type named `Service`, `ExtensionMethods` or `Bound` | The classes generated in each service's namespace, and the class a class with static methods nests | `Service_`. The function compiler maps the name back to the server's |
| C-nano | A service named as a prefix of the library's macros (`ERROR`, `CALLBACK`, `FAIL`, `RETURN`, `NULL`, `SET`, `SIZE` and the rest), of the generated macros (`CLASS`, `ENUMERATION`, `EXCEPTION`, `FIELD`, `IMPL`, `STRUCT`, `TYPE`) or of the build options (`FETCH`, `REGENERATE`) | An enumeration value macro `KRPC_<SERVICE>_<ENUM>_<VALUE>` names the service first, as the library's macros name their prefix | `KRPC_ERROR__<ENUM>_<VALUE>` |

Every list escapes more names than strictly clash, as no bundled service has any of them. The
C-nano library prefixes are checked against its sources, which a new macro prefix adds to.

The Python, Lua and JavaScript conformance testees name a service, a type and each member as their clients do,
and each client's conventions list its escapes for the driver.

A client that adds a public name beside a service or type adds a row here.

### Left open

The JavaScript package index exports each service the repository ships as a namespace, `export * as
<Service>`, beside the package's own exports, such as `Connection`, `Event` and `Stream`. A shipped
service of one of those names would clash. The index also declares the interface `Services`, which
`Connection` extends with a property per service, such as `spaceCenter`. A shipped service named as
a member of `Connection`, such as `Close`, would clash with that member there too. The index only
lists the repository's own services, and none clashes, so it is not escaped.

A JavaScript deprecation message names a static method without its escape, as the cref in the
reason does not say whether a method is static. A deprecated static method `Name` is reported as
`name`, where the client names it `name_`. Only the text of the message is affected.

The C-nano escape gives a macro a double underscore, `KRPC_ERROR__<ENUM>_<VALUE>`. C++ reserves an
identifier containing `__`, and the C-nano client also builds as C++. The escape keeps the trailing
`_` every client uses, and no compiler is known to define such a macro.

## Platform macros

An object-like macro rewrites any C or C++ identifier, after every technique above. `windows.h`
defines `near`, `far` and `interface`, and Arduino defines `HIGH`, `LOW` and `PI`. The C standard
headers define some too, such as `errno` and `EOF`. A member or parameter named after one fails to
compile where the header is included. Neither the scanner nor clientgen can know every
platform's macros, so this is left open.

## Tests

`tools/TestServer/src/TestServiceNames.cs` adds `TestService` classes named after the library types,
members named after the base class methods and builtins, an enumeration with a value `Mro`, a class
with static methods and members named `Bind` and `Bound`, and methods whose parameters are named after
the reserved names a parameter can take. Each client's build compiles the generated code, the conformance testees
included. A krpctools test runs the generated Python module, whose class bodies run on import. Each
client's change was checked against the old generator, which fails on the fixtures.
