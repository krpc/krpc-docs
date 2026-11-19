# Tracking KSA Builds

**Status:** in use from build 2026.11.16.5901. Part of the [KSA API](README.md) docs.

How a new KSA build becomes a port, an audit and a plan. The port keeps the mod working. The audit
finds what the build changed. The plan says what to add, change or remove, and in what order.

## Steps

| Step | Output | Where |
| --- | --- | --- |
| 1. Install | The build in `KSA-versions/v<version>/`, `KSA` repointed | Workspace |
| 2. Port | A branch `ksa-v<version>` on the previous build's branch | `krpc` |
| 3. Audit | API dumps of the old and new build, diffed | Scratch files |
| 4. Classify | Each change sorted by the table below | Per-build doc |
| 5. Plan | Phases, a row in each index table | Per-build doc and [README.md](README.md) |
| 6. Build | One PR per phase, with in-game tests | `krpc` |

### 2. Port

The port changes no API on purpose. It has two commits:

* "Build kRPC for KSA against v\<version\>": `ksa_version` in `experimental/ksa/config.bzl`, the
  compile fixes, and a changelog entry "Support KSA v\<version\>".
* "Update the KSA tests for the v\<version\> content": test changes the game's content forces,
  such as a moved launch site or a renamed part.

Then run every in-game test on the new build. A test that fails on a change in game behavior is a
finding for step 4, not a test to loosen.

### 3. Audit

The tools are in [tools/](tools/). `monodis` cannot read the .NET 10 assemblies, so the dump uses
reflection, and `ilspycmd` decompiles.

```bash
dotnet build -c Release -o /tmp/dump tools/dump
dotnet /tmp/dump/dump.dll $KSA_VERSIONS/v<old> > old.txt
dotnet /tmp/dump/dump.dll $KSA_VERSIONS/v<new> > new.txt
python3 tools/service_types.py new.txt <krpc checkout> > used.txt
python3 tools/apidiff.py old.txt new.txt --skip KSA.Kfs                  # new and removed types
python3 tools/apidiff.py old.txt new.txt --types used.txt                # types the mod uses
```

Then:

* **Content.** Diff the element names in `Content/Core/*GameData.xml` between the builds. A new
  element is often a new part module, and shows which parts carry it.
* **Behavior.** Decompile both builds with `ilspycmd -p` and diff the source of each game member
  the service calls. A member can keep its signature and change its meaning, as
  `Body.ScaleHeight` did in 5801. The compiler catches only the signature.
* **New systems.** For each, decompile enough to answer: does the game loop or physics apply it,
  is it gated by a setting or an environment variable, and does a save keep its state.
* **Parity.** For a new system with a KSP counterpart, read the `SpaceCenter` members for that
  area, and reuse their names where the meaning matches.

Most new types are UI windows, rendering and content loading, with no API. Skip them by name.

### 4. Classify

| Change | Action | When |
| --- | --- | --- |
| A game member the mod calls is renamed or moved, same meaning | Fix it | Port |
| A game member the mod exposes changes meaning or unit | Keep the API's meaning when the game still has it. Otherwise change the member, with a **Breaking:** changelog entry | Port |
| A game system the API covers is removed | Remove its members, with a **Breaking:** changelog entry. No deprecated aliases before 1.0 | Port |
| A new system, or a new part of an existing one | Proposed API in the per-build doc | Plan |
| A system that changed shape in this build, or is unused in game | Defer. Revisit once a build leaves it unchanged | Backlog |
| A system behind a prototype gate | Watch | *Watched* table |
| A KSP area gains a game type | Remove it from *Absent in KSA*, and plan it | Plan |
| UI, rendering, content loading, internals | Nothing | — |

### 5. Plan

Write `v<yyyy.mm.dd>.md` here, named for the build, when the build changes the API surface. A build
that only needs a port gets a row in *Builds* and no doc. Sections, in order:

* **Status**, then a paragraph on what the build adds and how it was audited.
* **Game changes**: a table of area, key game types and what is new.
* **Port changes**: members the port changed or removed, and why. Omitted when there are none.
* **Proposed API**: one subsection per phase, a table of class, members and game source. Mark a
  member *verify* when it was found in the dump but not tried in game.
* **Phases**: a table of phase, size and tests, in the order to build them.
* **Built differently**: added as phases land, with the reason for each change from the plan.
* **Decisions**: the questions the user ruled on.

Then update [README.md](README.md): a *Builds* row, a *Backlog* row per phase, and the *Watched*
and *Absent in KSA* tables. Order the backlog by value to scripts first: a member that lets a
script see or act on something it cannot today comes before parity with KSP. Items that wait on
the same test content go together.

A per-build doc is the plan for that build, and a historical record once its phases merge. Work it
leaves open moves to the backlog, which is the one current list.

### 6. Build

* One PR per phase, on the newest build's branch. A phase planned at an older build is checked
  against the newest one before it is built.
* Each new member has an in-game test. A phase that needs content the stock game lacks adds a test
  vehicle under `experimental/ksa/tools/TestingTools/vehicles/`.
* The PR updates the per-build doc's *Built differently* and the backlog row's state.
