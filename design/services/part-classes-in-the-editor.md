# Part classes in the editor

**Status:** proposal, every decision made 2026-11-27. Not started.

Every part class is usable in the VAB and the SPH. A class takes no game scene of its own, and
each member that needs flight takes `GameScene.Flight`. This reverses the default the
[editor scene API](editor-scene-api.md) chose in its phase 3.

The evidence for each member is in
[analysis/part-classes-editor-audit.md](../../analysis/part-classes-editor-audit.md). It comes from
the kRPC source, KSP 1.12.5's `Assembly-CSharp.dll`, and each mod's decompiled code at its pinned
version. Nothing in it was checked in game.

## Problem

`Part.Engine`, `Part.Leg` and the other typed accessors work in the editor, but 30 of the classes
they return are marked `GameScene.Flight`. A client in the editor gets the object, and most of its
members raise `UnsupportedSceneException`. Settings the player changes in the editor, such as a
servo's target angle or a solar panel's deployment, are out of reach.

The editor scene API chose the Flight default so that an unaudited member could not throw a
`NullReferenceException` in the editor. This design audits every member, and replaces that safety
with a test.

## Scope

In:

 * The 30 SpaceCenter part classes marked Flight, and the `Wheel`, `Undercarriage` and
   `DeployablePart` classes, which are already open.
 * The mod services' part classes: DockingCamera, RemoteTech, LiDAR, SCANsat, InfernalRobotics and
   RasterPropMonitor.
 * The SpaceCenter members whose behavior depends on a mod.
 * The fixes a member needs before it can open.

Out:

 * `Force`, which is an applied force and not a part module. It stays Flight.
 * Servo groups in the editor. IR's editor groups have no vessel, and `ServoGroup` is keyed on one.
 * Setting a part's symmetry counterparts, see [the rule](#the-rule).

## The rule

A member is **editor** when it works in the editor and its value or effect means something there:

 * design data, such as module config, thrust curves and part presence;
 * a setting the game offers in the editor's part action window (`guiActiveEditor`), such as a
   thrust limit or deploying a solar panel.

A member is **flight** when it:

 * needs a vessel, a rigidbody, an orbit, `FlightGlobals`, CommNet, science or a vessel reference
   frame;
 * is live state that means something only in flight, such as current thrust or `Grounded`, even
   when it returns 0 or false in the editor without throwing;
 * is an action or setting the game does not offer in the editor, such as `Parachute.Deploy` or
   `Sensor.Active`, even when the value is saved with the craft;
 * depends on the visibility of a game event that has no editor flag, as `Fairing.Jettisoned` does.

In code:

 * A class takes no `GameScene`. An editor member takes none, and a flight member takes
   `GameScene.Flight`.
 * Parts exist only in flight and the editor, so `Flight | Editor` means the same as no attribute.
   The 123 members that carry it lose it.
 * A setter sets one part, in both scenes. A script that wants the mirrored parts set sets each of
   them. Where a mod offers a one-part path, kRPC uses it. Where the mod's own handler mirrors the
   part, as B9's subtype switch and IR's editor moves do, kRPC keeps the handler, as bypassing it
   leaves the mod's state inconsistent.

## Classification

Each row lists every Flight member of the class. Every other member is editor. "Newly editor" lists
the members that change, for the tests. A member inherited from a base class takes the base class's
row.

### SpaceCenter

| Class | Flight | Newly editor |
| --- | --- | --- |
| `Engine` | `Active`, `Thrust`, `AvailableThrust`, `AvailableThrustAt`†, `MaxThrust`, `SpecificImpulse`, `Propellants` (until fix 5), `HasFuel`†, `Flameout`, `Throttle` getter, `GimbalOverride`, `GimbalActuation`, `AvailableTorque`, `PropellantStability`, `PropellantReliability`, `HasFeedPressure`† | `Thrusters`, `Throttle` setter, `IndependentThrottle`, `Mode`, `Modes`, `ToggleMode`, `AutoModeSwitch`, `ThrustReversed`, `ToggleThrustReversal`, `PropellantRatios` (fix 1) |
| `Thruster` | `Thrust`, `GimbalAngle` | every other member |
| `Propellant` | `CurrentAmount`, `CurrentRequirement`, `IsDeprived`, `TotalResourceAvailable`, `TotalResourceCapacity` | after fix 5: `Name`, `Ratio`, `IgnoreForIsp`, `IgnoreForThrustCurve`, `DrawStackGauge` |
| `Intake` | `Speed`, `Flow` | `Open` |
| `Antenna` | `CanTransmit`, `Transmit`, `Cancel`, `AllowPartial`, `DisablePermanently`, `TargetMode`, `TargetVessel`, `TargetBody`, `TargetDirection`, `SetTargetPosition`, `SetTargetAzimuthElevation`, `SetTargetOrbitRelative` | `CanTarget`, and `DeployablePart`'s |
| `RCS` | `Active`, `InputOverride`, `RotationOverride`, `TranslationOverride`, `AvailableTorque`, `AvailableForce`, `Force`, `Torque`, `OverrideWrench`, `AvailableThrust`, `MaxThrust`, `Thrusters`, `SpecificImpulse`, `HasFuel`† | `PropellantRatios` (fix 1) |
| `ReactionWheel` | none | `Active`, `Broken`, `AvailableTorque` |
| `ControlSurface` | `DeflectionOverride`, `Deflection`, `DeflectionAngle`, `AvailableTorque` | none |
| `Decoupler` | `Decouple`, `Decoupled` | none |
| `Light` | none | `Active`, `PowerUsage` |
| `Parachute` | `Deploy`, `Deployed`, `Arm`, `Armed`, `Cut`, `State`, `SafeState` | none |
| `CargoBay` | none | `State`, `Open` |
| `Fairing` | `Jettison`, `Jettisoned` | none |
| `LaunchClamp` | `Release` | none |
| `DockingPort` | `State`, `DockedPart`, `Undock`, `Position`, `Direction`, `Rotation`, `ReferenceFrame` | `ReengageDistance`, `HasShield`, `Shielded` (fix 3), `CanRotate`, `MaximumRotation`, `MinimumRotation`, `RotationTarget`, `RotationLocked` |
| `Sensor` | `Active`, `Value` | none |
| `Experiment` | `Run`, `Transmit`, `Dump`, `Reset`, `Inoperable`, `Deployed`, `HasData`, `Data`, `Available`, `Biome`, `ScienceSubject` | `Name`, `Title`, `Rerunnable` |
| `RoboticController` | none | every member |
| `RoboticServo` | `IsMoving` | `Locked`, `MotorEngaged` |
| `RoboticPositionServo` | `MoveHome` | `Rate`, `Damping` |
| `RoboticHinge` | `CurrentAngle` | `TargetAngle` (fix 2), `MinAngle`, `MaxAngle` |
| `RoboticRotation` | `CurrentAngle` | `TargetAngle` (fix 2), `MinAngle`, `MaxAngle`, `AllowFullRotation` |
| `RoboticPiston` | `CurrentExtension` | `TargetExtension`, `MinExtension`, `MaxExtension` |
| `RoboticRotor` | `CurrentRPM` | `TargetRPM`, `Inverted`, `TorqueLimit`, `MaxTorque`, `BrakePercentage` |
| `ResourceConverter` | `Active`, `Start`, `Stop`, `State`, `StatusInfo`, `ThermalEfficiency`, `CoreTemperature` | `Count`, `Name`, `Inputs`, `Outputs`, `OptimumCoreTemperature` |
| `ResourceHarvester` | `Active`, `ExtractionRate`, `ThermalEfficiency`, `CoreTemperature` | `State`, `Deployed`, `OptimumCoreTemperature` |
| `ResourceDrain` | `Start`, `Stop` | `AvailableResources`, `SetResource`, `CheckResource`, `DrainMode`, `MaxRate`, `MinRate`, `Rate` |
| `DeployablePart` | none | on each subclass: `State`, `Deployed` |
| `SolarPanel` | `EnergyFlow`, `SunExposure` | none beyond `DeployablePart` |
| `Radiator` | none | none beyond `DeployablePart` |
| `Undercarriage` | `Grounded` (breaking), `SuspensionSpring`, `SuspensionDamper`, `SuspensionTravel`, `Load`, `ContactPosition` | none |
| `Leg` | `IsGrounded` (deprecated) | none beyond `DeployablePart` |
| `Wheel` | `MotorState`, `MotorOutput`, `Broken`, `Stress`, `StressPercentage`, `Deflection`, `Slip`, each breaking | none |
| `Part` | `BoiloffRate` (RealFuels, breaking), and the members the editor scene API made Flight | none |

† Unchecked: Flight until the check under [Unchecked](#unchecked) passes.

The `Part` member of each class is already open, except `Thruster.Part`.

Mod notes on these classes:

 * The thrust reversers of Firespitter and KerbalActuators and Near Future Solar's curved panels
   act in the editor, as the stock ones do. The WBIPropSpinner reverser takes fix 7.
 * RealAntennas has no editor control for targets, so the `Target*` members stay Flight with it
   installed. Its link-budget members work in the editor.
 * `Antenna.PacketInterval`, `PacketSize` and `PacketResourceCost` read the stock config in the
   editor. RealAntennas replaces them from the link in flight, and their docs say so.
 * RealFuels builds `crossfeedPartSet` in the editor on every ship change, and its ullage set in
   every scene. Both bear on the † checks.

### Mod services

| Class | Flight | Newly editor |
| --- | --- | --- |
| DockingCamera `Camera` | `Image` (breaking): the mod starts its cameras in flight only | none |
| RemoteTech `Antenna` | `HasConnection` (breaking), `TargetVessel` (breaking) | none |
| RemoteTech `Comms`, `RemoteTech.Comms` | every member takes `Flight \| SpaceCenter \| TrackingStation`, the scenes where `RTCore` runs | none |
| LiDAR `Laser` | `Cloud`† | none |
| SCANsat `Scanner` | `Active`, `State`, already Flight | none |
| InfernalRobotics service | `ServoGroups`, `ServoGroupWithName`, `ServoWithName` | a new `Servo (Part)` procedure (fix 9) |
| InfernalRobotics `Servo` | `Position`, `CurrentSpeed`, `IsMoving`, `TargetPosition`, `TargetSpeed`, `IsRunning`, `MoveLeft`, `MoveRight`, `Stop`, `Highlight`† | every other member, with `MoveTo` and `MoveCenter` through fix 8 |
| InfernalRobotics `ServoGroup` | the class | none |
| RasterPropMonitor, every class | the classes, unchanged | none |

The InfernalRobotics service loses its service-level Flight. Each Flight member above takes it.

In the editor, IR's `Servo.Position` reads 0 after a craft loads, and `CommandedPosition` holds the
launch pose. RasterPropMonitor's `Monitor` and `Display` wrap IVA props, and the editor has no IVA.

## Fixes

| # | Fix | Why | Phase |
| --- | --- | --- | --- |
| 1 | `Engine.PropellantRatios` and `RCS.PropellantRatios` stop calling `Propellant.UpdateConnectedResources` | The ratios are config. The call reads `crossfeedPartSet`, which the stock editor does not build | 1 |
| 2 | `RoboticHinge.TargetAngle` and `RoboticRotation.TargetAngle` set through `BaseField.SetValue`, as the piston and rotor setters do | A direct write fires no `OnValueModified`. The part does not move in the VAB, but the craft saves the new angle as its launch position | 1 |
| 3 | `DockingPort.Shielded` reads and sets the shield's `ModuleAnimateGeneric` without going through `State` | `State` reads `part.vessel`, so it throws in the editor | 1 |
| 4 | `Engine.MaxThrustAt` reads a missing vessel as mach 0, and its doc says a jet's thrust is about zero in the editor | It is already open, and throws on every jet: `GetThrust` reads `engine.vessel.mach`. A jet's thrust needs a speed and a density, and the method takes only a pressure | 1 |
| 5 | `Propellant` keys on the kRPC `Part` in place of `flightID` | `flightID` is 0 in the editor | 4 |
| 6 | `Part.BoiloffRate`'s doc and editor test drop the editor case | It moves to Flight | 3 |
| 7 | The WBIPropSpinner reverser toggles through `ToggleThrust` | The event kRPC invokes also sets the symmetry counterparts | 6 |
| 8 | IR `Servo.MoveTo` and `MoveCenter` call `EditorSetTo` and `EditorMoveCenter` in the editor | The flight path queues a command the editor never runs, so the servo does not move and `IsMoving` sticks at true | 6 |
| 9 | A nullable `InfernalRobotics.Servo (Part)` procedure with no scene, as `DockingCamera.Camera (Part)` has | Every IR procedure takes a flight vessel, so no client reaches a servo in the editor | 6 |
| 10 | Correct the comments in `ExternalAPI/RealFuels.cs` and `RealFuelsEngine.UllageSet`, and the `TestPartsRealFuelsEditor` docstring | They say the ullage set is built once the engine starts. RealFuels builds it in every scene | 6 |

Fixes 1 to 4 change behavior in both scenes.

## A test in place of the default

The test keeps a member from throwing in the editor:

 * An editor craft carries at least one part of each class, built in game by the user. It carries
   no RealChute part, as `Parachute.DeployAltitude` and `DeployMinPressure` throw on one in both
   scenes. Each mod's parts go on a craft of their own.
 * The test walks the service definitions. For each class it gets an instance from the editor
   vessel's parts, and reads every property.
 * A read either returns or raises `UnsupportedSceneException`. Any other exception fails the test,
   naming the class and member.
 * Methods and setters are not swept, as a mis-marked action would act on the craft. Each class's
   own editor test covers them.

The sweep catches a member that opens by mistake, including one added later. A flight member that
returns a wrong value without throwing passes it, so the per-class tests check values.

## Phases

| Phase | Work | Tests |
| --- | --- | --- |
| 1 | Fixes 1 to 4 | The existing flight tests, and an editor check for each |
| 2 | The editor craft and the property sweep, against the classes as they are | The sweep |
| 3 | The SpaceCenter classification, one commit per group: engines (`Engine`, `Thruster`, `Intake`); control (`Antenna`, `RCS`, `ReactionWheel`, `ControlSurface`); general (`Decoupler`, `Light`, `Parachute`, `CargoBay`, `Fairing`, `LaunchClamp`, `DockingPort`, `Sensor`, `Experiment`); robotics, resources, deployables and undercarriage; and `Part` with fix 6 | The sweep, and per-class editor tests of the newly editor members and their setters |
| 4 | Fix 5, then `Propellant` | The sweep, and `Engine.Propellants` in the editor |
| 5 | The checks under [Unchecked](#unchecked) | As listed |
| 6 | Fixes 7 to 10, then the mod services classification | Each mod's editor tests, and the sweep on each mod's craft |

Each phase merges on its own. Phases 3 and 6 need phase 2.

## Unchecked

Each needs a check in game. Until it passes, the member stays Flight.

| Member | Check |
| --- | --- |
| `Engine.HasFuel`, `RCS.HasFuel` | In the VAB, read it under a full tank and an empty one, with and without RealFuels. Without RealFuels it may throw, as it reads `crossfeedPartSet` for stack flow |
| `Engine.AvailableThrustAt` | As `HasFuel`, which it calls |
| `Engine.HasFeedPressure`, with RealFuels | In the VAB, read it on a pressure-fed engine, swap its tank for a pressurized one with the part window closed, and read it again. If the value is stale, call RealFuels' `EditorPressurized` first |
| `Leg.Deployed`, `Wheel.Deployed` setters | In the VAB, `State` reads Deployed or Retracted after the move |
| IR `Servo.Highlight` setter | In the VAB, set it, move the mouse off the part, and see whether the part stays lit |
| LiDAR `Laser.Cloud` | In the VAB, read it on a LiDAR part. The class is deprecated, so leaving it Flight unchecked is fine |

## Known defects left as they are

Found by the audit. Each predates this work and behaves the same in both scenes.

 * `Thruster.InitialThrustPosition` and `InitialThrustDirection` throw on a thruster with no gimbal.
 * `Experiment.Title` throws when the game skips setting the experiment (`DeployEventDisabled`).
 * A velocity query against a part's reference frame throws in the editor, as the `Part` and
   `Thrust` frames take velocity from `part.vessel`. `Part.ReferenceFrame` is already open.
 * `ControlSurface.AuthorityLimiter` leaves the part window's slider field stale.
 * `Fairing.Jettisoned` reads true in flight for a ProceduralFairings fairing with its decoupler
   off.

## Docs and changelog

 * `doc/src/user-guide/game-scenes-and-saves.rst`, *What Works Where*: a bullet for part classes in
   the editor.
 * `doc/src/user-guide/parts.rst`: a short section with an editor example, such as setting a
   servo's target angle before launch.
 * The API reference lists each member's scenes, generated from the attributes. The member docs
   change for fixes 4 and 6, and for the RealAntennas packet members.
 * Changelog, an entry per component: the editor support in `service/SpaceCenter`, and
   `Servo (Part)` in `service/InfernalRobotics`.
 * Breaking entries, one per component, for the members marked breaking above: `Wheel` and
   `Undercarriage.Grounded` and `Part.BoiloffRate` in `service/SpaceCenter`, `Camera.Image` in
   `service/DockingCamera`, and `Antenna.HasConnection` and `TargetVessel` in
   `service/RemoteTech`.
