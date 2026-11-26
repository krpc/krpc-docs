# Per-thruster RCS control through an optional Harmony patch

[PR #1245](https://github.com/krpc/krpc/pull/1245) adds per-nozzle RCS control through
IndividualRCS, a mod with a Harmony patch on `ModuleRCS.FixedUpdate`. The patch was offered to
KSPCommunityPartModules as
[KSPCommunityPartModules#29](https://github.com/KSPModdingLibs/KSPCommunityPartModules/pull/29).
It has had no response since 2026-11-02, and IndividualRCS was never released. We stop waiting,
and kRPC carries the patch itself.

Stock KSP has no other route. `AdjusterRCSBase` hooks the rotation input, the linear input and
`IsAdjusterBreakingRCS`, and none of them reach the per-nozzle loop in `ModuleRCS.FixedUpdate`.

## Proposal

* **Harmony is optional.** kRPC binds HarmonyKSP by name through a `ModAPI` integration, as for
  any other mod, so kRPC never references `0Harmony.dll` at compile time. Without Harmony,
  `RCS.ThrustersOverride` throws, and every other RCS member works as now.
* **Best effort.** The patch is applied once, as the game loads. Any failure leaves `ModuleRCS`
  unpatched, and stock RCS behavior continues on every part:
  * Harmony missing: logged at info level, and no entry in the problems window.
  * Harmony installed, patch fails: a failed integration in the problems window, with the reason.
    "Don't show again" hides it until the problems change.
  * Either way, `ThrustersOverride` throws with the reason.
* **A prefix in place of a transpiler.** The prefix returns true for every module kRPC has not
  taken over, so the stock method runs. For a module with an active override, it runs our copy of
  the stock thruster loop with the client's levels, and returns false. The IL pattern matching of
  #1245's transpiler goes. KSP 1.12.5 is final, so the copied loop cannot drift from the stock one.
* **The override follows the other actuator overrides.** It goes through `ClientOwnedOverrides` in
  `ActuatorControlAddon`, released when the client disconnects or the vessel changes.
* **API from #1245**, its names reviewed when built: `RCS.ThrustersOverride`,
  `Thruster.ThrustLevel`, `Thruster.MaxThrust`, `Thruster.MinThrustLevel`, `Thruster.MinThrust`.
  The `IndividualRCSAvailable` property goes, replaced by an availability property for the patch.
  The reflection in `Thruster.MaxThrust` moves to `Accessor`.
* **Credit.** The contributor of #1245 can rework the PR, or we do it with their commits kept.

## Tests

In game:

* With Harmony installed: per-nozzle levels fire the expected nozzles, a released override
  returns to stock control, and a disconnect releases it.
* Without Harmony: `ThrustersOverride` throws, and stock RCS works.
* A forced patch failure, through a test hook: the problems window lists it, stock RCS works,
  and `ThrustersOverride` throws.

## Open questions

* **RCS subclasses that override `FixedUpdate`.** A patch on `ModuleRCS.FixedUpdate` misses an
  override that does not call the base method. RealFuels 15.16.1 has no `ModuleRCSFX`, but other
  mods may ship one. List them, and either patch them too or document the limit.
* **Other mods' patches on `ModuleRCS.FixedUpdate`.** Check the pinned mods for one, and decide
  whether a conflicting patch counts as a failure for the problems window.
