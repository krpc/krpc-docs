# In-game tests: reloading a save from flight hangs the game

`service/SpaceCenter/test/test_game_scene.py` hangs in the set-up of `TestGameSceneNotClearToSave`. The class before it, `TestGameSceneFromLoadedSave`, leaves the game in flight. `new_save(always_load=True)` then loads the save from the flight scene, a FLIGHT to FLIGHT scene change.

KSP fails that load:

* `FlightDriver.Start` throws a `NullReferenceException` in `FlightCamera.SetTarget`, by way of `FlightGlobals.SetActiveVessel`.
* `FlightCamera.UpdateCameraTransform` then throws on every frame.
* The game stays on the loading screen.

The test settings pause the server with the game, so no call is answered and the test waits forever. A run of the file has to be killed, and every test after it in the same run fails.

Reproduced on `main` after #1372 on 2026-11-17, so it is not from the update loop work. It is not limited to this file: `TestEmptyGame` in `test_game_state.py` hung the same way, in its set-up after an earlier class left the game in flight. All three flight-to-flight loads on 2026-11-17 failed, and `new_save` reloads from flight in many test files, so this blocks a large part of the in-game suite. The loaded save reported three vessels where a new save has one. All the earlier tests in the file pass. Run alone, the class may pass, as the game then starts outside flight.

## Cause

`TestingTools.LoadSave` started the load from its RPC, which runs in `FixedUpdate`. This is the race #1117 fixed for `KRPC.GameScene` (PR #1131), left in the test add-on:

1. `FlightDriver.StartAndFocusVessel` loads the scene, and `onGameSceneLoadRequested` runs `FlightGlobals.OnSceneChange`, which clears `FlightGlobals.ready`.
2. `FlightGlobals.FixedUpdate` runs later in the same physics step. The old vessel is still active, so it sets `ready` again.
3. In the new scene, `FlightCamera.Startup` sees `ready` and reads the destroyed vessel's transform. `FlightDriver.Start` then throws in `FlightCamera.SetTarget`, and the load never finishes.

Whether `FlightGlobals.FixedUpdate` runs after the RPC decides each load, so loads fail now and then. No commit on `main` caused it: `LoadSave` has loaded from `FixedUpdate` since 2014, and on 2026-11-17 two flight reloads in one run worked before the third failed. So the issue was not bisected. The three vessels are those of the blank `krpctest` save, two asteroids and the pod, and are not a cause.

## Fix

Two commits, local and not yet pushed:

* `new_save` gives the load `load_timeout` seconds, 120 by default. A load that does not finish raises `TimeoutError` and stops a game the run launched, so the next class launches a new one.
* A TestingTools addon runs the queued load from `Update`, where the game's own quickload runs. `LoadSave` then waits for a new active vessel.

Verified in game on 2026-11-17:

* Baseline, the timeout alone: `test_game_scene.py` failed on its first flight reload, with the `FlightCamera.SetTarget` exception. The class errored after 120 s, and the run went on.
* With both commits: `test_game_scene.py` and `test_game_state.py` passed, 15 tests and 4 flight reloads. `test_spacecenter.py`, `test_camera.py`, `test_stage.py`, `test_orbit.py` and `test_vessel.py` passed, 194 tests and 49 flight reloads. Neither run logged the exception.

Status: done by PR #1374, which moved the fix into SpaceCenter's loads, launches and vessel switches as well.
