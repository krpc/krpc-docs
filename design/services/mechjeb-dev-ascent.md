# MechJeb Dev Service: Ascent API

**Status:** done, released in `v1.0.0` of
[krpc/krpc-mechjeb-dev](https://github.com/krpc/krpc-mechjeb-dev) on 2026-11-21. The open questions are
settled under *Decisions*.

Part of [mechjeb-dev.md](mechjeb-dev.md). The ascent holds all 50 bindings the dev build
(dev-2.16.0.0-2120) still breaks after the renames and removals. MechJeb 2.16 replaces PVG with
PSG, and the API changes with it, so the port is a redesign.

## What Changed in MechJeb

| 2.15 | Dev |
| --- | --- |
| `MechJebModuleAscentBaseAutopilot`, the base of both autopilots | Gone. `IAscentAutopilot` has `Enabled`, `Users` and `Status`, with `Status.Text` |
| PVG autopilot and `MechJebModuleGuidanceController` | `MechJebModulePSGAutopilot`, with `MechJebModulePSGSimulation` holding the target orbit, aero model and optimizer |
| Classic path, corrective steering, AoA limit and skip circularization in `MechJebModuleAscentSettings` | In `MechJebModuleAscentClassicAutopilot`, under the same names |
| PVG target orbit in `MechJebModuleAscentSettings`: `DesiredApoapsis`, `DesiredAttachAlt`, `DesiredFPA`, `DesiredLan` | In `MechJebModulePSGSimulation`: `PeriapsisAltitude`, `ApoapsisAltitude`, `BurnoutAltitude`, `FPA`, `LAN`, `ArgP` |
| PVG stage options: optimize, coast, spin-up, unguided and last stage | PSG's logical stage plan, edited in the PSG stages table |
| Timed launch in the ascent autopilot and menu | `MechJebModuleLaunchCountdown`: `StartToPlaneOfTarget`, `StartToTargetLan`, `StartToLan`, `Abort`, `TMinus` |
| Launch to rendezvous, `LaunchPhaseAngle` | Gone |
| The ascent used the general thrust limits and autostaging | The ascent has its own `ThrustLimitSet` and `StagingRuleSet`, copied from the general ones once |

The kOS addon in MechJeb's dev tree (`MechJebKos/Ascent*Binding.cs`) is the closest thing to an
API for these. The proposal exposes what it exposes, plus the 2.15 service members that survive.

## Proposal

The service lays out its classes like MechJeb's windows ([mechjeb.md](mechjeb.md), #1382). In
dev, the ascent window holds the target orbit of both types, the ascent settings window the
options, and the PSG stages table the coast and ullage settings.

| Class | Members |
| --- | --- |
| `AscentGuidance` | `AscentType` (`Classic`, `PSG`), `Enabled`, `Status`. Classic orbit: `DesiredOrbitAltitude`, `DesiredInclination`. PSG orbit: `PeriapsisAltitude`, `ApoapsisAltitude`, `BurnoutAltitudeFlag`, `BurnoutAltitude`, `FlightPathAngle`, `ArgumentOfPeriapsisFlag`, `ArgumentOfPeriapsis`. Timed launch: `LaunchToTargetPlane`, `LaunchToTargetLan`, `LaunchToLan`, `AbortTimedLaunch`, `LaunchMode`, `TimeToLaunch`, `WarpCountDown`, `LaunchLANDifference`, `OverrideWarpToPlane`, `DesiredLan`. `ClassicPath`, `PSGSettings`, `Settings` |
| `AscentSettings` | The shared options: `ForceRoll`, `VerticalRoll`, `TurnRoll`, `RollAltitude`, `Autostage`, `Autowarp`, `AutoDeploySolarPanels`, `AutoDeployAntennas`. The ascent's own `Staging` and `Thrust` |
| `ClassicPath` | Its 2.15 members, plus the classic-only options moved from `AscentSettings`: `CorrectiveSteering`, `CorrectiveSteeringGain`, `LimitAngleOfAttack`, `MaxAngleOfAttack`, `AngleOfAttackLimitFadeoutPressure`, `SkipCircularization` |
| `PSGSettings`, replacing `PVGSettings` | `PitchStartHeight`, `PitchRate`, `DragCoefficient`, `ReferenceArea`, `AutoAero`, `LimitQAlpha`, `MinDeltaV`, `MaxCoast`, `MinCoast`, `UllageLeadTime`, `SpinupLeadTime`, `SpinupAngularVelocity`. Read-only guidance state: `HasSolution`, `GuidanceStatus`, `TimeToGo`, `VelocityToGo`, `Pitch`, `Heading` |

Removed, each a **Breaking:** changelog entry:

* `AscentType.PVG`, `PVGSettings` and its stage options. PSG plans the stages itself. Editing
  the plan is left for later, as kOS does not offer it either.
* `LaunchToRendezvous`, `LaunchPhaseAngle` and `AscentLaunchMode.Rendezvous`.
* `DesiredApoapsis`, `AttachAltFlag`, `DesiredAttachAlt` and `DesiredFPA`, for the PSG names.
* `LaunchToMatchLan`, renamed `LaunchToTargetLan` after `StartToTargetLan`.

## Tests

The 2.15 ascent tests cover the settings, the timed launches and one Classic flight. Each moves to
its new class. PSG gets a settings test, and a launch to orbit with the Basic craft, checking
that guidance converges and the orbit is reached within a tolerance.

## Decisions

| Question | Ruling |
| --- | --- |
| `Staging` and `Thrust` | New `AscentStaging` and `AscentThrustLimits` classes, holding the members of the ascent's own sets |
| PSG orbit placement | On `AscentGuidance`, as MechJeb's window has it. The service follows MechJeb, not kOS |
| `OperationTransfer.Rendezvous` | Renamed `MatchOrbit`, with MechJeb's meaning |

## Implementation

Built in `krpc-mechjeb-dev` as proposed, with these differences:

* `RelativeLan` is left out. MechJeb declares `RelativeLAN` and kOS sets it, but nothing reads it.
* `LaunchMode` tells whether a countdown runs, so there is no `TimedLaunch`. `AscentLaunchMode`
  drops `Unknown` too, as every timed launch goes through MechJeb's launch countdown.
* `AscentSettings.Autowarp` binds the ascent's own setting, and `AutodeploySolarPanels` takes
  MechJeb's spelling, `AutoDeploySolarPanels`.
* The PSG flight test of the stock Kerbal X reaches the 80 km circular orbit. It missed once,
  with a periapsis of about 39 km, though guidance converged and finished.
