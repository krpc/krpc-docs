# C-nano: drop the service prefix from the `KRPC` service's names

**Status:** proposal, 1.0. Before tick control, whose C-nano constructs use the new names.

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
