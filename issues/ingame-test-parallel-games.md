# In-game tests: run several games at once

An in-game run uses one KSP process, and KSP spends most of its time on one core. The test machine has 32 cores and about 36 GB of free memory. A stock game uses a few GB, so four to six games could run side by side and split the suite between them.

**What blocks it.** KSP itself allows a second process: Unity enforces a single instance only when the build asks for it, and KSP does not. The test framework assumes one game per install directory, and each of these is per install:

| State | Why two games cannot share it |
| --- | --- |
| `GameData/` | Install reconciles it to exactly the mod set of a test class |
| `saves/` | Tests load and change the `krpctest` save |
| `KSP.log` | The framework reads it, and each launch overwrites it |
| `settings.cfg`, `PluginData/` | The kRPC settings the framework installs fix the server on port 50000 |

The pytest plugin takes `--address`, but has no port option.

**Proposal.**

1. **Experiment.** Make a second install, start both games on different ports, and run one stock test file against each with `--no-launch`. Measure each file's time alone and side by side. This shows whether the games interfere before any framework work.
2. **One install per worker.** Build `KSP-<n>` from the main install. `KSP_Data/` (3.5 GB, read-only) and `GameData/Squad` (most of the 2 GB `GameData/`) are symlinks, and the rest is copied. Hard links do not work: KSP rewrites files such as `settings.cfg` in place, so a write would reach every copy.
3. **Port per worker.** A `--port` option, or a port from the worker index, written into the kRPC settings at install time.
4. **Split the suite with pytest-xdist.** One worker per install, with `--dist loadgroup` and the mod set as the group. Tests already group by mod set, so each worker keeps its game across a group, and the game restarts for new mod sets run in parallel.

**Risks.**

* Timing-sensitive tests, such as the autopilot tests and the FAR wrench frames test, may fail more often on a loaded machine.
* The Real Solar System and Realism Overhaul mod sets use far more memory, so fewer of those games fit at once.
* Every game window needs the display awake, as a single game does today.

A side benefit: worktree slots share one `KSP/` install today, so two slots running tests clash. Per-worker installs remove that clash.

**Tests.** The experiment's timings, then a full in-game run with one worker and with several, comparing time and failures.

Related: [ingame-test-scene-loads.md](ingame-test-scene-loads.md) cuts time within one game, and [ingame-test-saved-logs.md](ingame-test-saved-logs.md) changes the log handling that per-worker installs touch.

Labels: `enhancement`, `tools`, `ksp`. Milestone: none, as repo tooling.
