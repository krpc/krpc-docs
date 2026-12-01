# Expression builder: defects found by the cleanup audit

Found by the audit of the expression builder in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-service-expression.md)). None is fixed by the cleanup.

 * **An event on a nullable boolean function reports a false error.** `KRPC.EventCondition`
   checks `FunctionSpec.Type`, which is the underlying type, so it takes a `bool?` function.
   When the function evaluates to null, the condition throws "The function evaluated to null,
   which its result does not allow". The fix is a ruling: refuse a nullable function in
   `AddEvent`, or treat null as false. For the `KRPC` service cleanup unit. Found by reading;
   confirm with a test first.
 * **A null lazy sequence at a position whose elements cannot be null.** `CheckNulls` wraps a
   lazy sequence in `Select` to check its elements, and skips the null check of the sequence
   itself. A null sequence would fail with a .NET `ArgumentNullException ("source")` in place of
   the position's message. No builder found so far produces a null lazy sequence, so this may be
   unreachable.
