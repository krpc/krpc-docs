# Engine gimbal response lag in the auto-tuner

**Status:** done for 0.8.0: the tuning in [PR #1348](https://github.com/krpc/krpc/pull/1348), and `Engine.GimbalResponseSpeed` with the
axis toggles in [PR #1367](https://github.com/krpc/krpc/pull/1367). Fixes [#1347](https://github.com/krpc/krpc/issues/1347).
**Scope:** `service/SpaceCenter/src/AutoPilot/AttitudeController.cs`, the auto-pilot user guide.
**Related:** [aero-extension.md](aero-extension.md) (the control surface actuator model this sits
beside), [inner-loop.md](inner-loop.md), [oscillation.md](oscillation.md) (the control oscillation
latch, today's only defense).

## Problem

The auto-tuner places the rate loop's poles for a plant whose torque follows the command at once:

```
Kp = 2 zeta w0 I / tau        Ki = w0^2 I / tau
```

A stock `ModuleGimbal` with `useGimbalResponseSpeed = true` moves its nozzle each physics tick by

```
actuationLocal = Lerp (old, target, gimbalResponseSpeed * fixedDeltaTime)
```

`Mathf.Lerp` clamps its factor to 1. This is a discrete first-order lag with time constant
`T = -dt / ln (1 - k)`, `k = min (1, v dt)`, about `1/v`.

| Engines | `v` | `T` at 50 Hz |
| --- | --- | --- |
| KS-25 "Vector" (SSME), J-X4 "Whiplash" | 8 | 0.115 s |
| O-10 "Puff" (omsEngine) | 12 | 0.073 s |
| Making History LV-T91, LV-TX87 | 15 | 0.056 s |
| Making History KE-1, RE-I2 | 20 | 0.039 s |
| LV-909, Poodle, Twitch | 30 | 0.022 s |
| Others (Swivel, Reliant, Mainsail, Skipper, ...) | off | 0 |

Main models actuator speed for control surfaces only (#1191). Gimbals count as instant, so a
gimbal-steered booster gets the 0.7 gains unchanged.

A discrete model of the rate loop, with one tick of command delay, the lerp and main's default gains
(`T_P = 1`, `O = 0.01`, so `w0 = 5.6 rad/s`, `zeta = 0.83`), gives the dominant closed-loop pole:

| `v` | Main, damping ratio | Main, frequency |
| --- | --- | --- |
| 8 | 0.18 | 7.9 rad/s |
| 12 | 0.33 | 9.0 rad/s |
| 20 | 0.61 | 9.3 rad/s |
| instant | 0.91 | 2.7 rad/s |

With saturation and the outer loop, the KS-25's 0.18 is the reported limit cycle. The control
oscillation latch catches it only after it has started. The stock Dynawing launch test carries a
loose tolerance for this.

## Design

### Lag per axis

Each tick, sum over active, unlocked gimbals with `useGimbalResponseSpeed`:

```
T_axis = sum_i (tau_i,axis T_i) / tau_axis
```

`tau_i` is the engine's available torque and `tau_axis` the vessel's, from every source. The other
sources respond at once, so they dilute the lag. This is the low-frequency phase of a parallel
lagged and instant path, and overstates the lag at higher frequency, which errs safe. It mirrors
the control surface share. Pitch and yaw project onto the roll-invariant axes as `actuatorLag` does.

### Pole placement with the lag

Plant `alpha / (s (1 + T s))` under a PI controller has the characteristic polynomial

```
T s^3 + s^2 + alpha Kp s + alpha Ki
```

Place the dominant pair where the user asked for it, and the third pole at `p`:

```
(s^2 + 2 zeta w0 s + w0^2)(s + p),   p = 1/T - 2 zeta w0
Kp = (bw + T (w0^2 - bw^2)) I / tau,   bw = 2 zeta w0
Ki = w0^2 (1 - T bw) I / tau
```

At `T = 0` these are main's gains exactly, so a craft without lagged gimbals is unchanged.

`p` must stay clear of the dominant pair, or the third pole dominates. Cap `w0` so `p >= w0`:

```
w0 <= 1 / ((2 zeta + 1) T)
```

The cap scales `w0` and `bw` together, which keeps `zeta`. With the default overshoot it is
`w0 <= 0.38 / T`: 3.3 rad/s for the KS-25, a time to peak of 1.7 s, which matches the reporter's
manual fix. The fast gimbals (`v >= 15`) are not capped, only retuned.

The same model gives:

| `v` | New `w0` | Damping ratio | Frequency |
| --- | --- | --- | --- |
| 8 | 3.3 | 0.74 | 2.5 rad/s |
| 12 | 5.2 | 0.69 | 4.5 rad/s |
| 20 | 5.6 | 0.84 | 4.8 rad/s |
| 30 | 5.6 | 0.91 | 2.8 rad/s |

### Order with the other bandwidth changes

In `DoAutoTuneAxis`:

1. The actuator back-off scales `w0` (unchanged).
2. The lag cap lowers `w0`.
3. The unfloored `Kp` for the velocity profile is recorded from the lag-aware formula, as the rate
   loop really is that slow.
4. The control oscillation floor lowers `w0` (unchanged).
5. `Kp` and `Ki` from the lag-aware formula.

### Reversal lag in the stopping distance

The torque reverses about `T` after the command, so the vessel coasts `T (omega - omega_t)` further.
The outer loop already adds this for surfaces through `actuatorLag`. Adding the gimbal lag to it is
the same term. Kept only if the in-game runs show it helps and costs no ascent regression. It did
not help, see Findings.

### Out of scope

* An inverse of the lag (lead compensation). It amplifies a command change by `1/k`, about 6 times
  for the KS-25, and saturates at once.
* Gimbal rate limits from mods (e.g. RealismOverhaul's gimbal modules). Only the stock lerp is
  modeled.
* Control surfaces stay on their own rate-limit model.

## Testing

* The Dynawing (2 KS-25, 4 Puff) launch test, before and after. Its tolerance is tightened if the
  control oscillation latch no longer fires.
* No regression on the launch classes and `TestAutoPilotAttitudeTVC`, which steers with an
  instant gimbal (the Swivel).
* The diagnostic log gains a `gimbal_lag` column.

## Findings

Dynawing launch tests, main against the lag-aware tuning. `amp` is the control oscillation
amplitude the test asserts on, `sat` the fraction of ticks at full command.

| Test | Main amp | New amp | Main sat | New sat | Main max error | New max error |
| --- | --- | --- | --- | --- | --- | --- |
| `test_launch` | 0.019 | 0.018 | 0 | 0 | 0.43 deg | 0.51 deg |
| `test_sharp_turn` | 0.064 | 0.066 | 0 | 0 | 0.45 deg | 0.52 deg |
| `test_jittery_turn` | 0.31 | 0.11 | 0.06 | 0 | 0.83 deg | 0.94 deg |
| `test_smooth_turn` | 0.11 | 0.11 | 0 | 0 | 0.65 deg | 0.84 deg |

* The modeled lag is 0.08 to 0.10 s on pitch and yaw: the two KS-25s give about 80% of the torque.
  The pitch and yaw `Kp` halves, from about 11 to 5.4.
* The jittery turn's limit cycle is gone. The lower bandwidth costs about 0.1 to 0.2 deg of
  tracking error, well inside the tolerances.
* The reversal lag in the stopping distance made no measurable difference on any of the four, so
  it was left out.

`AutoPilotGimbal`, a test craft built for this (three KS-25s on a tri-adapter, no reaction wheels,
RCS or fins), reproduces the report. Its modeled lag is 0.115 s on all three axes.

| Test | Main amp | New amp | Main sat | New sat | Main nose rate p90 | New nose rate p90 |
| --- | --- | --- | --- | --- | --- | --- |
| `test_launch` | 0.001 | 0.000 | 0 | 0 | 0.00 deg/s | 0.00 deg/s |
| `test_sharp_turn` | 0.88 | 0.004 | 0.51 | 0 | 10.4 deg/s | 0.06 deg/s |
| `test_jittery_turn` | 0.41 | 0.04 | 0 | 0 | 4.4 deg/s | 1.0 deg/s |
| `test_smooth_turn` | 0.52 | 0.04 | 0.01 | 0 | 5.5 deg/s | 1.0 deg/s |

Main fails three of the four at the default tolerances, and the new tuning passes all four. A 30 s
hold at 70 deg after the smooth turn stays below 1 deg of error, with the command at most 0.14.

## Progress

* Design: this doc.
* Implementation: the lag model, the pole placement and cap, a `gimbal_lag` log column and a LAG row
  in the info window's PID GAIN section.
* Regression runs: the launch classes of every stock craft carrying a lagged gimbal (Kerbal 1,
  Kerbal X, Z-MAP, AeroEquus, Ariane 5, Learstar A1, Slim Shuttle, Science Jr, Munsplorer) and the
  Thunderbird flight class, 41 of 41 passed. Those launch craft fly with a modeled lag of 0, as their
  lagged engines are on upper stages, so their gains are main's exactly.
* The Dynawing test's loose hold tolerances were dropped; it passes the defaults in three runs.
* A launch test class for `AutoPilotGimbal`.
* Merged as [PR #1348](https://github.com/krpc/krpc/pull/1348) (2026-11-14).
