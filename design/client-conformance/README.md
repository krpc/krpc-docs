# Client conformance

**Status:** done, merged as [PR #1220](https://github.com/krpc/krpc/pull/1220) for 0.8, fixing
[#1123](https://github.com/krpc/krpc/issues/1123). Proposed 2026-10-22 and reviewed 2026-10-23. C0
to C7 and a coverage pass are built ([harness.md](harness.md) "Built in C1" to "Built in C7",
[client-tests.md](client-tests.md) "Built in C6" and "Built after C6"). The PRs planned under "Pull
requests" below merged as one, #1220. Since C7 the tests are the source of the spec's requirement
lists. Client defects the suite finds are recorded as expected failures, and fixing them is
follow-up work, in the client defects issues. Facts below were
surveyed before the single connection (#1219) and client codegen (#1172) merged.

This folder replaces three earlier docs: the conformance sketch (`client-conformance.md`), the
client testing standard (`client-testing.md`) and the client API parity audit
(`client-api-parity-audit.md`). Their history is in git. What they still decide is carried here.

| Doc | Covers |
| --- | --- |
| [README.md](README.md) | Problem, decisions, sequencing, phases, open questions |
| [spec.md](spec.md) | Naming, profile rulings and the compatibility mapping. The requirements live in the tests |
| [harness.md](harness.md) | The driver, the testee protocol, the scripted server, Bazel, expected failures |
| [test-service.md](test-service.md) | `TestService` as it stands, the changes, and the new `ConformanceService` |
| [client-tests.md](client-tests.md) | What stays in each client's own suite, and what the suite replaces |
| [defects.md](defects.md) | Client defects from the audits, the parity between clients, and the defect rulings |
| [client-guides.md](client-guides.md) | The client guide rewrite: its decisions and the doc examples run |
| [concurrent-handles.md](concurrent-handles.md) | Tests for program threads that change the same stream or event at once |

Generating the exception mapping and the service list is a separate piece of work that lands
first: [client-codegen.md](../client-codegen.md). Its G1, G3 and G5 merged in
[#1172](https://github.com/krpc/krpc/pull/1172). G2 and G4 were dropped.

## Problem

Every client hand-writes its runtime: connection, codec, streams, events, errors and threading.
Only the service stubs are generated. Each feature costs one port per client, and the ports drift.

- **The stream and event tests are ported by hand.** Python, Java, C# and C++ each have 1,300 to
  1,500 lines of stream tests (67 to 83 tests) and 400 to 560 lines of event tests. The names drift
  (Java `testInerleaved`, C# mixing `TestWait` with sentence names), and each client has tests the
  others lack.
- **Codec vectors are copied and disagree.** The NaN vectors are `...7f` in Python, Java, C++ and
  cnano, and `...ff` in C#, Lua and core. The Lua copy carries the comment "should be ...7f ??".
- **Exception mapping and error messages disagreed** across the clients until client codegen G1.
  Nothing pins the fix, so the clients can drift apart again.
- **Coverage is uneven.** A null return from a non-nullable procedure, an unknown object id,
  special numeric defaults and named arguments are tested in Python only.
- **Python as the reference hid its own bugs.** The audit asked of every client "does this match
  Python?", which cannot find a Python bug. A later sweep of Python found 26. Two practices the
  audit had recorded as house style were shared defects, copied across clients.

## Prior art

| Project | Mechanism |
| --- | --- |
| protobuf | One runner sends commands over stdin/stdout to a small testee per language. Each language keeps a checked-in failure list. |
| gRPC | Named interop cases specified in prose. Every client runs against every server. |
| MongoDB drivers | A spec repo of numbered requirements plus YAML tests. Each driver writes one runner. |
| Smithy / AWS SDKs | Clients and protocol tests generated from one model. |

kRPC takes three ideas: a written spec, shared tests run against every client, and more
generated code. A reference implementation alone makes the spec whatever the reference does.

## Decisions

Settled earlier, and kept:

- **The suite is driven from Python.** A Python driver keeps assertions, timing and sequencing in
  one place, and fits pytest and Bazel. Callbacks and threads become commands and notifications.
- **The spec is published in `krpc`**, with the protocol docs. `krpc-docs` holds only this plan.
- **Third-party clients can run the suite later**, so the testee protocol is versioned from the
  start.
- **The single connection and request ids land first.** Merged in #1219. The suite pins 0.8
  behavior, and only additive 1.0 work follows it.

New in this revision:

| Decision | Outcome |
| --- | --- |
| Requirement ids | `<area>-<name>`, where the name is the test's name. `streams-wait-timeout-short` is checked by `test_streams.py::test_wait_timeout_short`. See [spec.md](spec.md) "Naming". |
| Test names | Taken from the existing tests where one exists: the Python stream and event tests, which the other clients already mirror, and the client testing standard's catalog for the rest. |
| One requirement, one test | Variants (each scalar type, each member kind) are pytest parameters of that test. |
| Scripted server | The driver also hosts a scripted server, so the handshake, disconnect and compatibility rules are tested. Python's `ScriptedServer` and the C# and Java `StandInServer`s are the prior art. |
| Codec vectors | Move into the suite as `Encode`/`Decode` commands. A NaN must decode from either sign and encode to some NaN, which ends the vector drift. |
| Testee values | Cross as a `testee.proto` `Value` of plain protobuf fields, never as kRPC wire bytes. A codec bug that is symmetric in one client would otherwise cancel out in the testee. See [harness.md](harness.md) "Values". |
| Python is not the reference | The spec is. Where clients disagree, the spec picks, and the losing clients get expected failures until fixed. |
| Thread safety ([#427](https://github.com/krpc/krpc/issues/427)) | Answered by the spec's concurrency page, and pinned by the `concurrency` profile. Documented in each client guide by #1225, which closed #427. |
| Testee lifetime | One process per test session, with a fresh `Connect` per test. The driver restarts a testee that crashes or times out. `Counter` counts per client, so a fresh connection starts from clean state. |
| Timeouts | The handshake and stall timeouts are `Connect` settings. The spec says clients SHOULD make both settable. |
| Timing | Tests order events through `ConformanceService` (`SetValue`, `Block`, `TriggerEvent`) in place of wall-clock sleeps where they can. Tests that still race the clock are marked `@timing` ([harness.md](harness.md)). |
| `TestService` | Renames and removals wait until the per-client comms tests are deleted (the last PR), so each moves once. Additions land with the infrastructure. |
| Defect rulings | Lua streams, the C++ dropped stream handle, waiting in a callback and Java stream creation are ruled in [defects.md](defects.md) "Decisions". |

## Sequencing

Reviews of the single connection kept finding semantic gaps in the clients, because no agreed client
spec existed to review against. The spec is therefore settled first, and the clients are fixed to
match it afterwards, rather than the single connection chasing a moving target.

| Step | Work |
| --- | --- |
| 1 | Small fixes found while building the suite, ahead of everything, on main. |
| 2 | The single connection and request ids, held to a minimal bar: the server and protocol reviewed in full, the clients on one connection with no regression from 0.7. Client semantics beyond that are the spec's to define. |
| 3 | Done in #1172. Client codegen G1, G3 and G5 ([client-codegen.md](../client-codegen.md)). |
| 4 | The conformance infrastructure, then the spec one section at a time, each reviewed as requirement text. |
| 5 | Client fixes against the spec, each removing expected failures. They stack above the spec, never folded back into the single connection. |
| 6 | 1.0 additions ([#903](https://github.com/krpc/krpc/issues/903), [#251](https://github.com/krpc/krpc/issues/251), [#905](https://github.com/krpc/krpc/issues/905)), each with conformance tests. The suite pins the client tolerance rules that keep them additive ([protocol-compatibility.md](../protocol-compatibility.md)). |

0.8 is not released until the stack lands, so a later PR may still change client behavior or API.

## Pull requests

The suite was built in phases C0 to C7 (below), whose commits cut across areas. The PRs are cut from
the finished tree instead, so each one is the spec of one area plus the tests that are its source.
In the end, the rows from Infrastructure to Delete client tests merged together as #1220.

| PR | Scope |
| --- | --- |
| WebSockets frame length | Merged in #1193. A frame longer than `int.MaxValue` closes the connection with status 1009. Split out of the single connection. |
| Codec and clientgen fixes | Merged in #1194. Bytes default arguments in generated C#, C++ and Lua code, a C# nullable enum return, and a C++ short tuple. |
| Single connection | Merged in #1219. [protocol/single-connection.md](../protocol/single-connection.md), with the settable stall timeout. |
| Infrastructure | Driver, `testee.proto`, the six testees and the clientgen dispatch, the `TestService` additions and `ConformanceService`, the multi-transport TestServer, specgen, the spec index, coverage and testee protocol pages, and the driver in the TestServer archive. Two smoke tests, `connection-connect` and `calls-procedure`. |
| Calls, values, codec | Tests, pages and expected failures for those areas. |
| Errors, objects | As above. |
| Connection | As above, including the serial transport. |
| Streams, events, functions | As above. Server side functions come with events, as their page refers to events. |
| Threading | As above. The section to settle with care: a design note on the reader and dispatcher, stream `get`/`wait`, the timeouts and the order of ending a connection comes first. |
| Delete client tests | Every per-client test the suite covers, then the `EnumDefault` rename and the `EnumReturn` removal. |

Review each section PR by its generated requirement text, not its test code. A client defect it
finds becomes an expected failure, not a fix in that PR.

## Phases

How the suite was built, before it was regrouped into the PRs above. The harness and every
testee came first, on a small first set of tests. Each area then grew on a harness that already
ran all six clients.

| Phase | Scope |
| --- | --- |
| C0 | Spec skeleton in `krpc` (`doc/src/communication-protocols/client-spec/`), with the requirement labels from [spec.md](spec.md). Draft the connection, calls and streams pages from current behavior. |
| C1 | Harness: `testee.proto`, the driver and its fixtures, the scripted server, the Bazel macro and the Python testee. The first set below passes for Python. |
| C2 | The Java, C#, C++, Lua and cnano testees on the first set, with the clientgen dispatch backend and the expected-failures files. Java proves the `threads` notifications, Lua and cnano the profile skips. |
| C3 | Calls, values, codec, errors and objects in full, with the `TestService` additions. |
| C4 | Streams and events in full, with `ConformanceService` and the `threads` profile. Also `calls-request-ids` and `objects-types-from-different-connections`, moved from C3, and the connection page's remaining tests. `events-custom-event` moves to C5 with the functions. |
| C5 | Server-side functions, and the `serialio` transport for cnano. |
| C6 | Delete the per-client tests the suite replaces ([client-tests.md](client-tests.md)), then the `TestService` renames and removals. |
| C7 | Document the testee protocol, and ship the driver with the TestServer archive for third-party clients. |

A spec page is published only once its tests run.

### First set

Fifteen tests, chosen to use each harness mechanism once: `Hello` and profile skips, `Connect`,
the scripted server, `Invoke`, `Value` conversion, errors, `AddStream`, `Wait` and callback
notifications. All use members `TestService` has today.

| Area | Tests |
| --- | --- |
| Connection | `connection-connect`, `connection-client-name`, `connection-close`, `connection-calls-after-close-raise`, `connection-refused` (scripted server) |
| Calls | `calls-procedure`, `calls-class-method` |
| Values | `values-scalar-arguments` (the five existing `...ToString` types), `values-string` |
| Errors | `errors-mapped-exceptions`, `errors-message` |
| Objects | `objects-equality` |
| Streams | `streams-procedure`, `streams-wait`, `streams-callback` (profile `streams`, skipped in Lua and cnano) |

## Open questions

- **Transports per target.** Every testee over TCP. The local socket only for the connection page,
  as the transport sits below everything else.
- **Server-side function tests.** Settled in C5: the driver builds functions with `Invoke`s of each
  client's `KRPC.Expression` stubs, with no tree format of its own. The builders (Python's
  compiler, C#'s LINQ) keep their own per-client tests.
