# Server: a server side function can pause the stream or event that evaluates it

A stream of a remote procedure pauses while its object is not loaded or the procedure is not available in the game scene. It keeps its last value, and resumes after. A function stream or a function event cannot pause:

| Stream | On `ObjectNotLoadedException` or `UnsupportedSceneException` |
| --- | --- |
| A remote procedure (`ProcedureCallStream`) | Pauses, through `Services.IsHeld` |
| A function (`FunctionStream`) | Ends, as on every exception |
| A function event (`KRPC.AddEvent`, `EventStream` with `canBeHeld` false) | Ends, as on every exception |

The function cannot pause on these by default, as the guides explain. A function can have side effects before the exception, and the next update would repeat them. So the author decides. Today the author can only catch the exception and return a stand-in value, such as `0.0` for an altitude in `NotLoadedStream.py`. The program then reads the stand-in as a real value.

## Proposal

* **A pause exception**, `KRPC.PauseException`, a `[KRPCException]` in the `KRPC` service. A function raises it with the existing throw node: `raise conn.krpc.PauseException("...")` in Python, `throw` in C#.
* **`FunctionStream` holds on it.** The update returns with no new value, the stream keeps its last one, and the next update evaluates the function again.
* **A function event holds on it too.** The update skips the check and the event stays alive.
* **Anywhere else it is an ordinary error**, such as in `RunFunction` or thrown by a service procedure, as nothing there can pause.
* **Typical use**, once [function-scene-check-exception.md](function-scene-check-exception.md) makes the scene error catchable by name:

  ```python
  def altitude_km():
      try:
          return flight.mean_altitude / 1000
      except conn.krpc.ObjectNotLoadedException:
          raise conn.krpc.PauseException("vessel not loaded")
  ```

## Not part of yielding functions

[Resumable functions](../design/server-side-functions/yielding-procedures.md#resumable-functions) resume a `RunFunction` part way through, and leave function streams and events refusing waits. A pause needs no resume point, as a stream already evaluates its function from the start on each update. So this issue stands on its own, and does not wait on operations.

## Work

* Core: the exception, the hold in `FunctionStream` and `EventStream`, and `FunctionStreamTest` cases for a held stream, a held event and a pause in `RunFunction`.
* Clients: the exception comes with the generated `KRPC` service. A conformance test covers a function stream that pauses and resumes, and a spec requirement goes with it.
* Docs: the "Loads and unloaded vessels" part of the server side functions guide, and the function sections of each client guide, show the pause in place of the stand-in value.
* Changelog: a feature entry under `server` and `experimental/ksa`, and one per client guide that shows it.

## Questions

* The name: `PauseException`, `StreamPausedException` or `HoldException`.
* Whether a function stream should also take an opt-in to hold on `ObjectNotLoadedException` and `UnsupportedSceneException` with no catch, as a flag to `AddStream`.
