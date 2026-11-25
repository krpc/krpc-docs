# KSA API

The `KSA` service follows a game that ships a new build every week or two. This folder has one
doc per KSA build that changes the API, and this index holds the current state across them.
[tracking.md](tracking.md) says how to audit a new build and plan the work. Part of
[kRPC for KSA](../README.md).

## Builds

One row per KSA build the mod has targeted. A build with no doc needed only a port.

| Build | Doc | Port | API work |
| --- | --- | --- | --- |
| 2026.10.19.5638 | [v2026.10.19.md](v2026.10.19.md) | Released in `ksa-v0.1.0` | Phases 1 to 7 merged in PRs #1207 to #1215 |
| 2026.10.25.5707 | — | Released in `ksa-v0.2.0` (PR #1205) | The radiation calls moved to `SievertsPerSecond` |
| 2026.11.10.5801 | [v2026.11.10.md](v2026.11.10.md) | Done | Phases 1 to 4 done |
| 2026.11.16.5901 | [v2026.11.16.md](v2026.11.16.md) | Done | Phases 1 to 7 done. KFS phases 1 and 2 done, in [kfs.md](../kfs.md) |
| 2026.11.25.5949 | [v2026.11.25.md](v2026.11.25.md) | Done | Phase 1 done |

## Service Rules

* **One `KSA` service, in KSA's terms** (`Vehicle`, `Body`, `Sequence`, KSA's eight `Situation`
  values), not KSP names.
* **A member with no game counterpart is dropped**, never approximated. A game build that removes
  the counterpart removes the member, as a breaking change.
* **`TestingTools`** is a second service, for the in-game tests only.
* **A number is a `float` unless it needs a `double`.** A float is half the size on the wire, which
  matters to C-nano on microcontrollers. These stay `double`: absolute times (`UT` and anything
  added to it), vectors and quaternions, every `Orbit` member, the mass, radius and sphere of
  influence of a body, latitudes and longitudes, and altitudes. Durations outside `Orbit` are
  `float`, as their precision scales with them.
* **Units are SI**: meters, seconds, kilograms, `m/s`, pascals, joules, watts, teslas, sieverts,
  grays.
  The service converts the game's own units, such as km/s, nPa, nT and radians, and each XML doc
  names the unit. Angles are the exception, in degrees as in KSP's services. A member that keeps
  another unit names it, as `Body.CoronalMassEjectionsPerDay` does.
* **A duration that never ends is infinite**, and an event that never comes is NaN for a time and
  `null` for an object.
* **Game result enums stay out of the API.** A boolean `Can*` member pairs with an action that
  throws the reason, as `Kitten.CanGoOnEva` and `GoOnEva` do.
* **A forecast is a snapshot class**, computed on each read, as `LifeSupport` is.

## Backlog

The work across all builds. Done rows come first, and leave once their PR merges, as the per-build
doc records them. Open rows follow in the order to do them. *Since* is the build that made the
item possible.

| Item | Since | Doc | State |
| --- | --- | --- | --- |
| Atmosphere, life support, kitten condition, EVA supplies | 5801 | [v2026.11.10.md](v2026.11.10.md), phases 1 to 4 | Done |
| Control state, power switching and forecast, avionics | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 1 | Done |
| Crew forecasts, linked habitat zones | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 2 | Done |
| Lift, drag and aero torque | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 3 | Done |
| Solid boosters, engine performance at a pressure, inertia and torque | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 4 | Done |
| Space weather: solar wind, storm flux, coronal mass ejections | 5707 | [v2026.11.16.md](v2026.11.16.md), phase 5 | Done |
| KSP parity: raycasts, highlighting, buoyancy, orbit formulas, `Burn.UT` | 5638 | [v2026.11.16.md](v2026.11.16.md), phase 6 | Done |
| Mission plans and supply verdicts, read only | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 7 | Done |
| Radiation shielding: `Part.ShieldArealDensity`, `ShieldMass`, `TankCover` and `DoseRate`, as the game's part window | 5638 | [v2026.10.19.md](v2026.10.19.md) | Done |
| A `KFS` service: program upload and control, shared globals | 5901 | [kfs.md](../kfs.md), phases 1 and 2 | Done |
| A kFS launch tutorial | 5901 | [kfs.md](../kfs.md), phase 3 | Done |
| Mission return time, engine cycle | 5949 | [v2026.11.25.md](v2026.11.25.md), phase 1 | Done |
| kFS: `Control` against a program in game, `Headers`, the bench machine, profiling | 5901 | [kfs.md](../kfs.md), phases 3 and 4 | Open |
| A linked habitat zone test with two zones | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 2 | Open. Needs a two-zone craft built in game |
| Mission timing "from flight plan" | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 7 | Left for later |
| `Debug.AddForce` | 5638 | [v2026.11.16.md](v2026.11.16.md), phase 6 | Left for later. Needs a patch to the physics step |
| `Debug.SetResourceAmount`, `Debug.VelocityArrows` as a property | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 5 | Left for later |
| Loading a save from another star system | 5949 | [v2026.11.25.md](v2026.11.25.md) | Left for later. `KSA.Load` throws for one |
| `Kitten.ReferenceFrame` on EVA, EVA movement controls | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 4 | Left for later |
| Drawing: orbit paths, images, line thickness | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 6 | Left for later |
| UI: scroll views, images, toggle groups, styles | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 7 | Left for later |
| Breaking-change pass over the phase 1 review points | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 1 | Left for later |

## Watched

Game systems with no API and no design yet, checked again at each build.

| System | Since | Game types | Why watched |
| --- | --- | --- | --- |
| Destinations, arrivals, visit log, kitten firsts | 5949 | `DestinationRegistry`, `ArrivalService`, `VisitLog`, `KittenRosterEntryData.FirstVisits` | Shown only in a Debug window. The game plans science and missions on it |
| Body knowledge tiers | 5949 | `KnowledgeTiers`, `Universe.GetKnowledge` | Every body starts fully known |
| Minimum tank pressure | 5949 | `Rocket.InletPressureMins` | Used by nothing in game yet |

## Absent in KSA

KSP areas with no game type in the latest build. Checked at each audit.

| Area | Note |
| --- | --- |
| Science, experiments | No type |
| Career: funds, reputation, contracts, waypoints | No type |
| Antennas, comms | No type |
| Reaction wheels | Attitude comes from RCS, gimbals and aero torque |
| Control surfaces | Lift and aero torque come from the hull, with no movable surfaces. `Flight` gives them |
| Wheels, landing gear | Legs are animations, ground contact is `Situation` |
| Fairings | Fairing parts are tanks and decouplers |
| Action groups | Toggles live on the modules and `InputAction` |
| Alarms | `TimedAlert` toasts, and the crew clock's list of crew events |
| Thermal simulation | `ThermalCore` is a nuclear thermal engine core, not part heating |
