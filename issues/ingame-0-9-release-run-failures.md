# In-game test failures in the 0.9 release run

The full in-game run before the 0.9 release, on 2026-12-16 on 12 games, had 4 failures against 3174 passes. All four passed when rerun on their own. Left as they are for 0.9.

**MechJeb `capture` default.** `TestManeuverPlanner::test_settings` failed its `OperationTransfer.capture` subtest, and `TestManeuverPlannerTransferToVessel::test_transfer_with_capture` failed its `assertTrue(operation.capture)`. Both ran on the game that had earlier run the MechJeb tutorial examples. `LaunchToMinmus` sets `transfer.capture = False`, and MechJeb keeps the setting for the rest of the game. The two tests assume MechJeb's default of `True`, so they fail after the tutorial in the same game.

Fix the tests. `test_transfer_with_capture` sets `capture` to `True`. `test_settings` sets the negation of the value it reads, for a setting a test or example can change.

**Autopilot launch oscillation.** Two launch tests went just over their oscillation limit, with the message "actuators limit-cycled while holding the ascent attitude (bending mode)":

| Test | Amplitude | Limit |
| --- | --- | --- |
| `TestAutoPilotLaunchLearstarA1::test_sharp_turn` | 0.217 | 0.2 |
| `TestAutoPilotLaunchGDLV3::test_jittery_turn` | 0.443 | 0.4 |

Neither has failed before. The likely cause is load from 12 games at once. Watch for a repeat in later full runs. If one fails again, compare the amplitude with a run on one game, before loosening the limit. See [autopilot-test-gaps.md](autopilot-test-gaps.md) for the test plan.

**Tests.** The MechJeb tests pass when run after the tutorial examples in the same game.

Labels: `bug`, `tools`, `ksp`, plus `mods` for the MechJeb tests. Milestone: none, as repo tooling.
