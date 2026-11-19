# RP-1: crew, build queue and career APIs, and tests with RP-1 installed

Status: proposal, not scheduled. From a read of the RP-1 4.8.1.0 source while working on #1383. RP-1 was not installed or run.

RP-1 mostly changes the stock game behind the RPCs kRPC has. Some of its state has no stock equivalent, and a career script needs it.

## Covered by stock RPCs

| RP-1 behavior | kRPC | Source |
| --- | --- | --- |
| Training and rest after a flight mark a kerbal inactive until a time | `CrewMember.Inactive`, `InactiveUntil` (#1383) | `Crew/TrainingCourse.cs`, `Crew/CrewHandler.cs` call `SetInactive` |
| Probe cores with few or no SAS modes | `AvailableSASModes` (#1383), from `VesselAutopilot.CanSetMode` | Part configs set `SASServiceLevel` |
| Funds, recovery payouts and rollout costs | `SpaceCenter.Funds` returns RP-1's value | `Harmony/Funding.cs` |
| Control level, e.g. an inactive kerbal on EVA has none | `Control.State` | `Harmony/Vessel.cs` patches `GetControlLevel` |

## Candidate APIs

| Area | What | RP-1 source |
| --- | --- | --- |
| Retirement | Retirement time per kerbal. Whether a kerbal retired: RP-1 sets a retiree's roster status to `Dead`, so `RosterStatus` cannot tell retired from dead | `CrewHandler.GetRetireTime`, `GetLatestRetireTime`, `IsRetired` |
| Training | The parts a kerbal is trained for, mission training, and when each training expires. Training entries are in the career log, which `CrewMember.CareerLog` returns | `CrewHandler.NautHasTrainingForPart`, `GetTrainingFinishTime`, `TrainingCourses`, `TrainingExpiration` |
| Build queue | Vessels build over time before they launch. `SpaceCenter.LaunchVessel` starts a launch directly, past the queue and its costs. A career script needs the queue, and `LaunchVessel` may need to respect it | `SpaceCenter/SpaceCenterManagement.cs`, `SpaceCenter/Projects/VesselProject.cs` |
| Career systems | Programs, leaders, maintenance costs, the confidence currency | `Programs/`, `Leaders/`, `Maintenance/` |

## To check with RP-1 installed

* **Avionics lock.** With too little avionics, `Avionics/ControlLocker.cs` sets an input lock on pitch, yaw, roll, SAS and throttle, and disables the autopilot. kRPC's control inputs may bypass it.
* **Crew training on launch.** RP-1's crew selection checks training. `LaunchVessel` with a `crew` list may seat an untrained kerbal.

## Testing

Installing RP-1 4.8.1.0 takes 11 mods the registry does not pin: SXTContinued, RetractableLiftingSurface, ContractConfigurator, CustomBarnKit, VenStockRevamp (a 146 MB archive), Kerbalism, ROKerbalism, KerbalChangelog, ROLib, TexturesUnlimited and Skopos, plus RP-1 itself. Each has a GitHub release. The tests also need an RP-1 career save, made from `krpctest_ro`. CKAN's `RP-1` metadata lists the dependencies.

## Plan

1. Pin RP-1 and its dependencies, and add an RP-1 career save. Run the crew, SAS and control tests under it, and check the two items above.
2. An RP-1 integration through `ModAPI`, with retirement first.
3. The build queue, then the career systems, each decided separately.
