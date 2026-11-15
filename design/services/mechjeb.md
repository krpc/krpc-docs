# MechJeb2 service

**Status:** in progress. Phase 1, the port, done in PR #1326, except its 0.8.0 changelog and
the removal of `Operation.MakeNode`, which must land before 0.8.0 ships. Phases 2 to 8, the overhaul and the stage stats,
not scheduled. Issues [#288](https://github.com/krpc/krpc/issues/288)
(MechJeb2 and Kerbal Engineer Redux services; KER is in
[kerbal-engineer-redux.md](kerbal-engineer-redux.md)) and
[#311](https://github.com/krpc/krpc/issues/311) (stage stats), from the
[mod integrations index](../../issues/mod-integrations-index.md).

In this doc, #13, #22, #28, #29 and #30 are KRPC.MechJeb issues and PRs, linked under
[External work on KRPC.MechJeb](#external-work-on-krpcmechjeb). Other numbers are kRPC's.

## Goals

* A MechJeb2 service in `krpc`, ported from Genhis' third-party
  [KRPC.MechJeb](https://github.com/Genhis/KRPC.MechJeb) and improved.
* Stage stats from MechJeb's fuel-flow simulation, the open ask in #311.

## Context

| | |
| --- | --- |
| KRPC.MechJeb | 0.7.1, 2024-12-23, for KSP 1.12, kRPC 0.5.4 and MechJeb 2.14.3.0. GPL-3.0, as kRPC's mod services are |
| Covers | Ascent autopilot (classic, gravity turn, PVG), landing, docking, rendezvous and airplane autopilots, node executor, maneuver planner, SmartASS, SmartRCS, staging, thrust, RCS and deployable controllers, Translatron, target |
| Its to-do list | Advanced transfer maneuver, attitude adjustment, rover autopilot, spaceplane autoland |
| Fuel-flow simulation | `MechJebLib/FuelFlowSimulation`. Splits a KSP stage where its engines burn out at different times, and handles Realism Overhaul residuals and HTP, which the stock delta-v simulation behind `Stage` does not |

## Compatibility with KRPC.MechJeb 0.7.1

Scripts written for Genhis' last release, KRPC.MechJeb 0.7.1, are the service's existing users.
The service treats 0.7.1 as its previous release.

* **Changelog baseline.** Entries for `service/MechJeb` are relative to 0.7.1. A member removed
  or changed since 0.7.1 gets an entry, even though it never shipped in kRPC.
* **Deprecate rather than remove.** A 0.7.1 member that the service replaces is deprecated for
  one release cycle, then removed in the next release. This holds for the port and for every
  phase of the overhaul.
* **Exceptions.** These are removed outright, each with a `**Breaking:**` entry:
  * A member whose MechJeb feature is gone in 2.15, which cannot keep working. The port's
    "Removed with MechJeb" members are these.
  * `MechJeb.APIReady`. In 0.8 the mod services' availability members follow the mod
    integration framework, and the other services' members of this kind break without a
    deprecation, as Infernal Robotics' `Ready` does (#1341).
  * A member 0.7.1 already deprecated, which has had its release cycle: `Operation.MakeNode`.

### Changelog for 0.8.0

The port's changelog has one entry, "Add the MechJeb service, ported from Genhis' kRPC.MechJeb
and updated for MechJeb 2.15.4.0 (#1326)". It treats the service as new. Against 0.7.1, the
0.8.0 section reads:

```markdown
- Move the MechJeb service into kRPC from Genhis' KRPC.MechJeb 0.7.1, and update it for
  MechJeb 2.15.4.0 (#1326)
- **Breaking:** Remove `AscentGT` and `AscentAutopilot.AscentPathGT`, as MechJeb 2.15 has no
  gravity turn ascent path (#1326)
- **Breaking:** Remove `NodeExecutor.Tolerance`, `ThrustController.SmoothThrottle` and
  `ThrustController.ThrottleSmoothingTime`, which MechJeb 2.15 removed (#1326)
- **Breaking:** Remove `OperationTransfer.PeriodOffset`, which MechJeb 2.15 replaced with a lag
  time (#1326)
- **Breaking:** `AscentAutopilot.AscentPathIndex` throws an exception for a value other than 0
  or 2 (#1326)
- **Breaking:** Setting `SmartRCSMode.ZeroVelocity` or `TranslatronMode.KeepRelative` throws an
  exception, as MechJeb 2.15 has no such mode (#1326)
- **Breaking:** Remove `MechJeb.APIReady`, in place of `MechJeb.Available` and `MechJeb.Ready`
  (#1326)
- **Breaking:** Remove `Operation.MakeNode`, deprecated in 0.7.1 (#NNNN)
- `OperationLan.NewLAN` and `OperationLongitude.NewSurfaceLongitude` set the same longitude
  (#1326)
- Disabling the ascent autopilot releases the autopilots of both ascent paths (#1326)
- Log a MechJeb member the service cannot bind, and fail only the calls that use it, in place
  of an error pop-up (#1326)
```

* **`MakeNode` needs code.** The port keeps `Operation.MakeNode`. The PR that writes these
  entries removes it, and is `#NNNN`. No test or doc example uses it.
* **Timing.** The changelog and the `MakeNode` removal land before 0.8.0 ships, so the removal
  is in the release that ends its deprecation.
* The changelog rules let only the PR that adds a component edit its `CHANGELOG.md`. The PR that
  writes these entries is an exception: it rewrites the #1326 entry in
  `service/MechJeb/CHANGELOG.md` directly.
* Each later phase adds its entries in a fragment, relative to 0.7.1 in the same way.

## Phases

Each phase is one pull request, unless it says otherwise. Each one adds in-game tests to
`service/MechJeb/test/test_mechjeb.py` and a changelog fragment, and takes the next
`ksp-vX.Y.Z` milestone.

| Phase | Work | Changes the API | Depends on |
| --- | --- | --- | --- |
| 1. Port | [The port](#phase-1-the-port), done in #1326. The [0.8.0 changelog](#changelog-for-080) and the `MakeNode` removal are still open, and are due in 0.8.0 | Ports 0.7.1 | — |
| 2. Defect fixes | The fixes under [Inherited defects](#fixes) | Adds throws and remarks only | — |
| 3. Planner and Smart A.S.S. members | `OperationEccentricity`. From [#29](#members-from-29): `OperationTransfer.Capture`, `PlanCapture`, `Rendezvous`, `LagTime` and `Coplanar`, with `InterceptOnly` and `SimpleTransfer` deprecated, and `SmartASS.Roll` | Additive | — |
| 4. Layout decision | Settle the [open questions](#open-questions): the layout, the supported MechJeb versions, and Genhis' agreement. Record the ruling here. No code | — | — |
| 5. Ascent members | The ascent members [#29](#members-from-29) adds, placed in the layout from phase 4: the LAN launches and their `AscentLaunchMode` values, `OverrideWarpToPlane`, `RollAltitude`, the Qα limit and readouts, and the PVG settings | Additive | 2, 4 |
| 6. Layout migration | Move to the layout from phase 4, deprecating the members it replaces. Skipped if phase 4 keeps the 0.7.1 layout | Deprecations | 5 |
| 7. To-do list modules | Advanced transfer, attitude adjustment, rover autopilot, spaceplane autoland. One PR per module | Additive | 4 |
| 8. Stage stats | The [stage stats](#stage-stats) | Additive | MechJeb sharing the simulation |

* Phase 3 touches only the maneuver planner and Smart A.S.S., which mirror one MechJeb window
  each. They sit in the same place under each candidate layout, so they need not wait on phase 4.
* Phase 5 needs phase 2. Exposing `LimitQaEnabled` interacts with the fix that sets it from the
  ascent path. Decide whether a set value survives a later path change, and document it.
* Phase 5 also settles the two open choices in the #29 table: whether `LaunchToLan` is PVG only,
  and the units of `DesiredFPA` and `SpinupAngularVelocity`.

## Phase 1: the port

KRPC.MechJeb 0.7.1 does not load on MechJeb 2.15: most members were renamed to PascalCase, and
ascent guidance was rebuilt. The port targets MechJeb 2.15.4.0, the latest release. The dev
release stream is out of scope.

| Decision | Detail |
| --- | --- |
| API | Kept as in 0.7.1: service `MechJeb`, the same classes, members and enumerations |
| Ascent | `AscentAutopilot`, `AscentClassic` and `AscentPVG` read `MechJebModuleAscentSettings`. `Enabled`, `Status` and timed launches use the selected path's autopilot, and disabling releases both paths' autopilots (from #29) |
| Behavior change | `AscentPathIndex` keeps 0 (classic) and 2 (PVG), and throws for any other value. 0.7.1 ignored an invalid value |
| Removed with MechJeb | `AscentGT` and `AscentPathGT` (the GT path), `NodeExecutor.Tolerance`, `ThrustController.SmoothThrottle` and `ThrottleSmoothingTime`, `OperationTransfer.PeriodOffset` (now a lag time in seconds, a different setting) |
| Replaced | `MechJeb.APIReady` by `Available` and `Ready`, a hard break under [Compatibility](#compatibility-with-krpcmechjeb-071) |
| Kept, but rejected | `SmartRCSMode.ZeroVelocity`, `TranslatronMode.KeepRelative`: MechJeb has no such mode |
| Remapped | `OperationTransfer.InterceptOnly` is the inverse of `Capture`, `SimpleTransfer` is `Coplanar`. `OperationLan.NewLAN` and `OperationLongitude.NewSurfaceLongitude` share the target controller's `targetLongitude`. `AttitudeReference` maps by name, as MechJeb inserted CoT variants |
| Internals | `KRPC.Utils.Accessor` delegates bound by name at load. Each call resolves the active vessel's master MechJeb, so the 0.7.1 per-vessel initialization and its pop-ups are gone; a missing member is logged at load and throws when used |
| License and credit | `service/MechJeb/*` is GPLv3 in `LICENSE`, credited to Genhis there, in the assembly copyright and on the docs page |
| Tests | In-game tests round-trip every settable member, which checks each binding against 2.15.4.0. They drive the maneuver planner, node executor, Smart A.S.S. and timed launches, plus the circularize, periapsis and plane cases of #13 |
| Review | The branch imports the 0.7.1 sources unchanged, then ports them in one commit per area, then adds the build, the tests and the docs |

## External work on KRPC.MechJeb

Reviewed for phase 1, on 2026-11-10. In #28, Genhis said they no longer play KSP or maintain the
mod, but would review a PR and release it. Neither open port is merged.

| Item | What it is | Phase 1 |
| --- | --- | --- |
| [#28](https://github.com/Genhis/KRPC.MechJeb/issues/28) | Issue: 0.7.1 is incompatible with MechJeb 2.15 | Fixed by the port |
| [#22](https://github.com/Genhis/KRPC.MechJeb/issues/22) | Issue: Genhis' plan for 1.0, an API laid out like MechJeb's windows rather than its modules, so Ascent Guidance holds the staging and thrust settings. Names match the game, and the API depends less on MechJeb's internals | Input to phase 4 |
| [#29](https://github.com/Genhis/KRPC.MechJeb/pull/29) | PR by darchambault (fork releases 0.8.0, 0.8.1): a 2.15 port that flattens `AscentAutopilot` and adds members | The fix to disabling the ascent autopilot. Its member mapping matches the port's |
| [#30](https://github.com/Genhis/KRPC.MechJeb/pull/30) | PR by eontech64: a smaller 2.15 port | Nothing. It drops the auto turn readouts, which 2.15 still has, keeps a stub `AscentGT`, and binds the throttle smoothing 2.15 removed |
| [#13](https://github.com/Genhis/KRPC.MechJeb/pull/13) | Genhis' unfinished in-game test suite for the 0.7 API | Its circularize, periapsis and plane cases, rewritten as krpctools tests. The other modules are stubs that fail |

## Members from #29

What to take from #29, in phases 3 and 5. Code taken from it credits darchambault in `LICENSE`,
next to Genhis. MechJeb names are fields of `MechJebModuleAscentSettings` unless given.

| Member | MechJeb | Verdict | Notes |
| --- | --- | --- | --- |
| `SmartASS.Roll` | `MechJebModuleSmartASS.rol` | Take | Degrees. Applies with `ForceRoll` in the orbital, target, kill rotation and node modes |
| `AscentAutopilot.DesiredLan`, `LaunchToLan(lan)` | `DesiredLan`, `LaunchingToLan` | Take | MechJeb offers the launch for PVG only; #29 does not check the path. Decide whether to match |
| `AscentAutopilot.LaunchToMatchLan()` | `LaunchingToMatchLan` | Take, fixed | #29 times it with the minimum time to the target's plane and sets the inclination, as `LaunchToTargetPlane` does. MechJeb's "Launch to target LAN" (PVG only) times it to `target.LAN - LaunchLANDifference` at `DesiredInclination`, which it keeps |
| `AscentLaunchMode.Lan`, `MatchLan` | | Take | Without them both launches report `Unknown`, which `AbortTimedLaunch` refuses |
| `AscentAutopilot.OverrideWarpToPlane` | `OverrideWarpToPlane` | Take | |
| `AscentAutopilot.RollAltitude` | `RollAltitude` | Take | Meters, the altitude above which the roll is controlled |
| `LimitQa`, `LimitQaEnabled` | `LimitQa`, `LimitQaEnabled` | Take | Pa.rad, the Q-alpha limit. MechJeb's ascent window sets `LimitQaEnabled` to whether the path is PVG each frame it draws, which overrides a set value |
| `LimitingAoA`, `CurrentMaxAoA` | `LimitingAoA`, the autopilot's `CurrentMaxAoA` | Take | Read-only. Degrees |
| PVG settings: `DesiredAttachAltFixed`, `DesiredFPA`, `CoastBeforeFlag`, `MinDeltaV`, `LastStage`, `OptimizeStage(Flag)`, `CoastStage(Flag)`, `SpinupStage(Flag)`, `SpinupAngularVelocity`, `SpinupLeadTime`, `UnguidedStages(Flag)` | Same names, the stages from their `...Internal` fields | Take | `DesiredFPA` and `SpinupAngularVelocity` hold radians and rad/s, while the window shows degrees and rpm; pick one and document it. #29 exposes `UnguidedStages` read-only. MechJeb also has `MaxCoast`, `MinCoast`, `PreStageTime` and `OptimizerPauseTime`, which #29 omits |
| `AscentAutopilot.TimedLaunch` | the autopilot's `TimedLaunch` | Skip | `LaunchMode` covers it |
| `OperationTransfer.Capture`, `PlanCapture`, `Rendezvous`, `LagTime`, `Coplanar` | `OperationGeneric` | Take | `LagTime` in seconds replaces the removed `PeriodOffset`. Keep `InterceptOnly` and `SimpleTransfer` as deprecated aliases |
| Flat `AscentAutopilot`, `AscentType` 0 or 1 | | Decide with #22 | Breaks `AscentPathClassic`, `AscentPathPVG` and `AscentPathIndex`. If taken, deprecate them rather than remove them |
| Quickload re-initialization | | Not needed | The port looks up MechJeb on each call |
| Throttle smoothing bindings | | Do not take | MechJeb 2.15.4.0 has no such members |
| Removing `OperationLan.NewLAN`, `OperationLongitude.NewSurfaceLongitude` | | Do not take | The port keeps them on the target controller's longitude |

## Inherited defects

Phase 2. A review of the port found these defects in the 0.7.1 code. The port keeps each one as
it was.

| Member | Defect | Failure |
| --- | --- | --- |
| `LandingAutopilot.LandAtPositionTarget` | No check of `TargetController.PositionTargetExists` or of a landed vessel. MechJeb's own button is disabled in both cases | With no position target, the vessel deorbits toward 0°N 0°E, or toward an earlier target, and no error is returned |
| `Operation.MakeNodes` | Calls MechJeb's `MakeNodesImpl` directly, which skips the `ErrorMessage = ""` reset in MechJeb's `MakeNodes` | A warning from one call, such as Lan's low inclination warning, stays in `ErrorMessage` after later calls. In 2.15 the operations are static and shared by every vessel, so the stale warning also follows a vessel switch |
| `Operation.MakeNodes` | Plans from `vessel.orbit` at the current time. MechJeb's planner window plans from the last node's `nextPatch` at that node's time | With a node already on the vessel, a new node's burn is computed on the orbit before that node. Example: Apoapsis, then Circularize, gives a wrong second burn |
| `Operation.MakeNodes` | A failure in `PlaceManeuverNode` escapes unwrapped | Nodes placed earlier in the same call stay on the vessel. MechJeb's window behaves the same way |
| `TargetController.CanAlign`, `Position`, `Distance`, `RelativePosition`, `RelativeVelocity`, `DockingAxis`, `TargetOrbit` | No target check | With nothing targeted, the client gets a `NullReferenceException` or `ArgumentNullException` |
| `SmartASS.ForcePitch`, `ForceYaw`, and `ForceRoll` in the surface modes | MechJeb passes these to `SetAxisControl` only while its Smart A.S.S. window is drawn. `Engage` controls all three axes | With the window closed, `ForcePitch = False` then `Update(False)` in Surface mode still controls pitch. A fix binds `MechJebModuleAttitudeController.SetAxisControl` and calls it after `Engage` |
| `AscentAutopilot.CorrectiveSteering`, `CorrectiveSteeringGain` | Undocumented: only the classic path reads them | A script on the PVG path sets them, with no effect |
| `ThrustController.ManageIntakes` | Undocumented: MechJeb reads it only when `LimitToPreventFlameout` is on. Its siblings carry a "Requires" remark | A script sets `ManageIntakes` alone, with no effect |
| `NodeExecutor.ExecuteOneNode`, `ExecuteAllNodes` | No check for a maneuver node | With no node, MechJeb's `Init` throws `ArgumentOutOfRangeException` after the module is enabled. `Enabled` reads true until MechJeb's next `OnFixedUpdate` aborts it |

### Settings MechJeb 2.15 gates

MechJeb 2.15 reads these settings only under a condition the API cannot set. With older MechJeb,
0.7.1 set them with effect.

| Member | Defect | Failure |
| --- | --- | --- |
| `AscentAutopilot.LimitAoA`, `MaxAoA`, `AoALimitFadeoutPressure` | MechJeb applies the AoA limiter only when `LimitQaEnabled` is off. It defaults to on, and only MechJeb's ascent windows set it, to `AscentType == PVG` | A script on the classic path, with no ascent window ever drawn for the craft, gets the PVG Qα limiter. `MaxAoA` has no effect, and `LimitAoA = False` does not turn limiting off |
| `AscentPVG.FixedCoast`, `FixedCoastLength` | MechJeb reads them only when a coast stage is set (`CoastStageFlag`), which the API does not expose | A script sets a fixed coast with no effect |

### Fixes

* Throw an exception with a clear message when the target, position target or node is missing,
  or the vessel is landed, on each member above. Use `System.InvalidOperationException`, as
  `AscentAutopilot` already does: clients receive it as kRPC's `InvalidOperationException`.
  Document each throw with "Throws an exception if ...".
* Clear `ErrorMessage` before calling `MakeNodesImpl`. Bind the protected field for this.
* Plan from the last node's next patch when the vessel has nodes, as the planner window does.
* Remove the nodes the call placed when `PlaceManeuverNode` fails, then throw.
* Set `LimitQaEnabled` to `AscentType == PVG` in the `AscentPathIndex` setter and on enabling the
  ascent autopilot, as MechJeb's ascent window does.
* Document that `FixedCoast` needs a coast stage, set in MechJeb's PVG settings window. Phase 5
  exposes the coast stage.
* Apply the Smart A.S.S. axis settings after `Engage`, and add the missing "Requires" remarks.
* Add a test case for each fix to `service/MechJeb/test/test_mechjeb.py`.

## Stage stats

Phase 8, blocked. #311 asks for stage stats from MechJeb's fuel-flow simulation, which handles
the cases in [Context](#context) that the stock simulation does not.

* In #311, lamont-granquist (MechJeb) suggested a kRPC binding once MechJeb can share the
  simulation with other mods. It cannot yet.
* Once it can, bind the shared simulation and expose per-stage delta-v, burn time and thrust in
  the MechJeb service.
* The general "should stage now" check in #311 is a negative result, listed in
  [RELEASE_PLAN.md](../../RELEASE_PLAN.md).

## Open questions

* Genhis' agreement, credit, and what happens to the external project. Genhis no longer
  maintains it (#28), and the #29 fork has users. Its 0.7.1 API is kept, as
  [Compatibility with KRPC.MechJeb 0.7.1](#compatibility-with-krpcmechjeb-071) sets out.
* Which MechJeb versions to support.
* The API layout: #22's window layout, #29's flat ascent autopilot, or the 0.7.1 layout with
  members added.
