# Server: a service can mark a procedure as not streamable

A stream runs every operation and starts it again once it ends ([getter-operations.md](getter-operations.md)). A stream of an operation that acts on the game, such as `SpaceCenter.WarpTo`, repeats the action after each run. A stream of a plain procedure with side effects already repeats them in every update.

The core marks its own such procedures with `NotStreamableAttribute`, and a stream of one is refused when it is added: `KRPC.ReleaseTick`, `HoldTick`, `NextTick` and some `Expression` members. The attribute is internal to the core, so a third-party service has no way to do the same.

## Proposal

* **Make `NotStreamableAttribute` public**, in `KRPC.Service.Attributes`, and document it with the other attributes in `doc/src/extending/attributes.rst`.
* **Allow it on a property**, so a getter operation can opt out, and on an extension property's getter.
* **Say which procedures cannot be streamed** in the API reference, through docgen, as a client finds out only from the error.

## Questions

* A function stream or event is not restricted by the attribute: a program that calls an action in one repeats it, by its own choice (ruled 2026-12-06 in [yielding-procedures.md](../design/server-side-functions/yielding-procedures.md#rulings)).
* Should the built-in services mark their acts, such as `SpaceCenter.WarpTo` and `LaunchVessel`? Each one breaks a program that streams it.
* Should the flag reach clients through the service definitions, so that the client refuses the stream before sending it? That is a protocol addition, and could wait for `Procedure.operation` in 1.0.
