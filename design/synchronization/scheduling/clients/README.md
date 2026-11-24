# Client constructs for scheduling

**Status:** in review, 2026-11-23. Python, C#, Java, JavaScript, C++ and Lua settled. The other clients follow it, one at a time.

How each client exposes the [scheduling design](../README.md) in its own language. The protocol,
the `KRPC` procedures and the server behavior are settled in the
[API reference](../../README.md#c-protocol-and-krpc-api). These docs cover only the constructs a
program writes.

## Docs

One per client, each with the same sections in the same order:

| Doc | Client |
| --- | --- |
| [python.md](python.md) | Python |
| [csharp.md](csharp.md) | C# |
| [java.md](java.md) | Java |
| [js.md](js.md) | JavaScript |
| [cpp.md](cpp.md) | C++ |
| [lua.md](lua.md) | Lua |

To come: C-nano. Go joins when its client lands.

## Sections

| # | Section | Release |
| --- | --- | --- |
| 1 | Phases and tick numbers: `TickPhase`, `CurrentTick`, `CurrentPhase` | 1.0, generated |
| 2 | Streams and events with settings, and changing a stream's phases | 1.0 |
| 3 | The tick and phase of a stream value | 1.0 |
| 4 | A lockstep loop: `WaitForPhase`, holds, `ReleaseTick` | 1.0 generated. The loop helper later |
| 5 | Reverse streams of a procedure and of a function | 1.0 |
| 6 | Calls while paused, and the auto-pilot at a phase | 1.0, generated |
| 7 | `submit` and futures, operations included | 1.0, PR 10 |
| 8 | Batches, and a batch at a phase | After the split |
| 9 | Fire-and-forget | After the split |
| 10 | Async integration | After the split |

"Generated" means clientgen produces the construct from the service definitions, with no client
code of its own. Sections 2, 3 and 5 are the 1.0 client work, PRs 8 and 9 in the
[work table](../README.md#work).

## Shared Rules

These hold in every client. A client doc records only where its language departs from them.

* **The procedures stay callable as generated.** Every construct here is a convenience over a
  `KRPC` procedure a program can also call directly, such as `WaitForPhase`.
* **One name per concept**, in the language's case: `phases` for the phases a stream runs at, `tick`
  and `phase` for where a value came from, `update` for a reverse stream write, `submit` for a
  non-blocking call.
* **Stream settings are optional parameters** after the call, with no settings object (D24). A
  client that takes a procedure and its arguments in one list keeps them apart: keyword-only in
  Python, leading in Java, and a leading object in JavaScript.
* **Reverse stream updates are merged on the client** (D42): one message for every dirty stream,
  latest arguments only. During a hold, they go out before the next request.
* **Batches do not nest** (D43). An update inside a call batch is allowed, and stays outside it.
* **A reverse stream reports its error as a stream does.** The error ends it, and the next `update`
  raises it.
* **A stream value carries its tick and phase** where the language can return a small record
  cheaply. Reading the value alone stays as it is today.
