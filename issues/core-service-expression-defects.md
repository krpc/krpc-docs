# Expression builder: defects found by the cleanup audit

Found by the audit of the expression builder in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-service-expression.md)). None is fixed by the cleanup.

 * **A null `bool?` condition reports a false error.** `If`, `IfThenElse` and `While` take a
   nullable boolean condition and fail on a null with "The condition is null, which its type
   does not allow", which is false for a nullable condition. The event version of this defect
   is fixed on branch `cleanup-core-service-krpc` ([findings](../analysis/code-cleanup/core-service-krpc.md)),
   whose message names the event.
 * **A null lazy sequence at a position whose elements cannot be null.** `CheckNulls` wraps a
   lazy sequence in `Select` to check its elements, and skips the null check of the sequence
   itself. A null sequence would fail with a .NET `ArgumentNullException ("source")` in place of
   the position's message. No builder found so far produces a null lazy sequence, so this may be
   unreachable.
