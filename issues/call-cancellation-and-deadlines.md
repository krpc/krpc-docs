# Cancel a call, and give a call a deadline

A running call such as `WarpTo` or a yielding wait ends only by completing or by disconnect. A call that timed out on the client still runs later, so a setter can land after the script has moved on.

Proposal, as a follow-up to request ids (#1175):

* `Cancel { id }` names a request by its id, and the server drops it, queued or yielding. The
  overtakeable case lands in 1.0 with
  [operations](../design/synchronization/scheduling/operations.md#overtakeable-requests).
* A deadline on `ProcedureCall`. The server skips a call whose deadline has passed.

Both are the same check in the server core, so they are built together.

Design: [grpc-support.md](https://github.com/krpc/krpc-docs/blob/main/design/protocol/grpc-support.md), "gRPC features kRPC lacks".
