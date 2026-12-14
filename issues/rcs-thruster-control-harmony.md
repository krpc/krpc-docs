# Per-thruster RCS control through an optional Harmony patch

**Status:** done by [PR #1506](https://github.com/krpc/krpc/pull/1506), merged 2026-12-13 for 0.9. It replaces
[PR #1245](https://github.com/krpc/krpc/pull/1245) and keeps the contributor's commit.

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
* **Two patched methods, with no copy of the game's loop.** Each acts only on a module kRPC has
  taken over:
  * `ModuleRCS.FixedUpdate`: a prefix sets the private inputs so that the thruster loop runs while
    a level is above zero, and a postfix restores them.
  * `ModuleRCS.CalculateThrust`, which the loop calls once per nozzle and nothing else calls: a
    prefix replaces the demand with the level of the nozzle.
  * The game's code does the rest, so other mods' patches on the loop still run, and no
    decompiled game code goes into the repo. #1245's transpiler goes.
* **The override follows the other actuator overrides.** It goes through `ClientOwnedOverrides` in
  `ActuatorControlAddon`, released when the client disconnects or the vessel changes.
* **API, trimmed from #1245:**
  * Kept: `RCS.ThrustersOverride`, and `Thruster.ThrustLevel`, which returns the level that was
    set, and throws for the thruster of an engine.
  * `Thruster.MinThrustLevel` moves to `RCS.MinThrustLevel`, as it belongs to the block.
  * `Thruster.MinThrust` and `MaxThrust` go. `RCS.AvailableThrust` is the thrust of each nozzle.
    The getters of #1245 called `CalculateThrust`, which uses propellant on each read.
  * `SpaceCenter.HarmonyAvailable` replaces `IndividualRCSAvailable`.
* **No KSPCommunityPartModules path yet.** If KSPCommunityPartModules#29 is merged, kRPC can install
  its adjuster in place of its own patch. That mod needs Harmony, so kRPC's patch works wherever
  the adjuster would.
* **Credit.** We do it on top of #1245, with the contributor's commit kept.

## Tests

In game:

* With Harmony installed: per-nozzle levels fire the expected nozzles, a released override
  returns to stock control, and a disconnect releases it.
* Without Harmony: `ThrustersOverride` throws, and stock RCS works.
* A patch failure has no in-game test. The core tests cover a mod integration that fails to load.

## Other mods

None of the mods pinned in the registry on 2026-12-12 derives a class from `ModuleRCS`, or patches
`FixedUpdate` or `CalculateThrust`. The stock `ModuleRCSFX` overrides neither.
