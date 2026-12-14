# KSP server plugin: defects found by the cleanup audit

Found by the audit of `server/src` in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/server.md)). The defects of the window, the prompt
and the settings are fixed on `main`. These are open.

## Client-owned state

 * **A throwing release strands the rest of a collection.** `ClientOwnedObjects.Clear` and
   `ReleaseDetached` empty the list before releasing. A release that throws leaves the later
   objects unreleased and out of the collection. The release actions today are `Destroy` calls.
 * **The last scene load queued in a frame wins.** `GameSceneSwitcher.QueueLoad` holds one load.
   Two in one frame, from two clients or two RPCs, drop the first; a `SpaceCenter.LoadFlight`
   whose load was dropped keeps yielding, or returns for another vessel.

## SpaceCenter, for its unit

 * **`Force.Remove` ignores the owner.** It calls `ClientOwnedObjects.Remove`, so a client can
   remove another's force. Every other client-created object checks the owner.
 * **A part highlighted twice has two entries.** `PartHighlightAddon.Add` permits duplicates; a
   later disconnect sweeps the stale entry and clears another client's highlight.
