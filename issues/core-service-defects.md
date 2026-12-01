# Service layer: defects found by the cleanup audit

Found by the audit of `core/src/Service` in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-service.md)). The audit found fourteen; eleven are fixed
on branch `cleanup-core-service` (ruled 2026-11-30). These are left, each needing its own fix.

 * **`Scanner.GetMappedExceptionTypes` rescans every assembly on each call.** `DocumentationUtils`
   calls it once or twice for each type cref it fails to resolve, during the scan. It also maps
   the exceptions of services the scan later drops, so a cref can resolve to an exception absent
   from the service definitions. Caching it changes which crefs resolve, so it needs a small
   design.
 * **A NaN stream rate turns off rate limiting.** `KRPC.SetStreamRate` takes negative and NaN
   rates. After a NaN, the stream's due time stays NaN and the stream runs on every update until
   the rate is set to 0. A negative rate acts as unlimited. Ruled 2026-12-01: refused, on branch
   `cleanup-core-service-krpc` ([findings](../analysis/code-cleanup/core-service-krpc.md)).
 * **The argument masks wrap past 31 parameters.** `SetArguments` and `CheckArguments` track the
   arguments given in an `int` bit mask. No procedure has that many parameters.
 * **`KRPC.GameScene` throws in KSA with no system loaded.** KSA sets `CallContext.GameScene` to
   `None` there, and the getter throws the internal error "Unknown game scene". Found by the
   `KRPC` service audit.
 * **`GetStatus` reports protocol version 0 outside the message server.** A client of another
   transport, such as the HTTP gateway, gets 0. The documentation says "the protocol version of
   the connection". Found by the `KRPC` service audit.
 * **A tiny stream rate turns off rate limiting.** Below about 1e-35 Hz, `1000 / rate`
   overflows, so the stream's delay is infinite and it stops updating. A later rate change then
   leaves its due time NaN, and it runs on every update. Refusing a rate whose delay is not
   finite fixes it. Found by review of the `KRPC` service unit; left for later (ruled
   2026-12-01).
