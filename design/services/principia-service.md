# Principia support

**Status:** proposal, for [krpc/krpc#767](https://github.com/krpc/krpc/issues/767). Phase 1, a
"Using kRPC with Principia" docs page, was written and verified in game against Principia
`2026071410-Leray`. It is not merged, and needs the corrections listed under
[phase 1](#phase-1-the-docs-page). Phases 2 to 4 are proposals. The audit below was redone on
2026-11-29 against Principia `2026110907-Lie` (the November 2026 release) and kRPC main.

Related: [mod-integrations-index.md](../../issues/mod-integrations-index.md) lists Principia
among the unscheduled integrations. The [mod integration framework](mod-integration-framework/README.md)
is the binding machinery a service would use. [trajectories-service.md](trajectories-service.md)
is the same shape of problem with a mod that has an API.

## Answer

**Principia needs both shapes: a small set of SpaceCenter changes, like FAR, and its own service,
like MechJeb.** The two do different jobs.

 * **SpaceCenter changes** cover the stock RPCs whose values Principia changes. Principia writes
   its state back into the stock objects every frame, so most of SpaceCenter keeps working. The
   gaps are few: the guidance node, the body rotation axis, and the predictive members of `Orbit`.
   Most of them need a docs page. Two need code. Neither needs a call into Principia's native
   library.
 * **A `Principia` service** covers what has no stock equivalent: the flight plan, its maneuvers
   and their guidance, and the predicted apsides, nodes, closest approaches and impact. The flight
   plan is the part #767 asks for, and the part that makes a burn executable. Without it, a script
   can point at a Principia burn but cannot end it (see [phase 1 findings](#what-phase-1-found)).

**The service is the hard part, and its cost is a maintainer decision.** Principia removed its
external API in December 2025 and has no supported replacement. Unless upstream adds one, a
service has to bind to Principia's internal interface, which changes every month. The binding is safer than this doc first assumed (see
[binding](#binding-to-principia)), but it will break with Principia releases and needs a test after
each one.

## How Principia changes the stock game

Principia's `PrincipiaPluginAdapter` is a `ScenarioModule` that runs the native integrator and
writes its results back into KSP. What it overwrites decides which SpaceCenter RPCs change meaning.
Read from `ksp_plugin_adapter.cs` at `Lie`.

| Stock state | What Principia does | kRPC RPCs affected | Action |
| --- | --- | --- | --- |
| Vessel orbit | `UpdateFromStateVectors` from Principia's state every frame, for loaded and on-rails vessels | `Vessel.Orbit`: current elements are osculating and drift; `Period`, `TimeTo*`, `NextOrbit`, `TimeToSOIChange` and the `*At(ut)` methods extrapolate a conic the vessel is not on | Document. `Orbit` stays a conic |
| Body orbits | Same, for every body, every frame | `CelestialBody.Orbit` and its predictive members, closest approaches against a body | Document |
| Part motion | Sets each part's rigid-body position, velocity and rotation after the physics step | None found. The auto-pilot flew a burn in phase 1 | None |
| Stock gravity | Applies stock gravity in the physics step, then corrects the state to its own integration | `Flight.GForce` (`vessel.geeForce`) is unverified | Measure in game |
| Body rotation | Writes `body.rotation` and `BodyFrame` from its own model for every body. Writes `rotationPeriod` and `initialRotation` for the current main body only. `CBUpdate` still sets `angularVelocity` about the stock world axis | With a tilted body (Principia's RSS configs), `CelestialBody.AngularVelocity` and the angular velocity of `CelestialBody.ReferenceFrame` point along the wrong axis, while the frame's rotation is right | Code: derive the axis from the body's transform. Game-agnostic, stock unchanged |
| Tidal locking | `tidallyLocked = false` on every body | None | None |
| Maneuver nodes | While a flight plan has a future maneuver and *show maneuver on navball* is on, deletes every node and keeps one guidance node for the next maneuver. Otherwise leaves nodes alone and only hides them in map view | `Control.Nodes`, `Control.AddNode`, `Node.*`, see [phase 1](#what-phase-1-found) | Document. Code: a clear error for writes to the guidance node |
| SAS target | In prograde, normal and radial modes, overrides the SAS target with Principia's Frenet trihedron, in the navball's plotting frame | `Control.SASMode` follows Principia's vectors. `Flight.Prograde` and the other `Flight` directions are kRPC's own, in the frame the caller passes, and can differ | Document |
| Navball speed mode | Ties the navball mode to the plotting frame | `Control.SpeedMode` can change when the user changes Principia's frame | Document |
| `ORBIT_WARP_DOWN_AT_SOI` | Forced false | Rails warp, including `SpaceCenter.WarpTo`, no longer drops out at an SOI change | Document |
| Landed, splashed, pre-launch, or about to touch the ground | The vessel is "unmanageable", and stock physics runs | None | None |
| Vessel hits a body on rails | `vessel.Die()` | None | None |

### SpaceCenter changes

The code changes bind the adapter in a new `SpaceCenter/src/ExternalAPI/Principia.cs`, a `ModAPI`
like `FAR.cs`. They read only managed members and make no native calls.

| Change | Binding | Notes |
| --- | --- | --- |
| Body angular velocity about the body's actual axis | None | Matches stock exactly for untilted bodies. Needs an in-game check with RSS and Principia's RSS config |
| `Control.AddNode`, `Node.Remove` and the `Node` setters throw while Principia owns the nodes, naming Principia | `PrincipiaPluginAdapter.PluginRunning()` (public), the private `guidance_node_` field, and `FlightPlanner.show_guidance` (public property) | Today the call succeeds and the handle throws a frame later. Without guidance shown, nodes behave as stock and need no change |
| `Node.UT`, `Node.RemainingDeltaV` | None | Leave them, and document. Changing `UT` to the burn midpoint, or integrating the applied delta-v, makes up a value from a node another mod rewrites. The service gives the real figures |

Two other changes were considered and rejected:

 * **Principia data behind `Orbit`**, such as `TimeToApoapsis` from the prediction. An `Orbit`
   is a conic with consistent elements. Mixing in n-body values makes its members disagree with
   each other.
 * **`Control.AddNode` creating a Principia maneuver.** A stock node is an impulse. A Principia
   maneuver is a finite burn with a thrust, a specific impulse, an actuator and a reference frame.
   The mapping would guess four of those values.

## What the service would expose

The entry points are the `principia__*` functions declared from `serialization/journal.proto`.
Each takes the plugin handle and, mostly, a vessel GUID.

| Area | Entry points | kRPC surface |
| --- | --- | --- |
| Availability | `PluginRunning()` on the adapter, `GetVersion`, `CurrentTime` | `Available`, `Version` |
| Flight plan | `FlightPlanExists`, `FlightPlanCount`, `FlightPlanSelected`, `FlightPlanGetInitialTime`, `FlightPlanGetDesiredFinalTime`, `FlightPlanGetActualFinalTime`, `FlightPlanNumberOfManoeuvres`, `FlightPlanNumberOfAnomalousManoeuvres`, `FlightPlanGetAnomalousStatus` | `Principia.FlightPlan(vessel)`, null without one. A `FlightPlan` class |
| Maneuvers | `FlightPlanGetManoeuvre` (`NavigationManoeuvre`, `Burn`), `FlightPlanGetManoeuvreFrenetTrihedron` | A `Maneuver` class: start, end, duration, time of half delta-v, delta-v, intensity in TNB, thrust, specific impulse, actuator, masses, mass flow, inertially fixed |
| Guidance | `FlightPlanGetGuidance` | `Maneuver.Direction(ReferenceFrame)`. Works with the navball option off |
| Prediction and plan events | `RenderedPrediction{Apsides,Nodes,ClosestApproaches}`, `FlightPlanRendered{Apsides,Nodes,ClosestApproaches}` | Lists of (time, position) |
| Impact | The adapter's private `prediction_collision_` and `flight_plan_collision_`, or `CollisionNew*Executor` | Time and position of the first collision |
| Orbit analysis | `VesselRequestAnalysis`, `VesselGetAnalysis`, `FlightPlanGetCoastAnalysis` | Mean elements, recurrence, ground track. Later |
| Writes | `FlightPlanCreate`, `FlightPlanInsert`, `FlightPlanReplace`, `FlightPlanRemove`, `FlightPlanRebase`, `FlightPlanSetDesiredFinalTime`, `FlightPlanOptimizationDriver*` | Phase 4 |

With the read surface, a script flies a Principia burn the way Principia's own guidance does. It
points along `Maneuver.Direction`, starts at `Maneuver.StartTime` and cuts off at
`Maneuver.EndTime`. Principia computes the end time from the thrust, the specific impulse and the
masses.

**No trajectory curve is available.** The prediction, the history and the flight plan are drawn
by `PlanetariumPlot*`, which projects straight to screen lines. `FlightPlanRenderedSegment`, which
the first version of this doc cited, is gone. No entry point now returns a `DiscreteTrajectory`
iterator. Only the events on a curve are readable.

**Event times are robust and their positions are not.** The `Rendered*` functions place each point
where the map draws it, in the plotting frame the user picked in Principia's UI. A position converts
to a kRPC frame correctly only when that plotting frame is non-rotating and centered on the same
body. The times do not depend on the frame.

**The prediction is fresh only in map view.** `UpdatePredictions` runs only while the map is open,
for the active vessel and the target, and stops every other vessel's prognosticator. Outside map
view, the prediction events go stale. The service either documents that, or calls
`UpdatePrediction` itself, at a CPU cost.

## Binding to Principia

The first version of this doc assumed `DllImport` declarations and a native crash on any signature
mismatch. Principia has since changed how its C# side reaches the native library, and kRPC has
gained `Accessor` and `ModAPI`. The current picture:

| Piece | Visibility | How kRPC reaches it |
| --- | --- | --- |
| `PrincipiaPluginAdapter` | `public` `ScenarioModule` | `ScenarioRunner` or `FindObjectOfType` |
| `PluginRunning()` | `public` | `Accessor.Method` |
| `Plugin()`, the native handle | `internal` method | `Accessor.Method<Func<object, IntPtr>>` |
| `Interface.FlightPlanExists` and the rest | `internal static` wrappers in `principia.ksp_plugin_adapter.Interface`. Each calls a delegate that `Loader.LoadFunction` resolves from the loaded `principia` library | `Accessor.Method` with conversions |
| `NavigationManoeuvre`, `Burn`, `QP`, `Status`, iterators | `internal` generated classes and structs, except the `public` `XYZ` | Boxed as `object`, fields read with `Accessor.Getter` |

**kRPC calls Principia's own C# wrappers, so it uses Principia's own marshaling.** A change to an
entry point changes its wrapper. The wrapper then fails to bind, and `ModAPI` turns that into a
`ModMemberMissingException` from the RPCs that use it. A renamed field fails the same way. A change
of meaning with the same signature, such as a unit, is the one change that binds and gives wrong
values.

**The crash risk that remains is in Principia's preconditions.** The native side checks with
`CHECK` and `FindOrDie`, which abort the game. `GetVessel` on an unknown GUID, a maneuver index out
of range, or a call before initialization all end the process. Every service call checks first,
with `HasVessel`, `FlightPlanExists` and the counts, as Principia's own UI does.

**`Accessor` needs one extension.** It binds an `out` parameter only of the exact type, and several
entry points return iterators and `TQP` through `out` parameters of internal types. The extension
declares the local in the expression tree and hands it back as `object`. It goes in `core`, as the
need is not Principia's alone.

**Calls run in kRPC's `FixedUpdate`**, between Principia's `TimingManager` stages. Reads are safe
there. A write recomputes the flight plan synchronously, as an edit in Principia's own window does.
Writes wait for phase 4, and may need deferring to `Update`.

**Some calls change Principia's UI state:** `SetPlottingFrame`, `FlightPlanSelect`,
`VesselSetPredictionAdaptiveStepParameters`, and `VesselRequestAnalysis`, which clears every other
vessel's analysis. The read surface uses none of them.

### Churn

Principia ships monthly. `serialization/journal.proto` had 68 commits between November 2025 and
November 2026, including one titled "No compatibility in journal.proto". `Burn` gained `intensity`
in `Levi-Civita` and `actuator` in `Lichnerowicz`. Each release needs the in-game tests run
against it, and the tested version recorded through the `MODS` pin.

## Upstream position

| Item | State |
| --- | --- |
| External API (`ExternalInterface`) | Deprecated in `Landau` ([#4336](https://github.com/mockingbirdnest/Principia/issues/4336)), removed in `Laurent` ([#4354](https://github.com/mockingbirdnest/Principia/issues/4354), December 2025) |
| [#1621](https://github.com/mockingbirdnest/Principia/issues/1621) "kRPC support" | A user's request from 2017. A contributor tried reflection in 2021 and moved to a fork. Closed as not planned on 2026-09-05, because the fork was "5746 commits behind" and the effort presumed dead |
| [#1964](https://github.com/mockingbirdnest/Principia/issues/1964) stock nodes as an API | Closed in 2019. The maintainer judged a stock-node facade "a lot of work (and very brittle patching)" |
| [#3458](https://github.com/mockingbirdnest/Principia/issues/3458) MechJeb compatibility | Closed as not planned, 2024 |

The removal of the external API is the clear signal. Upstream removed the one API it had, and
judged a stock-node facade too brittle. Until that changes, upstream should not receive bug reports
caused by kRPC's binding. The docs page and the service's remarks say so.

The closure of #1621 is not a ruling on kRPC. It closed a stale user request, and kRPC's
maintainers have never asked. **Asking upstream remains an option before phase 3.** A narrow
request has the best chance: a small, versioned read-only accessor for the flight plan and its
guidance, which is the surface of phase 3 step 1. A yes replaces the internal binding with a
supported one. A no, or no answer, leaves the plan as it stands.

MechJeb still has no Principia code. It follows the guidance node, as kRPC does today.

## Phases

Each phase merges on its own.

### Phase 1: the docs page

Written on a branch, with `doc/src/principia.rst` and a changelog entry. Before it merges:

 * Rebase onto main and move the changelog entry into a `changelog.d` fragment, trimmed to one
   clause.
 * Fix one claim. The page says Principia deletes kRPC's nodes every frame. That holds only while
   a flight plan has a future maneuver and *show maneuver on navball* is on. Otherwise
   `Control.AddNode` works as in stock, and so does `Node.RemainingDeltaV`, as nothing rewrites
   the node.
 * Add the SAS, speed mode, warp and body axis rows from the
   [audit table](#how-principia-changes-the-stock-game).
 * Say that Principia does not support access from other mods, so a problem goes to kRPC.

### Phase 2: SpaceCenter changes

The two code changes under [SpaceCenter changes](#spacecenter-changes), each with an in-game test
where the harness can host Principia. The body axis change also needs a stock regression test, as
it touches every body.

### Phase 3: read-only `Principia` service

`service/Principia/`, one `ksp_service` call and a `service/registry.bzl` entry, with service id 8.
It depends on `//service/SpaceCenter` for `Vessel`, `CelestialBody` and `ReferenceFrame`, as
`RemoteTech` does. The binding is one `ModAPI` subclass.

Order inside the phase:

1. `Available`, `Version`, `FlightPlan`, `Maneuver` and `Maneuver.Direction`. This is enough to fly
   a flight plan without the guidance node, and answers the "conduct maneuvers" half of #767.
2. Prediction and flight plan events, and the impact point, with the frame caveat.
3. Orbit analysis, if asked for.

### Phase 4: writes

`FlightPlanCreate`, `Insert`, `Replace`, `Remove` and `SetDesiredFinalTime`. A `Burn` needs a
`NavigationFrameParameters`: a frame extension code from 6000 to 6999 and the bodies' city hashes,
from `CityHash64` or the adapter's body map. For `ACTIVE_ENGINES`, Principia's burn editor computes
the thrust and specific impulse from the active engines in C#, so kRPC computes them from the
vessel's engines. Phase 4 starts once phase 3 has survived two Principia releases.

## What phase 1 found

Measured against Principia `2026071410-Leray` on KSP 1.12.5, on a crewed vessel in a 200 km
circular Kerbin orbit with a two-maneuver flight plan and *show maneuver on navball* on. The source
reading at `Lie` agrees with every row.

| Claim | Result |
| --- | --- |
| `Control.Nodes` reports the guidance node and only that node | Confirmed. A two-maneuver plan still yields one node, for the next maneuver |
| `Node.DeltaV` matches the flight planner | Confirmed. 50 m/s planned read back as 50.000006, 100 m/s as 100.000012 |
| Auto-pilot on `Node.ReferenceFrame` flies the burn | Confirmed. 0.53° pointing error; resulting orbit matched a prograde burn |
| `Node.RemainingDeltaV` ends the burn | **Refuted. It does not count down** |
| One-frame node clear at burnout empties `Control.Nodes` | Not observed in 51328 samples |
| `Control.AddNode` is unusable | Confirmed, with guidance on. The node is deleted within a frame, and the handle then throws |
| `Control.RemoveNodes`, `Node.Remove` | The list empties, and the node returns next frame with a new identity |
| Node property writes | Take effect for one frame, then overwritten |
| `Node.Orbit` is a stock patched conic | Confirmed by source (`node.nextPatch`). The run did not bound its error |
| `Vessel.Orbit` is osculating | Confirmed. Eccentricity wanders frame to frame |
| Node identity stable frame to frame | Confirmed while the `ManeuverNode` survives. A recreated node has a new id, and the old handle throws cleanly |

The three findings that shape the design:

 * **`Node.RemainingDeltaV` never counts down.** `RenderGuidance` sets the node's `DeltaV` to the
   planned delta-v every frame. It held at 50.0000 across a 1.78 s burn, and at 100.0 across a
   120 s burn that emptied the tank. `while node.remaining_delta_v > eps` never ends.
 * **`Node.UT` is the start of the burn.** `RenderGuidance` sets `UT = burn.initial_time`. A script
   that starts half a burn before `UT` starts early.
 * **The one-frame clear is not observable by polling.** `RenderGuidance` runs in `LateUpdate`
   and RPCs run in `FixedUpdate`, so the clear and the recreate can fall between two physics steps.
   Scripts still need to handle an empty `Control.Nodes`.

## Testing

 * **Pinning.** Principia is not on CKAN. Each release is one download for all platforms, behind a
   bit.ly link to Google Drive. A `MODS` pin needs a stable URL and a `sha256`. Failing that, tests
   run with `--mod Principia PATH` against a local download, and stay out of CI as every in-game
   test does.
 * **Linux dependencies.** The Linux build needs libc++ 20 and libunwind 20 installed.
 * **The harness may not start Principia.** In phase 1, `AutoLoadGame` loaded the save and no
   `PrincipiaPluginAdapter` scenario ran, so verification loaded the save by hand. The adapter is
   `[KSPScenario(AddToAllGames, ...)]`, and `AutoLoadGame` now calls `UpdateScenarioModules`, which
   should add it. Re-check this first. If it still fails, the fix goes in the harness.
 * **Test save.** A vessel in orbit with a flight plan, saved with Principia, so that the plan is in
   the scenario node. The user builds it in game.

## Open questions

 1. Does kRPC ask upstream for a read-only flight plan accessor before phase 3? See
    [upstream position](#upstream-position).
 2. Without one, does kRPC carry a service bound to an unsupported internal interface, and update
    it for each monthly release? If not, #767 ends at phases 1 and 2.
 3. Is the read surface of phase 3 enough, or are writes (phase 4) wanted from the start?
 4. Outside map view, does the service document stale prediction events, or refresh the prediction
    itself?

A Principia port for Kitten Space Agency exists (PrincipiaKSA, a third-party listing). It is out
of scope here.

## References

 * kRPC issue: [krpc/krpc#767](https://github.com/krpc/krpc/issues/767)
 * [Interface for other KSP mods](https://github.com/mockingbirdnest/Principia/wiki/Interface-for-other-KSP-mods),
   the removed API and its removal notice
 * Principia source at `2026110907-Lie`: `ksp_plugin_adapter/ksp_plugin_adapter.cs`
   (`RenderGuidance`, `SetBodyFrames`, `RenderNavballAndAccessories`, `UpdatePredictions`,
   `RemoveStockTrajectoriesIfNeeded`), `ksp_plugin_adapter/interface.cs`,
   `ksp_plugin/interface_*.cpp`, `serialization/journal.proto`,
   `tools/journal_proto_processor.cpp`
