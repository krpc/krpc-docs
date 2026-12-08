# Part classes in the editor: member audit

The evidence behind [design/services/part-classes-in-the-editor.md](../design/services/part-classes-in-the-editor.md). Every member of the SpaceCenter part classes and of the mod services' part classes, classified for the editor from the kRPC source, the disassembled `Assembly-CSharp.dll` of KSP 1.12.5, and the mods' decompiled code at the versions pinned in `service/registry.bzl`. Nothing here was checked in game; the `unsure` items list what to check.

Re-checked on 2026-12-08 against main as of #1474. The members and their scenes are as listed. The
changes since are the defect fixes of #1436 and #1449 and the operations of #1468, which turn
`Decoupler.Decouple`, `DockingPort.Undock` and the RasterPropMonitor button presses into operations.
The review found three verdicts to change: the `DockingPort` frame members, the deployable setters,
and `Engine.Throttle`. Each is marked below.

The mod sections cite two decisions by the number they had while the design was ruled on, both now part of the design's rule: ruling 4, a setter sets one part and not its symmetry counterparts; ruling 6, a setting the game offers no editor control for stays Flight.

Columns: the scene each member has before the change (`F` or `Flight` for the class-level default, `F+E` or `F|E` for a member that opens itself to the editor, `All` for no scene set anywhere), the verdict, and the game or kRPC member that decides it.

## Editor-scene audit: Engine, Thruster, Propellant, Intake

"Current" is the member's effective scene today: `F` = Flight only (class default), `F+E` = member
opens itself to the editor. Game facts checked in the disassembled Assembly-CSharp (ksp.il).

Shared facts used below:
 * `PartModule.vessel` is `part.vessel` (null in the editor).
 * `Part.staticPressureAtm` / `Part.atmDensity` are written only by `FlightIntegrator`, `FlightEVA`
   and `ProtoPartSnapshot`, so they are 0 in the editor.
 * `ModuleEngines.maxFuelFlow`/`minFuelFlow` are set in `OnLoad`; `thrustTransforms` in `OnLoad`/`OnStart`;
   `ModuleGimbal.gimbalTransforms`/`initRots` in `OnStart` with no scene check. All present in the editor.
 * `ModuleEngines.realIsp` is written only in `ThrustUpdate`/`RequiredPropellantMass` (flight).
 * `Part.GetConnectedResourceTotals(id, mode, simulate=false, ...)` reads `part.crossfeedPartSet` for
   STACK_PRIORITY_SEARCH / STAGE_STACK_FLOW modes (the LF/Ox case). In the editor the only part-set
   builder is `ShipConstruct.UpdateResourceSets` (called from `DeltaVStageInfo.SimulateDeltaV`), and it
   builds with `PartBuildSetOptions.Simulate` (2), which fills `simulationCrossfeedPartSet` only. So the
   real `crossfeedPartSet` is null or stale in the editor. Other flow modes take an editor branch via
   `Part.ship` + `HighLogic.LoadedSceneIsEditor`.
 * kRPC `ReferenceFrame` has editor frames (`EditorVessel`, `EditorSurface`); `Thrust` frame position
   and rotation come from the thrust transform only. Its velocity/angular velocity use
   `InternalPart.vessel` (same as the `Part` frame, already open in the editor).

### Engine (52 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F+E | editor | kRPC `Part` |
| Active (get) | F | flight | `ModuleEngines.EngineIgnited`, running state |
| Active (set) | F | flight | `ModuleEngines.Activate`/`Shutdown`, ignition is a flight action |
| Thrust | F | flight | `finalThrust`, running state; also calls `HasFuel` |
| AvailableThrust | F | flight | `part.staticPressureAtm` is 0 in editor (silent vacuum value); `GetThrust` reads `engine.vessel.mach` when `useVelCurve` (jets) -> NRE; `HasFuel` |
| AvailableThrustAt | F | unsure | `GetThrust` NREs on jets (`vessel.mach`); for rockets it is design data but goes through `HasFuel` (see below) |
| MaxThrust | F | flight | `part.staticPressureAtm` 0 in editor; jets NRE via `engine.vessel.mach` |
| MaxThrustAt | F+E | flight (as built) | **Open but wrong for jets**: `GetThrust` -> `engine.vessel.mach` NRE when `useVelCurve`; `atmChangeFlow` uses `part.atmDensity` (0 in editor -> `CLAMP` 1e-5). Rockets work. Guarding `vessel == null` makes it editor for rockets |
| MaxVacuumThrust | F+E | editor | `ModuleEngines.maxThrust`, config |
| ThrustLimit (get/set) | F+E | editor | `thrustPercentage`, PAW slider; set bypasses symmetry and `onEditorShipModified` |
| Thrusters | F | editor | `thrustTransforms` set in `OnLoad`/`OnStart`; Thruster positions work with editor frames |
| SpecificImpulse | F | flight | `realIsp` 0 in editor -> fallback reads `engine.vessel.staticPressurekPa` -> NRE |
| SpecificImpulseAt | F+E | editor | `atmosphereCurve`, config |
| VacuumSpecificImpulse | F+E | editor | `atmosphereCurve.Evaluate(0)` |
| KerbinSeaLevelSpecificImpulse | F+E | editor | `atmosphereCurve.Evaluate(1)` |
| PropellantNames | F+E | editor | `propellants[].name`, config |
| Propellants | F | flight | `Propellant` keys on `part.flightID` and resolves via `FlightGlobals.FindPartByID`; flightID is only assigned in flight (ShipConstruction, ProtoPartSnapshot, OnAttachFlight) |
| PropellantRatios | F | unsure | ratios are config, but the getter first calls `Propellant.UpdateConnectedResources` -> `crossfeedPartSet` (null/stale in editor). Dropping that call makes it editor |
| HasFuel | F | unsure | `UpdateConnectedResources` -> `Part.GetConnectedResourceTotals(simulate=false)` -> `crossfeedPartSet`, built only for flight. Check in VAB: LF engine under a full tank, read HasFuel (NRE, false, or true?) |
| Flameout | F | flight | `ModuleEngines.flameout`, running state |
| Throttle (get) | F | flight | `currentThrottle`, running state |
| Throttle (set) | F | editor | `independentThrottlePercentage`: `UI_FloatRange`/`KSPAxisField` with `guiActiveEditor=true`. A getter and setter share one scene, so this needs a setter scene of its own (review, 2026-12-08) |
| ThrottleLocked | F+E | editor | `throttleLocked`, config |
| IndependentThrottle (get/set) | F | editor | `independentThrottle` KSPField `guiActiveEditor=true` |
| CanRestart | F+E | editor | `allowShutdown`/`allowRestart`, config |
| CanShutdown | F+E | editor | `allowShutdown`, config |
| HasModes | F+E | editor | `MultiModeEngine` present |
| Mode (get/set) | F | editor | `MultiModeEngine.mode`; `ModeEvent` `guiActiveEditor=true`; `ToggleMode` passes `fireEvents=LoadedSceneIsFlight` |
| Modes | F | editor | `primaryEngineID`/`secondaryEngineID`, module refs |
| ToggleMode | F | editor | `MultiModeEngine.ModeEvent` -> `ToggleMode`, editor-aware |
| AutoModeSwitch (get/set) | F | editor | `autoSwitch`; `Enable/DisableAutoSwitch` events `guiActiveEditor=true` |
| Gimballed | F+E | editor | `ModuleGimbal` present |
| GimbalRange | F+E | editor | `gimbalRange`, config |
| GimbalLocked (get/set) | F+E | editor | `LockAction`/`FreeAction` only set `gimbalLock` |
| GimbalLimit (get/set) | F+E | editor | `gimbalLimiter` field |
| GimbalResponseSpeedEnabled | F+E | editor | `useGimbalResponseSpeed`, config |
| GimbalResponseSpeed | F+E | editor | `gimbalResponseSpeed`, config |
| GimbalPitchEnabled (get/set) | F+E | editor | `enablePitch` field |
| GimbalYawEnabled (get/set) | F+E | editor | `enableYaw` field |
| GimbalRollEnabled (get/set) | F+E | editor | `enableRoll` field |
| GimbalOverride (get/set) | F | flight | `ActuatorControlAddon` is `KSPAddon.Startup.Flight` |
| GimbalActuation (get/set) | F | flight | `ActuatorControlAddon`, uses `vessel.ReferenceTransform` |
| AvailableTorque | F | flight | `Active` false in editor; `GetPotentialTorque` is vessel-CoM relative |
| CanReverseThrust | F+E | editor | `ThrustReverser.Create`, module scan |
| ThrustReversed (get/set) | F | editor | `ModuleAnimateGeneric.Toggle` branches on `LoadedSceneIsEditor`; `animSwitch` persists. Firespitter/WBIPropSpinner reversers unchecked (mod code) |
| ToggleThrustReversal | F | editor | as ThrustReversed |
| HasRealFuels | F+E | editor | `Fields["ignitions"]` etc. on the module |
| Ignitions | F+E | editor | RealFuels `ignitions` field, config (mod code not checked) |
| IgnitionResources | F+E | editor | RealFuels config (mod code not checked) |
| HasUllage | F+E | editor | RealFuels `ullage` field, config |
| PropellantStability | F | flight | RealFuels ullage simulation, live |
| PropellantReliability | F | flight | RealFuels ullage simulation, live |
| PressureFed | F+E | editor | RealFuels `pressureFed` field, config |
| HasFeedPressure | F | flight | RealFuels `ullageSet` pressure check, built in flight |

### Thruster (10 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F | editor | kRPC `Part` |
| Thrust | F | flight | `finalThrust` / `ModuleRCS.thrustForces`, running state |
| ThrustPosition | F | editor | `thrustTransforms[i].position` + `ReferenceFrame` (editor frames exist) |
| ThrustDirection | F | editor | `thrustTransforms[i]` forward/up |
| InitialThrustPosition | F | editor | `ModuleGimbal.initRots` set in `OnStart`. Note: NREs on a non-gimballed thruster in any scene (`StashGimbalRotation` derefs a null gimbal) |
| InitialThrustDirection | F | editor | as above, same NRE on non-gimballed |
| ThrustReferenceFrame | F | editor | `ReferenceFrame.Thrust` position/rotation from transform; velocity uses `part.vessel` (same as open `Part.ReferenceFrame`) |
| Gimballed | F | editor | gimbal ref present |
| GimbalPosition | F | editor | `gimbalTransforms[i].position`, set in `OnStart` |
| GimbalAngle | F | flight | `ModuleGimbal.actuation`, live |

### Propellant (10 members)

As built every member resolves `InternalPart` through `FlightGlobals.FindPartByID(part.flightID)`, so the
whole class is flight-only. It is reachable only through `Engine.Propellants` (flight). The parenthesized
verdict is what the member would be if the class keyed on kRPC `Part`/`PartId` instead.

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Name | F | flight (editor if rekeyed) | `Propellant.name`, config |
| CurrentAmount | F | flight | `currentAmount`, per-frame draw |
| CurrentRequirement | F | flight | `currentRequirement`, per-frame draw |
| TotalResourceAvailable | F | flight (unsure if rekeyed) | `UpdateConnectedResources` -> `crossfeedPartSet` |
| TotalResourceCapacity | F | flight (unsure if rekeyed) | as above |
| IgnoreForIsp | F | flight (editor if rekeyed) | config |
| IgnoreForThrustCurve | F | flight (editor if rekeyed) | config |
| DrawStackGauge | F | flight (editor if rekeyed) | config |
| IsDeprived | F | flight | `isDeprived`, live |
| Ratio | F | flight (editor if rekeyed) | config |

### Intake (5 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F+E | editor | kRPC `Part` |
| Open (get/set) | F | editor | `intakeEnabled`; `Activate`/`Deactivate` events `guiActiveEditor=true`, they only flip the field and events |
| Speed | F | flight | `intakeSpeed`, live airflow |
| Flow | F | flight | `airFlow`, live |
| Area | F+E | editor | `area`, config |

## Editor-scene audit: Antenna, RCS, ReactionWheel, ControlSurface

Current: `F` = Flight only (class default), `F+E` = member already sets `Flight | Editor`.
Game references are to the disassembled Assembly-CSharp (`ksp.il`).

### Antenna (with DeployablePart members)

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F+E | editor | plain reference |
| State | F | editor | `ModuleDeployablePart.deployState` is persisted; `FixedUpdate` runs `updateFSM` when `LoadedSceneIsEditor`; non-deployable returns Deployed |
| Deployable | F+E | editor | `ModuleDeployableAntenna` present or not |
| Deployed (get) | F | editor | from `deployState` as State |
| Deployed (set) | F | editor (fix needed) | `Extend`/`Retract` are `guiActiveEditor` events. `Extend` calls `DoExtend`, then extends each symmetry counterpart when `eventsInSymmwtryAlways`, or in the editor `eventsInSymmwtryEditor` (true by default). Call the protected `DoExtend`/`DoRetract` to set one part (review, 2026-12-08) |
| CanTransmit | F | flight | `ModuleDataTransmitter.CanTransmit` reads `vessel.connection` (CommNet) |
| Transmit | F | flight | `StartTransmission` calls `CanTransmit`, queues science |
| Cancel | F | flight | `StopTransmission` on a live transmission |
| AllowPartial (get) | F | editor | `xmitIncomplete` is a persistent KSPField |
| AllowPartial (set) | F | editor | `TransmitIncompleteToggle` is null-safe on `commStream`; only posts a screen message. No editor PAW button, but the value persists in the craft |
| Power | F+E | editor | `CommPower` = `antennaPower` + adjusters |
| Combinable | F+E | editor | config field |
| CombinableExponent | F+E | editor | config field |
| PacketInterval | F+E | editor | config field |
| PacketSize | F+E | editor | config field |
| PacketResourceCost | F+E | editor | config field |
| Gain | F+E | editor | RealAntennas antenna object (already opened on purpose) |
| TransmitPower (get/set) | F+E | editor | setter guarded by `CheckEditor` |
| MaxTransmitPower | F+E | editor | module config |
| TechLevel (get/set) | F+E | editor | setter guarded by `CheckEditor` |
| MaxTechLevel | F+E | editor | module config |
| Band | F+E | editor | RA band |
| Frequency | F+E | editor | RA band |
| DataRate | F+E | editor | RA antenna |
| Beamwidth | F+E | editor | RA antenna |
| IdlePowerDraw | F+E | editor | RA antenna |
| ActivePowerDraw | F+E | editor | RA antenna |
| Enabled (get/set) | F+E | editor | setter guarded by `CheckEditor` |
| DisablePermanently | F | flight | "rest of the flight", RA permanent shutdown |
| CanTarget | F | editor | `RealAntennasAPI.IsDish` = antenna shape, design data |
| TargetMode | F | unsure | reads RA `Target`; body lookup via `FlightGlobals.GetBodyByName` (bodies exist in editor). Check in game whether RA keeps/loads a TARGET in the editor and the getter returns a sane value |
| TargetVessel (get) | F | flight | `FlightGlobals.FindVessel`; `Vessel` objects are flight state |
| TargetVessel (set) | F | flight | needs a `Vessel` |
| TargetBody (get) | F | unsure | as TargetMode |
| TargetBody (set) | F | unsure | as SetTargetPosition |
| TargetDirection | F | flight | `ReferenceFrame` + RA `ToTarget` world vector |
| SetTargetPosition | F | unsure | RA `AntennaTarget.LoadFromConfig` + `Target` setter with no vessel. Check in game whether it throws in the editor and whether the target survives into launch |
| SetTargetAzimuthElevation | F | flight | `Part.InternalPart.vessel.id`, NRE in editor |
| SetTargetOrbitRelative | F | flight | `Part.InternalPart.vessel.id`, NRE in editor |

### RCS

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F+E | editor | plain reference |
| Active | F | flight | `p.vessel.ActionGroups`, NRE in editor |
| Enabled (get/set) | F+E | editor | `rcsEnabled`, persistent, `guiActiveEditor` set in `OnStart` |
| PitchEnabled (get/set) | F+E | editor | `enablePitch` persistent toggle |
| YawEnabled (get/set) | F+E | editor | `enableYaw` |
| RollEnabled (get/set) | F+E | editor | `enableRoll` |
| ForwardEnabled (get/set) | F+E | editor | `enableZ` |
| UpEnabled (get/set) | F+E | editor | `enableY` |
| RightEnabled (get/set) | F+E | editor | `enableX` |
| InputOverride (get/set) | F | flight | `ActuatorControlAddon` is `KSPAddon.Startup.Flight`; installs adjuster, rewrites `useLever`/`precisionFactor`, no cleanup addon in editor |
| RotationOverride (get/set) | F | flight | as InputOverride |
| TranslationOverride (get/set) | F | flight | as InputOverride |
| AvailableTorque | F | flight | `Active` (NRE) + `Part.Vessel.ReferenceFrame` |
| AvailableForce | F | flight | as AvailableTorque |
| Force | F | flight | live thrust, vessel frame |
| Torque | F | flight | live thrust, vessel frame |
| OverrideWrench | F | flight | `Active`, vessel frame, `AvailableThrust` |
| AvailableThrust | F | flight | `InternalRCS.vessel.staticPressurekPa`, NRE |
| MaxThrust | F | flight | `vessel.staticPressurekPa`, NRE |
| MaxVacuumThrust | F+E | editor | `thrusterPower` config |
| ThrustLimit (get/set) | F+E | editor | `thrustPercentage` persistent, editor PAW slider |
| Thrusters | F | flight | `Thruster` class is Flight-only and its members take reference frames (`thrusterTransforms` itself is filled in `OnStart` via `FindThrusters` in every scene) |
| SpecificImpulse | F | flight | `realISP` written only in `FixedUpdate` under `LoadedSceneIsFlight` |
| VacuumSpecificImpulse | F+E | editor | `atmosphereCurve.Evaluate(0)` |
| KerbinSeaLevelSpecificImpulse | F+E | editor | `atmosphereCurve.Evaluate(1)` |
| Propellants | F+E | editor | `propellants` from config |
| PropellantRatios | F | unsure | ratios are config, but the getter first calls `Propellant.UpdateConnectedResources` -> `Part.GetConnectedResourceTotals`, which for some flow modes reads `part.crossfeedPartSet` (editor path uses `part.ship` only for the other modes). Check it does not throw in the editor; dropping the needless `UpdateConnectedResources` call would make it plainly editor |
| HasFuel | F | unsure | same `GetConnectedResourceTotals`; editor path through `ShipConstruct.GetConnectedResourceTotals` exists. Check in game: true with monoprop on the ship, false with tanks emptied in the PAW, no exception |

### ReactionWheel

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F+E | editor | plain reference |
| Active (get) | F | editor | `wheelState`, saved by `OnSave`/`OnLoad` |
| Active (set) | F | editor | `Toggle` -> `OnToggle` -> `set_State` sets two fields only; `OnToggle` is `guiActiveEditor` (= `moduleIsEnabled`) |
| Broken | F | editor | `wheelState == Broken`, persisted; false in a fresh craft |
| AuthorityLimiter (get/set) | F+E | editor | `authorityLimiter` persistent, `UI_FloatRange` in all scenes |
| AvailableTorque | F | editor | kRPC computes from `moduleIsEnabled`, `Active`, `actuatorModeCycle`, torque fields, limiter; no vessel |
| MaxTorque | F+E | editor | `PitchTorque`/`RollTorque`/`YawTorque` config |

### ControlSurface

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F+E | editor | plain reference |
| PitchEnabled (get/set) | F+E | editor | `ignorePitch` persistent toggle |
| YawEnabled (get/set) | F+E | editor | `ignoreYaw` |
| RollEnabled (get/set) | F+E | editor | `ignoreRoll` |
| AuthorityLimiter (get/set) | F+E | editor | `authorityLimiter` persistent (see note on `authorityLimiterUI`) |
| Inverted (get/set) | F+E | editor | `deployInvert` persistent toggle |
| Deployed (get/set) | F+E | editor | `deploy` persistent toggle; override check reads a static table |
| DeployAngle (get/set) | F+E | editor | `deployAngle` persistent; `ActuatorControlAddon` statics are readable without the addon |
| MinDeployAngle | F+E | editor | `deployAngleLimits` set in the module constructor |
| MaxDeployAngle | F+E | editor | as MinDeployAngle |
| DeflectionOverride (get/set) | F | flight | Flight-only `ActuatorControlAddon`; install rewrites `ignore*`/`deploy`, which would be saved into the craft with no client cleanup |
| Deflection (get/set) | F | flight | as DeflectionOverride |
| DeflectionAngle | F | flight | live `deflection` field, physics only |
| ControlRange | F+E | editor | `ctrlSurfaceRange` config |
| ActuatorSpeed | F+E | editor | `actuatorSpeed` config |
| SurfaceArea | F+E | editor | `ctrlSurfaceArea` config |
| AvailableTorque | F | flight | `RollGain` reads `surface.vessel.CurrentCoM` (NRE); `PotentialTorque` needs `part.Rigidbody`; rotor path calls `GetPotentialTorque` |

### Notes

* No currently open (`F+E`) member looks wrong in the editor.
* Setters that write module fields directly (RCS axes/ThrustLimit/Enabled, ReactionWheel AuthorityLimiter, all ControlSurface setters) skip the symmetry counterparts that the PAW updates (`affectSymCounterparts`), and fire no `onEditorShipModified`. In the editor a symmetric pair can be saved with different settings. Pre-existing, but it becomes visible once these are used to build craft.
* `ControlSurface.AuthorityLimiter` writes `authorityLimiter` and leaves `authorityLimiterUI` (the PAW slider, mapped through `ModifyAuthorityLimiter`/`ModifyAuthorityLimiterUI`) stale. Pre-existing, both scenes.

## Editor audit: Decoupler, Light, Parachute, CargoBay, Fairing, LaunchClamp, DockingPort, Sensor, Experiment

Current = the scene the member has today (class-level `Flight` unless it sets its own; `F|E` = `Flight | Editor`).
Event visibility in kRPC's `Module.VisibleEvents` and `PartModuleExtensions.InvokeEvent` uses
`guiActiveEditor` in the editor, so a game event without `guiActiveEditor` is invisible there.

### Decoupler

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Decouple() | Flight | flight | `ModuleDecouple.OnDecouple` calls `Part.decouple` and `PartModule.vessel`; kRPC reads `FlightGlobals.Vessels` and waits for a new vessel in `PartSeparation.NewVessel` |
| Decoupled | Flight | flight | `isDecoupled` is run state, always false in the editor |
| Staged | F\|E | editor | `ModuleDecouplerBase.StagingEnabled` returns `PartModule.stagingEnabled`, set in the editor |
| Impulse | F\|E | editor | `ejectionForce`, config field |
| IsOmniDecoupler | F\|E | editor | `isOmniDecoupler`, config field |
| AttachedPart | F\|E | editor | `ModuleDecouplerBase.OnStart` sets `explosiveNode` (srfAttachNode or `FindAttachNode`) in every scene; editor links `attachedPart` |

### Light

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Active (get) | Flight | editor | `isOn`, persistent field |
| Active (set) | Flight | editor | `ToggleLightAction` -> `SetLightState`, which has a `LoadedSceneIsEditor` branch (`ProcessLightEditorScene`); stock PAW toggles lights in the editor |
| Color (get/set) | F\|E | editor | `lightR/G/B` fields; `lights` list filled at the top of `ModuleLight.OnStart` in every scene |
| Blink (get/set) | F\|E | editor | `SetBlinkState` toggles `guiActiveEditor` of the blink fields, editor-aware |
| BlinkRate (get/set) | F\|E | editor | `blinkRate` field; `FixedUpdate` blinks before its editor check |
| PowerUsage | Flight | editor | `resourceAmount` config rate when `isOn`; no consumption runs in the editor (`FixedUpdate` editor branch), but the value is the design draw, as the engineer's report shows |

### Parachute

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Deploy() | Flight | flight | `ModuleParachute.Deploy` KSPEvent has no `guiActiveEditor`; it would set the persistent state to ACTIVE in the craft. RealChute path uses visible events, editor-invisible |
| Deployed | Flight | flight | `deploymentState` run state; RealChute path reads visible events, which differ in the editor |
| Arm() | Flight | flight | same as `Deploy` for stock |
| Armed | Flight | flight | run state; RealChute "Disarm parachute" event visibility |
| Cut() | Flight | flight | `CutParachute` KSPEvent has no `guiActiveEditor` |
| State | Flight | flight | run state; for RealChute in the editor the event checks fall through to `Cut` (wrong value) |
| DeployAltitude (get/set) | F\|E | editor | `deployAltitude` KSPField with `guiActiveEditor`, `isPersistant`, UI_FloatRange |
| DeployMinPressure (get/set) | F\|E | editor | `minAirPressureToOpen` KSPField with `guiActiveEditor`, `isPersistant` |
| SafeState | Flight | flight | `deploymentSafeState` computed in `FixedUpdate` from `vessel` |

### CargoBay

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| State | Flight | editor | `ModuleAnimateGeneric.IsMoving` reads `anim.isPlaying`; `animSwitch` and `closedPosition` are fields |
| Open (get) | Flight | editor | `animSwitch` vs `ModuleCargoBay.closedPosition` |
| Open (set) | Flight | editor | `ModuleAnimateGeneric.Toggle` has `guiActiveEditor` and a `LoadedSceneIsEditor` path; kRPC's `ToggleEvent` already checks `guiActiveEditor` |

### Fairing

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Jettison() | Flight | flight | `ModuleProceduralFairing.DeployFairing` KSPEvent has no `guiActiveEditor`, so `TriggerVisibleEventById` finds nothing (no-op) |
| Jettisoned | Flight | flight | `!HasVisibleEventById("DeployFairing")`: event invisible in the editor, so it would return true, wrong |

### LaunchClamp

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Release() | Flight | flight | `LaunchClamp.Release` calls `Part.decouple` and `vessel.persistentId`/`GroundContacts` |

### DockingPort

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| State | Flight | flight | `GetDockedPart` reads `part.vessel[dockedPartUId]` unless `state == "PreAttached"`: NRE with no vessel |
| DockedPart | Flight | flight | `GetDockedPart`, as above |
| Undock() | Flight | flight | `State`, `FlightGlobals.Vessels`, `PartSeparation.NewVessel` |
| ReengageDistance | Flight | editor | `minDistanceToReEngage`, config field |
| HasShield | Flight | editor | `ModuleAnimateGeneric` presence |
| Shielded (get/set) | Flight | flight | goes through `State` (NRE above); the shield itself is toggleable in the editor via `ModuleAnimateGeneric.Toggle`, so editor support needs a `State`-free path |
| CanRotate | Flight | editor | `canRotate`, config field |
| MaximumRotation | Flight | editor | `hardMinMaxLimits.y`, KSPField |
| MinimumRotation | Flight | editor | `hardMinMaxLimits.x`, KSPField |
| RotationTarget (get/set) | Flight | editor | `targetAngle` is `isPersistant`; `OnStart`/`UpdatePAWUI` set its `guiActiveEditor` for rotating ports. Set bypasses `BaseField.SetValue` (no symmetry, no `OnValueModified`), same as in flight |
| RotationLocked (get/set) | Flight | editor | `nodeIsLocked` KSPField `guiActiveEditor`, `isPersistant`, UI_Toggle scene All. Set bypasses the `ModifyLocked` callback, same as in flight |
| Position(rf) | Flight | editor | `nodeTransform.position`. `ModuleDockingNode.OnAwake` sets `nodeTransform`, so it exists in the editor, and an editor frame works (review, 2026-12-08) |
| Direction(rf) | Flight | editor | `nodeTransform.forward`. `ModuleDockingNode.OnAwake` sets `nodeTransform`, so it exists in the editor, and an editor frame works (review, 2026-12-08) |
| Rotation(rf) | Flight | editor | `nodeTransform` rotation. `ModuleDockingNode.OnAwake` sets `nodeTransform`, so it exists in the editor, and an editor frame works (review, 2026-12-08) |
| ReferenceFrame | Flight | editor (fix needed) | `ReferenceFrame.Object`. Position and rotation come from `nodeTransform`; velocity and angular velocity read `InternalDockingPort.vessel`, null in the editor. #1436 zeroed them for the `Part` and `Thrust` frames only (review, 2026-12-08) |

### Sensor

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Active (get/set) | Flight | unsure | `sensorActive` is `isPersistant` but its `Toggle` event is `guiActive` only, no `guiActiveEditor`: the game offers no editor toggle. Check in game that a value set in the editor survives launch and is wanted |
| Value | Flight | flight | reads `vessel.orbit`, `FlightGlobals.getGeeForceAtPosition`, `vessel.geeForce`, `vessel.staticPressurekPa`; `part.temperature` for TEMP is a live reading |

### Experiment

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F\|E | editor | plain reference |
| Name | Flight | editor | `experimentID`, config field |
| Title | Flight | editor | `experiment` set in `OnStart` (all scenes) from `ResearchAndDevelopment.GetExperiment`, skipped when `DeployEventDisabled` (NRE then, in both scenes) |
| Run() | Flight | flight | `gatherData` coroutine uses vessel situation |
| Transmit() | Flight | flight | `ScienceLabSearch(part.vessel)`, `ScienceUtil.GetBestTransmitter(vessel)` |
| Dump() | Flight | flight | science data, empty in the editor |
| Reset() | Flight | flight | `ResetExperiment`, run state |
| Inoperable | Flight | flight | run state, false in the editor |
| Deployed | Flight | flight | run state |
| Rerunnable | Flight | editor | `IsRerunnable` returns the `rerunnable` config field (DMagic overrides via the interface) |
| HasData | Flight | flight | science data |
| Data | Flight | flight | science data |
| Available | Flight | flight | `ScienceUtil.GetExperimentSituation(part.vessel)`, `vessel.mainBody`: NRE |
| Biome | Flight | flight | `vessel.LandedInKSC`, `vessel.latitude`: NRE |
| ScienceSubject | Flight | flight | `Available`, `vessel.mainBody`: NRE |

## Editor-scene audit: robotics, resources, solar panels, radiators, legs, wheels

Current scene: `Flight` = the class-level `GameScene.Flight` applies; `F|E` = the member sets
`Flight | Editor`; `All` = no scene set anywhere (Wheel, and base members called on a Wheel);
`F (own)` = the member sets `Flight` itself. Base members resolve to the subclass's class-level
scene. IL references are to the real Assembly-CSharp.dll (robotics are in it, namespace
`Expansions.Serenity`).

### RoboticController

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| Enabled (get/set) | Flight | editor | `controllerEnabled` KSPField; editor FixedUpdate sets `hasEnoughResources` true |
| Playing | Flight | editor | `ModuleRoboticController.Update` plays the sequence when `LoadedSceneIsEditor` (preview) |
| Position (get/set) | Flight | editor | `SetSequencePosition` is pure sequence math; editor Update advances it |
| Length | Flight | editor | `SequenceLength` from the sequence curves (design data) |
| PlaySpeed | Flight | editor | `sequencePlaySpeed` field |
| Play | Flight | editor | `SequencePlay` sets `SequenceIsPlaying`; editor Update runs `UpdatePlayingSequencePosition` |
| Stop | Flight | editor | `SequenceStop` |
| HasPart | Flight | editor | `HasPart` over `controlledAxes` |
| Axes | Flight | editor | `ControlledAxes` list, loaded config |
| AddAxis | Flight | editor | `AddPartAxis` list add + events, no vessel; KAL is set up in the VAB |
| AddKeyFrame | Flight | editor | edits `timeValue.Curve` |
| ClearAxis | Flight | editor | edits `timeValue.Curve` |

### RoboticServo (base; members resolve to each subclass, all `Flight`)

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| Locked (get) | Flight | editor | `servoIsLocked` KSPField |
| Locked (set) | Flight | editor | `ModifyLocked` has an editor branch (`EditorLogic.fetch.ship.parts[0]` as root) |
| MotorEngaged (get/set) | Flight | editor | `EngageMotor`/`DisengageMotor` -> `ModifyServo`, which calls `VisualizeServo` in the editor |
| IsMoving | Flight | flight | `IsMoving` reads `transformRateOfMotion`, written only by `CalculateAverageRateOfMovement` from `FixedUpdate` under `LoadedSceneIsFlight`; always false in editor |

### RoboticPositionServo (base of hinge, piston, rotation)

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Rate (get/set) | Flight | editor | `traverseVelocity` tweakable field |
| Damping (get/set) | Flight | editor | `hingeDamping`/`pistonDamping` tweakable field |
| MoveHome | Flight | flight | targets `modelInitialAngle`/`launchPosition`; in the editor the built position is whatever is being designed (`OnSaveShip` -> `SetLaunchPosition(targetAngle)`), and hinge/rotation write the field directly so the VAB preview does not move |

### RoboticHinge

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| TargetAngle (get) | Flight | editor | `targetAngle` tweakable |
| TargetAngle (set) | Flight | editor (fix needed) | direct field write fires no `OnValueModified`, so `ModifyServo`/`VisualizeServo` never run in the VAB, yet `OnSaveShip` saves it as `launchPosition`. Use `Fields["targetAngle"].SetValue` as the piston does |
| CurrentAngle | Flight | flight | `modelInitialAngle + currentTransformAngle` of `movingPartObject`; in the editor only the preview pose, not motion |
| MinAngle (get/set) | Flight | editor | `softMinMaxAngles`, `SetSoftLimits` -> `UpdateAxisFieldSoftLimit`, no vessel |
| MaxAngle (get/set) | Flight | editor | same |

### RoboticPiston

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| TargetExtension (get/set) | Flight | editor | setter uses `targetExtensionAxisField.SetValue`, fires callbacks -> preview |
| CurrentExtension | Flight | flight | `UpdateCurrentExtension` computes from `servoJoint` (flight only); editor returns the persisted value |
| MinExtension (get/set) | Flight | editor | `SetSoftLimits` |
| MaxExtension (get/set) | Flight | editor | `SetSoftLimits` |

### RoboticRotation

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| TargetAngle (get) | Flight | editor | `targetAngle` tweakable |
| TargetAngle (set) | Flight | editor (fix needed) | same direct-write problem as the hinge |
| CurrentAngle | Flight | flight | `currentTransformAngle`, preview pose only in editor |
| MinAngle (get/set) | Flight | editor | `SetSoftLimits` |
| MaxAngle (get/set) | Flight | editor | `SetSoftLimits` |
| AllowFullRotation (get/set) | Flight | editor | `allowFullRotation` field |

### RoboticRotor

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| TargetRPM (get/set) | Flight | editor | `rpmLimit`; setter via `rpmLimitAxisField.SetValue` |
| CurrentRPM | Flight | flight | `transformRateOfMotion`, flight FixedUpdate only |
| Inverted (get/set) | Flight | editor | `inverted` tweakable |
| TorqueLimit (get/set) | Flight | editor | `Fields["servoMotorLimit"].SetValue` |
| MaxTorque (get/set) | Flight | editor | `maxTorque` config field |
| BrakePercentage (get/set) | Flight | editor | `brakePercentage` tweakable |

### ResourceConverter

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| Count | Flight | editor | kRPC module refs |
| Active | Flight | flight | `IsActivated`, running state |
| Name | Flight | editor | `ConverterName` from OnLoad config |
| Start | Flight | flight | `StartResourceConverter`; `BaseConverter.OnStart` returns early when `vessel == null`, so the animation-group check is skipped and it just sets `IsActivated` |
| Stop | Flight | flight | `StopResourceConverter`, running state |
| State | Flight | flight | `IsActivated` + `status` (status null in editor, OnStart skipped) |
| StatusInfo | Flight | flight | `status`, set by converter updates |
| Inputs | Flight | editor | `inputList` from `BaseConverter.OnLoad` |
| Outputs | Flight | editor | `outputList` from `BaseConverter.OnLoad` |
| ThermalEfficiency | Flight | flight | curve at `GetCoreTemperature` (live) |
| CoreTemperature | Flight | flight | `ModuleCoreHeat.CoreTemperature` or `part.temperature` |
| OptimumCoreTemperature | Flight | editor | `CoreTempGoal + CoreTempGoalAdjustment`, both KSPFields (falls back to `part.temperature` with no core heat module) |

### ResourceHarvester

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| State | Flight | editor | `IsActivated` false, then `ModuleAnimationGroup.isDeployed`/`ActiveAnimation` |
| Deployed (get/set) | Flight | editor | `DeployModule`/`RetractModule` -> `SetDeployedState`, which has an editor branch (sped up) |
| Active (get/set) | Flight | flight | `IsActivated`; setter uses `ResourceHarvesterAddon` (`KSPAddon.Startup.Flight`) |
| ExtractionRate | Flight | flight | `_resFlow`, live |
| ThermalEfficiency | Flight | flight | 0 unless active |
| CoreTemperature | Flight | flight | live core heat |
| OptimumCoreTemperature | Flight | editor | `CoreTempGoal + CoreTempGoalAdjustment` |

### ResourceDrain

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| AvailableResources | Flight | editor | `resourcesAvailable` from `Initialize`, called by `OnStart` and `PartPlaced` (`onEditorPartPlaced`); `Resource` is F\|E |
| SetResource | Flight | editor | `TogglePartResource` -> `UpdateResourceDrainStatus`, a setting |
| CheckResource | Flight | editor | `GetResourceDrainStatus` |
| DrainMode (get/set) | Flight | editor | `flowMode` tweakable |
| MaxRate | Flight | editor | `maxDrainRate` config |
| MinRate | Flight | editor | `minDrainRate` config |
| Rate (get/set) | Flight | editor | `drainRate` tweakable (clamped in OnStart) |
| Start | Flight | flight | `TurnOnDrain`; `FixedUpdate` drains only with a `snapshot`, running state |
| Stop | Flight | flight | `TurnOffDrain` |

### SolarPanel

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| Deployable | F\|E | editor | `Events["Extend"/"Retract"].active` set in `ModuleDeployablePart.OnStart` |
| State | Flight | editor | `deployState` |
| Deployed (get) | Flight | editor | `deployState` |
| Deployed (set) | Flight | editor (fix needed) | `ModuleDeployablePart.Extend`/`Retract` handle the editor (`editorAnimationSpeedMult`; `DoRetract` ignores `retractable` in the editor), and set the symmetry counterparts there, as on `Antenna`. Near Future curved panels: kRPC calls the one-part `Deploy`/`Retract`; `DeployPanels` is the mirroring event |
| EnergyFlow | Flight | flight | `flowRate`, computed in flight |
| SunExposure | Flight | flight | `sunAOA`, computed in flight |

### Radiator

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| Deployable | F\|E | editor | presence of `ModuleDeployableRadiator` |
| State | Flight | editor | `ModuleDeployableRadiator.deployState` (or Deployed) |
| Deployed (get/set) | Flight | editor (fix needed) | `ModuleDeployablePart.Extend`/`Retract`, editor-aware, and mirrored in the editor as on `Antenna` |

### Undercarriage (base; `Flight` on a Leg, `All` on a Wheel unless the member sets its own)

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Grounded | Flight (Leg) / All (Wheel) | flight | `ModuleWheelBase.isGrounded`, false in editor. Open on Wheel today: wrong |
| HasSuspension | F\|E | editor | module presence |
| SuspensionSpringStrength | F\|E | editor | `springTweakable` |
| SuspensionDamperStrength | F\|E | editor | `damperTweakable` |
| SuspensionSpring | F (own) | flight | `KSPWheelController`, created by `wheelSetup` only under `LoadedSceneIsFlight` |
| SuspensionDamper | F (own) | flight | same |
| SuspensionTravel | F (own) | flight | `WheelPhysics.Collider` throws "Wheel collider is not set up" in editor |
| Load | F (own) | flight | wheel controller state |
| ImpactTolerance | F\|E | editor | `impactTolerance` KSPField |
| ExplodeMultiplier | F\|E | editor | `explodeMultiplier` KSPField |
| ContactPosition | F (own) | flight | wheel collider + reference frame |

### DeployablePart members on a Leg / Wheel

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Part | F\|E | editor | kRPC field |
| Deployable | F\|E | editor | `ModuleWheelDeployment` presence |
| State | Flight (Leg) / All (Wheel) | editor | `ToDeployableState`: `position` vs `deployedPosition`, FSM state names; FSM built in editor OnStart |
| Deployed (get/set) | Flight (Leg) / All (Wheel) | editor | `ActionToggle` drives the FSM; `animLength` is 0 outside flight, so the move is instant |

### Leg

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| IsGrounded (deprecated) | Flight | flight | `Grounded` |
| (inherited) | | | see Undercarriage and DeployablePart tables |

### Wheel (class open, `All`)

| Member | Current | Verdict | Evidence |
| --- | --- | --- | --- |
| Radius | All | editor | `ModuleWheelBase.radius` field |
| HasBrakes | All | editor | module presence |
| Brakes (get/set) | All | editor | `brakeTweakable` |
| AutoFrictionControl (get/set) | All | editor | `autoFriction` |
| ManualFrictionControl (get/set) | All | editor | `frictionMultiplier` |
| Powered | All | editor | module presence |
| MotorEnabled (get/set) | All | editor | `motorEnabled` tweakable |
| MotorInverted (get/set) | All | editor | `motorInverted` |
| MotorState | All | flight | `ModuleWheelMotor.state`, running state. Open today: wrong |
| MotorOutput | All | flight | `driveOutput`, live torque. Open today: wrong |
| TractionControlEnabled (get/set) | All | editor | `autoTorque` |
| TractionControl (get/set) | All | editor | `tractionControlScale` |
| DriveLimiter (get/set) | All | editor | `driveLimiter` |
| Steerable | All | editor | module presence |
| SteeringEnabled (get/set) | All | editor | `steeringEnabled` |
| SteeringInverted (get/set) | All | editor | `steeringInvert` |
| SteeringAngleAuto (get/set) | All | editor | `autoSteeringAdjust` |
| SteeringAngleLimit (get/set) | All | editor | `angleTweakable` |
| SteeringResponseTime (get/set) | All | editor | `responseTweakable` |
| Broken | All | flight | `isDamaged`, always false in editor. Open today: harmless but meaningless |
| Repairable | All | editor | `isRepairable` KSPField config |
| Stress | All | flight | `totalStress`, plain non-KSPField live value. Open today: wrong |
| StressTolerance | All | editor | `stressTolerance` KSPField |
| StressPercentage | All | flight | `stressPercent`, live. Open today: wrong |
| Deflection | All | flight | `currentDeflection`, live. Open today: wrong |
| Slip | All | flight | `currentSlip`, live. Open today: wrong |

None of the wrongly-open Wheel members throws in the editor: they are plain fields and return
0/false/default.

### Unsure

 * RoboticHinge/RoboticRotation `TargetAngle` setter in the VAB: confirm in game that the part
   does not move after a set, and that it does with `Fields["targetAngle"].SetValue`.
 * SolarPanel `Deployed` setter on a Near Future Solar curved panel in the editor
   (`ModuleCurvedSolarPanel.Deploy`/`Retract`; NFS assembly not checked).
 * Leg/Wheel `Deployed` setter in the VAB: confirm `State` reads Deployed/Retracted afterwards
   and does not land in the `InvalidOperationException` branch of `ToDeployableState`.

## SpaceCenter part members through mod code: editor audit

Verdicts follow "The rule" in `krpc-docs/design/services/part-classes-in-the-editor.md`, with the mod
installed. Current: `F` = Flight (explicit, or the class default), `F|E` = open, `open` = no scene
on an unscened class. Mod code read from the decompiled sources; stock facts from `ksp.il`.

Stock fact used throughout: `HighLogic.setLevelFlags` sets `LoadedSceneHasPlanetarium` for scenes
5, 7, 8 (Space Center, Flight, Tracking Station) only, so it is false in the editor. `BaseField`
gives a field whose `UI_Control.scene` lacks a scene a plain `UI_Label` for that scene, with no
`onFieldChanged`.

### RealAntennas

 * `ModuleRealAntenna.OnStart` runs in every scene and calls `RecalculateFields`, which sets the
   `RealAntenna`'s `TechLevelInfo`, `TxPower`, `RFBand`, `SymbolRate`, `Gain` and the modulator
   bits from persistent fields. So every link-budget getter has its value in the editor.
 * `TxPower`, `TechLevel`, `RFBand` and `_enabled` are `UI_Scene.Editor` controls whose
   `uiControlEditor.onFieldChanged` (`OnTxPowerChange`, `OnTechLevelChange`,
   `OnAntennaEnableChange`) recompute the antenna. kRPC's `PartField.SetValue` fires those in the
   editor. `OnAntennaEnableChange` writes `Condition`, which `Enabled` reads.
 * Targeting has no editor control: the `AntennaTargetGUI` event and the `sAntennaTarget` field are
   `guiActive` only.
 * A dish placed in the editor has no target. `RealAntenna.LoadFromConfigNode` calls
   `SetDefaultTarget` only when `LoadedSceneHasPlanetarium`, so the default (home body center)
   appears only once the vessel loads in flight. A craft saved with a target loads it in the editor
   (`OnLoad` -> `AntennaTarget.LoadFromConfig`); vessel and Az/El targets then find no vessel.
 * `RealAntenna.ToTarget` reads `ParentNode.precisePosition`; `ParentNode` is the CommNet node,
   null in the editor.
 * `PermanentShutdownAction` reads `vessel.connection`, and its event is `guiActiveEditor = false`.
 * `SetTransmissionParams` overwrites `packetInterval`, `packetSize` and `packetResourceCost` from
   the CommNet link, in flight only.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Antenna | Gain | F\|E | editor | `RecalculateFields` sets `RAAntenna.Gain` in `OnStart`, all scenes |
| Antenna | TransmitPower (get) | F\|E | editor | `RAAntenna.TxPower` from the persistent `TxPower` field |
| Antenna | TransmitPower (set) | F\|E | editor | `TxPower` is `UI_Scene.Editor`; `OnTxPowerChange` fires through `uiControlEditor`. kRPC throws in flight by design |
| Antenna | MaxTransmitPower | F\|E | editor | `MaxTxPower` KSPField, config |
| Antenna | TechLevel (get/set) | F\|E | editor | `TechLevelInfo` set by `RecalculateFields`; `OnTechLevelChange` on `uiControlEditor`. The setter skips `onSymmetryFieldChanged`, per ruling 4 |
| Antenna | MaxTechLevel | F\|E | editor | `maxTechLevel` clamped in `OnStart` from game parameters, and `TechLevelInfo.MaxTL` |
| Antenna | Band, Frequency | F\|E | editor | `RAAntenna.RFBand` from `RFBand` field |
| Antenna | DataRate | F\|E | editor | `RealAntennaDigital.DataRate` = modulator rate; modulator bits set in `RecalculateFields` |
| Antenna | Beamwidth | F\|E | editor | `Physics.Beamwidth(Gain)` |
| Antenna | IdlePowerDraw, ActivePowerDraw | F\|E | editor | `TechLevelInfo.BasePower`, `PowerDrawLinear` from `TxPower`; shown in the editor PAW (`sIdlePowerConsumed`) |
| Antenna | Enabled (get/set) | F\|E | editor | `Condition`; `_enabled` toggle is `UI_Scene.Editor` with `OnAntennaEnableChange` |
| Antenna | PacketInterval, PacketSize, PacketResourceCost | F\|E | editor (value caveat) | Stock config in the editor; RA's `SetTransmissionParams` replaces them from the link in flight. The doc could say so, as it does for `Power` |
| Antenna | DisablePermanently | F | flight | `PermanentShutdownAction` reads `vessel.connection`; event `guiActiveEditor = false` |
| Antenna | CanTarget | F | editor | `RealAntenna.Shape` = `Gain <= 5`, `Gain` set in `OnStart` |
| Antenna | TargetMode | F | flight | No editor control (`AntennaTargetGUI` `guiActive` only). A new dish reads `None` in the editor and `Body` in flight, as `SetDefaultTarget` needs `LoadedSceneHasPlanetarium` |
| Antenna | TargetBody (get/set) | F | flight | As `TargetMode`. The setter would work (`LoadFromConfig`, then `OnSave` writes `TARGET`), but ruling 6 keeps a setting with no editor control in Flight |
| Antenna | SetTargetPosition | F | flight | As `TargetBody` setter |
| Antenna | TargetVessel (get/set) | F | flight | `AntennaTargetVessel.Load` -> `FlightGlobals.FindVessel`; no editor control |
| Antenna | SetTargetAzimuthElevation, SetTargetOrbitRelative | F | flight | kRPC reads `Part.InternalPart.vessel.id`, null in the editor |
| Antenna | TargetDirection | F | flight | `RealAntenna.ToTarget` reads `ParentNode` (CommNet), null in the editor |

### RealFuels

 * `ModuleEnginesRF.Start` runs in every scene and builds `ullageSet = new UllageSet(this)`. The
   `UllageSet` constructor calls `SetTanks` when `LoadedSceneIsEditor`. So the ullage set exists in
   the editor. kRPC's comments (`ExternalAPI/RealFuels.cs` `UllageSet`, `RealFuelsEngine.UllageSet`)
   and the `TestPartsRealFuelsEditor` docstring say it is built only once the engine starts. The
   stock audit's evidence for `HasFeedPressure` ("built in flight") repeats it.
 * In the editor RealFuels shows the feed pressure in the PAW: `Update` calls
   `ullageSet.EditorPressurized()` (re-runs `SetTanks`) only when the part's PAW is open, and
   `propellantStatus` is `guiActiveEditor` for a pressure-fed engine. `PressureOK` returns the cached
   `tanksHighlyPressurized`, so kRPC's read is as fresh as the last `SetTanks`.
 * `EditorPartSetMaintainer` (KSPAddon `EditorAny`) calls `PartSet.BuildPartSets(ship.parts)` on every
   `onEditorShipModified`. With RealFuels installed, `part.crossfeedPartSet` is built in the editor,
   so the `crossfeedPartSet` concern behind the `HasFuel` Unsure row and fix 1 does not apply.
   `Utilities.FindResources` reads `crossfeedPartSet` for stack flow modes.
 * `ignitions` (persistent), `ullage`, `pressureFed` are KSPFields from config; `ignitionResources`
   is filled in `OnLoad` and `[SerializeField]`. `ModuleEngineConfigs` rewrites them on a config
   switch in the editor.
 * `ModuleFuelTanks.boiloffMassT` is written only by `CalculateTankBoiloff`, the flight thermal
   step. `highlyPressurized` is a `guiActiveEditor` KSPField set from the tank definition.
 * `ModuleEnginesRF.Start` sets `thrustPercentage.guiActiveEditor = minFuelFlow != maxFuelFlow`.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Engine | HasRealFuels | F\|E | editor | kRPC type name and `Fields` check |
| Engine | Ignitions | F\|E | editor | `ignitions` persistent KSPField; `sIgnitions` `guiActiveEditor` |
| Engine | IgnitionResources | F\|E | editor | `ignitionResources` from `OnLoad`, serialized into clones |
| Engine | HasUllage | F\|E | editor | `ullage` config KSPField |
| Engine | PressureFed | F\|E | editor | `pressureFed` config KSPField |
| Engine | PropellantStability | F | flight | `UllageSimulator` state, advanced by `UllageSet.Update` in flight; the editor has the initial sim |
| Engine | PropellantReliability | F | flight | As `PropellantStability` |
| Engine | HasFeedPressure | F | unsure (stock audit: flight) | Design meaning in the editor: RF's own editor PAW check (`EditorPressurized`). kRPC's `PressureOK` reads a cache that RF refreshes only with the PAW open. Check: in the VAB, a pressure-fed engine on a non-pressurized tank, read it, swap to a pressurized tank with the PAW closed, read again. If stale, open it with a fix: call `EditorPressurized` in the editor |
| Engine | HasFuel, AvailableThrustAt | F | unsure | Stock Unsure row stands without RF. With RF, `EditorPartSetMaintainer` builds `crossfeedPartSet`. Run the design's check with and without RealFuels |
| Engine | ThrustLimit (set) | F\|E | editor (note) | RF hides the slider on an unthrottleable engine; kRPC still writes `thrustPercentage`. Both scenes |
| Part | HasRealFuelsTank | open | editor | `ModuleFuelTanks` presence |
| Part | HighlyPressurized | open | editor | `highlyPressurized` KSPField, `guiActiveEditor` |
| Part | BoiloffRate | open | flight (open today, wrong) | `boiloffMassT` written only by `CalculateTankBoiloff` in flight; returns 0 in the editor, which the rule calls live state |

### RealChute

 * Every `RealChuteModule` event (`GUIDeploy`, `GUIArm`, `GUIDisarm`, `GUICut`, `GUIRepack`) has
   `guiActive` and no `guiActiveEditor`. kRPC's `Module.AllEvents` filters on `guiActiveEditor` in the
   editor, so every event-based read sees none.
 * kRPC's `DeployAltitude` and `DeployMinPressure` throw `InvalidOperationException` on a
   RealChute part (`CheckStock`), in both scenes.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Parachute | Part | F\|E | editor | kRPC |
| Parachute | Deploy, Arm, Cut | F | flight | Events have no `guiActiveEditor`; no-op in the editor |
| Parachute | Deployed, Armed | F | flight | Visible events; none visible in the editor |
| Parachute | State | F | flight | Falls through to `Cut` in the editor |
| Parachute | DeployAltitude, DeployMinPressure | F\|E | editor (stock); throws on RealChute in both scenes | `CheckStock`. A sweep craft with a RealChute part fails on these |
| Parachute | SafeState | F | flight | Stock only, `CheckStock` |

### Firespitter (thrust reverser)

 * `FSswitchEngineThrustTransform.OnStart` has no scene check. `setTTReverseState` moves the thrust
   transform, sets the persistent `isReversed`, and sets the events' `guiActiveEditor`. The
   `reverseTT`/`normalTT` events are `guiActiveEditor = true`. The actions kRPC invokes
   (`reverseTTAction`, `normalTTAction`, `switchTTAction`) call `setTTReverseState` and touch no
   vessel and no symmetry counterpart.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Engine | CanReverseThrust | F\|E | editor | Field and action presence |
| Engine | ThrustReversed (get/set) | F | editor | `isReversed` persistent; `reverseTT` event `guiActiveEditor`; `OnStart` re-applies it in flight |
| Engine | ToggleThrustReversal | F | editor | `switchTTAction` -> `setTTReverseState` |

### KerbalActuators (WBIPropSpinner)

 * `WBIPropSpinner.OnStart` has no scene check and calls `SetupThrustTransform` from the persistent
   `reverseThrust`. `ToggleThrustTransform` is `guiActiveEditor = true` and touches no vessel.
   Vessel reads (`getThrustThrottleRatio`) are in the rotor update, gated on `LoadedSceneIsFlight`.
 * `ToggleThrustTransform`, the event kRPC invokes, also sets every symmetry counterpart. The
   public `ToggleThrust()` does the same on the one part.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Engine | CanReverseThrust | F\|E | editor | `canReverseThrust` KSPField |
| Engine | ThrustReversed (get/set) | F | editor | `reverseThrust` persistent; `ToggleThrustTransform` `guiActiveEditor`. Sets the counterparts too, against ruling 4 |
| Engine | ToggleThrustReversal | F | editor | As above |

### ProceduralFairings

 * `ProceduralFairingDecoupler`'s `Jettison` event has no `guiActiveEditor`. `SetJettisonEvents`
   sets its `guiActive` and `active` to `fairingStaged`, an editor toggle ("Fairing Decoupler").

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Fairing | Part | F\|E | editor | kRPC |
| Fairing | Jettison | F | flight | `OnJettisonFairing` event not `guiActiveEditor`; `HandleFairingDecouple` calls `part.decouple` |
| Fairing | Jettisoned | F | flight | Event visibility; reads true in the editor. In flight it also reads true for an unstaged fairing (`fairingStaged = false` hides the event), a pre-existing flight defect |

### DMagic (DMModuleScienceAnimateGeneric)

 * `DMModuleScienceAnimateGeneric.OnStart` calls `base.OnStart` (stock, which sets `experiment`),
   then on `StartState.Editor` runs `editorSetup()` and returns before `setup()`.
 * `IsRerunnable()` = `rerunnable || experimentsReturned < experimentsLimit`, config and
   persistent fields.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Experiment | Part | F\|E | editor | kRPC |
| Experiment | Name | F | editor | `experimentID` config |
| Experiment | Title | F | editor | Stock `experiment`, set by `base.OnStart`; the stock `DeployEventDisabled` caveat applies |
| Experiment | Rerunnable | F | editor | DMagic `IsRerunnable` reads config and persistent fields |
| Experiment | Run, Transmit, Dump, Reset, Inoperable, Deployed, HasData, Data, Available, Biome, ScienceSubject | F | flight | Unchanged from the stock audit; `setup()` (flight) builds DMagic's run state |

### Near Future Solar (ModuleCurvedSolarPanel)

 * `DeployPanels`/`RetractPanels` are `guiActiveEditor = true`. `Deploy`/`Retract` set the animation
   speed (10 in the editor) and `State = EXTENDING`/`RETRACTING`. `Update` (Unity, all scenes)
   moves the state to `EXTENDED`/`RETRACTED` when the animation completes. `State` is the
   persistent `SavedState`, and `Start` restores the animation from it.
 * `FixedUpdate` returns unless `flight`, so `energyFlow` and `sunExposure` are never computed in
   the editor.
 * The events set the symmetry counterparts in the editor; kRPC calls `Deploy`/`Retract` on the
   one module, per ruling 4.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| SolarPanel | Deployable | F\|E | editor | `Deployable` config KSPField |
| SolarPanel | State | F | editor | `SavedState`, advanced by `Update` in the editor |
| SolarPanel | Deployed (get/set) | F | editor | `Deploy`/`Retract` have an editor branch |
| SolarPanel | EnergyFlow, SunExposure | F | flight | `FixedUpdate` gated on `flight` |

### B9PartSwitch (PartField)

 * `currentSubtypeIndex` has `UI_SubtypeSelector(scene = UI_Scene.Editor, suppressEditorShipModified
   = true, affectSymCounterparts = None)`, with `uiControlEditor.onFieldChanged = OnSliderUpdate`.
   `OnSliderUpdate` switches the subtype, and `UpdateOnSwitch` in the editor updates the symmetry
   counterparts and fires `onEditorShipModified` itself.
 * In flight the field's `uiControlFlight` is the `UI_Label` that `BaseField.SetupUIControls`
   creates, with no `onFieldChanged`. B9 switches in flight only through `ShowSubtypesWindow`.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| PartField | IntValue/Value get on B9 fields | open | editor | KSPField values |
| PartField | IntValue set on `currentSubtypeIndex` | open | editor | `OnSliderUpdate` via `uiControlEditor`. Also sets the symmetry counterparts (B9's own handler). In flight the set writes the index without switching, a pre-existing flight defect |

### KSPCommunityPartModules (ModuleNameTag)

 * `nameTag` is a persistent `guiActiveEditor` KSPField. `PopupNameTagChanger` in the editor checks
   `CanTagInEditor` (facility level) before opening the window. The only other SpaceCenter-visible
   pieces, `ModuleAutoCutDrogue` and the `ModuleParachuteEvents` patch, act in flight and back no
   kRPC member.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Part | Tag (get/set) | open | editor | `nameTag` field. The setter skips the facility-level gate the editor button applies |

### FerramAerospaceResearch

 * No `Part` member open in the editor reaches FAR. `Part.Lift` and `Part.Drag` call `CheckNoFAR`
   and are Flight. `StockAeroReadout` is used only by them. The `Flight` class is Flight.

| Class | Member | Current | Verdict | Evidence |
| --- | --- | --- | --- | --- |
| Part | Lift, Drag | F | flight | Throw with FAR installed (`CheckNoFAR`); stock aero forces are flight state |

## Mod part classes already open in the editor: member audit

Scope: DockingCamera, RemoteTech, LiDAR and the SCANsat `Scanner`, on branch `part-class-scenes`.
Each service is `[KRPCService (GameScene = GameScene.All)]` and its classes set no scene, so
"Current" is `All` unless a member sets its own. Verdicts follow the rule in
`design/services/part-classes-in-the-editor.md`, including ruling 6 (a setting with no editor
control stays Flight). Mod code is the decompiled source. Nothing was
checked in game.

### SpaceCenter.Module (inherited by Camera, Antenna, Scanner)

Facts:
 * `InternalModule` is `reference.Get (Part.InternalPart)`, which needs no vessel.
 * `Config` reads `part.partInfo.partConfig`. `FieldList`, `EventList` and `ActionList` wrap the
   module's `Fields`, `Events` and `Actions`. All of these exist in the editor.

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Name | All | editor | `PartModule.moduleName` |
| Part | All | editor | kRPC `Part` |
| Config | All | editor | `partInfo.partConfig`, config |
| FieldList | All | editor | `PartModule.Fields` |
| EventList | All | editor | `PartModule.Events` |
| ActionList | All | editor | `PartModule.Actions` |

### DockingCamera

Facts:
 * `DockingCameraModule.Start` returns at once unless `HighLogic.LoadedSceneIsFlight`, so its
   `_camera` is null in the editor.
 * `PartCameraModule.OnStart` builds `_camera` in every scene, but `Activate` (which fills
   `BaseCamera.AllCameras` through `InitCameras`) runs only from `OnUpdate`. `Part.Update` calls
   `ModulesOnUpdate` only in flight states.
 * Both modules' `IsEnabled` field is `guiActive = true, guiActiveEditor = false`: the camera has
   no editor control.
 * kRPC `API.GetImage` throws `InvalidOperationException ("The camera is off or not started")`
   when `AllCameras` is empty. So in the editor `Image` always throws, with a clean message.

### Service

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Available | All | editor | `ModAPI.IsAvailable` |
| Camera (part) | All | editor | `API.GetModule` reads `part.Modules`; `DockingCameraModule` is on every docking port via `MM_KSPCamera.cfg` |

### Camera

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Image | All | flight | **Open, always throws in the editor.** `DockingCameraModule._camera` null outside flight; `PartCameraModule` cameras start only in `OnUpdate`; `IsEnabled` has `guiActiveEditor = false` |
| Module members | All | editor | see SpaceCenter.Module |

### RemoteTech

Facts:
 * `RTCore` is a `KSPAddon` for Flight, TrackingStation and (optionally) SpaceCentre only. No
   `RTCore` in the editor, so every API call that checks `RTCore.Instance` returns false or
   `+Infinity`.
 * `RTEditor` (`KSPAddon.Startup.EditorAny`) draws the mod's windows in the editor.
 * `ModuleRTAntenna.OnStart` sets `Events["EventTarget"].guiActiveEditor` for dishes
   (`Mode1DishRange > 0`). `EventTarget` opens `AntennaWindowStandalone` in the editor, which
   offers No Target, Active Vessel, every celestial body (`FlightGlobals.Bodies`) and every ground
   station (`RTSettings.Instance.GroundStations`). It offers no vessels.
 * `ModuleRTAntenna.Target` is a plain field (`RTAntennaTarget`), saved in `OnSave`, so a target
   set in the editor goes into the craft. Its setter calls `RTUtil.TargetName`, which has an
   editor branch for bodies.
 * `RTSettings.Instance` loads lazily in any scene.
 * `Comms` is a vessel class, not a part class. In the editor a client can only pass a saved
   vessel, and the values are the no-`RTCore` defaults. Its members work in the tracking station,
   so `GameScene.Flight` alone would close a scene they work in today.

### Service

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Available | All | editor | `ModAPI.IsAvailable` |
| Antenna (part) | All | editor | `part.Modules.Contains ("ModuleRTAntenna")` |
| Comms (vessel) | All | flight (not editor) | Every `Comms` member reads `RTCore`, absent in the editor. Keep SpaceCenter and TrackingStation: `Flight \| SpaceCenter \| TrackingStation` |
| GroundStations | All | editor | `RTSettings.Instance.GroundStations`, settings |

### Antenna

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| HasConnection | All | flight | **Open, always false in the editor.** `API.AntennaHasConnection` returns false when `RTCore.Instance` is null; live link state |
| Target (get) | All | editor | `ModuleRTAntenna.Target` field; `GetNoTargetGuid`/`GetActiveVesselGuid`/`GroundStationIds` read `RTSettings`. Also reads `FlightGlobals.Vessels.Any`, a list in every scene |
| Target (set) | All | editor | `SetAntennaTarget` writes the field; No Target and Active Vessel are in `AntennaWindowStandalone` |
| TargetBody (get) | All | editor | field plus `FlightGlobals.Bodies` (the mod itself reads it in the editor) |
| TargetBody (set) | All | editor | bodies are offered by `AntennaWindowStandalone.AddCelestialBodies` |
| TargetGroundStation (get) | All | editor | `RTSettings` ground stations |
| TargetGroundStation (set) | All | editor | offered by `AntennaWindowStandalone.AddMissionControls` |
| TargetVessel (get) | All | flight | A vessel target only arises from the flight window or this setter; editor window offers no vessels |
| TargetVessel (set) | All | flight | Ruling 6: `AntennaWindowStandalone` offers no vessel targets in the editor |
| Module members | All | editor | see SpaceCenter.Module |

Unsure: whether a target set on an omni antenna in the editor (no `EventTarget` there, since
`Mode1DishRange <= 0`) matters. kRPC sets it in both scenes today; same as flight. No change.

### LiDAR

Facts:
 * The service and `Laser` are deprecated (`[Obsolete]`), so they get no tests.
 * `Laser` is not a `Module` subclass; its members are `Part` and `Cloud`.
 * `Cloud` calls the mod's `LiDAR.API.GetCloud (Part)`. The mod source is not available.

### Service

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Available | All | editor | `ModAPI.IsAvailable` |
| Laser (part) | All | editor | `part.Modules.Contains ("LiDARModule")` |

### Laser

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | All | editor | kRPC `Part` |
| Cloud | All | unsure, lean flight | Live raycast point cloud from the mod; in the VAB it has nothing to hit. Check in game: read `Cloud` on a LiDAR part in the VAB (empty list, stale data, or an exception from the mod) |

### SCANsat

Facts:
 * `SCANcontroller` is a `KSPScenario` for FLIGHT, SPACECENTER and TRACKSTATION only, so
   `SCANcontroller.controller` is null in the editor.
 * `SCANsat.OnStart (StartState.Editor)` hides the scan info fields and leaves only
   `editorExtend`/`editorRetract` (`guiActiveEditor = true`), which play the animation and do not
   touch `scanning`.
 * `startScan` and `stopScan` are `guiActive = true` with no `guiActiveEditor`: the scanner has
   no editor on/off control. `scanning` is `[KSPField (isPersistant = true)]`, so a write in the
   editor would go into the craft. `registerScanner` skips the controller when it is null, so the
   scanner would launch with `scanning` set and no registered sensor.
 * `sensorType`, `fov`, `min_alt`, `max_alt`, `best_alt` and `requireLight` are plain
   `[KSPField]` config.

### Service (scanner procedures)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Scanner (part) | All | editor | `API.GetModule` type check on `part.Modules` |
| Scanners (vessel) | Flight | flight | takes a `SpaceCenter.Vessel` and reads `vessel.Parts`; the editor craft is an `EditorVessel` |

### Scanner

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| ScanTypes | All | editor | `SCANsat.sensorType`, config |
| FieldOfView | All | editor | `SCANsat.fov`, config |
| MinAltitude | All | editor | `SCANsat.min_alt`, config |
| MaxAltitude | All | editor | `SCANsat.max_alt`, config |
| BestAltitude | All | editor | `SCANsat.best_alt`, config |
| RequiresLight | All | editor | `SCANsat.requireLight`, config |
| Active (get) | Flight | flight | `scanningNow` is running state; ruling 6, no editor control |
| Active (set) | Flight | flight | `startScan`/`stopScan` have no `guiActiveEditor`; in the editor `registerScanner` skips the null `SCANcontroller` and persists `scanning` |
| State | Flight | flight | `getSensorStatus (controller, part.vessel, ...)`: no controller and no vessel in the editor |
| Module members | All | editor | see SpaceCenter.Module |

## Mod services in the editor: InfernalRobotics and RasterPropMonitor

Classified against "The rule" and the rulings of `design/services/part-classes-in-the-editor.md`,
from the kRPC source on `part-class-scenes` and the decompiled mod code (IR Next 3.1, RPM). Nothing
was checked in game.

Columns: the effective scene today (`F` = Flight from the service or class, `All` = no scene set),
the verdict, and the mod or kRPC member that decides it.

### InfernalRobotics

Facts:

 * **Scenes.** The service is `GameScene.Flight`. Only `Available` takes `All`. `Servo` and
   `ServoGroup` set no scene, so both inherit Flight from the service.
 * **Controller in the VAB.** IR runs a controller in the editor: `ControllerEditor` is
   `[KSPAddon(EditorAny)]`. `Controller.Awake` sets `ControllerInstance` in both scenes.
   `RebuildServoGroupsEditor` builds the groups from `EditorLogic.fetch.ship.Parts`, and
   `APIReady` is true once one servo exists. Editor groups are built with `new ServoGroup(Settings)`,
   so their `Vessel` is null.
 * **kRPC's group lookup.** `API.ControllerGroups` keeps only the groups whose `Vessel.id` matches
   a `global::Vessel`, so it drops every editor group. The synthesized fallback (`ServoHelper.ToServos(Vessel)`)
   needs a vessel too. `ServoGroup` is keyed on a `SpaceCenter.Vessel`, which the editor cannot
   supply.
 * **No route to a servo in the editor.** All three service procedures take a `SpaceCenter.Vessel`,
   and the editor has only `SpaceCenter.Editor.Vessel`, an `EditorVessel`. `API.ServoOnPart(global::Part)`
   already exists and works on any part, and the `Servo (Part)` constructor exists. The smallest
   entry point is a nullable `InfernalRobotics.Servo (SpaceCenter.Part part)` procedure with no
   scene, built on `ServoOnPart`. It matches `DockingCamera.Camera (Part)` and `RasterPropMonitor.Computer (Part)`.
   A client then walks `editor.vessel.parts.all`. Editor groups would need a new group identity
   that holds no vessel, so they are left for later.
 * **Servo state in the editor.** `ModuleIRServo_v3.OnStart(StartState.Editor)` runs `EditorInitialize`
   and `InitializeValues`. The PAW fields are `guiActiveEditor`: lock, invert, force, acceleration,
   max speed, spring, damping, limits, rotor acceleration, target position and max power. Each
   `onChanged_*` handler guards `Joint` with `(bool)Joint`, or branches on the scene
   (`onChanged_isLocked` acts only in flight). So the setters kRPC calls do not throw in the editor.
 * **Movement.** The editor moves servos by a separate path. `IServo.EditorSetTo`,
   `EditorMoveCenter` and `EditorMove` rotate the meshes at once and write `position` and
   `commandedPosition`. The flight path (`MoveTo`, `MoveLeft`, `MoveRight`, `MoveCenter`) only calls
   `ip.SetCommand` on the `Interpolator`. The editor branch of `FixedUpdate` never calls
   `ip.Update`, so the servo does not move and `ip.IsMoving` stays true. IR's own GUI picks the
   method by scene (`WindowManager`: `s.MoveTo` in flight, `s.EditorSetTo` in the editor).
 * **Saved pose.** `commandedPosition` is persistent and is the launch pose. `EditorInitialize`
   resets `position` to 0 and leaves `commandedPosition` alone, so `Position` reads 0 after a craft
   loads until the servo moves. `CommandedPosition` is the editor value.
 * **Symmetry.** `EditorSetTo`, the limit setters and `AddPresetPosition` also set the symmetry
   counterparts. These are IR's own behavior in both scenes, so ruling 4 (kRPC sets one part) is
   not broken by kRPC.
 * **Removing the service-level Flight.** `Servo` would open in full. Each flight member below then
   needs `GameScene.Flight`. `ServoGroup` takes a class-level `GameScene.Flight`, and the three
   procedures take Flight one by one. Without the new `Servo (Part)` procedure no editor client can
   reach a `Servo`, so the change has no effect on its own.

### InfernalRobotics (service)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Available | All | editor | `ModAPI.IsAvailable`, unchanged |
| ServoGroups | F | flight | Takes `SpaceCenter.Vessel`; `API.ControllerGroups` drops editor groups (null `Vessel`) |
| ServoGroupWithName | F | flight | As ServoGroups |
| ServoWithName | F | flight | Takes `SpaceCenter.Vessel`; `ServoHelper.ToServos(Vessel)` |
| *Servo (Part)*, proposed | none | editor | `API.ServoOnPart(part.InternalPart)` reads `part.Modules`, with no vessel |

### Servo (45 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Name (get/set) | F | editor | `servoName` is persistent; IR's editor window renames servos (`s.Name = n`) |
| UID | F | editor | `part.craftID`, set in the editor |
| Part | F | editor | kRPC `Part` |
| Mode | F | editor | `mode` is persistent; the editor offers the `modeIndex` option |
| Highlight (set) | F | unsure | `part.SetHighlight` works, but the editor's hover highlighter may reset it. Check in the VAB: set it true, move the mouse off the part, and see whether the part stays lit |
| Position | F | flight | Live `position`. `EditorInitialize` sets it to 0, so it reads 0 after a load while the part is posed |
| MinConfigPosition, MaxConfigPosition | F | editor | `minPosition` and `maxPosition`, config |
| MinPosition (get/set) | F | editor | `minPositionLimit`; the `minmaxPositionLimit` PAW range is `guiActiveEditor`; setter guards `Joint` |
| MaxPosition (get/set) | F | editor | As MinPosition |
| ConfigSpeed | F | editor | `DefaultSpeed`, config clamped to `speedLimit` |
| Speed (get/set) | F | editor | `speedLimit`, "Max Speed" axis field `guiActiveEditor`; `onChanged_speedLimit` touches only `ip` and power |
| CurrentSpeed | F | flight | `ip.Speed`, interpolator running state |
| Acceleration (get/set) | F | editor | `accelerationLimit`, "Acceleration" field `guiActiveEditor` |
| IsMoving | F | flight | `ip.IsMoving`, running state. It sticks at true in the editor after a flight-path move |
| IsFreeMoving | F | editor | `isFreeMoving`, config |
| IsLocked (get/set) | F | editor | `isLocked`, "Lock" toggle `guiActiveEditor`; `onChanged_isLocked` only calls `UpdateUI` outside flight |
| IsAxisInverted (get/set) | F | editor | `isInverted`, "Invert Direction" `guiActiveEditor`; `onChanged_isInverted` goes to `EditorSetTo` in the editor |
| TargetPosition | F | flight | `ip.TargetPosition`. Editor moves do not write `ip`, so the value is stale |
| TargetSpeed | F | flight | `ip.TargetSpeed`, running state |
| CommandedPosition | F | editor | Persistent `commandedPosition`, the launch pose; `EditorSetToPositionExecute` writes it |
| DefaultPosition | F | editor | Persistent `defaultPosition` |
| ForceLimit (get/set) | F | editor | `forceLimit`, "Force" field `guiActiveEditor`; `onChanged_forceLimit` guards `Joint` |
| MaxForce, MaxAcceleration, MaxSpeed | F | editor | Config times `motorSizeFactor` |
| ElectricChargeRequired | F | editor | `maxPowerDrawRate`, "Max Power Consumption" `guiActiveEditor`; `InitializeValues` runs `UpdateMaxPowerDrawRate` in the editor |
| SpringPower (get/set) | F | editor | `jointSpring`, "Spring Force" `guiActive=false, guiActiveEditor=true`, `UI_Scene.Editor` |
| DampingPower (get/set) | F | editor | `jointDamping`, "Damping Force", editor only, as SpringPower |
| RotorAcceleration (get/set) | F | editor | `rotorAcceleration` `guiActiveEditor`; handler guards `Joint` |
| IsLimited (get/set) | F | editor | `hasPositionLimit`, "Limits" toggle `guiActiveEditor` |
| IsRotational, IsServo, CanHaveLimits, HasSpring | F | editor | Config and mode |
| IsRunning | F | flight | `isRunning` is not persistent; the "Motor" field is `guiActiveEditor=false`, `UI_Scene.Flight` |
| PresetPositions | F | editor | `PresetPositions`, saved through `presetsS` in `OnSave` |
| MoveRight, MoveLeft | F | flight | `Move` calls `ip.SetCommand`, which does nothing in the editor. The editor equivalent `EditorMove` steps one frame per call, for a held button |
| MoveCenter | F | editor (fix A) | Today it calls `ip.SetCommand`, with no effect. The editor path is `EditorMoveCenter`, which is `EditorSetTo(DefaultPosition)` |
| MoveTo | F | editor (fix A) | Today it calls `ip.SetCommand`, with no effect. The editor path is `EditorSetTo(position)`, which ignores the speed. Posing a servo before launch is the main editor use |
| Stop | F | flight | `ip.Stop`. The editor has no motion to stop |
| AddPreset, RemovePresetAt, SortPresets | F | editor | `ServoPresets` edits `PresetPositions`, saved with the craft; the presets panel is shared by the editor window |

Fix A: `IRServo.MoveTo` and `MoveCenter` call `EditorSetTo` and `EditorMoveCenter` when
`HighLogic.LoadedSceneIsEditor`. Both methods are on `IServo`, so they bind through the same
`ModBinder`.

### ServoGroup (20 members)

kRPC cannot make a `ServoGroup` in the editor (see facts), so the class stays Flight. The column
"if editor groups existed" gives the verdict for a later `ServoGroups (EditorVessel)`.

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Name (get/set) | F | flight (editor if reachable) | `settings.name`; `ModuleIRController.OnSave` saves it in the editor |
| ForwardKey, ReverseKey (get/set) | F | flight (editor if reachable) | `settings.forwardKey`; IR's editor window sets the keys; saved by `ModuleIRController.OnSave` |
| Speed (get/set) | F | flight (editor if reachable) | `GroupSpeedFactor`, saved |
| Expanded (get/set) | F | flight (editor if reachable) | IR window state, in both scenes |
| Vessel | F | flight | Editor groups have a null `Vessel` |
| MovingDirection | F | flight | `iMovingDirection`, written only by the flight moves |
| AdvancedMode (get/set) | F | flight (editor if reachable) | Window flag |
| ElectricChargeRequired | F | flight (editor if reachable) | Sum of servo `ElectricChargeRequired` |
| BuildAid (get/set) | F | flight (editor if reachable) | IR's build aid exists only in the editor: the toggle is `SetActive(LoadedSceneIsEditor)` and `IRBuildAidManager` is `EditorAny`. In flight the property has no effect |
| IKActive (get/set) | F | flight | IK is an external module, used by `_RebuildServoGroupsFlight` |
| Servos, ServoWithName, Parts | F | flight (editor if reachable) | `servos` list, filled by `RebuildServoGroupsEditor` |
| MoveRight, MoveLeft, MoveCenter | F | flight | Flight moves; the editor has `EditorMoveLeft/Center/Right` |
| MoveNextPreset, MovePrevPreset | F | flight | Flight path; the editor has `EditorMoveNextPreset`. That method calls `EditorMovePrev`, an IR bug |
| Stop | F | flight | No editor motion |

### RasterPropMonitor

Facts:

 * **Scenes.** The service is `GameScene.All`, and every procedure except `Available` is
   `GameScene.Flight`. `Computer`, `ExternalCamera`, `Monitor` and `Display` are all class-level
   Flight.
 * **No IVA in the editor.** `Part.CreateInternalModel` is called only from `Part.SpawnIVA`, which
   only `Vessel.SpawnCrew` calls. So `part.internalModel` is null in the editor, and no `InternalProp`
   or `InternalModule` exists. `Monitor` and `Display` have nothing to wrap there.
   `RasterPropMonitor.Start` also returns at once in the editor.
 * **Computer in the editor.** `RasterPropMonitorComputer.Start` returns at once in the editor, so
   the module has no `vid`, variable modules or variable cache. Only `OnLoad` runs, filling the
   part's own `m_persistentVariables`. A global lookup goes through `RPMVesselComputer.Instance(vessel)`.
   With a null vessel that throws: `instances` is null outside flight, or `v.id` raises a
   `NullReferenceException`. kRPC's `API.PersistentVariable` falls back to the global lookup, so it
   throws whenever the part has no local variable of the name. Persistent variables have no editor
   control, so ruling 6 keeps them Flight anyway.
 * **External camera in the editor.** `JSIExternalCameraSelector.OnStart(StartState.Editor)` runs.
   It numbers the camera, and offers `IdPlus` and `IdMinus` (`guiActiveEditor`) and the FoV cone.
   `current` is persistent. kRPC reaches a camera only through `Cameras (Vessel)`, so it has no
   editor route.

### RasterPropMonitor (service)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Available | All | editor | `ModAPI.IsAvailable` |
| Computer (Part) | F | flight | Returns a `Computer`, whose members all need a vessel (below) |
| Computers, Monitors, Display, Cameras | F | flight | Take `SpaceCenter.Vessel`; `Monitors` checks `FlightGlobals.ActiveVessel` |
| GlobalPersistentVariable, SetGlobalPersistentVariable, RemoveGlobalPersistentVariable, GlobalPersistentVariableChanged | F | flight | `RPMVesselComputer.Instance(vessel)`, a `VesselModule` |

### Computer (9 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F | flight | Only reachable through `Computer (Part)`; the class has no editor member |
| PersistentVariable | F | flight | Throws in the editor when no local variable has the name: `HasPersistentVariable(global: true)` reaches `RPMVesselComputer.Instance(null)`. Ruling 6: no editor control |
| SetPersistentVariable | F | flight | `RasterPropMonitorComputer.SetPersistentVariable` calls `RPMVesselComputer.Instance(vessel)` after the set, so it throws |
| RemovePersistentVariable | F | flight | kRPC `vesselComputer(computer.vessel)` with a null vessel |
| PersistentVariableChanged | F | flight | Through PersistentVariable |
| VariableType, NumberVariable, StringVariable, FormatVariables | F | flight | `instantiateVariable` needs the variable cache, which `Start` builds in flight only; `updateVariable` needs `vesselComputer(computer.vessel)`. Vessel data |

### ExternalCamera (7 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Part | F | editor (no route) | kRPC `Part` |
| Name | F | editor (no route) | `cameraIDPrefix` + persistent `current`; the editor offers `IdPlus` and `IdMinus` |
| MinFoV, MaxFoV | F | editor (no route) | `cameraFoVMin` and `cameraFoVMax`, config |
| FoV (get/set) | F | flight | kRPC's `fieldsOfView` keys on `part.flightID`, which is 0 for every editor part. It is unsaved and only feeds `Image` |
| Image | F | flight | Checks `FlightGlobals.ActiveVessel`; `FlyingCamera` renders the flight scene |

"No route": the class can open these members only with a new `Camera (Part)` procedure. Name,
MinFoV and MaxFoV are of little use in the editor, and kRPC has no setter for the ID. The class can
stay Flight.

### Monitor (23 members) and Display (9 members)

| Member | Current | Verdict | Evidence |
|---|---|---|---|
| Monitor: every member (Part, PropName, Pages, ActivePage get/set, Buttons, PressButton, PageButtons, PressPageButton, CaptureButton, ReleaseCapture, CapturedButtonPressed, Display, ScreenWidth, ScreenHeight, ScreenPixelWidth, ScreenPixelHeight, LetterWidth, LetterHeight, DefaultColor, Text, RawText, Variables, Image) | F | flight | `part.internalModel` is null in the editor (`SpawnIVA` is flight only), so `InternalMonitor` throws `ObjectNotLoadedException`. `RasterPropMonitor.Start` returns in the editor |
| Display: every member (Name, Text get/set, Image get/set, Clear, Shown, ButtonPressed, ButtonReleased) | F | flight | `DisplayState` keys on a vessel id or `flightID` plus a `propID`; it is reached through `Display (Vessel, name)` or `Monitor.Display`, both flight |

