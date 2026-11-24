# Service Tests on the Scheduling Features

**Status:** proposal, 2026-11-24, not started. How the in-game tests in `service/*/test/` wait for
the game, and how the [scheduling](README.md) features replace those waits. Each step lands after
the scheduling PR it needs, as listed under [Work](#work).

## Problem

The tests wait in wall-clock time for effects that take game ticks, frames or game time. A test
then passes only at the pace it was written at. A slower game fails it, and so do a slower client
and the 12 parallel games of `-n 12`. A faster game does too, where a sleep must land mid-way
through an animation. The macOS CI work showed late timer wake-ups of 4 to 66 ms. That case was in
the conformance tests, but the service tests rest on the same timers.

Counts over `service/*/test/`, about 30k lines:

| Pattern | Count | What it waits for | Pace dependent |
| --- | --- | --- | --- |
| `wait()`, a 0.1 s sleep, after a setter | ~280 | The next tick, or the next `Update` | Yes. Assumes a tick or frame within 100 ms |
| `wait(N)`, 0.5 to 10 s | ~300 | Physics to settle, an animation, a mod's refresh, a scene change, a window of game time | Yes |
| `wait_for_frame()`, a 0.1 s sleep | 47, almost all Drawing | The render code to run on the new state | Yes. Assumes 10 fps or more |
| `while cond: wait()` with no limit | ~70 | A state change: deploy, transfer, servo move | Hangs the suite when it never happens. One spins RPCs with no sleep (`test_parts_docking_port.py:91`) |
| Loops with a deadline that pass silently | ~5 | Rover at rest, CommNet path | The test goes on from an unsettled state (`test_control.py:428`, `test_comms.py:24`) |
| `wait_until` / `wait_while`, 30 s wall-clock limit | ~175 | A state change, convergence, a mod's next update | Only at the limit |
| `AutoPilot.Wait (timeout)` | ~30 through helpers | Convergence, over game time | The timeout is `DateTime.UtcNow`. Three calls have none |
| Hand-written convergence loops | ~6 in `test_autopilot.py` | Error below a bound for 1 s | The dwell is wall time |
| `wait_game_time`, or a loop on `ut` | ~15 | Game time | No, though the limit is wall time |
| Sampling in fixed sleeps, `20 × wait(0.05)` | ~6 | A mean or a peak over a window | The window's length and the samples per tick vary |
| UT compared with wall time | 2 (`test_spacecenter.py:180`, `test_vessel.py:57`) | The game running at real time | Yes |
| Negative evidence over a fixed sleep | ~15 | "Nothing happens": no second load, no recompute, no event | Passes vacuously on a slow game |
| Reads over several RPCs, tolerance widened | ~15, `delta=200` m in `test_referenceframe.py` | Values from one tick | Tolerance absorbs a tick or more of motion |
| `hold_tick` / `release_tick` | 12 | Several reads from one tick | No, but padded by sleeps in `test_autopilot_update_mode.py` |
| Retries on a transient error | 3 | The game reverting a state | Within a wall-clock window |

The sleeps cluster in `test_parts_rcs.py` (38), `test_autopilot.py` (37), `test_parts_engine.py`,
`test_control.py`, `test_parts_control_surface.py`, `test_camera.py` and
`test_object_lifetime.py`. Outside SpaceCenter they are in InfernalRobotics, RasterPropMonitor,
Drawing and Debug. MechJeb and Trajectories mostly poll on state already.

Several sleeps follow a procedure that already waits for the game to settle. The act-then-wait
procedures in [yielding-calls.md](../../../analysis/yielding-calls.md) include `Quickload`,
`Load`, the `ActiveVessel` setter, `Undock`, `ActivateNextStage` and the `Debug` teleports. A sleep
after one is either redundant, or shows that the procedure's settle is incomplete. An example is
`SETTLE = 4` after `set_orbit`, for the unpack countdown of `PrepTeleport`
(`test_vessel_physics_range.py:24`).

## What Each Wait Means

Each wall-clock wait stands for one of six events, each with a scheduling construct:

| Wanted | Construct | Phase |
| --- | --- | --- |
| A write's effect in the game | `WaitForPhase (AfterPhysics)` after the write. A plain call writes at `BeforeInput`, so this returns after the physics step of the write's tick, or of a later one | `AfterPhysics` |
| Unity's `Update` to run after a write, for modules that latch there, such as `ModuleRCS`, and the mods' per-frame code | `WaitForPhase (AfterRender)`. `Update` and `LateUpdate` run before it, in the same frame. Then a tick, for a module that acts in the next `FixedUpdate` | `AfterRender`, then `AfterPhysics` |
| A frame rendered with the new state | `WaitForPhase (AfterRender)` | `AfterRender` |
| A process over several ticks | A limit in ticks, polled each tick or watched by an event | `AfterPhysics` |
| Game time | An event on `UT`, with a limit in ticks | `AfterPhysics` |
| Several values from one tick | A hold, or one `RunFunction` | Any |

Tick numbers make every limit and window exact. A window of 50 ticks is 1 s of game time at 1x
warp, whatever the wall-clock time it takes.

## Test Helpers

New members of `krpctools.game.testcase.TestCase`, game-agnostic as the `KRPC` service is. They
replace `wait`, `wait_for_frame`, `wait_until` and `wait_while`, which are then removed.

| Helper | Does | Built on |
| --- | --- | --- |
| `wait_ticks(n=1)` | Returns at `AfterPhysics` of the `n`th tick after the call, with its number | `WaitForPhase` |
| `wait_frames(n=1)` | Returns at `AfterRender` of the `n`th frame after the call | `WaitForPhase` |
| `wait_until(pred, ticks=..., message=...)` | Calls `pred` once a tick until it is truthy, and returns its value. Fails after `ticks` ticks. In a scene with no simulation it counts frames | `wait_ticks`, `wait_frames` |
| `wait_for(condition, ticks=..., message=...)` | The same, evaluated on the server at `AfterPhysics` of every tick, so a state that lasts one tick is seen. `condition` compiles as a server side function | `add_event (phases=)` |
| `wait_game_time(seconds)` | Returns once `UT` has advanced by `seconds`. Limit in ticks, from `seconds` at 1x, doubled | `wait_for` |
| `assert_never(condition, ticks=n)` | Fails if `condition` holds at any tick of the next `n` | `add_event (phases=)` |
| `sample(read, ticks=n)` | One `Sample (value, tick, phase)` per tick, for `n` ticks | `add_stream (phases=AfterPhysics, changes_only=False)` |
| `same_tick()` | A context manager. The calls in its block run in one held tick | `WaitForPhase (BeforeInput, hold=True)`, `ReleaseTick` |

**Two kinds of failure.** A limit in ticks fails with "condition not met in N ticks", a property of
the test. A game that makes no progress, such as a paused game, a stalled load or a monitor that is
off, fails with "the game made no tick in 60 s". The stall check waits on a `submit` future with a
wall-clock timeout, and cancels the call on expiry (D38, D40). It is the only wall-clock limit left.

**Polling or an event.** `wait_until` takes any Python predicate, and sees the state once a tick at
`BeforeInput` of a later tick. `wait_for` sees every tick. It suits the transient states, such as
a servo's `is_moving` at the start of a move, which a poll can miss.

### Examples

A setter, then its effect:

```python
# Today
sensor.active = True
self.wait()
self.assertEqual(expected, sensor.value)

# With the helpers
sensor.active = True
self.wait_ticks()
self.assertEqual(expected, sensor.value)
```

A module that latches in `Update` and acts in the next tick:

```python
rcs.input_override = True
self.wait_frames()
self.wait_ticks()
self.assertAlmostEqual(expected, rcs.available_torque, delta=...)
```

A servo move, seen at its first tick:

```python
servo.move_to(0.5, 1.0)
self.wait_for(lambda: servo.is_moving, ticks=10)
self.wait_for(lambda: not servo.is_moving, ticks=1500)
```

Game time against tick numbers, in place of wall time (`test_spacecenter.py:180`):

```python
with self.same_tick():
    tick0, ut0 = krpc.current_tick, sc.ut
self.wait_ticks(50)
with self.same_tick():
    tick1, ut1 = krpc.current_tick, sc.ut
self.assertAlmostEqual((tick1 - tick0) * TICK, ut1 - ut0, places=6)
```

Reads from one tick, in place of `delta=200` (`test_referenceframe.py`):

```python
with self.same_tick():
    position = vessel.position(body.reference_frame)
    transformed = sc.transform_position(position, body.reference_frame, frame)
    expected = vessel.position(frame)
self.assertAlmostEqual(expected, transformed, places=6)
```

An auto-pilot settled for one second of game time, in place of `capture_recovery`:

```python
run = 0
for s in self.sample(lambda: ap.error, ticks=recover_ticks):
    run = run + 1 if s.value < angle_error else 0
    if run == 50:
        break
else:
    self.fail("error not below %g for 50 ticks" % angle_error)
```

## Pattern by Pattern

| Pattern | Rewritten as | Needs |
| --- | --- | --- |
| `wait()` after a setter | `wait_ticks()`, or `wait_frames()` then `wait_ticks()` for an `Update` latch | PR 5 |
| `wait(N)` for an animation or settle | `wait_until` or `wait_for` on the state the animation ends in: `deployed`, `jettisoned`, the warp rate, the thrust | PR 5, PR 4 |
| `wait_for_frame()` in Drawing, RPM, UI, DockingCamera | `wait_frames()`. RPM's "every few frames" becomes `wait_until` on the text | PR 5 |
| Unbounded `while` loops | `wait_until`, or `wait_for` where the state may last one tick | Today, then PR 5 |
| Sleeps after act-then-wait procedures: quickload, load, undock, staging, teleports | Removed. A test that still fails without its sleep shows an incomplete settle, fixed in the operation's steps (`Step.Until`, D37), not in the test | PR 0 |
| Scene and editor waits: `_set_game_scene`, `wait_for_editor` | The scene setter as an operation that completes when the scene is usable. The helpers go | PR 0 |
| `AutoPilot.Wait (timeout)` | An operation with `Step.Until` and a limit in ticks. Every call gets a limit | PR 0 |
| Convergence loops and dwells in `test_autopilot.py`, MechJeb `wait_until(..., timeout=60)` | `sample` or `wait_for`, with the dwell and the limit in ticks | PR 4, PR 8 |
| Sampling windows of `wait(0.05)` | `sample(read, ticks=n)`, every tick once | PR 4, PR 8 |
| `wait_game_time`, loops on `ut`, KAC and SmartASS `ut + 10` | `wait_game_time` on an event | PR 4, PR 8 |
| Negative evidence: `wait(5)` for no second load, Trajectories with no recompute, `event.wait(0.5)` returning false, ScanSat and IR stops | `assert_never(condition, ticks=n)`, or a frame count for UI | PR 4, PR 8 |
| Reads over RPCs with widened tolerances | `same_tick()`, or one `conn.run`. `hold_tick` does it today | Today, then PR 5 |
| `test_tick_hold.py`, Trajectories `held_tick` | Moved to `WaitForPhase`, as PR 5 lists | PR 5 |
| `test_autopilot_update_mode.py` and its padding sleeps | Rewritten for `AutoPilot.Phase`, with `wait_ticks` | PR 6 |
| UT compared with wall time | Tick numbers and `UT`, as in the example | PR 1 |
| RPM stream rate, `rate = 10` over 2 s | Stays wall-clock, as a stream rate is in wall time. Its tick stamps let it also check one update per frame at most | PR 8 |
| Retries on a transient error, `check_sas_error` | `wait_until` on the state, limit in ticks | PR 1 |

## Before 1.0

Some fixes need nothing new, and remove hangs and silent passes now:

* The ~70 unbounded loops become `wait_until`.
* The deadline loops that pass silently fail at their deadline.
* `wait_for_delta_v` in `test_editor_stage.py` fails the test, in place of raising `RuntimeError`.
* Reads across RPCs take `hold_tick`, as Trajectories does, and their tolerances tighten.
* `wait(1)` after a warp factor becomes `wait_for_warp_rate`, which the same file has.
* Every `AutoPilot.Wait` gets a timeout.

## Finding What Is Left

The fragile tests pass at the pace they were written at. Two `krpc-game` options run them at
another pace:

| Option | Does | Catches |
| --- | --- | --- |
| `--slow-game` | Caps the frame rate at 5 fps and `Time.maximumDeltaTime` at one tick, through `TestingTools`, so the game runs at a tenth of real time | Sleeps standing in for ticks, frames or game time |
| `--slow-client` | Delays each call by 20 ms in the Python client | Read-after-write races hidden by a fast client, and waits sized to a round trip |

A test that passes at both paces and at the normal one has no pace dependence. The options run a
selection locally, after each step under [Work](#work), and are in no CI job.

## Work

| Step | Work | Needs |
| --- | --- | --- |
| 1 | `--slow-game` and `--slow-client`, and a list of the tests each fails | — |
| 2 | [Before 1.0](#before-10) | — |
| 3 | `wait_ticks`, `wait_until` with tick limits, polling `CurrentTick`. Tests stop failing at a slow pace, and still sleep between polls | Scheduling PR 1 |
| 4 | Sleeps after act-then-wait procedures removed, settles fixed in the operations, scene and editor helpers removed, `AutoPilot.Wait` limits | PR 0 |
| 5 | `wait_ticks`, `wait_frames` and `same_tick` on `WaitForPhase`. The `wait()` and `wait_for_frame()` calls replaced, file by file | PR 5 |
| 6 | `wait_for`, `assert_never`, `sample` and `wait_game_time` on streams at a phase. Convergence, sampling and negative checks rewritten | PR 4, PR 8 |
| 7 | The stall check on `submit`. `wait`, `wait_for_frame` and `wait_while` removed | PR 10 |
| 8 | `test_autopilot_update_mode.py` for `AutoPilot.Phase` | PR 6 |

Steps 3 and 5 touch most test files, and split by service.

## Open Questions

| Question | Options |
| --- | --- |
| Default limit for `wait_until` and `wait_for` | 1500 ticks (30 s at 1x), as today's 30 s. Or no default, so each wait states its own |
| The unit of `AutoPilot.Wait`'s timeout | Wall seconds as today, game seconds, or ticks. 1.0 may change it (D19) |
| The stall timeout | 60 s with no tick. A scene load counts as progress only through its operation |
| Whether `wait_until` waits once before its first poll | Not waiting keeps a condition already true free. Waiting gives every write its tick |
