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
| 2026.11.10.5801 | [v2026.11.10.md](v2026.11.10.md) | Built, not yet in a PR | Phases 1 to 4 built and tested in game, not yet in a PR |
| 2026.11.16.5901 | [v2026.11.16.md](v2026.11.16.md) | Built, not yet in a PR | Phases 1 to 7 built and tested in game, not yet in a PR. KFS is designed in [kfs.md](../kfs.md) |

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

The open work across all builds, in the order to do it. A row leaves once its PR merges, and the
per-build doc records it. *Since* is the build that made the item possible.

| Item | Since | Doc | State |
| --- | --- | --- | --- |
| Atmosphere, life support, kitten condition, EVA supplies | 5801 | [v2026.11.10.md](v2026.11.10.md), phases 1 to 4 | Built, not yet in a PR |
| Control state, power switching and forecast, avionics | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 1 | Built and tested in game, not yet in a PR |
| Crew forecasts, linked habitat zones | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 2 | Built and tested in game, not yet in a PR. A positive linked zone test needs a two-zone craft |
| Lift, drag and aero torque | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 3 | Built and tested in game, not yet in a PR |
| Solid boosters, engine performance at a pressure, inertia and torque | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 4 | Built and tested in game, not yet in a PR |
| Space weather: solar wind, storm flux, coronal mass ejections | 5707 | [v2026.11.16.md](v2026.11.16.md), phase 5 | Built and tested in game, not yet in a PR |
| KSP parity: raycasts, highlighting, buoyancy, orbit formulas, `Burn.UT` | 5638 | [v2026.11.16.md](v2026.11.16.md), phase 6 | Built and tested in game, not yet in a PR |
| `Debug.AddForce` | 5638 | [v2026.11.16.md](v2026.11.16.md), phase 6 | Left for later. Needs a patch to the physics step |
| Mission plans and supply verdicts | 5901 | [v2026.11.16.md](v2026.11.16.md), phase 7 | Built and tested in game, not yet in a PR. Read only |
| Radiation shielding: `Part.ShieldArealDensity`, `ShieldMass`, `TankCover` and `DoseRate`, as the game's part window | 5638 | [v2026.10.19.md](v2026.10.19.md) | Built and tested in game, not yet in a PR |
| `Debug.SetResourceAmount`, `Debug.VelocityArrows` as a property | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 5 | Left for later |
| `Kitten.ReferenceFrame` on EVA, EVA movement controls | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 4 | Left for later |
| Drawing: orbit paths, images, line thickness | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 6 | Left for later |
| UI: scroll views, images, toggle groups, styles | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 7 | Left for later |
| Breaking-change pass over the phase 1 review points | 5638 | [v2026.10.19.md](v2026.10.19.md), phase 1 | Left for later |

## Watched

Game systems with no API yet, checked again at each build.

| System | Since | Waiting for |
| --- | --- | --- |
| KFS, the in-game flight software VM | 5901 | Nothing. Proposed as a `KFS` service in [kfs.md](../kfs.md) |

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
