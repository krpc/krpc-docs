# Images from more cameras

Images come from DockingCamera parts (`DockingCamera.Camera.Image`) and RPM external cameras (`RasterPropMonitor.ExternalCamera.Image`). A script cannot get an image of the game's own view, the one `SpaceCenter.Camera` controls. A dashboard showing what the game shows, or a script recording frames, needs it.

Telemachus serves both stock views as JPEGs. It copies the scene's camera stack to a render texture without the UI, in a `LateUpdate` coroutine after `WaitForEndOfFrame`:

* **Flight view.** The galaxy, scaled space and the near and far local cameras, rendered in order.
* **IVA view.** Every scene camera but the UI ones, placed at `InternalCamera`'s position and field of view, so the cockpit and the scene through the windows render together.

## Proposal

* `SpaceCenter.Camera.Image (format, quality)`, rendered now from the current mode's cameras, and the IVA ones in IVA mode. Use the shared `ImageEncoder` and `ImageFormat`, as the DockingCamera and RPM images do.
* A width and height, defaulting to the screen size. A frame costs a full scene render on the main thread, so measure it at a few sizes and record the cost in the remarks.
* In-game tests: the flight view and the IVA view each give an image of the requested size that is not blank, in both formats.

## Candidates

Each is a mod integration, chosen on its own:

| Mod | Cameras |
| --- | --- |
| Hullcam VDS Continued | Camera parts a player can switch the view to. |
| VesselView | A 2D schematic of the vessel, colored by fuel, stage or temperature. Telemachus renders it through reflection. |
