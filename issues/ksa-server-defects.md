# KSA server: defects found by the cleanup audit

Found by the audit of `experimental/ksa/server` in the
[code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/ksa-server.md)). The entries marked *Fixed* are fixed on
branch `cleanup-ksa-server`, by a ruling; the rest are open.

## Server window

 * *Fixed.* **The info window uses the wall clock.** `InfoWindow`'s 0.2 s refresh is timed on
   `DateTime.UtcNow`. When the system clock steps back, the values freeze until it catches up.
   KSP moved to a monotonic clock in the server cleanup.
 * *Fixed.* **A settings file kept at startup is never retried.** A `settings.toml` that cannot be read
   at startup, for example while another program holds it, is kept, and no setting is saved for
   the session. KSP retries the load at each scene change.
 * **An empty error entry stays after a save.** `Addon.ServerErrors` adds an entry that a
   successful save leaves empty. Harmless.

## Connection prompt

 * *Fixed.* **An answer can be lost.** The stored request is dropped when another client's request
   event comes first, if the player has answered it. The answering client then asks again, and
   the player sees a second prompt. The comment says the request is dropped only for a client
   that has gone.
 * *Fixed.* **The prompt stays open for a client that disconnected**, and holds every other client
   until the player answers it.
 * **The prompt stays open after auto-accept is turned on in the window.** The core then allows
   the client with no further event, and the answer goes nowhere. If auto-accept is turned off
   again first, the next client waits until the stale prompt is answered. KSP's dialog has the
   same gap.
 * **KSP logs a disconnect "before the player allowed or denied it"** when the player had
   answered, and the client left before the answer was passed on.
 * *Fixed.* **KSA and KSP close the prompt on different server stops.** KSP closes it on any one stop,
   KSA once no server runs, and not at unload.

## gRPC

 * **A pending client's calls never end.** When a connection closes while its client is still
   pending, the client leaves `pending` with its stream never ended, and its queued calls never
   complete or abort. Kestrel has already aborted the requests, so only the tasks leak.
 * **A class id is decoded with no wire type check.** A length-delimited field 1 in a class
   message decodes as id 0, a null object, where it should be an error.
 * **A call in flight can hold the game at a stop.** `GrpcServer.Stop` waits for Kestrel's
   graceful shutdown on the main thread, before it ends the clients' streams. A call that
   completes only on the main thread then holds the game until the shutdown timeout. Unverified in
   the game.
 * **A client the player disconnects keeps its connection.** `Remove` leaves it in
   `connections`, so every later call on that connection fails with Unavailable.
 * **`ProtoCodec` skips `Encoder`'s checks.** It accepts an undeclared enum value, and truncates an
   out-of-range 32-bit integer, where the other protocols reject both.
 * **The KRPC service is not served over gRPC.** HTTP serves it, except `Expression` and `Type`.
   Ruled 2026-12-02: gRPC serves it, except the procedures marked `Internal`. `protogen.py`
   generates it too.
 * *Fixed.* **`GrpcClient.Connected` is false while the client is pending.** Core's message clients are
   connected while pending, as the `IClient` documentation implies.

## Client objects

 * *Fixed.* **`ClientObjects` releases inside `List.RemoveAll`.** A release that throws leaves the list
   partly compacted, and escapes into the server update. Today's releases only set flags.
 * *Fixed.* **Any client can remove another client's drawing, window or orbit.** KSP throws for an
   object another client created.
