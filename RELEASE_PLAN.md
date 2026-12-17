# Release plan

The authoritative list of work, by release or not scheduled. Each item is an issue in
[issues/](issues/) or a design in [design/](design/), done as pull requests on
[`krpc/krpc`](https://github.com/krpc/krpc). Every issue and design has a row here.
The GitHub issue tracker is for public bug reports; the few items that started there keep their
GitHub issue.

✅ done · 🚧 in progress or partly done · ⬜ not started · ⛔ blocked

The **Issue** column says what tracks the item:

* A link into [issues/](issues/): the issue, done as one or more PRs, which the column then lists.
* `#N`: a GitHub issue, with the release given here.
* `#N`, then a **bold action**: a GitHub issue that needs that change.
* `PR #N`: no issue, the pull request tracks the work.
* —: no issue, the design doc in the last column tracks the work.

Finished items are collapsed under **Done** in each section.

| | Release | Theme | Progress |
| --- | --- | --- | --- |
| ✅ | [0.7](#07-server-side-functions-streams-and-events-service-improvements) | Server-side functions, streams and events, protocol additions, service improvements | Tagged 2026-10-21 |
| ✅ | [0.8](#08-single-connection-client-codegen-then-client-conformance-and-thread-safety) | Single connection, client codegen, then client conformance testing and thread safety | Released 2026-11-20; both vcpkg ports merged 2026-11-21 |
| ⬜ | [0.9](#09-inheritance-the-go-and-rust-clients-operations) | Inheritance, the Go and Rust clients, operations in place of yielding calls, and fixes, for the clients and KSP | All 55 items done, the last merged 2026-12-17; ready to release |
| ⬜ | [1.0](#10-synchronization-stable-interfaces-then-the-release-trains-split) | Synchronization: tick control and reverse streams line client work up with the game's ticks. Also stable interfaces, function release, breaking client fixes and the mod tests, then the release trains split | 0 of 10 done; release trains, tick control and the mod tests in progress |

## 0.7: server-side functions, streams and events, service improvements

Everything merged since v0.6.0, PRs #1015 to #1163 on milestone 0.7.0. Tagged 2026-10-21.

<details>
<summary>Done (41)</summary>

### Protocol and server

| | Feature | PRs | Design doc |
| --- | --- | --- | --- |
| ✅ | Protocol version 1 in the handshake, with version 0 served as 1 | #1162 | [protocol/protocol-version.md](design/protocol/protocol-version.md) |
| ✅ | Server-side functions | #1124 to #1130 | [server-side-functions/server-side-functions.md](design/server-side-functions/server-side-functions.md) |
| ✅ | Stream and event improvements: refcounting, invalidation | #1122, #1108, #1109 | [protocol/stream-and-event-improvements.md](design/protocol/stream-and-event-improvements.md), superseding [protocol/stream-refcounting.md](design/protocol/stream-refcounting.md) and [protocol/stream-invalidation.md](design/protocol/stream-invalidation.md) |
| ✅ | Stream freezing removed | #1118 | [protocol/stream-freezing-removal.md](design/protocol/stream-freezing-removal.md) |
| ✅ | Extension members | #1077 | [protocol/extension-members.md](design/protocol/extension-members.md) |
| ✅ | Structure types | #1066, #1067 | [protocol/struct-types.md](design/protocol/struct-types.md) |
| ✅ | Nullable values, incl. inside structures and collections | #1017, #1091 | [protocol/nullable-values.md](design/protocol/nullable-values.md), [protocol/nested-nullable-values.md](design/protocol/nested-nullable-values.md) |
| ✅ | Object lifetime and removal | #1051, #1072, #1120 | [object-lifetime.md](design/object-lifetime.md) |
| ✅ | Physics tick synchronization (tick hold, stopgap for #251), auto-pilot update timing | #1070 | [synchronization/tick-hold.md](design/synchronization/tick-hold.md), [synchronization/update-timing.md](design/synchronization/update-timing.md) |
| ✅ | Local socket transport | #1065 | [protocol/local-transports.md](design/protocol/local-transports.md) |
| ✅ | More communication protocols; local sockets landed in 0.7, gRPC moved to #1187 | [#899](https://github.com/krpc/krpc/issues/899) | [protocol/local-transports.md](design/protocol/local-transports.md) |
| ✅ | Definition ordering | #1044 | [protocol/definition-ordering.md](design/protocol/definition-ordering.md) |
| ✅ | RPCs deprecated in 0.6.0 removed | #1140 | — |
| ✅ | Game state and scene handling (no game loaded, scene checks, scene loads) | #1041, #1119, #1121, #1131 | — |
| ✅ | Client optimization, benchmark suite | #1056, #1052 | [build-tools/benchmarks.md](design/build-tools/benchmarks.md) |
| ✅ | Get object id helper in every client | #1160 | — |
| ✅ | Cnano client TCP/IP | #1055 | — |
| ✅ | Lua 5.1 to 5.4, lua-protobuf, `socket.unix` on Windows | #1142 | [build-tools/lua-5.4-and-lua-protobuf.md](design/build-tools/lua-5.4-and-lua-protobuf.md), [build-tools/lua-socket-unix-on-windows.md](design/build-tools/lua-socket-unix-on-windows.md) |

### Services

| | Feature | PRs | Design doc |
| --- | --- | --- | --- |
| ✅ | Debug service, force RPCs, `SetFlight` teleport fix | #1033, #1146, #1158 | [services/debug-service.md](design/services/debug-service.md) |
| ✅ | Editor scene API, matched to `Vessel` and `Flight` | #1038, #1059, #1064, #1153 | [services/editor-scene-api.md](design/services/editor-scene-api.md), [services/editor-vessel-center-of-mass.md](design/services/editor-vessel-center-of-mass.md) |
| ✅ | Value classes and tuples returned as structures | #1132, #1148 | [services/struct-adoption-audit.md](design/services/struct-adoption-audit.md) |
| ✅ | UI: code-built controls, layout and widgets | #1040 | [services/ui-controls-and-layout.md](design/services/ui-controls-and-layout.md), [services/ui-widget-gap-audit.md](design/services/ui-widget-gap-audit.md) |
| ✅ | Drawing: map view, editor, tracking station, primitives, navball markers | #1115, #1116, #1037 | — |
| ✅ | Orbits from state vectors, expanded orbit API | #1046, #1087 | [services/orbits-from-state-vectors.md](design/services/orbits-from-state-vectors.md), [services/orbit-position-and-velocity.md](design/services/orbit-position-and-velocity.md) |
| ✅ | Buoyancy | #1103 | [services/buoyancy.md](design/services/buoyancy.md) |
| ✅ | Precision mode, RCS force and torque | #1082, #1080 | — |
| ✅ | Time warp in the space center and tracking station | #1145 | — |
| ✅ | Name tags from KSPCommunityPartModules or kOS (#829) | #1155 | [services/kos-nametag-shared-module.md](design/services/kos-nametag-shared-module.md) |
| ✅ | Infernal Robotics servo deduplication | #1154 | — |
| ✅ | RealFuels support | #1039 | — |
| ✅ | Plus many smaller SpaceCenter additions and fixes | — | — |

### Build and tools

| | Feature | PRs | Design doc |
| --- | --- | --- | --- |
| ✅ | Windows build and test in CI | #1058, #1060 | — |
| ✅ | KSP version compatibility code removed | #1048 | — |
| ✅ | Package metadata and release process cleanup | #1015 | — |
| ✅ | Culture analyzers | #1133 | [build-tools/culture-analyzers.md](design/build-tools/culture-analyzers.md) |
| ✅ | ruff and pyright replace pylint, black and mypy | #1134, #1135 | — |
| ✅ | Build tools and dependencies updated, sphinx-csharp 1.0.0 | #1139, #1159, #1163 | — |
| ✅ | Doc examples checked, client API docs match the stubs, link checker | #1141, #1151, #1156 | — |
| ✅ | Generated client files named after their service, C/C++ header includes | #1149, #1150 | — |
| ✅ | In-game test waits, buildifier as a test | #1147, #1152 | — |
| ✅ | Changelogs grouped by topic | #1157 | — |

</details>

## 0.8: single connection, client codegen, then client conformance and thread safety

One connection per client in place of separate RPC and stream connections, on protocol version 2,
with client behavior set by a runtime specification and checked by a conformance suite across every
client. A hard break: clients older than 0.8 cannot connect to a 0.8 server.

Released as v0.8.0 on 2026-11-20, PRs on milestone `ksp-v0.8.0`.

### Features

<details>
<summary>Done (34)</summary>

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ✅ | Single connection: RPC and stream connections merged | [#1174](https://github.com/krpc/krpc/issues/1174), fixed by #1219 | [protocol/single-connection.md](design/protocol/single-connection.md) |
| ✅ | Protocol version 2, with the single connection | Part of the single connection issue, #1219 | [protocol/protocol-version.md](design/protocol/protocol-version.md) |
| ✅ | Procedure ids derived from names, with protocol version 2 | [#1196](https://github.com/krpc/krpc/issues/1196), fixed by #1265 | [protocol/procedure-ids.md](design/protocol/procedure-ids.md) |
| ✅ | Request ids (phase 1), on the single connection branch | [#1175](https://github.com/krpc/krpc/issues/1175), fixed by #1219 | [protocol/request-ids.md](design/protocol/request-ids.md) |
| ✅ | Client codegen: the exception mapping and the service list, generated | #1172 | [client-codegen.md](design/client-codegen.md) |
| ✅ | Client conformance tests and runtime specification | [#1123](https://github.com/krpc/krpc/issues/1123), fixed by #1220 | [client-conformance/](design/client-conformance/README.md) |
| ✅ | Client thread safety: define and document what is thread-safe | [#427](https://github.com/krpc/krpc/issues/427), fixed by #1225 | — |
| ✅ | C-nano: every transport compiled in, chosen at run time, so vcpkg ships them all; a custom transport is a table of functions | [#1176](https://github.com/krpc/krpc/issues/1176), fixed by #1275 | [cnano-transports.md](design/cnano-transports.md) |
| ✅ | Streams of calls and server side functions that return no value, run for their side effects | [#1198](https://github.com/krpc/krpc/issues/1198), fixed by #1272 | — |
| ✅ | Lua and C-nano: compile and run server side functions built with the expression API, which the internal `KRPC` procedures left them without | [#1267](https://github.com/krpc/krpc/issues/1267), fixed by #1297, C-nano in #1295 | — |
| ✅ | `GetStatus` returns a kRPC struct in place of the `KRPC.Status` protobuf message | [#1197](https://github.com/krpc/krpc/issues/1197), fixed by #1244 | — |
| ✅ | DockingCamera on the public Docking Camera (KURS) release; with the LIDAR deprecation, supersedes #674 | [#1232](https://github.com/krpc/krpc/issues/1232), fixed by #1264 | [services/dockingcam-lidar-tests.md](design/services/dockingcam-lidar-tests.md) |
| ✅ | Deprecate LIDAR in favor of `SpaceCenter.RaycastDistance`, and raycasts ignore trigger colliders; makes #1181 moot | [#1233](https://github.com/krpc/krpc/issues/1233), fixed by #1263 | [services/dockingcam-lidar-tests.md](design/services/dockingcam-lidar-tests.md) |
| ✅ | C#: target .NET Standard 2.0 in place of .NET Framework 4.7.2 | [#1230](https://github.com/krpc/krpc/issues/1230), fixed by #1274 | [csharp-client-targets.md](design/csharp-client-targets.md) |
| ✅ | C#: import the NuGet packages with rules_dotnet's `nuget_repo`, one target per package for every framework; straight after #1230 | [csharp-nuget-repo.md](issues/csharp-nuget-repo.md), done by PR [#1294](https://github.com/krpc/krpc/pull/1294) | [csharp-client-targets.md](design/csharp-client-targets.md) |
| ✅ | Java: publish the client to Maven Central | [#1231](https://github.com/krpc/krpc/issues/1231), fixed by #1276 | — |
| ✅ | Flags enumerations, for `SpaceCenter.MapFilter`, with conformance tests; breaking for `MapFilterType.All` | [krpc-enum-flags.md](issues/krpc-enum-flags.md), done by PR #1311 | — |
| ✅ | Flags enumerations in server side functions: `Expression.Not`, and the Python and C# compilers' operators | [krpc-enum-flags-functions.md](issues/krpc-enum-flags-functions.md), done by PR #1313 | — |
| ✅ | RealAntennas: link budget and targeting on `Antenna`, data rates on `CommLink`; `Parts.Antennas` lists one entry per transmitter module | [real-antennas.md](issues/real-antennas.md), done by PR #1320 | [services/real-antennas.md](design/services/real-antennas.md) |
| ✅ | Trajectories service; a PR from an outside contributor | PR #1253 | [services/trajectories-service.md](design/services/trajectories-service.md) |
| ✅ | MechJeb2 service, ported from Genhis' KRPC.MechJeb 0.7.1 to MechJeb 2.15; service id 14 by #1329. The follow-ups are not scheduled | [#288](https://github.com/krpc/krpc/issues/288), fixed by #1326 | [services/mechjeb.md](design/services/mechjeb.md) |
| ✅ | Kerbal Engineer Redux service: impact, suicide burn, staged simulation in flight and the editor, burn times, rendezvous angles; service id 15 by #1329 | [#288](https://github.com/krpc/krpc/issues/288), fixed by #1327 | [services/kerbal-engineer-redux.md](design/services/kerbal-engineer-redux.md) |
| ✅ | SCANsat service: coverage, readouts, anomalies, scanners, maps; service id 16 by #1329. Phase 2 is not scheduled | [mod-integrations-index.md](issues/mod-integrations-index.md), done by PR #1328 | [services/scansat.md](design/services/scansat.md) |
| ✅ | Raster Prop Monitor service: persistent variables, variable reads, monitor pages, buttons, text and images, script-drawn displays, camera views | [#424](https://github.com/krpc/krpc/issues/424), fixed by #1335; [#375](https://github.com/krpc/krpc/issues/375) | [services/raster-prop-monitor.md](design/services/raster-prop-monitor.md) |
| ✅ | Client name collisions: the clashing `ConfigNode` methods removed, a contract for client naming, and the scanner rule for member keys, compared case-insensitively | [#1237](https://github.com/krpc/krpc/issues/1237), done by #1261, #1273, #1338 | [protocol/service-definition-rules.md](design/protocol/service-definition-rules.md), [protocol/client-naming.md](design/protocol/client-naming.md) |
| ✅ | Python: build every service from the server's definitions, with generated declarations for type checking; removes `use_pregenerated_stubs` and replaces the Python part of #1195. Phases 1 to 2b, and three phase 3 follow-ups: typed function compiler, `definitions` and `declarations` conformance profiles, pyright on the generated modules. The other follow-ups are not scheduled | [python-declarations.md](issues/python-declarations.md), done by PRs #1298, #1302, #1303, #1304, #1305, #1306, #1307 | [python-declarations.md](design/python-declarations.md) |
| ✅ | Server side functions: `Match` and `Switch` statements, before the JavaScript compiler's statements; then Python `match` | [switch-statements.md](issues/switch-statements.md), done by PRs #1334, #1337 | [server-side-functions/switch.md](design/server-side-functions/switch.md) |
| ✅ | Scanner errors disable only the broken members, listed in a problems window with the mods the mod integration framework disabled and the RPCs a missing member breaks. The KSA side waits for a 0.8 core | [#1227](https://github.com/krpc/krpc/issues/1227), fixed by #1345 | [server/partial-loading.md](design/server/partial-loading.md), [server/problem-reporting.md](design/server/problem-reporting.md) |
| ✅ | Mod integration framework, refactoring first: one registry in `service/` for the services and mods, a build macro, test helpers in krpctools, one binding layer, `ModAPI` loaded at startup, `RequiresMod` in place of `CheckAPI`, tested mod versions in the docs. Phases 1 and 2 in #1340, 3 and 4 in #1341, 5 to 7 in #1342 | [mod-integration-framework.md](issues/mod-integration-framework.md), done by PRs #1340, #1341, #1342 | [services/mod-integration-framework/](design/services/mod-integration-framework/README.md) |
| ✅ | JavaScript client for the browser and Node.js, on WebSockets: calls, streams, events, server side functions and a compiler from JavaScript functions, TypeScript declarations, docs, npm publishing. The follow-ups are not scheduled | PR #1346 | [javascript-client.md](design/javascript-client.md) |
| ✅ | Name case conversion: one specified algorithm per case style, followed and tested by every client, so `UInt64` is `uint64` and Java enumeration constants match the docs. Breaking renames. Phases 1 to 3 in #1339, phase 4 dropped, phase 5 in #1346 | PRs #1339, #1346 | [protocol/name-case-conversion.md](design/protocol/name-case-conversion.md) |
| ✅ | Server update loop: transport threads, a wait policy from measured turnarounds in place of the receive timeout, a per-frame budget, presets for the rate settings, read-ahead for pipelining on the server; supersedes raising the default receive timeout and per-client receive patience. Settings renamed, breaking. The KSA server follows with a 0.8 core | PR #1376 | [synchronization/update-loop.md](design/synchronization/update-loop.md) |
| ✅ | MechJeb2 service overhaul, after the minimal port in #1326: the window layout as a clean break with a migration guide, the 0.8.0 changelog against KRPC.MechJeb 0.7.1, the inherited defect fixes, members from KRPC.MechJeb #29, the MechJeb 2.15 windows and a tutorial. What it left out is listed in the design doc; phase 9 is undecided | PR #1382 | [services/mechjeb.md](design/services/mechjeb.md#phases) |
| ✅ | HTTP gateway: JSON calls on one permanent server-side session, with kebab case REST paths built from `GetServices`, the docgen HTTP reference, an OpenAPI document, allowed origins and CORS set in the server window (phases 1 to 3b); WebSockets connections checked against the allowed origins too, `localhost` by default. Phases 4 and 5 are not scheduled | PRs #1391, #1392 | [protocol/http-gateway.md](design/protocol/http-gateway.md) |

</details>

### Merged

<details>
<summary>Done (59)</summary>

| | Item | PRs | Design doc |
| --- | --- | --- | --- |
| ✅ | Rails warp limit matches the game's in flight (fixes #1164) | #1167 | — |
| ✅ | Math and units rendered in the service docs | #1169 | [build-tools/doc-math.md](design/build-tools/doc-math.md) |
| ✅ | Docs restructured into User Guides, Clients and Developer Guide (fixes #1050) | #1170 | [build-tools/doc-structure.md](design/build-tools/doc-structure.md) |
| ✅ | Build and CI: krpctest changelog on release, vcpkg caches, `KRPC_TEST_` variables, CI version sha, nanopb download | #1165, #1166, #1168, #1171, #1173 | — |
| ✅ | Autopilot with large planes (fixes #526) | #1191 | [autopilot/aero-extension.md](design/autopilot/aero-extension.md) |
| ✅ | Client API docs: XML doc crefs to exceptions, checked docs in every client (fixes #1183) | #1185 | [build-tools/doc-crefs-to-exceptions.md](design/build-tools/doc-crefs-to-exceptions.md) |
| ✅ | Bazel sandbox in CI, in the processwrapper sandbox, and a slimmer build image | #1184 | — |
| ✅ | Refuse an enumeration default the enumeration does not declare | #1192 | — |
| ✅ | Compare stream values by their encoding | #1199 | — |
| ✅ | Client guides restructured, one guide per client; developer documentation brought up to date (fixes #427) | #1225 | — |
| ✅ | New logo, README refresh, license fixes | #1221 | — |
| ✅ | Build and CI: Python autodoc timeout, Lua lint in CI, doc serve staging, third-party C++ disk cache, vcpkg cache per runner image | #1208, #1218, #1224, #1226, #1229 | — |
| ✅ | Events from `AddEvent` are edge triggered | #1234 | — |
| ✅ | Quieter server logging, with the client named in log lines (fixes #1180) | #1235 | — |
| ✅ | Adaptive rate control keeps the configured max. time per update (fixes #1236) | #1250 | — |
| ✅ | Compiled delegates for reflected members | #1251 | — |
| ✅ | Internal procedures for the `KRPC` service's stream, event and function plumbing, hidden from stubs and docs | #1269 | — |
| ✅ | Conformance: the `threads` profile renamed `concurrency`, before the JavaScript client | #1270 | [javascript-client.md](design/javascript-client.md) |
| ✅ | Build and CI: changelog fragments and PR hints, merge queue, CI hardened against flaky downloads, docs build on Windows (fixes #1259), run-ksp follows the current log | #1239, #1240, #1242, #1254, #1260, #1268 | — |
| ✅ | Lua: `nil` for null values, and a `nil` argument no longer drops the ones after it | #1278 | — |
| ✅ | Python: `isinstance` and `issubclass` with a class reached through a connection | #1279 | [static-method-binding.md](design/static-method-binding.md) |
| ✅ | Build and CI: versions dropped from the Java guide's `javac` example, flaky Python client tests listed | #1238, #1246, #1248 | — |
| ✅ | C++ and C-nano clients and the Arduino library licensed under MIT | #1281 | — |
| ✅ | C#: each target built for the framework that runs it | #1283 | — |
| ✅ | Client design pages on the docs site; guides corrected on when a stream ends and a connection stays open | #1287 | — |
| ✅ | Conformance: `Rate` testee command renamed `GetRate`, `TestService2` and `ConformanceService` definitions shipped in krpctools, more flaky tests listed | #1282, #1284, #1288 | — |
| ✅ | Build and CI: service imports sorted in generated Python stubs, tool package tests started once the Python client is built | #1292, #1293 | — |
| ✅ | C# tools: System.CommandLine and System.Text.Json replace NDesk.Options and Newtonsoft.Json; `krpc-testserver` and `krpc-servicedefs` reject unknown options, service definitions written in a fixed order | #1296 | — |
| ✅ | Python: an `RPCError` for a server error naming a class that is not an exception, and a deprecated procedure keeps its signature | #1300, #1301 | — |
| ✅ | Conformance: run Python's `:conformance-base` with no stubs, as it loads them today; first phase of the Python declarations work | #1298 | [python-declarations.md](design/python-declarations.md) |
| ✅ | `Accessor.Constructor`: a compiled delegate calling a constructor found by its parameters | #1308 | — |
| ✅ | TestingTools: `LoadSave` adds the scenario modules a test save lacks | #1309 | — |
| ✅ | Rate limited streams keep to their rate when physics ticks run in bursts | #1310 | — |
| ✅ | Client guides: a Values section with each language's types, holding flags enumerations and Lua null values | #1312 | — |
| ✅ | B9PartSwitch, Near Future Solar and TweakScale Rescaled support, with in-game tests; `PartField` runs the right-click menu's callbacks, `Part.Cost` adds module costs | #1314 | [services/mod-compat-test-coverage.md](design/services/mod-compat-test-coverage.md) |
| ✅ | Conformance: more flaky tests listed in Python and C++ | #1315 | — |
| ✅ | In-game tests: install a mod zip whose folder sits at the archive root, with no `GameData` | #1316 | — |
| ✅ | Start the remaining servers when one fails to start, and name each that failed | #1330 | — |
| ✅ | Build and CI: the build tooling tests grouped in `//tools/build:test` | #1331 | — |
| ✅ | A new install starts with a running default server: no `settings.cfg` shipped, missing or unreadable settings keep their defaults, auto-start on; a wider server window; "One RPC per update" removed, breaking; getting started guide refreshed. KSA follows | #1349 | — |
| ✅ | Client guides: the Values section names each language's own values, not the kRPC types | #1351 | — |
| ✅ | User guides for parts and staging, vectors and rotations, streams and events, scenes and saves, and time warp; the guides page regrouped | #1354 | — |
| ✅ | Docs: JavaScript examples highlighted, and a JavaScript tab in the tutorials and reference frames guide; the clients as logo cards; the supported mods list moved to a Mods user guide | #1356, #1364, #1365, #1372 | — |
| ✅ | Docs: code wrapped at 76 columns, checked for the C, C++, Python, Lua and JavaScript examples; C#, Java and Arduino are wrapped by hand, see [doc-example-formatters.md](issues/doc-example-formatters.md) | #1358 | — |
| ✅ | Doc examples run in game in every language, fixed where they drifted; the tutorials fly stock craft, a docking tutorial in every language. Phase 7, the `extending/` clients, is not scheduled | #1375 | [build-tools/doc-examples-in-game.md](design/build-tools/doc-examples-in-game.md) |
| ✅ | SpaceCenter tested with Kopernicus, Real Solar System, Realism Overhaul and Procedural Parts: a root star not named `Sun` no longer throws, `SurfaceGravity` is GM/R² | #1359 | [mod-integrations-index.md](issues/mod-integrations-index.md) |
| ✅ | A new install also starts a WebSockets server, on port 50001, the JavaScript client's default | #1371 | — |
| ✅ | Auto-pilot: follows a moving target through a gravity turn, clears the flexible-craft latch after staging, and smooths a reference frame change | #1373 | — |
| ✅ | Client conformance: the small fixes to the expected failures, malformed results refused in every client, and the tests a language cannot carry out listed as unsupported | #1377 | [client-conformance/](design/client-conformance/README.md) |
| ✅ | Dependency manifest `tools/deps/deps.toml` with an update tool and a check of every pin, and the dependencies updated for 0.8; replaces `//tools/build/dotnet:versions-test` | #1378 | — |
| ✅ | Release: publish the KSP mod on SpaceDock from a release script | #1368 | — |
| ✅ | In-game tests: wait on game time, read compared values in one held tick, forces through `Debug.AddForce` | #1381 | — |
| ✅ | Build and CI: a moderate timeout for the Python lock file check, an older ccache restored on a key miss, the pipelining drop test waits for the disconnect | #1357, #1379, #1380 | — |
| ✅ | SpaceCenter: the crew roster, inactive kerbals and when they return, a kerbal's experience level, and the SAS modes a vessel allows; `OnMission` no longer inverted, `GetKerbal` searches the whole roster. The follow-ups are not scheduled | #1384 | — |
| ✅ | Server window: added servers named "Server", "Server 2" and so on, expanded servers remembered, a server's client count in its header | #1385, #1388 | — |
| ✅ | MechJeb2: setting `OperationAdvancedTransfer.PeriapsisHeight` keeps the departure search running | #1390 | [services/mechjeb.md](design/services/mechjeb.md) |
| ✅ | In-game tests: the Munsplorer's ascent hold limit restored to 1, after #1373 | #1389 | — |
| ✅ | Build and CI: the doc test jobs sped up, clang-tidy over the doc examples in a job of its own | #1393 | — |
| ✅ | Release: Arduino library includes rewritten, npm staged publishing with 2FA, the release guide, the v0.8.0 release, and the script fixes found making it | #1387, #1394, #1395 | — |

</details>

### Fixes and smaller items

<details>
<summary>Done (45)</summary>

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| ✅ | Close a WebSockets connection whose frame is too large | #1193 | — |
| ✅ | Codec and clientgen fixes: bytes default arguments in generated code, a C# nullable enum return, a C++ short tuple | #1194 | [client-conformance/](design/client-conformance/README.md) |
| ✅ | `RemoveStream` and `SetStreamRate` take a `Stream`; resolved the other way, streams and events encoded as bare stream ids | [#1178](https://github.com/krpc/krpc/issues/1178), fixed by #1266 | — |
| ✅ | `KerbalAlarmClock.Alarm.PlaySound` has no effect | [#1179](https://github.com/krpc/krpc/issues/1179), fixed by #1262 | [services/kac-remotetech-tests-and-api.md](design/services/kac-remotetech-tests-and-api.md) |
| ✅ | DockingCamera log spam | [#1180](https://github.com/krpc/krpc/issues/1180), fixed by #1235 | [services/dockingcam-lidar-tests.md](design/services/dockingcam-lidar-tests.md) |
| ✅ | Fail a call with an invalid argument position: past the last parameter, or two arguments at one position; breaking | #1290 | — |
| ✅ | Strict argument decoding: fail a call with an argument the server cannot decode in full, each call failing on its own; breaking | #1280 | — |
| ✅ | Publish the bundled TestServer and ServiceDefinitions for every platform, so `krpc-conformance` and `servicedefs` run on Windows; the TestServer ships only in krpctools, as `krpc-testserver` | [#1228](https://github.com/krpc/krpc/issues/1228), fixed by #1271 | [ksa/build-and-test-tools.md](design/ksa/build-and-test-tools.md), "Service definitions" |
| ✅ | Run clang-format and clang-tidy over every C and C++ source | [#1177](https://github.com/krpc/krpc/issues/1177), fixed by #1277 | — |
| ✅ | C++: hold the client strongly, so objects never dangle, add `close()`, and take the client by reference in the public API; breaking | #1285, #1286 | — |
| ✅ | Clients: scope streams and events with each language's scoping construct, with a conformance test for events; removes Python's `Client.stream`, breaking | #1291 | — |
| ✅ | Documentation crefs use the C# service name | [#1188](https://github.com/krpc/krpc/issues/1188), fixed by #1243 | — |
| ✅ | Client disconnect during a yielding call stops the server on .NET | [#1189](https://github.com/krpc/krpc/issues/1189), fixed by #1249 | — |
| ✅ | Server window does not resize to fit its content | [#1186](https://github.com/krpc/krpc/issues/1186), fixed by #1247 | — |
| ✅ | Publish wheels for krpc and krpctools, in place of sdists | #1289 | — |
| ✅ | Lua API docs on sphinx-lua-ls, when luadomain breaks on a Sphinx bump | [#1202](https://github.com/krpc/krpc/issues/1202), fixed by #1252 | — |
| ✅ | Move krpctest into krpctools, as a game-agnostic in-game test runner | PR #1299 | [build-tools/krpctest-in-krpctools.md](design/build-tools/krpctest-in-krpctools.md), [ksa/build-and-test-tools.md](design/ksa/build-and-test-tools.md) |
| ✅ | Audit how each client binds static methods and streams to a connection: Python by #1302; a generated `Bind` for classes with static methods in C#, Java and C++, Java `addStream` and `getCall` taking only a static method's arguments | [#1195](https://github.com/krpc/krpc/issues/1195), fixed by #1321 | [static-method-binding.md](design/static-method-binding.md) |
| ✅ | Deprecation signals for every member kind in every client; members inherit their container's deprecation | [deprecation-all-members.md](issues/deprecation-all-members.md), done by PR #1322 | — |
| ✅ | DockingCamera: `Camera.Image` becomes a method taking an image format, PNG or JPEG, and a JPEG quality; breaking | [dockingcam-image-format.md](issues/dockingcam-image-format.md), done by PR #1317 | — |
| ✅ | SpaceCenter: setting the IVA camera mode waits for the crew after a launch, stays in IVA when already there, and throws for an uncrewed vessel | [camera-iva-mode-setter.md](issues/camera-iva-mode-setter.md), done by PR #1318 | — |
| ✅ | In-game tests for Firespitter, KerbalActuators and Procedural Fairings, the last mod compatibility gap | [mod-compat-tests.md](issues/mod-compat-tests.md), done by PR #1319 | [services/mod-compat-test-coverage.md](design/services/mod-compat-test-coverage.md) |
| ✅ | Lua: `platform.sleep` calls `socket.sleep` in place of a busy-wait to whole seconds, and is deprecated; the doc examples call `socket.sleep` | [lua-platform-sleep.md](issues/lua-platform-sleep.md), done by PR #1323 | — |
| ✅ | Clients: `Connection` for the entry point in every client, with `Transport` for the layer under it and `Remote<Kind>` for the generated bases; breaking | [client-class-names.md](issues/client-class-names.md), done by PR #1332 | — |
| ✅ | Clients: one shape for errors, with a `RemoteError` base and a subclass per category; type ids (E0) in #1324; breaking | [client-errors.md](issues/client-errors.md), done by PR #1333 | [client-errors.md](design/client-errors.md) |
| ✅ | Server side functions: name types, exceptions and fields by id, and the C-nano examples with them | [function-api-by-id.md](issues/function-api-by-id.md), done by PR #1336 | [client-errors.md](design/client-errors.md#type-ids) |
| ✅ | Scanner rules for service and type names: unique case-insensitively, and no type named as its service. The parameter and enumeration value name rules by #1338; the C++ client keeps its helpers apart in place of a helper key rule | [clientgen-qualified-names.md](issues/clientgen-qualified-names.md), done by PRs #1324, #1325, #1338 | [protocol/service-definition-rules.md](design/protocol/service-definition-rules.md) |
| ✅ | RealChute: `test_deploy_and_cut` timed out waiting for the cut state. A race in the test between RC_stack's two canopies, not a regression | [realchute-cut-regression.md](issues/realchute-cut-regression.md), done by PR #1344 | — |
| ✅ | Testing tools: `--load-craft` launches with the craft's default crew, in place of none | [testing-tools-load-craft-crew.md](issues/testing-tools-load-craft-crew.md), done by PR #1340 | — |
| ✅ | SpaceCenter: `Vessel.Name`, `EditorVessel.Name` and `EditorVessel.Description` return the display text, in place of a localization key for stock craft | [vessel-name-localization.md](issues/vessel-name-localization.md), done by PR #1343 | — |
| ✅ | Clients: call templates, a call with no instance or arguments for `CallWithArguments`, which now requires one; breaking | [call-with-arguments-template.md](issues/call-with-arguments-template.md), done by PR #1352 | [server-side-functions/call-templates.md](design/server-side-functions/call-templates.md) |
| ✅ | Auto-pilot: tune for the engine gimbal response lag (`gimbalResponseSpeed`), which limit-cycles a gimbal-steered booster | [#1347](https://github.com/krpc/krpc/issues/1347), fixed by #1348 | [autopilot/gimbal-lag.md](design/autopilot/gimbal-lag.md) |
| ✅ | Docs: service index pages without the "API" suffix, each saying what the service is for with an example per client, and the services grouped: the server's, the stock game's, then the mods. The member page is titled "Service" in place of one page for a small service | [docs-service-index-pages.md](issues/docs-service-index-pages.md), done by PR #1350 | — |
| ✅ | Docs: the third-party projects page, resolved by removing it: most links were stale or do not work with 0.8, and the docs link the forum thread and Discord in its place | [docs-third-party-page.md](issues/docs-third-party-page.md), done by PR #1350 | — |
| ✅ | In-game tests: reloading a save from flight hung the game, as KSP's flight camera failed the load. SpaceCenter's loads, launches and vessel switches out of flight now start the load from Update | [game-scene-test-flight-reload-hang.md](issues/game-scene-test-flight-reload-hang.md), done by PR #1374 | — |
| ✅ | MechJeb2: the 0.8.0 changelog relative to KRPC.MechJeb 0.7.1, removing `Operation.MakeNode`, deprecated in 0.7.1, and the inherited defect fixes (phase 2) | PR #1382 | [services/mechjeb.md](design/services/mechjeb.md#phases) |
| ✅ | kRPC is very slow to load on large installs: documentation crefs resolved from an index of types by name, and other mods' assemblies no longer read | [#1353](https://github.com/krpc/krpc/issues/1353), fixed by #1355 | — |
| ✅ | `Engine.GimbalResponseSpeed`, and the gimbal's axis toggles, honored by `AvailableTorque` and the overrides | [#1360](https://github.com/krpc/krpc/issues/1360), fixed by #1367 | [autopilot/gimbal-lag.md](design/autopilot/gimbal-lag.md) |
| ✅ | Legs and wheels: live suspension spring, damper and travel, ground load, damage limits and contact position | [#1361](https://github.com/krpc/krpc/issues/1361), fixed by #1370 | — |
| ✅ | `Part`: break force, break torque and stiffness of the joint to its parent | [#1362](https://github.com/krpc/krpc/issues/1362), fixed by #1369 | — |
| ✅ | `Vessel.LaunchSite`, and a launch site's latitude, longitude and altitude | [#1363](https://github.com/krpc/krpc/issues/1363), fixed by #1366 | — |
| ✅ | C#: keep the `.csproj` package versions in step with the Bazel lock files, through the dependency manifest | [csproj-package-versions.md](issues/csproj-package-versions.md), done by PR #1378 | — |
| ✅ | Serial IO: RTS/CTS flow control, and Mono's serial port classes built into the net472 `KRPC.Core` in place of the prebuilt `KRPC.IO.Ports.dll`, fixing RTS/CTS on Windows | [core-serial-ports.md](issues/core-serial-ports.md), done by PR #1386 | — |
| ✅ | Update the `krpc` and `krpc-cnano` vcpkg ports for 0.8.0: MIT licenses, copyright files, every C-nano transport (done in the repo: #1275, #1281). Merged as [microsoft/vcpkg#55210](https://github.com/microsoft/vcpkg/pull/55210) and [microsoft/vcpkg#55211](https://github.com/microsoft/vcpkg/pull/55211); vcpkg's generated usage in #1397 | [vcpkg-ports-0-8.md](issues/vcpkg-ports-0-8.md) | — |
| ✅ | GitHub showed v0.7.0 as the latest release after v0.8.0, fixed on the release page | [#1437](https://github.com/krpc/krpc/issues/1437) | — |

</details>

## 0.9: inheritance, the Go and Rust clients, operations

A release of the clients and the KSP mod before the trains split. KSA releases from `main` on its
own tags, for the 0.8 clients and then the 0.9 ones, until the split. Operations replace yielding calls with no protocol change; the scheduling work that
changes the protocol is in 1.0.

Inheritance moves 0.9 to protocol version 3 (#1459), and the server accepts that version alone. A 0.9
client cannot connect to kRPC for KSA 0.3.0, nor a 0.8 client to a 0.9 server.

### Features

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ✅ | Go client: calls, error types, streams and events, server side functions, docs, released from `krpc/krpc-go` as the Arduino library is from `krpc/krpc-arduino`. Its first release is 0.9, and the KSA stubs follow it | PR #1504 | [go-client.md](design/go-client.md) |
| ✅ | Rust client `krpc-rust` on tokio: calls, error types, streams and events, server side functions, stubs for every service, docs, released to crates.io. Its first full release is 0.9, and the KSA stubs follow it | PR #1505 | [rust-client.md](design/rust-client.md) |
| ✅ | Operations in place of `YieldException`: a procedure that spans several ticks is a C# iterator the core runs, and a plain call waits for it, as a yielding call does today. PR 0 of tick control, with no protocol change, so `Procedure.operation` waits for 1.0 with the rest of the scheduling work | #1468 | [synchronization/scheduling/operations.md](design/synchronization/scheduling/operations.md), [analysis/yielding-calls.md](analysis/yielding-calls.md) |
| ✅ | MechJeb2 stage stats from MechJeb's fuel-flow simulation, in flight: `MechJeb.StageStats`, each stage's segments in vacuum and in the atmosphere. The editor and the port to the MechJeb dev service stay open | [#311](https://github.com/krpc/krpc/issues/311), fixed by #1518 | [services/mechjeb.md](design/services/mechjeb.md#stage-stats) |
| ✅ | Resumable functions: a server side function waits on operations, getters included, and on `WaitTicks` and `WaitUntil`, lowered to a state machine; `RunFunction`, function streams and events run them. Removes the regression of getter operations in functions. Tick phases and `Expression.Start` follow in 1.0 | #1470 | [server-side-functions/yielding-procedures.md](design/server-side-functions/yielding-procedures.md) |

### Fixes and smaller items

<details>
<summary>Done (16)</summary>

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| ✅ | Part of operations (PR 0 of tick control): release what a yielded call holds when its client disconnects or the call is cancelled, and drop its actions queued for `Update`; `ScanSat.Map` leaks a map | [yielded-call-cleanup.md](issues/yielded-call-cleanup.md), done by #1468 | — |
| ✅ | Part classes in the editor: the 30 SpaceCenter part classes lose their class-level Flight scene, and each member that needs flight takes it, in the mod services too; the part member defects the sweep found fixed | PRs #1497 to #1501 | [services/part-classes-in-the-editor.md](design/services/part-classes-in-the-editor.md) |
| ✅ | Getter operations: a getter that spans several ticks returns an operation, in place of throwing `NotReadyException`, and streams run operations; for 0.9. Part of #1468 since 2026-12-07. Functions follow with resumable functions | [getter-operations.md](issues/getter-operations.md), done by #1468 | [synchronization/scheduling/operations.md](design/synchronization/scheduling/operations.md) |
| ✅ | `KRPCNotStreamable` public: a third-party service marks a procedure or property that a stream must not repeat, as the core does for its own; the definitions carry `not_streamable` and the API reference shows it; the built-in services mark their acts; reverse streams will refuse it too. First `RequiresMod` renamed `KRPCRequiresMod`, the old name a deprecated alias | [public-not-streamable.md](issues/public-not-streamable.md), done by PRs #1494, #1495 | — |
| ✅ | One rule for the attributes of a property's getter and setter: nullability shared, mod requirement, scenes, deprecation and not streamable per accessor, ids per accessor. Adds `KRPCRequiresMod` on an accessor and `GetterGameScene`, refuses the forms that break the rule | [property-accessor-attributes.md](issues/property-accessor-attributes.md), done by PR #1496 | — |
| ✅ | Test: the unloaded function stream test streams a one-call lambda, which the Python client sends as a held procedure stream, so it times out on main | [unloaded-function-stream-test.md](issues/unloaded-function-stream-test.md), fixed by #1470 | — |
| ✅ | Protocol messages out of the client APIs: service definitions as `KRPC` structures with `GetServices` internal, opaque call types, client enums for connection errors, the generated code's runtime API outside the guarantee; so a protobuf runtime bump forces no client bump. Breaking. Before the Go and Rust clients, which follow it | PRs #1484 to #1489 | [protocol/protocol-messages-in-client-apis.md](design/protocol/protocol-messages-in-client-apis.md) |
| ✅ | Asteroids and comets: `SpaceCenter.SpaceObjects`, `Vessel.SpaceObject` with kind, size class and comet type, tracking controls, and Debug spawn RPCs for the tests | [#1455](https://github.com/krpc/krpc/issues/1455), fixed by #1493 | [services/space-objects.md](design/services/space-objects.md) |
| ✅ | Per-thruster RCS control through an optional Harmony patch in kRPC, best effort: a failed patch shows in the problems window and RCS stays stock. Replaces PR #1245, whose IndividualRCS dependency was never released | [rcs-thruster-control-harmony.md](issues/rcs-thruster-control-harmony.md), done by PR #1506 | — |
| ✅ | Throw `UnsupportedSceneException` from the scene check in a server side function, as a direct call does, in place of a plain error | [function-scene-check-exception.md](issues/function-scene-check-exception.md), done by #1508 | — |
| ✅ | C#: close the socket when a TCP/IP connect fails, checked on Windows | [csharp-connect-socket-leak.md](issues/csharp-connect-socket-leak.md), done by #1509 | — |
| ✅ | Core utilities: three small defects found by the cleanup audit, such as `Reflection.GetAttribute` misreporting a member with two attributes | [core-utils-defects.md](issues/core-utils-defects.md), fixed by #1511 | — |
| ✅ | C-nano: retry POSIX serial reads and writes interrupted by a signal, and loop short writes | [cnano-serial-eintr.md](issues/cnano-serial-eintr.md), done by #1516 | — |
| ✅ | Client defects from the audits: Lua and C-nano skip stream updates, so an event a call returned no longer ends the connection; Lua refuses an assignment to a property with no setter and closes a to-be-closed connection; C-nano takes a null name and closes once; Java hashes equal streams alike; server side function errors for a null no longer blame its type; three stale texts | PR #1523, merged 2026-12-16 | — |
| ✅ | C-nano: `krpc_string_t` with a length, results into a caller's buffer or array for strings, bytes and collections, reuse of a result's memory, and generated frees, so an Arduino program can avoid the heap; fixes the heap overflow on a reused result. Breaking | [cnano-string-buffers.md](issues/cnano-string-buffers.md), done by #1526 | — |
| ✅ | Clients: one rule for timeout values; C++ and Java stop taking zero as no limit, and every connect timeout is checked | #1525 | [client-timeouts.md](design/client-timeouts.md) |

</details>

### Merged

<details>
<summary>Done (34)</summary>

| | Item | PRs | Design doc |
| --- | --- | --- | --- |
| ✅ | Members deprecated in 0.7 and 0.8 removed, and the LIDAR service. Breaking | #1502 | — |
| ✅ | CI jobs on macOS, in the daily run, and the fixes they led to: stream values skipped by a wait, and hangs on close on macOS | #1412, #1503 | — |
| ✅ | Conformance tests from the Go and Rust clients: a skipped required argument apart from a skipped default, clients without callbacks, an abandoned `AddStream`, a wait after a close | #1476 | [client-conformance/](design/client-conformance/README.md) |
| ✅ | `Control.Throttle` lost when another fly-by-wire handler copies the tick's throttle back, as MechJeb's RSS mode does: a set throttle is written to the tick's control state ([#1475](https://github.com/krpc/krpc/issues/1475)) | #1477 | — |
| ✅ | C# setter streams, `Connection.AddSetStream`, and setter streams tested in every client; clientgen shares the stream removal alias between its languages | #1478, #1479 | — |
| ✅ | Docs: each example checked to be in every client language or listed in `missing.txt`, a state variable example in every client, the client version floors in the guides tied to the dependency manifest | #1480, #1491, #1492 | — |
| ✅ | Multi-tick procedures: `Procedure.multi_tick` marks each procedure, getter and setter that returns an operation, in the service definitions and the API reference of every language | #1472 | [synchronization/scheduling/operations.md](design/synchronization/scheduling/operations.md) |
| ✅ | API reference: `Procedure.required_mods` lists the mods a member needs, from its `RequiresMod` attributes, shown as a Requires field in every language in place of hand-written remarks; C# shows game scenes only for a restricted member | #1473, #1474 | [services/mod-integration-framework/requires-mod.md](design/services/mod-integration-framework/requires-mod.md) |
| ✅ | Python server side functions: class patterns in `match`, `case Circle():`, compiled to `IsInstance` with the subject narrowed. Sub-patterns stay a compile error | [python-match-class-patterns.md](issues/python-match-class-patterns.md), done by PR #1466 | [protocol/inheritance.md](design/protocol/inheritance.md) |
| ✅ | Inheritance for remote objects: an object's class sent with it, a wire change; class hierarchies in SpaceCenter, UI, Drawing and the mod services, with a mod's part module classes (#900), and the flattened copies kept | [#905](https://github.com/krpc/krpc/issues/905), fixed by #1459, #1460, #1461 | [protocol/inheritance.md](design/protocol/inheritance.md) |
| ✅ | Getter and setter forms: a Python lambda or one-assignment `def` sent as a procedure call, C# setter and `nameof` forms; the docs use the lambda forms. Java's method references are not scheduled | [getter-setter-forms.md](issues/getter-setter-forms.md), done by PR #1465 | — |
| ✅ | C++: `x_call()` returns a typed `Call<T>` with `.stream()`, and the `x_stream()` members go, as in the Go and Rust clients. Breaking | [cpp-stream-on-call.md](issues/cpp-stream-on-call.md), done by PR #1464 | — |
| ✅ | The KSA HTTP gateway example and page read a returned object as `{id, class}`, as the gateway returns since the class bases change | [http-examples-object-ids.md](issues/http-examples-object-ids.md), done by PR #1462 | — |
| ✅ | MechJeb: remove `MJServiceException`, throwing the mapped exceptions in its place. Breaking | [mechjeb-service-exception.md](issues/mechjeb-service-exception.md), done by PR #1435 | — |
| ✅ | Transports outside `core` on public API, supported for third-party mods: every protocol, built-in or not, registered by an open id, with server window forms drawn from its settings in both games; procedure kinds, error categories that HTTP and gRPC map to their statuses (HTTP gains 409 and 404), a shared call stream for one-shot transports, the transport API documented; the KSA gRPC server drops `(Protocol)100` and its friend assembly. All phases land before `release/0.8` is cut, so KSA has them | PRs #1429 to #1433 | [server/transports-outside-core.md](design/server/transports-outside-core.md) |
| ✅ | Share the HTTP request parsing and response writing of the WebSockets and HTTP servers | [shared-http-parsing.md](issues/shared-http-parsing.md), done by PR #1440 | — |
| ✅ | SpaceCenter part members: seven defects found by the editor audit, such as `Thruster.InitialThrustPosition` on a thruster with no gimbal and velocity against a part frame in the editor | [spacecenter-part-member-defects.md](issues/spacecenter-part-member-defects.md), done by PRs #1436, #1449 | — |
| ✅ | C++: the CMake fetch build works without protobuf installed, and the CI fetch scenarios no longer see vcpkg's packages | #1396 | — |
| ✅ | clientgen and docgen: `float` defaults written in plain form, `10.0` in place of `1e+01`, in the stubs and the API reference | [float32-default-literals.md](issues/float32-default-literals.md), done by PR #1426 | — |
| ✅ | A KSP settings file the server cannot read is kept, with a backup, and the edit form's Manual option fixed | #1398 | — |
| ✅ | kRPC for KSA 0.3.0, released 2026-11-22: built with Bazel on the 0.8 core, ported to KSA v2026.11.10.5801 with life support and to v2026.11.16.5901, an HTTP docs page, doc examples run in game, and every call no longer fails with no vehicle under control. The API and `KFS` rows are under Not scheduled | #1399 to #1401, #1404 to #1407, #1409, #1421, #1422 | [ksa/README.md](design/ksa/README.md) |
| ✅ | Generated C# without the .NET 3.5 type aliases | #1423 | — |
| ✅ | Conformance: an enumeration with values out of order and negative, which a client numbering values by position fails | #1450 | — |
| ✅ | Release: KSP-AVC download link on SpaceDock, the banner code from each game's docs example, a link to krpc-mechjeb-dev for MechJeb's development builds | #1415, #1417, #1425 | [releases.md](design/releases.md#ksp-avc) |
| ✅ | Performance: optimized builds of the C# assemblies and the C and C++ clients, a collection's items encoded through one buffer; tests left out of the Python packages and the Lua rock | #1442 to #1444 | — |
| ✅ | Build and CI: Windows and release-only jobs run daily, C++ doc examples sharded, the cache refresh in a workflow of its own, a smaller download cache, `tools/gates.py` for the pre-PR gates, a goldens update target, test craft without `.loadmeta` files, 0.9 as the next version, the game launched before a `setUpClass` inherited from a mixin, a failing daily run tracked in an issue, and its first failures fixed; the workspace status command on Windows, the pipelining drop test waiting for its blocking call, CMake extracting the archives in the Windows build tests | #1410, #1411, #1416, #1418, #1419, #1420, #1434, #1438, #1458, #1463, #1467, #1471, #1481, #1482, #1490 | — |
| ✅ | Core update loop: three small defects found by the cleanup audit, such as a throw while answering a call running the update's calls again | [core-core-defects.md](issues/core-core-defects.md), fixed by #1448 | — |
| ✅ | HTTP and WebSockets servers: six small defects found by the cleanup audit, such as a one-byte close frame payload answered with an empty close | [core-server-http-defects.md](issues/core-server-http-defects.md), fixed by #1440 and #1441 | — |
| ✅ | Clients: escape a service or type name that meets a client's own name; no official client collides today. Member, parameter and library type names kept clear of the names in generated code, in every client including JavaScript, and the service and type escapes; the C++ helpers kept clear of the members beside them | [client-name-escapes.md](issues/client-name-escapes.md), done by PRs #1413, #1414 | [protocol/client-reserved-names.md](design/protocol/client-reserved-names.md) |
| ✅ | In-game tests: run several games at once, one install and port each, with the suite split across them by mod set; KSA's runner too | [ingame-test-parallel-games.md](issues/ingame-test-parallel-games.md), done by PRs #1427, #1428 | — |
| ✅ | One mod for both games: every decision of the KSP and KSA mods in `core`, with models the games draw; one problems window hidden by a digest of its content; one settings sequence around each game's format. 32 differences, all ruled. | #1453, #1454 | [server/mod-unification.md](design/server/mod-unification.md); [audit](analysis/mod-unification.md) |
| ✅ | KSP server window polish after MechJeb's UI: rounded windows, red close hover, field-style dropdowns, right aligned numbers with units, a cleaner expand arrow, tinted server headers, advanced settings in their own window. KSA follows for the layout items. Done on uGUI, except right aligned numbers | #1456 | [server/server-window-polish.md](design/server/server-window-polish.md) |
| ✅ | KSP server windows on uGUI, under the pause menu and dialogs, with the look and behavior of the IMGUI windows | #1456 | [server/ksp-ugui-windows.md](design/server/ksp-ugui-windows.md) |
| ✅ | The Go and Rust Sphinx domains published on PyPI on 2026-12-10, as `sphinx-go` and `sphinx-rs`, so a mod's `docgen` pages need no copy of the kRPC source | [sphinx-go-rust-packages.md](issues/sphinx-go-rust-packages.md), used since #1504 and #1505 | [go-client.md](design/go-client.md), [rust-client.md](design/rust-client.md) |
| ✅ | Small fixes: `Force.Remove` checks the owner; a stream's rate limit survives a tiny rate; Python fails the connection on a malformed size after a response, and orders remote objects against other types with `TypeError`; Go and Rust fail on a size prefix over five bytes; Rust sends its disconnect when closed after a failure; Go drains the connection before it closes after a protocol failure; C-nano frees results and checks allocations on every path, its error header includes what `KRPC_CHECK` calls, and it builds with `KRPC_PRINT_ERRORS_TO_STDERR` and `PB_NO_ERRMSG` together; the SCANsat test craft charged before each test; the core tests given the medium timeout, and four slow tests larger sizes | #1507, #1510, #1512 to #1515, #1517, #1519, #1521, #1522 | — |

</details>

## 1.0: synchronization, stable interfaces, then the release trains split

Synchronization is the headline feature of 1.0. Tick control says which tick and which phase of
it a client's work runs in, and reverse streams send values from the client once per tick. The
design is in [synchronization/scheduling/](design/synchronization/scheduling/README.md).

1.0 also settles what would force several trains to release together once they split: the protocol
version, the interface between generated stubs and each client runtime, and the `KRPC` and
`StdLib` services that ship in every runtime. Then the trains split. Additive work ships after the split, on its
own train: see "Before the split" in [releases.md](design/releases.md#before-the-split).

### Release trains

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| 🚧 | Release trains: one for each game mod, one per client and one for the tools, each with its own versions, tags, changelogs and docs site; the game stub packages; and a ruling on the stub-only revision, the one way to avoid a game release after a client major. Phase 1, one version per train, in #1424; `KRPC.Core` versioned on its own in #1408, release branches in #1419 | — | [releases.md](design/releases.md) |

### Protocol, generated code and the `KRPC` service

The rest of meta-issue #906 ([protocol/improvements.md](design/protocol/improvements.md)) that
fixes an interface, covered by the conformance suite as it lands. Each item aims to be an addition
on protocol version 3, so 0.9 clients keep working: see
[protocol-compatibility.md](design/protocol-compatibility.md).

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Protocol improvements (meta issue) | [#906](https://github.com/krpc/krpc/issues/906) | [protocol/improvements.md](design/protocol/improvements.md) |
| 🚧 | Tick control: which tick work runs in (`WaitForPhase`, holds at a phase, tick numbers), where in it (eight phases, the auto-pilot's included), and one batch per tick, on the operations of 0.9. Removes the tick hold stopgap and `AutoPilot.UpdateMode`; wire changes additive on protocol version 3 | [#251](https://github.com/krpc/krpc/issues/251) | [synchronization/scheduling/](design/synchronization/scheduling/README.md), design settled, D1 to D41; [tick-control.md](design/synchronization/scheduling/tick-control.md), [tick-phases.md](design/synchronization/scheduling/tick-phases.md); [synchronization/tick-hold.md](design/synchronization/tick-hold.md) is the stopgap; [operations.md](design/synchronization/scheduling/operations.md), [analysis/yielding-calls.md](analysis/yielding-calls.md) |
| ⬜ | Reverse streams: client to server streams, of a call or of a server side function, with the `KRPC` RPCs; they run at phases in the tick, as streams do | [#903](https://github.com/krpc/krpc/issues/903) | [synchronization/scheduling/reverse-streams.md](design/synchronization/scheduling/reverse-streams.md) |
| ⬜ | Function release: a client releases the functions it no longer needs, through `KRPC.RemoveFunction`; decides whether a function stream owns its function | [#1107](https://github.com/krpc/krpc/issues/1107), closed as premature, **reopen** | [server-side-functions/function-release.md](design/server-side-functions/function-release.md) |
| ⬜ | Clients: the breaking fixes to generated names, the runtime API and relied-on behavior, done in 1.0 or ruled out | [client-breaking-fixes-before-1-0.md](issues/client-breaking-fixes-before-1-0.md) | — |

### Server

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Remove the deprecated `RequiresMod` alias of `KRPCRequiresMod`, and seal `KRPCRequiresMod` again | [public-not-streamable.md](issues/public-not-streamable.md) | — |
| 🚧 | Tests of the mod itself: first the two mods unified, each behavior once in `core` (KSA gains the problems window), done by #1453 and #1454; then the startup sequence, settings and prompt in one `Core` instance per start with a window model, tested in core; then a `test_mod.py` per game through a side channel to TestingTools, a reload by a new `Core`, and a recorder of what the server windows draw. No game restarts | — | [server/mod-tests.md](design/server/mod-tests.md) |

### Tests

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | In-game service tests on the scheduling features: waits in ticks, frames and holds in place of wall-clock sleeps, with `--slow-game` and `--slow-client` runs to find pace-dependent tests. Fixes needing nothing new first | — | [synchronization/scheduling/service-tests.md](design/synchronization/scheduling/service-tests.md), proposal |
| ⬜ | Conformance: race points in C# and Python, forced orders in place of guessed sleeps, and wait points for the threads a test waits on to block | [conformance-race-points.md](issues/conformance-race-points.md) | [client-conformance/harness.md](design/client-conformance/harness.md) |

## Not scheduled

### Features

#### Protocol and server

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Host names and IPv6 for addresses: a server resolves a host name off the main thread at each start; the Python, Lua and JavaScript clients connect to an IPv6 address | [server-host-name-address.md](issues/server-host-name-address.md) | — |
| ⬜ | Events that carry a value: a core stream of the unsent firings as a list, no protocol change; waits for a service that needs it | [events-with-values.md](issues/events-with-values.md) | — |
| ⬜ | Dead peer detection: a heartbeat drops a client that vanished, so its disconnect cleanup runs | [dead-peer-detection.md](issues/dead-peer-detection.md) | [protocol/grpc-support.md](design/protocol/grpc-support.md#grpc-features-krpc-lacks) |
| ⬜ | Call cancellation and deadlines, after request ids. `Cancel` for an overtakeable request lands in 1.0 with tick control (PR 5) | [call-cancellation-and-deadlines.md](issues/call-cancellation-and-deadlines.md) | [protocol/grpc-support.md](design/protocol/grpc-support.md#grpc-features-krpc-lacks) |

#### Server side function follow-ups

Follow-ups to server side functions, which merged in 0.7 (#1124 to #1130). Function release is in
1.0, as it changes the `KRPC` service.

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Shared nodes compiled once, removing the `MaxNodes` bound | — | [server-side-functions/shared-nodes.md](design/server-side-functions/shared-nodes.md) |
| ⬜ | Batched tree construction, gated on measuring real tree sizes | — | [server-side-functions/batched-tree-construction.md](design/server-side-functions/batched-tree-construction.md) |
| ⬜ | C# functions with statements | — | [server-side-functions/csharp-statement-functions.md](design/server-side-functions/csharp-statement-functions.md) |
| ⬜ | Arbitrary expressions: opt-in calls to arbitrary CLR members | — | [server-side-functions/server-side-arbitrary-expressions.md](design/server-side-functions/server-side-arbitrary-expressions.md) |
| ⬜ | Loop time limit: stop a function loop that runs past a configurable deadline, 5 s by default, in place of freezing the game | [function-loop-timeout.md](issues/function-loop-timeout.md) | — |
| ⬜ | Pause a function stream or event: a function raises a pause exception, and the stream keeps its last value | [function-stream-pause.md](issues/function-stream-pause.md) | — |

#### Clients

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Lua: documentation for the dynamically built services | [#1182](https://github.com/krpc/krpc/issues/1182) | — |
| ⬜ | Lua: pre-generated type hints, LuaCATS annotations first, as the Python declarations | [lua-type-hints.md](issues/lua-type-hints.md) | [python-declarations.md](design/python-declarations.md) |
| ⬜ | MicroPython client, for boards such as the Raspberry Pi Pico; first check that generated stubs fit | [micropython-client.md](issues/micropython-client.md) | — |
| ⬜ | JavaScript client after 0.8: browser test runs, pages served by the mod with an origin check, TLS (`wss://`), Node.js transports after checking the local socket on Windows | — | [javascript-client.md](design/javascript-client.md) |
| ⬜ | C++: whether destroying the last handle removes a stream or reverse stream, and cancels a call; revisit after the C++ client's 1.0 | [cpp-handle-destruction.md](issues/cpp-handle-destruction.md) | [cpp.md](design/synchronization/scheduling/clients/cpp.md) |
| ⬜ | Lua: streams, events and reverse streams, after 1.0 | [lua-streams.md](issues/lua-streams.md) | [lua.md](design/synchronization/scheduling/clients/lua.md) |
| ⬜ | Python declarations follow-ups: escape a class named `<Service>Client`, `krpc-clientgen python --bundle`, a connect per game before the KSA client types | [python-declarations.md](issues/python-declarations.md) | [python-declarations.md](design/python-declarations.md) |
| ⬜ | Custom transports in every client, as C-nano has: the program supplies the functions that send and receive | [client-custom-transports.md](issues/client-custom-transports.md) | — |
| ⬜ | Non-blocking calls and batching (`submit`), then fire-and-forget, negotiated in the handshake; `KRPC.RunFunction` (#1124) already runs a batch in one tick | [#903](https://github.com/krpc/krpc/issues/903) | [synchronization/scheduling/non-blocking-calls.md](design/synchronization/scheduling/non-blocking-calls.md), [synchronization/scheduling/fire-and-forget.md](design/synchronization/scheduling/fire-and-forget.md) |
| ⬜ | Java: method references for the getter and setter forms, `flight::getMeanAltitude`, in place of the method name as a string | [getter-setter-forms.md](issues/getter-setter-forms.md) | — |
| ⬜ | Python: asyncio conveniences over `submit` | [python-asyncio-client.md](issues/python-asyncio-client.md) | [protocol/request-ids.md](design/protocol/request-ids.md) |

#### C-nano on microcontrollers

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | CI: compile the Arduino library with arduino-cli for each board, as the library failed to compile from 0.5.4 to 0.7.0 unnoticed (phase 2) | [cnano-arduino-ci.md](issues/cnano-arduino-ci.md) | [cnano-arduino.md](design/cnano-arduino.md) |
| ⬜ | More Arduino boards: the unchecked official boards, then the ESP32, RP2040, Teensy and STM32 cores | [cnano-arduino-boards.md](issues/cnano-arduino-boards.md) | [cnano-arduino.md](design/cnano-arduino.md) |
| ⬜ | An ESP-IDF component with UART and TCP/IP transports, published to the ESP Component Registry | [cnano-esp-idf.md](issues/cnano-esp-idf.md) | — |
| ⬜ | A Pico SDK library with UART, USB and TCP/IP transports, released on GitHub | [cnano-pico-sdk.md](issues/cnano-pico-sdk.md) | — |
| ⬜ | C-nano: streams and events on every transport, polled from the program's loop with no thread; TCP/IP first, serial IO once #1204 is in | [cnano-streams-and-events.md](issues/cnano-streams-and-events.md) | [protocol/serial-streams.md](design/protocol/serial-streams.md) |
| ⬜ | C-nano: C++ constructors for `krpc_string_t`, so a C++ call passes a string literal unchanged | [cnano-cpp-strings.md](issues/cnano-cpp-strings.md) | — |
| ⬜ | Streams and events over serial IO: server pacing by send backlog, then opt-in client credit (phases 1 and 2; the C-nano client API is the row above) | [#1204](https://github.com/krpc/krpc/issues/1204) | [protocol/serial-streams.md](design/protocol/serial-streams.md) |

#### Services and mod integrations

| | Feature | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Autopilot extensions: bank-to-turn, heterogeneous actuators, output filter knobs, sign convention refactor | — | [autopilot/bank-to-turn.md](design/autopilot/bank-to-turn.md), [autopilot/heterogeneous-actuators.md](design/autopilot/heterogeneous-actuators.md), [autopilot/output-filter-manual-knobs.md](design/autopilot/output-filter-manual-knobs.md), [autopilot/sign-convention-refactor.md](design/autopilot/sign-convention-refactor.md) |
| 🚧 | Index of mod integrations: what is done for 0.8, Kopernicus, RSS and RO tested in #1359, RP-1, Kerbalism, Astrogator and other compatibility checks | [mod-integrations-index.md](issues/mod-integrations-index.md) | — |
| 🚧 | RemoteTech API bindings and KAC alarm actions | [remotetech-kac-api.md](issues/remotetech-kac-api.md) | [services/kac-remotetech-tests-and-api.md](design/services/kac-remotetech-tests-and-api.md) |
| ⬜ | InfernalRobotics input linking and sun tracking | [infernal-robotics-input-linking.md](issues/infernal-robotics-input-linking.md) | [services/infernal-robotics-input-linking.md](design/services/infernal-robotics-input-linking.md) |
| 🚧 | Principia support: a docs page (written, not merged), two SpaceCenter fixes, then a `Principia` service for the flight plan, bound to internals upstream does not support | [#767](https://github.com/krpc/krpc/issues/767) | [services/principia-service.md](design/services/principia-service.md) |
| 🚧 | MechJeb dev service: `v1.0.0` released 2026-11-21 for kRPC 0.8.0, linked from the docs in #1425. Open: a version for kRPC 0.9 with the stage stats of #1518, and the tooling gaps it found. A drop-in `MechJeb` replacement for MechJeb dev builds, released best effort from `krpc/krpc-mechjeb-dev` with its own versions, built only with kRPC's public tooling to find its gaps | — | [services/mechjeb-dev.md](design/services/mechjeb-dev.md) |
| ✅ | MechJeb dev service ascent API, released in its `v1.0.0`: PSG in place of PVG, the classic options on `ClassicPath`, the ascent's own staging and thrust limits | — | [services/mechjeb-dev-ascent.md](design/services/mechjeb-dev-ascent.md) |
| ⬜ | RP-1: pin it and its 11 dependencies for tests, then crew retirement and training, the build queue and its career systems; `LaunchVessel` bypasses the build queue | [rp1-integration.md](issues/rp1-integration.md) | — |
| ⬜ | SCANsat phase 2: science experiments, background scanning, Breaking Ground surface features, survey waypoints | [mod-integrations-index.md](issues/mod-integrations-index.md) | [services/scansat.md](design/services/scansat.md) |
| ⬜ | Images from more cameras: `SpaceCenter.Camera.Image` of the flight and IVA views, then Hullcam VDS and VesselView as candidates | [camera-images.md](issues/camera-images.md) | — |
| ✅ | KSA API at game build 2026.11.16.5901: control and power state, avionics, crew forecasts, aerodynamics, solid boosters, space weather, KSP parity, mission planning | PR #1402 | [ksa/api/v2026.11.16.md](design/ksa/api/v2026.11.16.md) |
| 🚧 | A `KFS` service for kFS, the in-game flight software: program upload and control, shared globals as a two-way channel, and a launch tutorial. Phases 1 and 2 and the tutorial merged | PR #1403 | [ksa/kfs.md](design/ksa/kfs.md) |
| 🚧 | KSA API at game build 2026.11.25.5949: the port, then the destinations registry and the other additions of the build. Port and phase 1 built and tested in game, not yet in a PR | — | [ksa/api/v2026.11.25.md](design/ksa/api/v2026.11.25.md) |
| 🚧 | A `KittenEngineerRedux` service for the Kitten Engineer Redux mod in KSA, bound through `MemberBinder`. Built and tested in game, not yet in a PR | — | [ksa/kitten-engineer-redux.md](design/ksa/kitten-engineer-redux.md) |

### Fixes, tests and tooling

#### Server and protocol

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Transports and server base classes: four small defects left by the cleanup audit, such as one response over 16 MiB ending a socket client and no size limit on a session message | [core-server-transports-defects.md](issues/core-server-transports-defects.md) | — |
| ⬜ | Service layer: small defects left by the cleanup audits, such as `KRPC.GameScene` throwing in KSA with no system loaded | [core-service-defects.md](issues/core-service-defects.md) | — |
| ⬜ | KSP server plugin: small defects found by the cleanup audit, such as a part highlighted twice clearing another client's highlight | [server-defects.md](issues/server-defects.md) | — |
| ⬜ | KSA server: small defects found by the cleanup audit, such as a call in flight holding the game as the gRPC server stops | [ksa-server-defects.md](issues/ksa-server-defects.md) | — |
| ⬜ | Expression builder: a null lazy sequence where its elements cannot be null fails with a .NET error, found by the cleanup audit; may be unreachable | [core-service-expression-defects.md](issues/core-service-expression-defects.md) | — |
| ⬜ | HTTP gateway performance: `--steps` for HTTP, a turnaround history per caller | [http-performance.md](issues/http-performance.md) | [protocol/http-gateway.md](design/protocol/http-gateway.md) |
| ⬜ | Reject a string argument holding invalid UTF-8 in the KSP mod; measure the cost first | [invalid-utf8-arguments.md](issues/invalid-utf8-arguments.md) | — |
| ⬜ | Find out what users see with a mismatched client, server or service, per client; document the symptoms in the docs | [client-server-mismatch.md](issues/client-server-mismatch.md) | [protocol-compatibility.md](design/protocol-compatibility.md) |
| ⬜ | Compiled delegates for the KSA control inputs; waits on a `KRPC.Core` release with `Accessor` | [ksa-control-inputs-delegates.md](issues/ksa-control-inputs-delegates.md) | — |

#### Client spec and conformance

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Client spec: rule on the behavior clients differ on, starting with one callback thread per connection, and add the tests | [conformance-spec-rulings.md](issues/conformance-spec-rulings.md) | [client-conformance/spec.md](design/client-conformance/spec.md) |
| ⬜ | Conformance: coverage gaps, including skipped arguments in a call built for a server side function | [conformance-coverage-gaps.md](issues/conformance-coverage-gaps.md) | [client-conformance/](design/client-conformance/README.md) |
| ⬜ | Conformance driver: notification waits, the serial link wait, a self-removing callback helper | [conformance-driver.md](issues/conformance-driver.md) | [client-conformance/harness.md](design/client-conformance/harness.md) |
| ⬜ | Conformance: two program threads changing the same stream or event, and mixed requests on several threads | — | [client-conformance/concurrent-handles.md](design/client-conformance/concurrent-handles.md) |
| ⬜ | Conformance: an extension member of a base class, called on a derived class, in the generated clients (Go, C++, C#, Java, Rust): stubs from the extended definitions, and a dispatch entry per inherited member | [conformance-extension-member-of-a-base-class.md](issues/conformance-extension-member-of-a-base-class.md) | — |

#### Clients

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | Clients: defects more than one client shares | [client-design-shared-defects.md](issues/client-design-shared-defects.md) | — |
| ⬜ | Generate the client API references from the client sources | [client-api-reference-autodoc.md](issues/client-api-reference-autodoc.md) | — |
| ⬜ | C#: defects found writing the design doc | [client-csharp-defects.md](issues/client-csharp-defects.md) | — |
| ⬜ | C++: client defects | [client-cpp-defects.md](issues/client-cpp-defects.md) | — |
| ⬜ | Clients: a manual ASan, UBSan and TSan run for C++ and C-nano | [sanitizer-testing.md](issues/sanitizer-testing.md) | — |
| ⬜ | Java: defects found writing the design doc | [client-java-defects.md](issues/client-java-defects.md) | — |
| ⬜ | Python: defects found writing the design doc | [client-python-defects.md](issues/client-python-defects.md) | — |
| ⬜ | Python: Ctrl-C during a call on Windows, with the single connection | [python-ctrl-c-windows.md](issues/python-ctrl-c-windows.md) | [protocol/single-connection.md](design/protocol/single-connection.md) |
| ⬜ | Python: trim client frames from server error tracebacks | [python-traceback-trim.md](issues/python-traceback-trim.md) | — |
| ⬜ | clientgen: a Python `--include` given as a file path makes a wrong import; take a module name only; follows the Python declarations | [clientgen-python-include-paths.md](issues/clientgen-python-include-paths.md) | [python-declarations.md](design/python-declarations.md) |
| ⬜ | Lua: defects found writing the design doc | [client-lua-defects.md](issues/client-lua-defects.md) | — |
| ⬜ | Lua 5.1: `math.huge` stands for the largest integer, so 2^63 - 1 reads as infinity | [lua-51-math-huge.md](issues/lua-51-math-huge.md) | — |
| ⛔ | luasocket release pin, blocked upstream on lunarmodules/luasocket#469 | [#1203](https://github.com/krpc/krpc/issues/1203) | [build-tools/lua-socket-unix-on-windows.md](design/build-tools/lua-socket-unix-on-windows.md) |
| ⬜ | C-nano: defects found writing the design doc | [client-cnano-defects.md](issues/client-cnano-defects.md) | — |
| ⬜ | C-nano API docs: function and macro references from another type do not link; both sites ignore them in nitpicky mode | [cnano-doc-function-refs.md](issues/cnano-doc-function-refs.md) | — |
| ⬜ | C-nano: follow-ups to server side functions: generated functions, heap use, header opt-out, examples, testee cleanups | [cnano-functions-follow-ups.md](issues/cnano-functions-follow-ups.md) | — |
| ⬜ | Clients: calls that cannot go in a server side function | [calls-a-function-cannot-make.md](issues/calls-a-function-cannot-make.md) | — |
| ⬜ | Clients: the cache of each server side function's types grows for the life of a connection, in Python, C#, C++, Java and Go | [client-function-type-caches.md](issues/client-function-type-caches.md) | — |

#### Services

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| ⬜ | SpaceCenter: crew roster follow-ups to #1384: check the level-up event in game, a set `Experience` that lasts | [crew-roster-follow-ups.md](issues/crew-roster-follow-ups.md) | — |
| ⬜ | SpaceCenter: `LaunchVessel` and vessel switches wait for the ease onto the surface, then Debug drops its own readiness wait | [launch-vessel-ease-in.md](issues/launch-vessel-ease-in.md) | — |

#### Tests, build and CI

| | Item | Issue | Design doc |
| --- | --- | --- | --- |
| 🚧 | Code cleanup sweep: component by component, behavior and API preserved, bugs and API smells recorded for their own PRs; picked up between features. Wave 1, `core`, merged as #1439 to #1441 and #1445 to #1448; wave 2, the KSP and KSA servers, as #1451 and #1452 | — | [code-cleanup.md](design/code-cleanup.md) |
| 🚧 | Autopilot test-plan gaps | [autopilot-test-gaps.md](issues/autopilot-test-gaps.md) | [autopilot/test-plan.md](design/autopilot/test-plan.md) |
| ⬜ | NUnit 5 | [nunit-5-migration.md](issues/nunit-5-migration.md) | [build-tools/nunit-5-migration.md](design/build-tools/nunit-5-migration.md) |
| 🚧 | Code coverage: a local report per component and test set, LCOV merged across all seven languages, diff coverage for agents; in game and a CI gate last. Before the cleanup sweep's test phase, which must not lower coverage. Phase 0 built, not yet in a PR | — | [build-tools/code-coverage.md](design/build-tools/code-coverage.md) |
| ⬜ | Windows CI: C-nano serial transport tests, over a named pipe | [#1200](https://github.com/krpc/krpc/issues/1200) | — |
| ⬜ | In-game tests for local sockets and server restarts, for what `TestServer` and the unit tests do not reach | [ingame-protocol-tests.md](issues/ingame-protocol-tests.md) | — |
| ⬜ | In-game tests: keep each game's log in a folder per run, in place of the one `KSP.log` each launch overwrites | [ingame-test-saved-logs.md](issues/ingame-test-saved-logs.md) | — |
| ⬜ | In-game tests: fewer scene loads per test class, as most classes reload the save and then launch, about 10 s each | [ingame-test-scene-loads.md](issues/ingame-test-scene-loads.md) | — |
| ⬜ | In-game tests: reach a parallel game from the doc examples by `XDG_RUNTIME_DIR` and a network namespace or address override, in place of the `connect` shim and its Go copy | [doc-examples-redirect-shim.md](issues/doc-examples-redirect-shim.md) | — |
| ⬜ | CI: install each client's release package and make one call, as only C++ and C-nano are installed today | [client-package-smoke-tests.md](issues/client-package-smoke-tests.md) | — |
| ⬜ | CI: generate `ci.yml` from the Bazel build, with a test that it is current, as its hand-kept target lists drift from the build unchecked | [ci-yml-generated-from-bazel.md](issues/ci-yml-generated-from-bazel.md) | — |
| ⬜ | Flaky tests: the FAR wrench reference frames test and C++ conformance `test_wait_on_condition_object` each failed once and passed on rerun; the SCANsat one is fixed by #1510 | [flaky-tests.md](issues/flaky-tests.md) | — |
| ⬜ | In-game test failures in the 0.9 release run: the MechJeb `capture` tests assume a default the MechJeb tutorial changes in the same game, and two autopilot launch tests went just over their oscillation limit | [ingame-0-9-release-run-failures.md](issues/ingame-0-9-release-run-failures.md) | — |
| ⬜ | Formatters for the C#, Java and Arduino doc examples, at the 76 columns of a rendered code block | [doc-example-formatters.md](issues/doc-example-formatters.md) | — |
| ⬜ | Run the `extending/` client examples in game, with the example service as a test add-on (phase 7) | — | [build-tools/doc-examples-in-game.md](design/build-tools/doc-examples-in-game.md) |

### Negative results

| Feature | Design doc |
| --- | --- |
| A general "should stage now" check ([#311](https://github.com/krpc/krpc/issues/311)): when to stage depends on the craft's design. Scripts build their own rule on `Engine.Flameout` and the `Stage` API, in one round trip as a server side function. The rest of #311 is in the MechJeb2 service | [services/mechjeb.md](design/services/mechjeb.md) |
| Service versioning | [services/service-versioning.md](design/services/service-versioning.md) |
| CI lite and merge queue | [build-tools/ci-lite-merge-queue.md](design/build-tools/ci-lite-merge-queue.md) |
| CI remote cache | [build-tools/ci-remote-cache.md](design/build-tools/ci-remote-cache.md) |
| Constructor calls ([#898](https://github.com/krpc/krpc/issues/898)), closed: static class methods cover it | [protocol/inheritance.md](design/protocol/inheritance.md#constructors) |
| Nullable set elements and dictionary keys: implemented, then dropped over open questions on key semantics | [protocol/nullable-keys-and-set-elements.md](design/protocol/nullable-keys-and-set-elements.md) |
| gRPC on KSP ([#1187](https://github.com/krpc/krpc/issues/1187)), by a bridge or an in-process HTTP/2 server: the native clients serve KSP better, for far less work. KSA has gRPC on Kestrel | [protocol/grpc-in-process.md](design/protocol/grpc-in-process.md), [protocol/grpc-support.md](design/protocol/grpc-support.md) |
| Clients calling by procedure id in place of name: measured in C++, C#, Java and Python, with no measurable round trip gain over TCP/IP or a local socket, for 36% fewer bytes on a one-argument call. C-nano keeps ids, for flash and slow serial links | [analysis/procedure-ids-vs-names.md](analysis/procedure-ids-vs-names.md) |
| Leaving an argument at its default out of a generated stub's call: 84 of 2198 procedures have a defaulted parameter, mostly setup calls, and 55 of them save 6 or 7 bytes a call. Omitting it would let a stub call an older server after a service appends a parameter, at the cost of a comparison per argument, and of an explicit value equal to the stub's default giving way to the server's | — |
| Detecting a stub older than a service, such as by a hash of the signature on each call. An old stub leaves out a parameter appended with a default, so the call runs with the default, and a server cannot tell it from a current client. A client and server mismatch is never guaranteed to work. This case stays undetected, and users keep their stubs matched to the server | — |
| Python: warning at connect when the server's definitions differ from the generated declarations, by a hash per service from `clientgen`. The calls are built from the server's definitions and run correctly, so only static type checking is out of date | [python-declarations.md](design/python-declarations.md) |
| SSL encryption and authentication ([#11](https://github.com/krpc/krpc/issues/11)), closed as not planned: use a proxy or tunnel | — |
| Streams and events of a function with parameters, the arguments fixed when added: wrap it in a function with no parameters that calls it with constants. Doing that in the clients was also rejected: no constant node for collections, tuples or structs, and the server keeps every constant for the life of the connection | [server-side-functions/server-side-functions.md](design/server-side-functions/server-side-functions.md#function-arguments) |
| A stream rate in force from the stream's first update, by a rate argument to `AddStream` or a stream added stopped. The first value is never rate limited, and the rate timer starts when the stream is added. Extra updates need `SetStreamRate` to land two or more ticks after `AddStream`. To rule them out, add the stream and set its rate inside a tick hold, or inside its successor from [#251](https://github.com/krpc/krpc/issues/251) | [synchronization/tick-hold.md](design/synchronization/tick-hold.md) |
| Generating client stubs in `order.txt` order: `clientgen` sorts members by name, and the docs website already takes its order from `order.txt` through `docgen`. The new order would reach only stub readers and IDE outline views, and would reorder every stub and most `clientgen` goldens. Worth revisiting if a client's documentation system reads its order from the stubs | — |
| C-nano: dropping the service part from the `KRPC` service's names, as `krpc_WaitForPhase` for `krpc_KRPC_WaitForPhase`. It would break released code that uses server side functions, add a second naming rule, and put the `KRPC` members in the same namespace as every service name | [cnano-krpc-service-prefix.md](issues/cnano-krpc-service-prefix.md) |

## Issues

Each file in [issues/](issues/) is one issue: the heading is the title, the rest is the body. An
issue refers to another by a link to its file. A PR that does the work describes it on its own, as
nothing public may reference this repo.
