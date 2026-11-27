# Wait for the ease onto the surface before LaunchVessel returns

`SpaceCenter.LaunchVessel` and the vessel switches return 25 ticks after the active vessel
unpacks, in `WaitForVesselSwitch`. They do not wait for `Vessel.easingInToSurface` to clear.
Under load, such as twelve games at once, the ease-in outlasts those ticks.

A script that acts on the vessel straight after the launch meets a vessel still easing in. A
Debug orbit teleport in that window left the vessel flagged as landed in orbit and on rails for
good. The parallel in-game tests work around this in the Debug service:

* `Debug.SetCircularOrbit` and `Debug.SetOrbit` wait in `WhenReady` for the vessel to be off rails
  and done easing in.
* `SetPosition`, `SetVelocity` and the latitude and longitude teleport have only the one minute
  timeout.

## Proposal

* Make `WaitForVesselSwitch` also wait for `!easingInToSurface`. It covers the load, launch and
  switch paths.
* Then drop `WhenReady` from Debug, or reduce it to one readiness check every teleport uses. Keep
  the one minute timeout as a backstop.
* Check in game that a launch on the pad, a splashed launch and a vessel switch still return.
