# C-nano: drop the service prefix from the `KRPC` service's names

**Status:** negative result (2026-12-11). The names keep the service part, as below.

C-nano names a definition `krpc_<Service>_<Name>`, and an enumeration value
`KRPC_<SERVICE>_<ENUM>_<VALUE>`. For the `KRPC` service the library prefix and the service name
are the same word, which reads as a typo:

```c
krpc_KRPC_WaitForPhase(conn, &tick, KRPC_KRPC_TICKPHASE_AFTERINPUT, true);
krpc_KRPC_GameScene_t scene;  // KRPC_KRPC_GAMESCENE_SPACECENTER
```

**Change.** clientgen leaves the service name out of every name in the `KRPC` service:

```c
krpc_WaitForPhase(conn, &tick, KRPC_TICKPHASE_AFTERINPUT, true);
krpc_GameScene_t scene;  // KRPC_GAMESCENE_SPACECENTER
```

* Procedures, classes, enumerations, structures, exceptions and their macros all lose the
  `KRPC_` service part. The header stays `krpc_cnano/services/krpc.h`.
* The library's own names are `snake_case` and its macros name no `KRPC` definition, so the
  short names meet none today. A later clash takes a trailing `_`, as in
  [client-name-escapes.md](client-name-escapes.md).
* Breaking for C-nano programs, with no deprecated aliases, as for the other 0.8 renames. The
  guide, the API reference, the doc examples and `functions.h` change with it.
* Other clients keep their names. Their service part is a namespace or a member, so it does
  not double the library prefix.

## Ruling

Not done. The cost outweighs a shorter name:

* **Breaking.** 0.8 has shipped with these names, so the 0.8 clean-break ruling does not cover
  them. Every server side function uses `krpc_KRPC_Expression_*` and `krpc_KRPC_Type_*`.
* **A second naming rule.** Today one rule, `krpc_<Service>_<Name>`, maps each C name to the API
  reference and to the other clients. The change adds a branch to every name `cnano.tmpl` builds,
  and to the C-nano cross-references in `cnano.py`.
* **A new clash.** With no service part, the `KRPC` members share `krpc_<X>_` with every service
  name: a service `Expression` with a procedure `Call` gives `krpc_Expression_Call`, as
  `KRPC.Expression.Call` would. The trailing `_` escape covers only library names.
* **The doubling is not C-nano's alone.** C# has `KRPC.Client.Services.KRPC` and C++
  `krpc::services::KRPC`.

The gain is about five columns a name, which matters most in the 76-column server side function
examples. Wrapping those lines is cheaper. The tick control design uses `krpc_KRPC_*`.
