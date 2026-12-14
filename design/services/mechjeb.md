# MechJeb2 service

**Status:** done for 0.8. Phase 1, the port, in PR #1326. Its 0.8.0 changelog, the removal
of `Operation.MakeNode`, and phases 2, 3, 5, 6 and 7 in PR #1382. Phase 4, the layout decision,
is settled: the window layout, as a clean break in 0.8. Phase 8, the stage stats,
is built for flight and tested in game, and not yet in a PR.
Phase 9 is undecided. Issues [#288](https://github.com/krpc/krpc/issues/288)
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
* **Clean break in 0.8.** 0.8 moves the API to the [window layout](#api-layout) and removes
  the 0.7.1 members it replaces, with no deprecated aliases. Ruled 2026-11-15. Each removal or
  rename gets a `**Breaking:**` entry.
  * 0.8 is the service's first kRPC release, so a break now reaches only 0.7.1 scripts. A break
    in a later release would reach kRPC users.
  * 0.7.1 does not load on MechJeb 2.15, and 0.8 breaks client API elsewhere without aliases,
    so a 0.7.1 script needs editing for 0.8 in any case.
  * A deprecation release would carry two layouts of about 300 members, with untested wrappers.
* **Migration guide.** A docs page maps each 0.7.1 member to its replacement. It ships in the
  0.8 docs only, and is dropped in the release after 0.8.
* **After 0.8.** A replaced member is deprecated for one release cycle, then removed, as in the
  other services.
* Removed in #1382, before the layout change: the port's "Removed with MechJeb" members, whose
  MechJeb feature is gone in 2.15; `MechJeb.APIReady`, which breaks without a deprecation as
  Infernal Robotics' `Ready` does (#1341); and `Operation.MakeNode`, deprecated in 0.7.1.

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
- **Breaking:** Remove `Operation.MakeNode`, deprecated in 0.7.1 (#1382)
- `OperationLan.NewLAN` and `OperationLongitude.NewSurfaceLongitude` set the same longitude
  (#1326)
- Disabling the ascent autopilot releases the autopilots of both ascent paths (#1326)
- Log a MechJeb member the service cannot bind, and fail only the calls that use it, in place
  of an error pop-up (#1326)
```

* **`MakeNode` needs code.** The port keeps `Operation.MakeNode`. The PR that writes these
  entries removes it, and is #1382. No test or doc example uses it.
* **Timing.** The changelog and the `MakeNode` removal land before 0.8.0 ships, so the removal
  is in the release that ends its deprecation.
* The changelog rules let only the PR that adds a component edit its `CHANGELOG.md`. The PR that
  writes these entries is an exception: it rewrites the #1326 entry in
  `service/MechJeb/CHANGELOG.md` directly.
* Each later phase adds its entries in a fragment, relative to 0.7.1 in the same way. #1382's
  fragment lists the layout change as `**Breaking:**` entries, one per moved class, and points
  to the migration guide.
* The layout phase edits the entries above that the layout makes false. It drops the
  `AscentPathIndex` entry, as `AscentType` replaces the member, and renames the members in
  the phase 2 fragment to their window classes, such as `LandingGuidance.LandAtTarget`.
* The `core` change of #1382, `MemberBinder.ReadOnlyField`, has its own entry under `core`.

## Phases

One pull request, #1382, carried the work for 0.8 after the port: the rest of phase 1, then
phases 2, 3, 5, 6 and 7. It was planned as two, the second stacked on the first.

Each phase adds in-game tests and changelog entries. The tests in `service/MechJeb/test/` have
one file per MechJeb window, with the shared base classes in `mechjeb_test_case.py`.

| Phase | Work | Changes the API | Depends on |
| --- | --- | --- | --- |
| 1. Port | [The port](#phase-1-the-port), done in #1326. The [0.8.0 changelog](#changelog-for-080) and the `MakeNode` removal are in #1382 | Ports 0.7.1 | — |
| 2. Defect fixes | The fixes under [Inherited defects](#fixes), in #1382. It also splits the tests into a file per MechJeb module | Adds throws and remarks only | — |
| 3. Planner and Smart A.S.S. members | Done in #1382. `OperationEccentricity`. From [#29](#members-from-29): `OperationTransfer.Capture`, `PlanCapture`, `Rendezvous`, `LagTime` and `Coplanar`, replacing `InterceptOnly` and `SimpleTransfer`, and `SmartASS.Roll` | Additive, and removes two members | — |
| 4. Layout decision | Done: [Phase 4: rulings](#phase-4-rulings). No code | — | — |
| 6. Window layout | Built in #1382. Move to the [window layout](#api-layout) as a clean break, and add the migration guide. Lands before phase 5 | Breaking | 4 |
| 5. Ascent members | Built in #1382. The ascent members [#29](#members-from-29) adds, in the window layout: the LAN launches and their `AscentLaunchMode` values, `OverrideWarpToPlane`, `RollAltitude`, the Qα limit and readouts, and the PVG settings | Additive | 2, 6 |
| 7. To-do list modules | Built in #1382. Advanced transfer, attitude adjustment, rover autopilot, spaceplane autoland, each a window class | Additive | 6 |
| 8. Stage stats | The [stage stats](#stage-stats), in flight. Built and tested in game. The editor is open | Additive | — |
| 9. Window visibility | Not decided whether it is needed. Show and hide each MechJeb window from a script, as a `Visible` property of each window class. Noted 2026-11-15 | Additive | 6 |

* Phases 5 and 6 keep their numbers from before the layout ruling. Phase 6 now comes first, so
  phase 5 adds its members straight into the window layout.
* Phase 5 left `LimitQaEnabled` unexposed, so the phase 2 fix that sets it from the ascent path
  stands alone. No window shows the setting.
* Phase 5 settled the two open choices in the #29 table, as the
  [implementation notes](#implementation-notes) record.
* What phases 5 and 7 leave out is listed under [Not built](#not-built).

## Phase 1: the port

KRPC.MechJeb 0.7.1 does not load on MechJeb 2.15: most members were renamed to PascalCase, and
ascent guidance was rebuilt. The port targets MechJeb 2.15.4.0, the latest release. The dev
release stream is out of scope, and is proposed as a separate project in
[mechjeb-dev.md](mechjeb-dev.md).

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
| `SmartASS.Roll` | `MechJebModuleSmartASS.rol` | Take | Degrees. Applies with `ForceRoll` in every mode but kill rotation and the surface modes, the ones that point in a direction |
| `AscentAutopilot.DesiredLan`, `LaunchToLan(lan)` | `DesiredLan`, `LaunchingToLan` | Take | MechJeb offers the launch for PVG only; #29 does not check the path. Taken PVG only |
| `AscentAutopilot.LaunchToMatchLan()` | `LaunchingToMatchLan` | Take, fixed | #29 times it with the minimum time to the target's plane and sets the inclination, as `LaunchToTargetPlane` does. MechJeb's "Launch to target LAN" (PVG only) times it to `target.LAN - LaunchLANDifference` at `DesiredInclination`, which it keeps |
| `AscentLaunchMode.Lan`, `MatchLan` | | Take | Without them both launches report `Unknown`, which `AbortTimedLaunch` refuses |
| `AscentAutopilot.OverrideWarpToPlane` | `OverrideWarpToPlane` | Take | |
| `AscentAutopilot.RollAltitude` | `RollAltitude` | Take | Meters, the altitude above which the roll is controlled |
| `LimitQa`, `LimitQaEnabled` | `LimitQa`, `LimitQaEnabled` | Take `LimitQa` only | Pa.rad, the Q-alpha limit, on `PVGSettings`. MechJeb's ascent window sets `LimitQaEnabled` to whether the path is PVG each frame it draws, which overrides a set value, so it stays unexposed |
| `LimitingAoA`, `CurrentMaxAoA` | `LimitingAoA`, the autopilot's `CurrentMaxAoA` | Take | Read-only. Degrees |
| PVG settings: `DesiredAttachAltFixed`, `DesiredFPA`, `CoastBeforeFlag`, `MinDeltaV`, `LastStage`, `OptimizeStage(Flag)`, `CoastStage(Flag)`, `SpinupStage(Flag)`, `SpinupAngularVelocity`, `SpinupLeadTime`, `UnguidedStages(Flag)` | Same names, the stages from their `...Internal` fields | Take | `DesiredFPA` and `SpinupAngularVelocity` hold radians and rad/s, while the window shows degrees and rpm; taken as degrees and rad/s. #29 exposes `UnguidedStages` read-only; it is settable here, through the window's text. `DesiredAttachAltFixed` is reached through `DesiredAttachAlt`, which picks the field MechJeb reads. MechJeb also has `MaxCoast`, `MinCoast`, `PreStageTime` and `OptimizerPauseTime`, which #29 omits and no window shows |
| `AscentAutopilot.TimedLaunch` | the autopilot's `TimedLaunch` | Skip | `LaunchMode` covers it |
| `OperationTransfer.Capture`, `PlanCapture`, `Rendezvous`, `LagTime`, `Coplanar` | `OperationGeneric` | Take | `LagTime` in seconds replaces the removed `PeriodOffset`. They replace `InterceptOnly` and `SimpleTransfer`, removed in the clean break |
| Flat `AscentAutopilot`, `AscentType` 0 or 1 | | Do not take | The window layout replaces the ascent classes, with `AscentGuidance.AscentType` in place of `AscentPathIndex` |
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
  exposed the coast stage, and the remark now names `PVGSettings.CoastStageFlag`.
* Apply the Smart A.S.S. axis settings after `Engage`, and add the missing "Requires" remarks.
* Add a test case for each fix, in the test file of the module it changes.

As implemented in #1382:

* `LandUntargeted` also throws on a landed vessel, as MechJeb's window disables both landing
  buttons on the ground.
* `MakeNodes` reads the vessel's nodes through the planner's `GetManeuverNodes`, which leaves out
  the landing predictions' aerobrake node, as the window does.
* `Update` sets the axes only in the three surface modes, the ones whose window section calls
  `SetAxisControl`.
* Two fixes have no in-game test. The API cannot read `LimitQaEnabled`, which stays unexposed,
  and no operation's output makes `PlaceManeuverNode` fail on demand.

## Stage stats

Phase 8. #311 asks for stage stats from MechJeb's fuel-flow simulation, which handles the cases in
[Context](#context) that the stock simulation does not. Built for flight on 2026-12-14, for
MechJeb 2.15.4.0. Its in-game tests pass (2026-12-14).

This phase was blocked on MechJeb sharing its simulation with other mods, as lamont-granquist
(MechJeb) suggested in #311. The service does not need that: MechJeb's own
`MechJebModuleStageStats` has public results, and MechJeb's kOS binding reads them the same way.
A shared simulation would only save running it twice.

| Decision | Detail |
| --- | --- |
| API | `MechJeb.StageStats` returns a struct with the start time of the run and two lists of `StageSegment`, `Vacuum` and `Atmosphere`. One call returns everything |
| Segments | MechJeb splits a KSP stage where its thrust changes, so an entry is a segment, not a stage. The lists are in ascending stage order, as `KerbalEngineerRedux.Stages` is |
| Two lists | MechJeb 2.15.4.0 can split a stage differently in each, so they are not paired by index |
| Current results | MechJeb starts a run at most every 100 ms, on a worker thread. The call is an operation that waits for a run stamped later than MechJeb's clock at the call |
| Units | SI, as the rest of the service. MechJeb's are tonnes and kilonewtons |
| `SpoolUpTime` | 0 for a segment with no thrust, where MechJeb divides by zero |
| Left out | The RCS thrust-to-mass ratios and MechJeb's other derived values, which a client computes from the thrust and masses |

* **Editor, open.** MechJeb simulates the editor's craft for a body, altitude and Mach number
  that its window sets. A call would set them too, and so change what the window shows.
* **Accuracy.** 2.15.4.0 lacks fixes made on MechJeb's dev branch in November 2026, such as jets
  in a vacuum, and engines shut down in the current stage.
* **Dev builds, open.** [mechjeb-dev.md](mechjeb-dev.md) needs a port. There `FuelStats` is a class
  with more fields, among them the minimum and maximum thrust and the RP-1 controllable mass, and
  the two lists line up by index. A failed run empties both lists, in place of keeping the last.
* The general "should stage now" check in #311 is a negative result, listed in
  [RELEASE_PLAN.md](../../RELEASE_PLAN.md).

## Phase 4: rulings

Settled on 2026-11-15.

* **Layout.** The API follows MechJeb's windows, as Genhis planned in #22: the
  [window layout](#api-layout). 0.8 moves to it as a clean break, under
  [Compatibility](#compatibility-with-krpcmechjeb-071).
* **Inheritance.** The layout does not wait for inheritance (#905), which targets 1.0. Exposing
  a base class later is additive, as the flattened copies stay. Candidates are `Operation`, with
  `MakeNodes`, `ErrorMessage` and `TimeSelector`, and an autopilot base with `Enabled` and
  `Status`. The window classes override no member a base would expose, as the inheritance rules
  make an override of an exposed member a scanner error.
* **MechJeb versions.** The latest MechJeb release only, now 2.15.4.0. The pin moves with each
  release. The dev stream is best effort: members bind by name, so a change fails only the RPCs
  that use it. Dev builds get a separate replacement service, [mechjeb-dev.md](mechjeb-dev.md).
* **Genhis.** Genhis agreed to the move into kRPC. The GPLv3 credit stays in `LICENSE`, the
  assembly copyright and the docs page.

## API layout

The API follows MechJeb's windows: a setting is found where MechJeb's GUI shows it, under the
window's name. Ruled 2026-11-15, as the [phase 4 rulings](#phase-4-rulings) record. Phase 6
builds it.

### Rules

* **One class per window.** A class takes the window's title, without spaces: Ascent Guidance is
  `AscentGuidance`. A sub-window that a window opens is a property of it: Ascent Settings is
  `AscentGuidance.Settings`.
* **A button takes the window's label**, in the API's casing: "Land at target" is
  `LandAtTarget`, "Execute next node" is `ExecuteNextNode`. A setting keeps its 0.7.1 name, or
  MechJeb's field name, as the labels are often abbreviated or shared.
* **A setting no window shows is not exposed**, such as `LimitQaEnabled`, which the ascent
  window sets from the path, and the PVG settings MechJeb's window comments out.
* **A single setting shown in several windows is a property of each.** The node executor's
  "Auto-warp" is `Autowarp` on Ascent Settings, the maneuver planner, Landing Guidance and the
  Rendezvous Autopilot, all one MechJeb value.
* **A group of settings shown in several windows is one object**, which each window returns.
  The thrust limiters and the autostaging settings appear in Ascent Settings and in Utilities.
* **State with no window** stays in its own class. `TargetController` holds MechJeb's target,
  which the game's target sets, and which several windows read.
* A window's side effects on MechJeb's settings happen in the class too, as the
  [phase 2 fix](#fixes) to `LimitQaEnabled` does.

### Classes

```text
MechJeb                     Available, Ready, and one property per window below
  AscentGuidance            Enabled, Status, AscentType, the target orbit, the timed launches
    .Settings  AscentSettings      roll, AoA limit, corrective steering, autostage, deploys,
                                   skip circularization, Autowarp, .Staging, .Thrust
    .PVGSettings  PVGSettings      pitch program, triggers, coast, Qα limit, stages (phase 5)
    .ClassicPath  ClassicPath      turn shape, automatic path
  Utilities                 .Staging, .Thrust, solar panel and antenna deploy
    .Staging  Autostaging          Enabled, AutostageOnce, delays, limit, fairings, hot staging
    .Thrust   ThrustLimiter        the limiters, intakes, differential and electric throttle
  ManeuverPlanner           the operations, and the node execution of the window's lower half
  LandingGuidance           target coordinates, land at target or somewhere, settings, Status
  RendezvousAutopilot       as now, plus Autowarp and MaxClosingSpeed
  DockingAutopilot          as now
  AircraftAutopilot         the members of AirplaneAutopilot
  SmartASS                  as now
  SmartRCS                  as now, with the RCS settings of its window
  Translatron               as now
  TargetController          as now, without the position target members
  AircraftApproach          phase 7: the Aircraft Approach & Autoland window
  RoverAutopilot            phase 7: the Rover Autopilot window, with its waypoints
    .Waypoints  RoverWaypoint  position, radius, name and speed limits of the Waypoints window
  AttitudeAdjustment        phase 7: the attitude controller selection
ManeuverPlanner.OperationAdvancedTransfer   phase 7: the advanced transfer operation
```

`AircraftApproach` shortens the window's title, "Aircraft Approach & Autoland".

### Implementation notes

Built in #1382, 2026-11-15.

* **Inheritance.** `Enabled` is declared once, on the module base, and a subclass changes the
  internal `SetEnabled` instead. No window class overrides an exposed member.
* **Phase 5.** The LAN launches are PVG only, as MechJeb's window offers them. `DesiredFPA` is
  in degrees, as the service's other angles are, and `SpinupAngularVelocity` in rad/s, as
  SpaceCenter's angular velocities are. The window shows rpm.
* **Read-only fields.** MechJeb declares the rover's brake and stability toggles `readonly`,
  and its GUI writes them by reflection. `MemberBinder.ReadOnlyField` in `core` binds them.
* **Rover Autopilot.** MechJeb's rover window holds the rover controller while any of its
  controls is on, and the controller runs the window's update each frame while the window is
  closed. The class runs that update when a control is set, so the controller lets go once a
  drive ends, as it does for a player.
* **Rover waypoints.** `RoverWaypoint` wraps MechJeb's waypoint object, with the fields the
  Waypoints window edits. A list of `(lat, lon)` tuples would have needed a breaking change to
  add those fields later. Each member of a waypoint out of the controller's list throws
  `ObjectDestroyedException`, as MechJeb builds new waypoint objects when it loads a list. The
  object store sweeps only after game events, so the check is in the members. Setting the position of a waypoint
  at a vessel throws, as MechJeb moves it to the vessel each physics frame.
* **Window settings.** `ManeuverPlanner.RCSOnly` and `KillRollRotation`,
  `RendezvousAutopilot.MaxClosingSpeed`, and the thrust limiter's unstable ignition, RCS
  ullaging and `Limiter` readout were added after the not built review of 2026-11-15. MechJeb
  shows unstable ignition and RCS ullaging only with Real Fuels.
* **Advanced transfer.** Only the limited-time search: the porkchop mode needs a point picked on
  the window's plot. The first `MakeNodes` starts the search in the background and throws until
  it finishes, as MechJeb's does.
* **Attitude Adjustment.** The controller selection and RCS auto mode. Each controller's tuning
  and the debug arrows are left out.
* **Aircraft Approach.** The class name shortens the window's title, "Aircraft Approach &
  Autoland", and its docs spell the title with "and": the Java client's javadoc rejects `&`.
* **Tests.** One file per window. The last full in-game run, 2026-11-15, passed every test but
  two, which passed in a rerun of their files after their fixes. The review of 2026-11-15 ran
  the files of every window it changed, the rover waypoints and window settings among them.
* **Review.** The review of #1382 on 2026-11-15 found and fixed:
  * `Operation.MakeNodes` sets `ErrorMessage` to the error it throws, as MechJeb's does.
  * `Autostaging.AutostageOnce` is the window's "Autostage once" button, and `AutostagingOnce`
    is read-only, as the window shows it only as a status.
  * `LandingGuidance.GetTargetPosition` throws with no landing target, and `RcsAdjustment` is
    renamed `RCSAdjustment`, MechJeb's name.
  * Setting `PVGSettings.UnguidedStages` writes the window's text, which MechJeb parses the
    stages from. Writing the list left the text stale, and the window then restored it.
  * The advanced transfer takes MechJeb's window defaults for a new target: the periapsis
    10 km above the atmosphere or 100 km, and the arrival time from the synodic period. A
    value a script sets while the target is selected is kept. Without this, the periapsis was
    0 km unless the window had drawn the operation.
  * The transfer test plans a capture at a vessel. MechJeb leaves a warning for a capture at a
    body, and plans it wrong.

### Not built

Members and features of MechJeb's windows that phases 5 to 7 left out. All are additive, and
were deferred past 0.8 on 2026-11-15. The rows marked unexposed by design stay out.

| Window | Left out | What it would take |
| --- | --- | --- |
| Maneuver Planner, advanced transfer | The porkchop mode. MechJeb plans from a point picked on the window's plot of departure time against transfer time | A method taking a departure time and transfer time, mapped to the plot's indices, or a call to the calculator's `OptimizeEjection` with them |
| Attitude Adjustment | Each controller's tuning settings, drawn by the controller's own `GUI` method. The readouts under "Show Numbers": axis control, torque, moment of inertia, angular velocity and momentum | A class per controller for its settings. The readouts as read-only properties |
| Attitude Adjustment | The debug arrows and spheres of `MechJebModuleDebugArrows` | A display aid. Could go with [phase 9](#phases) |
| Aircraft Approach & Autoland | "Show landing navball guidance", which sets an ILS direction target. The readouts while landing: distance to waypoint, target speed, altitude, vertical speed and heading | A property for the guidance. The readouts as read-only properties |
| Rover Autopilot | The rest of the Waypoints window: removing and reordering waypoints, routes saved and loaded, and the waypoint quicksave flag. The rover's tuning settings in MechJeb's info items: turn speed, terrain look-ahead, brake speed limit, traction limit and the heading and speed PIDs | Methods on `RoverAutopilot` and `RoverWaypoint`, and properties for the tuning |
| PVG Settings | `ExtendIfRequired` and `MaxCoast`, which MechJeb's window comments out. `MinCoast`, `PreStageTime` and `OptimizerPauseTime`, which no window shows | Properties on `PVGSettings`, if MechJeb shows them again |
| Ascent Guidance | `LimitQaEnabled`, set from the ascent path, as no window shows it | Unexposed by design |
| Utilities and Ascent Settings | The thrust controller's terminal velocity limit, `LimitToTerminalVelocity`, which MechJeb's windows comment out | Unexposed by design, while no window shows it |
| Docking Autopilot | "Draw Bounding Box". "Override Start Distance" is `OverrideTargetSize`, from 0.7.1 | A property. A display aid, so it could go with phase 9 |
| Landing Guidance | The landing predictions: their display toggles, `DescentSpeedPolicy`, `UseAtmosphereToBrake`, and the predicted landing site and readouts | Properties for the settings, and a class for the prediction |

### Moves from 0.7.1

The migration guide lists every member. By class:

| 0.7.1 | 0.8 |
| --- | --- |
| `AscentAutopilot` | `AscentGuidance`, its target orbit and launches. Its roll, AoA, steering, staging and deploy settings move to `AscentGuidance.Settings` |
| `AscentAutopilot.AscentPathIndex` (0 or 2) | `AscentGuidance.AscentType`, an `AscentType` enumeration with `Classic` and `PVG` |
| `AscentAutopilot.ThrustController`, `StagingController` | `AscentGuidance.Settings.Thrust`, `Staging` |
| `AscentClassic` | `AscentGuidance.ClassicPath` |
| `AscentPVG` | `AscentGuidance.PVGSettings`. `DesiredApoapsis`, `AttachAltFlag` and `DesiredAttachAlt` move to `AscentGuidance`, as the main window shows them |
| `MechJeb.ThrustController`, `StagingController` | `Utilities.Thrust`, `Utilities.Staging` |
| `MechJeb.AntennaController`, `SolarPanelController` | `Utilities`: the deploy and retract buttons and the automatic deploy settings |
| `MechJeb.NodeExecutor` | `ManeuverPlanner`: `ExecuteNextNode`, `ExecuteAllNodes`, `AbortNodeExecution`, `ExecutingNode`, `Autowarp`, `LeadTime` |
| `MechJeb.RCSController` | `SmartRCS`: `RCSThrottle`, `RCSForRotation`. `SmartRCS.RCSController` goes |
| `LandingAutopilot` | `LandingGuidance`. `LandAtPositionTarget` is `LandAtTarget`, `LandUntargeted` is `LandSomewhere`, `StopLanding` is `AbortAutoland` |
| `TargetController.SetPositionTarget`, `PickPositionTargetOnMap`, `GetPositionTargetString`, `GetPositionTargetPosition` | `LandingGuidance`, which enters the target coordinates in MechJeb's GUI |
| `AirplaneAutopilot` | `AircraftAutopilot` |
| `MechJeb.AscentAutopilot`, `AirplaneAutopilot`, `LandingAutopilot`, and the controller properties | Removed, as their classes moved |

Unchanged: `ManeuverPlanner`'s operations and `TimeSelector`, `SmartASS`, `Translatron`,
`DockingAutopilot`, `RendezvousAutopilot`, the rest of `TargetController`, and the enumerations
other than the new `AscentType`.
