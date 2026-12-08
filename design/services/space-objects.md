# Space objects: asteroids and comets

**Status:** in progress, for [#1455](https://github.com/krpc/krpc/issues/1455). All three phases are
built on one branch, not yet in a PR. [As built](#as-built) lists where the code departs from
this design.

A script cannot find an asteroid or a comet. `SpaceCenter.Vessels` drops every vessel of type
`SpaceObject`, and kRPC has no RPC to track one or read its size class. #1455 asks for three things:
a list of space objects, tracking controls, and the object's properties (asteroid or comet, size
class A to E).

## What KSP provides

Read from a `monodis` disassembly of the real `Assembly-CSharp.dll`, KSP 1.12.5.

### Space objects are vessels

| Fact | Source |
| --- | --- |
| Asteroids and comets are ordinary `Vessel`s with `vesselType == SpaceObject` and one part, `PotatoRoid` or `PotatoComet` | `DiscoverableObjectsUtil.SpawnAsteroid`, `SpawnComet` |
| They spawn with discovery level `Presence` and a size class | `ProtoVessel.CreateDiscoveryNode` |
| `SpaceCenter.Vessels` filters out `EVA`, `Flag`, `SpaceObject` and `Unknown`, since 2016 | `service/SpaceCenter/src/Services/SpaceCenter.cs` |
| `SpaceCenter.TargetVessel` already returns a targeted asteroid, so a script can reach one only by targeting it in the UI | same file |
| A comet carries a `CometVessel` vessel module. Its `typeName` is the comet orbit type: `short`, `intermediate`, `long` or `interstellar` in stock, from `COMET_ORBIT_TYPE` nodes in `CometDefs.cfg`. `Vessel.Comet` returns the module | `CometVessel`, `GameData/Squad/Resources/CometDefs.cfg` |
| The game tells a comet from an asteroid by a part named `PotatoComet` | `CometManager.OnVesselAdded`, through `VesselUtilities.VesselHasPartName` |
| An asteroid captured with the Klaw becomes a part of the player's vessel, which is not a space object | — |

### Discovery and tracking

Every vessel has a `DiscoveryInfo` (`Vessel.DiscoveryInfo`). Its `Level` is a bit set:

| `DiscoveryLevels` | Value | Meaning |
| --- | --- | --- |
| `None` | 0 | |
| `Presence` | 1 | Shown as an unknown object, with its size class and signal |
| `Name` | 4 | Name known |
| `StateVectors` | 8 | Orbit known. This bit is "tracked" |
| `Appearance` | 16 | Model known |
| `Unowned` | 29 | All of the above |
| `Owned` | -1 | Player vessels |

`DiscoveryInfo` also holds `objectSize` (`UntrackedObjectClass`, `A` to `H`), `lastObservedTime`,
`fadeUT`, `unobservedLifetime` and `referenceLifetime`.

The tracking station buttons call two public static methods. Neither needs the tracking station
scene:

| Method | Body |
| --- | --- |
| `SpaceTracking.StartTrackingObject(Vessel)` | `Level \|= Name \| StateVectors \| Appearance` |
| `SpaceTracking.StopTrackingObject(Vessel)` | `Level &= ~StateVectors`, then `SetLastObservedTime(UT)` |

`DiscoveryInfo.SetLevel` fires `GameEvents.onKnowledgeChanged`. `ScenarioDiscoverableObjects`
listens, and moves the object between its untracked and discovered lists. `CometVessel` listens too.
Calling the static methods gives the same game state as the buttons, apart from the tracking
station's own list, which `SpaceTracking.buildVesselsList` rebuilds.

Stopping tracking starts a countdown. An untracked object is removed when `UT` passes `fadeUT`
(`ScenarioDiscoverableObjects.ExpireDiscoveredObjects`).

| Signal | Formula |
| --- | --- |
| `GetSignalLife(UT)` | 1 when tracked, else `clamp(1 - (UT - lastObservedTime) / (fadeUT - lastObservedTime), 0, 1)` |
| `GetSignalStrength(UT)` | `clamp(unobservedLifetime / referenceLifetime, 0, 1) * GetSignalLife(UT)` |

### Career gating

| Rule | Where |
| --- | --- |
| The Track button shows only when `GameVariables.UnlockedSpaceObjectDiscovery(tracking station level)` is true | `SpaceTracking.SetVessel`, `unownedTrackingUnlocked` |
| Below that level, `ScenarioDiscoverableObjects` spawns no new objects | `ScenarioDiscoverableObjects.Start`, `discoveryUnlocked` |
| `GameVariables.GetTrackedObjectLimit` is called only by `KSCFacilityLevelText`, the facility description. The game does not enforce the limit | grep of callers |

## API

All in `SpaceCenter`, KSP only. KSA has no space objects.

### Listing

| Member | Description |
| --- | --- |
| `SpaceCenter.SpaceObjects` → `IList<Vessel>` | Every vessel of type `SpaceObject`, tracked or not |

`SpaceCenter.Vessels` stays as it is. Scripts loop over it to find their own craft, and a career
save holds dozens of untracked asteroids. A separate list keeps those scripts unchanged and makes
the intent explicit. It also matches the game, which lists space objects under their own filter.

Each entry is a plain `Vessel`, so `Name`, `Type`, `Orbit`, `Position`, `Velocity` and
`SpaceCenter.TargetVessel` work as they do for any vessel.

### `Vessel.SpaceObject`

| Member | Description |
| --- | --- |
| `Vessel.SpaceObject` → `SpaceObject` (nullable) | The space object data, or `null` if the vessel is not a space object |

This follows `Part.Engine` and the other part module accessors, which return `null` when the part
lacks the module. It keeps discovery members off `Vessel`, where they would mean nothing for a
player vessel.

### `SpaceObject` class

| Member | Type | Game source |
| --- | --- | --- |
| `Vessel` | `Vessel` | |
| `Kind` | `SpaceObjectKind` | `VesselUtilities.VesselHasPartName ("PotatoComet", vessel)`, as `CometManager` decides |
| `SizeClass` | `SpaceObjectSizeClass` | `DiscoveryInfo.objectSize` |
| `CometType` | `string`, nullable | `CometVessel.typeName`. `null` for an asteroid |
| `Tracked` | `bool` | `DiscoveryInfo.HaveKnowledgeAbout(StateVectors)` |
| `StartTracking()` | method | `SpaceTracking.StartTrackingObject` |
| `StopTracking()` | method | `SpaceTracking.StopTrackingObject` |
| `SignalStrength` | `double`, 0 to 1 | `DiscoveryInfo.GetSignalStrength(UT)` |
| `TimeToSignalLoss` | `double`, seconds | `fadeUT - UT` while untracked, `NaN` while tracked |

New enums:

| Enum | Values |
| --- | --- |
| `SpaceObjectKind` | `Asteroid`, `Comet` |
| `SpaceObjectSizeClass` | `A` to `H` |

Draft XML summaries, in the house style:

| Member | Summary |
| --- | --- |
| `SpaceObjects` | The asteroids and comets in the game, tracked or not. |
| `Vessel.SpaceObject` | The asteroid or comet data, or `null` if the vessel is not a space object. |
| `Kind` | Whether the space object is an asteroid or a comet. |
| `SizeClass` | The size class. The enum's summary gives the range, from A for the smallest to H. |
| `CometType` | The comet's orbit type, e.g. `"short"`, or `null` for an asteroid. |
| `Tracked` | Whether the tracking station is tracking the space object. |
| `StartTracking` | Starts tracking the space object. Throws an exception if the tracking station cannot yet track space objects. |
| `StopTracking` | Stops tracking the space object. The object is lost after `TimeToSignalLoss`. |
| `SignalStrength` | The tracking station's signal strength, between 0 and 1. |
| `TimeToSignalLoss` | The time until an untracked space object is lost, in seconds. |

### Decisions

| # | Decision | Reason |
| --- | --- | --- |
| D1 | A separate `SpaceObjects` list, not added to `Vessels` | Above |
| D2 | `StartTracking`/`StopTracking` methods, not a `Tracked` setter | Stopping is not the inverse of starting: it keeps the name and starts the loss countdown. The methods also match the game's buttons and the issue |
| D3 | `StartTracking` throws below the tracking station level that shows the Track button | kRPC follows the game's rules for game actions, as hiring crew checks funds. `StopTracking` has no check, as the game shows that button at every level |
| D4 | No tracked object limit | The game does not enforce one |
| D5 | `CometType` is a string | Orbit types come from config nodes, and mods add their own. An enum would fail on those |
| D6 | `SizeClass` runs `A` to `I` | The game's `UntrackedObjectClass` has all nine, and stock comets use `E` to `I` (`CometDefs.cfg`), with `I` for interstellar comets only |
| D7 | Read members ignore the discovery level. `Vessel.Orbit` of an untracked object returns its orbit, and `Vessel.Name` its name | kRPC exposes game state, as with every other vessel. Gating would touch dozens of `Vessel` members. A script that wants the game's rules checks `Tracked` |
| D8 | Available in every scene that `SpaceCenter.Vessels` is | The game's methods need no scene |

D7 was the one open to dispute. The alternative was to fail `Vessel.Orbit` and friends until
`Tracked`. That is closer to the game, but no other kRPC member hides state for gameplay reasons.
D7 stands, with a note on `SpaceObject.Tracked` that the `Vessel` members read an untracked
object's state.

### Not in scope

| Item | Why |
| --- | --- |
| The full `DiscoveryLevels` bit set | `Tracked` covers the one bit scripts act on. Add a level later if a script needs the others |
| Asteroid resources, such as ore content | `ModuleAsteroidResource` exists only on a loaded part. A captured asteroid already shows its resources through `Part.Resources` |
| Radius and mass of an unloaded object | Radius needs the module's seed from the proto part. `Vessel.Mass` is Flight-only and reads loaded parts. A follow-up if asked |
| Spawning objects in `SpaceCenter` | A cheat. Spawning goes in the Debug service, below, which holds the game's cheats and which the tests need |

## Testing

New space objects spawn at random, so the tests create their own. The spawn RPCs go in the Debug
service, with its other cheats, and are user-facing like them:

| RPC | Game method |
| --- | --- |
| `Debug.SpawnAsteroid(body, ..orbit.., sizeClass)` → `Vessel` | `DiscoverableObjectsUtil.SpawnAsteroid` |
| `Debug.SpawnComet(body, ..orbit.., sizeClass, cometType)` → `Vessel` | `DiscoverableObjectsUtil.SpawnComet`, with a `CometDefinition` from `CometManager` |

The orbit arguments match `Debug.SetOrbit`. Spawning runs through `DeferredActions`, as a spawn of a
physics object from `FixedUpdate` misbehaves.

`service/SpaceCenter/test/test_space_objects.py`, in flight and in the tracking station:

 * A spawned asteroid and comet appear in `SpaceObjects` and not in `Vessels`. A player vessel's
   `SpaceObject` is `None`.
 * `Kind`, `SizeClass` and `CometType` match the spawn arguments.
 * A new object is untracked, with `TimeToSignalLoss` finite and `SignalStrength` between 0 and 1.
 * `StartTracking` sets `Tracked`, `TimeToSignalLoss` becomes NaN, and `SignalStrength` is the
   lifetime ratio.
 * `StopTracking` clears `Tracked`, and `TimeToSignalLoss` counts down with `UT`.
 * `StartTracking` throws at a low tracking station level. This needs a career save, or setting the
   facility level, which kRPC cannot do yet. Otherwise it is checked by hand.
 * In the tracking station, the list shows the change. If `StartTrackingObject` leaves it stale,
   the RPC also calls `buildVesselsList` on the `SpaceTracking` instance, through `Accessor`.

## Phases

1. **Debug spawn RPCs.** `Debug.SpawnAsteroid` and `Debug.SpawnComet`, with their tests.
2. **Read API.** `SpaceObjects`, `Vessel.SpaceObject`, the `SpaceObject` class without the tracking
   methods, the enums, docs and a short example in the SpaceCenter user guide.
3. **Tracking.** `StartTracking`, `StopTracking`, the level check, and the tracking station list
   refresh if the tests show it is needed.

Phases 2 and 3 can be one PR. Each needs a changelog fragment under `## service/SpaceCenter`, and
phase 1 under `## service/Debug`.

## As built

| Item | Outcome |
| --- | --- |
| D6 | The design said `A` to `F`. The game's enum runs to `I`, and stock comet types span `E` to `I`, so the enum has nine values |
| Tracking station list | Stale after `StartTrackingObject`: `SpaceTracking` does not listen to `onKnowledgeChanged`. Its Track button calls `buildVesselsList` and `SetVessel(selected, true)`, and its stop button `SetVessel(null, true)` and `buildVesselsList`. Both RPCs do the same when the scene is up |
| Spawn registration | The game's asteroid spawner adds the new object to `ScenarioDiscoverableObjects.discoveredObjectIDs` and `untrackedObjectIDs`. Its comet spawner does not. `SpawnAsteroid` and `SpawnComet` match each |
| Spawn lifetimes | Drawn between the scenario's `minUntrackedLifetime` and `maxUntrackedLifetime`, in days, as the game's spawner does. The RPCs take no lifetime |
| Spawn scenes | Flight, space center and tracking station: the scenes of `ScenarioDiscoverableObjects` |
| `Vessel.Name` | An untracked asteroid returns its real name. An untracked comet is named `UnknownComet` until tracked, when `CometVessel` gives it a name. Both are game state, per D7 |
| `CometType` | Set on an unloaded comet, as the tests read it from a distant one |
| Example | The space objects API page has an example that tracks every untracked object, in each client |
