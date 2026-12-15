# Index of mod integrations

This issue indexes the mod support that is planned or worth considering. Each option gets its own issue when work starts. Download counts are lifetime CKAN totals from 2026-11-07, for rough comparison only. They include installs pulled in as dependencies, and some look too low: MechJeb2 shows about 36k.

## Done for 0.8

| Mod | Downloads | Done by | Notes |
| --- | --- | --- | --- |
| MechJeb2 | 36k | #1326 | Port of the third-party [kRPC.MechJeb](https://genhis.github.io/KRPC.MechJeb) service, fixes #288. The overhaul is done in #1382: [design/services/mechjeb.md](../design/services/mechjeb.md#phases). |
| Kerbal Engineer Redux | 1.92M | #1327 | Impact, suicide burn, staged simulation, burn times, rendezvous angles: [design/services/kerbal-engineer-redux.md](../design/services/kerbal-engineer-redux.md). |
| [SCANsat](https://github.com/KSPModStewards/SCANsat) | 1.43M | #1328 | Coverage, readouts, anomalies, scanners and maps. Phase 2 is not scheduled: [design/services/scansat.md](../design/services/scansat.md). |
| Raster Prop Monitor | 2.05M | #1335 | Persistent variables, monitors, script pages and cameras. Fixes #424 and #375. The count likely includes installs as a dependency of IVA packs. |
| Trajectories | 1.11M | #1253 | From an outside contributor. |
| RealAntennas | - | #1320 | Link budget and targeting on `Antenna`, data rates on `CommLink`. |
| [Near Future Solar](https://github.com/post-kerbin-mining-corporation/NearFutureSolar) | 1.50M | #1314 | `SolarPanel` wraps the curved panels' `ModuleCurvedSolarPanel`. |
| [B9PartSwitch](https://github.com/blowfishpro/B9PartSwitch) | 2.02M | #1314 | Setting a `PartField` now calls the UI control's `onFieldChanged`, which switches the subtype. |
| [TweakScale](https://github.com/TweakScale/TweakScale), [TweakScale Rescaled](https://github.com/JonnyOThan/TweakScale) | 1.52M, 1.07M | #1314 | Scaled parts read correctly. `Part.Cost` adds module costs as the game's ship cost does. |
| Procedural Fairings, Firespitter, KerbalActuators | 1.19M, -, - | #1319 | In-game tests for the last integrations without them. |

The [mod integration framework](mod-integration-framework.md) (#1340, #1341, #1342) gives every service a shared build, binding and availability check. Every integration now has in-game tests, except LIDAR.

## Open

| Mod | Downloads | Tracked in | Notes |
| --- | --- | --- | --- |
| MechJeb2 | 36k | [design/services/mechjeb.md](../design/services/mechjeb.md#phases), #311 | Overhaul done in #1382. Stage stats in flight done in #1518, for 0.9; the editor and the dev service port are open. |
| RemoteTech, Kerbal Alarm Clock | 689k, 1.33M | [remotetech-kac-api](remotetech-kac-api.md) | Complete the existing services. In progress. |
| Harmony | - | [rcs-thruster-control-harmony](rcs-thruster-control-harmony.md), PR #1506 | Per-thruster RCS control, through a patch in kRPC. Started by an outside contributor. Done, for 0.9. |
| Infernal Robotics | - | [infernal-robotics-input-linking](infernal-robotics-input-linking.md) | Input linking and sun tracking. |
| Principia | not on CKAN | #767 | Docs page written, not merged. SpaceCenter fixes and a flight plan service proposed; upstream removed its API. |
| [Kerbalism](https://github.com/Kerbalism/Kerbalism) | 684k | - | A service for radiation, crew health and background resource state, through its `API` class. Also a compatibility fix, below. |
| Astrogator | - | - | Transfer windows to other bodies from the current orbit, their burns, and creating a transfer's maneuver node. Its model is internal, so the binding reads private members. |

## Real Scale and Realism Overhaul

Phases 1 to 3 are done, with in-game tests, in PR #1359. RP-1 stays after 0.8.

| Mod | Downloads | Tests | Found |
| --- | --- | --- | --- |
| Kopernicus | 1.41M | The stock system with its star renamed Kerbol, through a test overlay | The root body's velocity skipped the body named `Sun`, so a star with another name threw from every velocity, orbit and orbital frame that depends on it. Fixed. |
| Real Solar System | 1.32M | Bodies, atmosphere, a vessel on the Cape Canaveral pad, low Earth orbit, escape, an orbit around Mars | `CelestialBody.SurfaceGravity` multiplied `GeeASL` by 9.81, and read about 0.03% off on stock and RSS bodies alike. Now the gravitational parameter over the radius squared. |
| Realism Overhaul | 985k | A craft of RO parts: the AJ10-137's RealFuels config, nitrogen RCS, an auto-pilot hold in orbit, an ignition | No defect. RealFuels varies each engine's thrust by a few percent, so `Thrust` differs from `AvailableThrust` by that much. |
| Procedural Parts | - | A service module tank's shape, contents and mass, and resizing it in the editor | No defect. |
| RP-1 | 581k | - | Career flow: `LaunchVessel` and the KCT build queue, programs, funds, crew retirement and training. After 0.8. See [rp1-integration.md](rp1-integration.md). |

The test framework needed three changes:

- **Mod presence.** A mod no service reports counted as loaded, so a stock game passed for one with RSS. TestingTools now lists the GameData folders the game loaded.
- **Generated files.** FAR writes `Custom_FARAeroData.cfg` to GameData, which failed the install check of every later run. A mod version now lists such files.
- **RO saves.** RO's parts do not load the stock test saves, so the RO tests use a blank save and a craft built in game. RealFuels' stock engine configs clash with RO's, and are now requested only by the RealFuels tests.

Costs: each of the Kopernicus, RSS and RO mod sets restarts the game, and a run of its tests takes one to two minutes. RSS textures are the 2048 set, 117 MB.

## Other Compatibility Fixes and Checks

| Mod | Downloads | Work |
| --- | --- | --- |
| Kerbalism | 684k | It replaces `ModuleScienceExperiment` with its `Experiment` module, and `ModuleScienceContainer` with its `HardDrive` module. The `Experiment` class in SpaceCenter only wraps the stock module, so the replaced experiments are missing. |
| Contract Configurator | 1.50M | Check its contracts and parameters through the contracts API. |

## Considered and Not Planned

| Mod | Reason |
| --- | --- |
| BDArmory | Niche, and a large API to cover. Revisit on request. |
| TAC Life Support, USI Life Support | Their supplies should already be readable as resources. |
| Transfer Window Planner | Scripts can calculate transfer windows themselves. |
| KAS | No clear scripting use. |

## Suggested Order for 0.8

1. The root star fix, RSS smoke tests, then RO craft tests with Procedural Parts. Done in #1359.
2. Review IndividualRCS, PR #1245, as the code exists already. Replaced by #1506, for 0.9.
3. The Kerbalism experiment compatibility fix. Later.

After 0.8: RP-1, the Kerbalism service, Contract Configurator and SCANsat phase 2. Astrogator is not scheduled.
