# Release what a yielded call holds when its client disconnects

**Status:** fixed by PR 0 of the scheduling work, built 2026-12-05 and not yet opened.
`ScanSat.Map` destroys its map in a `finally`, which a disconnect runs. `//core:test` covers the
drop, and `test_scansat.py` the disconnect during a render.

A procedure that yields keeps its state in the continuation it throws. `Core` drops a
continuation whose client has disconnected (`ExecuteRequests` in `core/src/Core.Update.cs`), and the procedure has no hook to run on that drop. A continuation that
holds a game resource leaks it.

* `ScanSat.Map` builds a `SCANmap` with its own `RenderTexture` over many frames. It destroys the
  map once the render completes or throws. A client that disconnects mid-render leaves the map and
  its texture behind until the game exits.
* The other yielding procedures hold nothing that needs releasing: the `Debug` teleport waits, the
  `AutoPilot` wait, staging, the EVA ladder and boarding waits, the editor and scene loads.

**Operations in 1.0 solve this** ([operations.md](../design/synchronization/scheduling/operations.md)):
a cancel or a disconnect disposes the operation's iterator, which runs its `finally` blocks.
`ScanSat.Map` moves to an operation and destroys its map in a `finally`. What remains here is the
test of the drop, which moves to PR 0 of the scheduling work. The earlier proposal follows.

Earlier proposal:

* A continuation that holds a resource is wrapped with a release action, such as
  `YieldException<T> (continuation, release)`. `Core` runs the action when it drops the
  continuation on client disconnect, and on any other path that drops it.
* Test the drop in `//core:test` with a continuation that counts its releases.
* An action queued by `Services.RunInUpdate` (D35 in the
  [scheduling design](../design/synchronization/scheduling/README.md#decisions)) belongs to its
  call, and is dropped with it. Today a queued scene load or EVA spawn runs after its client has
  gone.
* The same hook serves call cancellation
  ([call-cancellation-and-deadlines.md](call-cancellation-and-deadlines.md)), which drops a
  yielding call.
* Move `ScanSat.Map` to it.

Until then, a service can track its yielded state in a `ClientOwnedObjects` collection with a
release action, swept by a `ClientCleanupAddon`. It removes the entry when the call completes,
and the sweep releases the entries of a disconnected client.
