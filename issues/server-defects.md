# KSP server plugin: defects found by the cleanup audit

Found by the audit of `server/src` in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/server.md)). The branch fixes the edit save order, the
log level, the `%2F` decoding, the wall clock and the connection prompt; `MainWindow.OnDestroy`
went with the cleanup. The rest are open.

## Server window

 * **`MainWindow.OnDestroy` can throw.** `core` is set in `Init`, which `Window.OnGUI` skips while
   the game UI is hidden, as during a scene load. A scene change requested before the window's
   first drawn frame destroys a window that never ran `Init`, and the unsubscribe dereferences
   null.
 * **Saving an edited server writes the file before creating the server.** `MainWindow` calls
   `ReplaceServer` and saves, then `core.Replace (newServer.Create ())` with no catch. A throwing
   `Create`, such as a mod protocol's, leaves the file with the new settings, the old server
   running, and the exception escaping `OnGUI`. KSA creates first and reports the error.
 * **The windows use the wall clock.** `InfoWindow`'s 0.2 s refresh and `MainWindow`'s activity
   light use `DateTime.Now`. When the clock goes back, as at the end of daylight saving, the
   info values freeze and a client shows active for an hour. KSA uses a monotonic count.
 * **`ComboOptionsStyle`'s border is uneven.** `x > texture.width - border` makes the right and
   bottom edges one pixel narrower than the left and top. Cosmetic.
 * **`comboButtonPositions` gains entries per edit.** The static dictionary is keyed by combo
   ids, and each `EditServer` makes new ones. A few entries per edit, for the process.

## Connection prompt

 * **"Allow (don't ask again)" leaves the dialog's request open.** The button turns on
   auto-accept, and since #1448 `Core` then allows the client itself, on the next poll, with no
   request event. The dialog never sees the request answered, so it holds the request until the
   client disconnects. It then logs "disconnected before the player allowed or denied it" for an
   allowed client. If auto-accept is turned off again meanwhile, the next client's prompt is
   ignored until then. Found in the smoke test of the server cleanup, and fixed there: the
   button closes the dialog. KSA's prompt closes itself on any answer, and drops an answered
   request at the next client, so it is unaffected.

## Settings

 * **A bad `logLevel` is reported to stdout.** `ConfigurationFile.AfterLoad` writes the message
   with `Console.WriteLine`, which does not reach `KSP.log`. `Enum.Parse` also takes a number,
   so `logLevel = 7` sets an undefined level.
 * **`%2F` in a setting turns into `/`.** `Encode` replaces `//` only, and `Decode` every `%2F`.
   A setting holding a literal `%2F`, such as an encoded path in an origin, changes on the next
   load.

## Settings reload

 * **A reload of a kept settings file leaves the running servers behind.** When `settings.cfg`
   cannot be read at startup, the servers are built from the defaults. A later read replaces
   `Configuration.Servers` with the file's, while `Core` keeps the default servers: their
   Edit finds no settings, and the next save drops them from the file. The reload before each
   window save had the same gap; the retry at each scene change that replaced it does too.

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
