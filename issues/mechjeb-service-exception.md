# MechJeb: remove `MJServiceException` in favor of the mapped exceptions

**Status:** done, merged as [PR #1435](https://github.com/krpc/krpc/pull/1435) (2026-11-29).

`MechJeb.MJServiceException` is an exposed exception documented as "A general error in the
service", with a message and nothing else. It came in with Genhis' KRPC.MechJeb and shipped in
0.8.0. Every place that throws it has a better fit among the exceptions the server already maps:

| Where | Cause | Replacement |
| --- | --- | --- |
| `SmartASS.InterfaceMode` and `SmartASS.AutopilotMode` set to `Automatic`, `Translatron.Mode` set to an internal value, `SmartRCS.Mode` set to `ZeroVelocity` | The setter rejects the value | `ArgumentException`, which clients see as `KRPC.ArgumentException` |
| `SmartASS.AdvancedReference` getter | MechJeb uses a reference that `AttitudeReference` lacks | `InvalidOperationException` |
| `MechJeb.Module` and `ManeuverPlanner.Operation`, "module or operation not found" | The installed MechJeb lacks a module or operation the service binds to | `ModMemberMissingException`, as for any other missing mod member |
| `Operation.MakeNodes`, around an unexpected exception from MechJeb | Re-throws MechJeb's message under its own type | Let the exception through. The server sends it as the general `Error`, with the same message |

`OperationException` stays, as it reports an operation that cannot make its nodes.

The change breaks a client that catches `MJServiceException` by name, so it lands in 1.0 with a
**Breaking:** changelog entry. It removes the exception's entry from the MechJeb API page. The
Translatron, SmartRCS and SmartASS in-game tests expect `ArgumentException` in its place.

Labels: `enhancement`, `service`, `ksp`, `mods`.
