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
   the rate is set to 0. A negative rate acts as unlimited. Refusing them is an RPC check, for the
   `KRPC` service cleanup unit.
 * **The argument masks wrap past 31 parameters.** `SetArguments` and `CheckArguments` track the
   arguments given in an `int` bit mask. No procedure has that many parameters.
