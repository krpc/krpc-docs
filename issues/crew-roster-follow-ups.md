# SpaceCenter: crew roster follow-ups

Open items from the review of PR #1384, which merged before the in-game check.

**Level-up event, unchecked in game.** Setting `CrewMember.Experience` now fires `GameEvents.onKerbalLevelUp` when the level changes. `VesselAutopilotUI` refreshes the navball SAS buttons only on that event, and `KerbalPortraitGallery` the crew portraits. The in-game tests call the RPCs and never look at the UI. To check: in a career game, launch a crewed craft with a pilot and no probe core, such as Jumping Flea. Raise the pilot's experience from 0 to 64 through the RPC. Each level should enable more navball SAS buttons, matching `Control.AvailableSASModes`, and add a star to the portrait.

**`SpaceCenter.Kerbals` with no game loaded.** `Kerbals`, `GetKerbal` and `CreateKerbal` read `HighLogic.CurrentGame` unchecked. With no current game they throw a `NullReferenceException`. The server stops at the main menu, so this does not happen there. In the game's code, only two Making History mission dialogs clear the current game elsewhere, so the case is rare. `CrewMember` already raises `ObjectNotLoadedException` for this case, and the roster RPCs should do the same. This predates #1384.

**A set `Experience` does not last.** `ProtoCrewMember.UpdateExperience` recomputes `experience` and the level from the career log, on load, on recovery and on a flight log change. The save holds only `extraXP`, which `CalculateExperiencePoints` does not add back. A value set through the RPC holds until the next recompute. Either make it last, or say so in the `<remarks>`. This predates #1384.

**Not covered by tests.** Inactive kerbals, as no RPC sets one inactive, and applicants and tourists in `GetKerbal`, as no test save holds one.

Labels: `bug`, `service`, `ksp`. Milestone: `ksp-v0.8.0`.
