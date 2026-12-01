# Core update loop: defects found by the cleanup audit

Found by the audit of `core/src/Core.cs` and `core/src/Scheduling` in the
[code cleanup sweep](../design/code-cleanup.md)
([findings](../analysis/code-cleanup/core-core.md)). All three are fixed on branch
`cleanup-core-core` (ruled 2026-12-01), each with a test in `UpdateFailureTest`.

 * **A throw while answering a call runs the update's calls again.** `ExecuteContinuation`
   catches what a procedure throws, but not what writing its response throws, such as a mod
   transport's `Call.Complete`. The throw leaves `ExecuteRequests` with `rpcContinuations` still
   full. The next update executes the whole list from the start, so calls already answered run
   a second time and send a second response. The calls the batch had deferred or that yielded
   are dropped, as the next update clears `rpcYieldedContinuations`.
 * **A throwing `OnClientActivity` handler drops the client as malformed.** The handler runs
   inside the `try` around the request read in `PollRequests`. A throw there disconnects the
   client with "Failed to read a request", and the request it read is lost. The two window
   handlers do not throw today.
 * **A throw while writing a stream update leaves the call context set.** `UpdateStreams` sets
   `CallContext` per client and clears it after the loop. A throw from `Stream.Write` skips the
   clear and the streams' `Sent`, so the next update sends the same results again.
