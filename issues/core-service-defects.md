# Service layer: defects found by the cleanup audit

Found by the audit of `core/src/Service` in the [code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-service.md)). Each is small and needs its own fix.

## Scanner and validation

 * **A nested service is always rejected.** `ValidationUtils.ValidateKRPCService` walks the declaring
   types but tests `type`, which has the attribute. A `KRPCService` nested in any class fails with
   "must not be declared inside another KRPCService". No test covers nesting.
 * **An enumeration error names a class.** `ValidateKRPCEnum` reports "KRPCClass ... is declared
   inside a KRPCService, but has the service name explicitly set".
 * **`GetNullable`'s error says "attribute"** where it means a method.
 * **A bad default value aborts the scan.** A `KRPCDefaultValue` value constructor with no public
   `Create` throws a `NullReferenceException`, and a throwing `Create` a
   `TargetInvocationException`. Neither is a scan error, so the exception escapes
   `Scanner.GetServices` in place of one error naming the procedure.
 * **A cref to an overloaded method aborts the scan.** `ResolveMethodCref` calls
   `Type.GetMethod (name)`, which throws `AmbiguousMatchException` when a procedure shares its
   name with another public method, even one with no attribute. Seen in a test: an unattributed
   `FloatToString (double)` beside the `FloatToString (float)` method fails the `M:` cref to it.
   The exception is not a scan error. `DocumentationUtils.Transform` also throws
   `InvalidOperationException` on a CDATA node (unverified).
 * **A first error in throw mode loses its context.** With no error list, as in
   ServiceDefinitions, `HandleError (errors, context, Exception)` rethrows without the "In
   service X: " prefix that the string overload adds.
 * **Any `Messages` type passes as an RPC type.** Every class in `KRPC.Service.Messages` is an
   `IMessage`, but only `Services`, `ProcedureCall`, `Stream` and `Event` encode. A procedure
   returning, say, `Messages.Class` passes the scan, is written to the definitions as code
   `CLASS` with no service or name, and fails at call time. `extending/types.rst` says the whole
   namespace serializes.
 * **An eight-item tuple passes the scan (unverified).** `IsATupleCollectionType` accepts
   `Tuple<..., TRest>`; the item limit is enforced only by the `KRPC` service's type and
   expression code.
 * **`Scanner.GetMappedExceptionTypes` rescans every assembly on each call.** `DocumentationUtils`
   calls it once or twice for each type cref it fails to resolve, during the scan. It also maps
   the exceptions of services the scan later drops.
 * **Documentation lookup is quadratic.** `DocumentationExtensions.GetDocumentation` scans every
   `<member>` node per lookup: SpaceCenter's 2575 nodes for each member at load.

## Calls and streams

 * **An exception type the scan dropped fails the error report.** `Services.HandleException`
   validates a thrown `[KRPCException]` type to find its service. A type the scan reported and
   dropped, such as one that is not public, throws a `ServiceException` from inside the error
   handler. In a multi-call request the whole request then fails with the validation message,
   and the other calls' results are lost.

 * **A yielded call that throws fails the whole request.** `Services.ExecuteCallInto (procedure,
   continuation, result)` rethrows as `RPCException`, which reaches `Core.ExecuteContinuation` and
   becomes a request-level error. A call that fails without yielding gets a per-call error, and
   the other calls of the request keep their results. `ServicesTest.HandleBlockingRequestArgsThrows`
   catches the exception by hand. No conformance test covers yield-then-throw.
 * **The argument masks wrap past 31 parameters.** `SetArguments` uses `1 << index` in an `int`
   and `CheckArguments`. No procedure has that many.
 * **A NaN stream rate turns off rate limiting.** `SetStreamRate` takes negative and NaN rates.
   After a NaN, the stream's due time stays NaN and the stream runs on every update until the
   rate is set to 0. A negative rate acts as unlimited.
