# SpaceCenter part members: defects found by the editor audit

**Status:** done, merged as [PR #1436](https://github.com/krpc/krpc/pull/1436) (2026-11-30).
`Fairing.Jettison` on the same unstaged fairing did nothing, and now throws:
[PR #1449](https://github.com/krpc/krpc/pull/1449) (2026-12-02).

The audit behind [part classes in the editor](../design/services/part-classes-in-the-editor.md)
found these defects in part members. Each predates that work, and none blocks it. The evidence is
in [analysis/part-classes-editor-audit.md](../analysis/part-classes-editor-audit.md). Nothing here
was checked in game.

| Member | Defect | Scenes | Proposed fix |
| --- | --- | --- | --- |
| `Thruster.InitialThrustPosition`, `InitialThrustDirection` | Throw on a thruster with no gimbal. `StashGimbalRotation` reads the gimbal before checking for one | Both | With no gimbal, the initial thrust is the thrust transform as it is |
| `Experiment.Title` | Throws a `NullReferenceException` when the game skips setting the experiment, which it does when `DeployEventDisabled` is set | Both | Look the experiment up by `experimentID` through `ResearchAndDevelopment.GetExperiment` |
| Velocity against a part's reference frame | Throws in the editor. The `Part` and `Thrust` frames take velocity and angular velocity from `part.vessel`, which is null there. `Part.ReferenceFrame` is open in the editor | Editor | Zero velocity and angular velocity when the part has no vessel, as the editor ship is at rest |
| `ControlSurface.AuthorityLimiter` setter | Writes `authorityLimiter` and leaves the part window's slider field, `authorityLimiterUI`, at its old value | Both | Set the value through the field the slider maps, so both stay in step |
| `DockingPort.RotationLocked` setter | Writes `nodeIsLocked` directly, so the module's `ModifyLocked` handler does not run | Both | Set it through `BaseField.SetValue`, which fires `OnValueModified` |
| `Fairing.Jettisoned` with ProceduralFairings | Reads true for a fairing whose "Fairing Decoupler" option is off, as that option hides the jettison event the member checks | Flight | Read ProceduralFairings' own jettison state in place of the event's visibility |
| `PartField` set on B9PartSwitch's subtype index | In flight, writes the index without switching the subtype. B9's change handler is registered for the editor only | Flight | Throw in flight, as B9 switches a subtype there only through its own window |

Each fix comes with an in-game test of the member in the scene where it fails.
