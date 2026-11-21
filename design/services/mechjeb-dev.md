# MechJeb dev service

**Status:** in progress. Phases 1 and 2 done locally on 2026-11-21, with no remote yet.

A drop-in replacement for kRPC's MechJeb service that tracks MechJeb's dev builds. It is
released from its own repository, `krpc/krpc-mechjeb-dev`, with its own version numbers, as a
best-effort project for players who run MechJeb dev. It is also the first service built entirely
with kRPC's public tooling for external authors, so it doubles as a test of that tooling.

kRPC's own service stays on the latest MechJeb release only ([mechjeb.md](mechjeb.md), *MechJeb
versions*).

## Context

| | |
| --- | --- |
| kRPC's service | `service/MechJeb`, id 14, for MechJeb 2.15.4.0. Built in #1326 and #1382 |
| Dev builds | Tagged `dev-2.16.0.0-<build>` on MuMech/MechJeb2. Old pre-releases are pruned: on 2026-11-18 the oldest kept was from 2026-09-21 |
| Against `dev-2.16.0.0-2116` | 70 bindings fail: ascent and PSG, the deleted aircraft autopilot, renames |
| 2.16 changes | MuMech/MechJeb2#2226 lists them: PSG replaces PVG, the aircraft autopilot is deleted, hoverslam may replace landing guidance |
| Ruling, 2026-11-18 | No dev support in kRPC; wait for 2.16. This doc keeps that ruling for `krpc` |

A dev service is a different API from kRPC's 2.15 service, not a patched copy of it. Its work is
the 2.16 port done early, so it merges back into `krpc` when 2.16 is released.

## Goals

* A `MechJeb` service DLL that binds to the current MechJeb dev build, with client stubs and an API
  reference.
* Built, tested and documented with released kRPC tooling only: the kRPC release archive,
  `krpctools` from PyPI and the KSP stub assemblies from `krpc/ksp-lib`. No Bazel and no `krpc`
  checkout.
* Each gap in that tooling recorded, and fixed in `krpc` where the fix is general.

Out of scope: support guarantees, CI in-game tests, KSA, and any change to kRPC's own service
while 2.16 is unreleased.

## Decisions

| Decision | Choice | Reason |
| --- | --- | --- |
| Repository | `krpc/krpc-mechjeb-dev`, GPLv3 as the service is | Own releases and issue tracker. Keeps dev churn out of `krpc` |
| Service name and id | `MechJeb`, id 14 | A replacement. Scripts carry over to kRPC's 2.16 service with no rename |
| Assembly | `KRPC.MechJeb`. The release archive holds the four files kRPC's archive has for the service: `GameData/kRPC/KRPC.MechJeb.dll`, `.xml`, `.json` and `CHANGELOG.MechJeb.md` | Unzipping the release overwrites kRPC's copy, so the two cannot be installed together. Two services sharing a name or id would leave both out ([partial-loading.md](../server/partial-loading.md#clashes)) |
| Versions | Own semver, `v0.<minor>.<patch>`, staying at major 0. A minor release moves the MechJeb dev build or the API. A patch release fixes bugs | Best effort. The release notes name the one kRPC release and the one MechJeb dev build each release is tested with |
| kRPC pin | One kRPC release per version of the repository. A kRPC release that changes the service API needs a new version | The DLL builds against `KRPC.dll` and `KRPC.Core.dll` |
| MechJeb pin | One dev build per release, mirrored as a release asset of the repository | Upstream prunes old dev builds. GPLv3 allows the mirror, and the upstream tag is its source |
| Support | Issues on `krpc/krpc-mechjeb-dev`. The README and the docs front page say best effort, and that reports about it do not go to `krpc/krpc` | The `krpc` tracker would otherwise get dev-build reports |
| Starting point | A copy of `service/MechJeb` (sources, tests, doc templates, examples) at kRPC 0.8.0. The README records the source commit | Merging back stays a diff against the same layout |
| Lifetime | When a MechJeb release ships, the port merges into `krpc` as that release's service update. The repository then rebases on kRPC's service and tracks the next dev cycle | One repository for every dev cycle, with no permanent fork |

## Repository Layout

| Path | Holds |
| --- | --- |
| `src/` | The service, `KRPC.MechJeb.csproj` |
| `test/` | The in-game tests, `conftest.py`, the craft they launch |
| `doc/` | Sphinx project: templates, `order.txt`, examples, `conf.py` |
| `stubs/` | Generated client stubs, per language, rebuilt by a script |
| `scripts/` | Fetch the pinned kRPC release, KSP stubs and MechJeb build; build; generate stubs and docs; package |
| `CHANGELOG.md` | Changes relative to kRPC's service at the pinned kRPC release |

## Build

`dotnet build` with a hand-written `csproj` for `net472`, which references:

* `KRPC.dll`, `KRPC.Core.dll` and `Google.Protobuf.dll` from the pinned kRPC release archive;
* `Assembly-CSharp.dll`, `UnityEngine*.dll` from `krpc/ksp-lib`;
* no MechJeb assembly. Members bind by name at run time, as in `krpc`.

kRPC's `ksp_service` rule generates `ServiceInfo` (the id) and the assembly attributes. The
repository writes `ServiceInfo.cs` by hand, and sets the attributes as `csproj` properties and
`AssemblyAttribute` items. The `csproj` sets `GenerateDocumentationFile`, which
`krpc-servicedefs` and `krpc-docgen` need.

CI on the repository builds the DLL, runs `krpc-servicedefs`, generates the stubs and builds the
docs. In-game tests run locally before each release.

## Tests

The tests use `krpctools.game` from the `krpctools` release matching the kRPC pin.

* **The MechJeb dev build** is a `Mod` named `MechJeb` in `conftest.py`, with no version, so it
  replaces the registry's 2.15.4.0 entry. It takes the mirrored archive with its `sha256`, and
  reports presence through `MechJeb.Available`.
* **The service DLL** goes in through `KSP(krpc=...)`: the pinned kRPC archive with
  MechJeb files swapped for the built ones. A user's install is the same: kRPC unzipped, then
  this DLL over it.
* **The binding check.** `krpctools.game` fails every test class whose mod binds a stub. The
  conftest overrides `KSP.mod_problems` to leave MechJeb out, so the tests of the members that
  bind still run. `test_bindings.py` fails with the list of missing members, from
  `TestingTools.ModProblems`.
* The test files move from `service.MechJeb.test.*` imports to the repository's own modules. The
  `Basic` craft, now taken from `service/SpaceCenter/test/craft`, is copied into `test/craft`.

## Client Stubs

Python and Lua build services from the server at connect. The compiled clients ship kRPC's
MechJeb 2.15 stubs inside their packages, so a replacement must take precedence over them.

| Client | Shipped stubs | Replacement |
| --- | --- | --- |
| Python | `krpc/ksp/mechjeb.py` | Optional, for type checking. A connection type built from this repository's `MechJebConnection` picks its module first, by the MRO rule |
| Lua | None | None needed |
| C# | Compiled into `KRPC.Client.dll` | `MechJeb.cs` added to the program. To check: does the source type shadow the assembly's, and does `conn.MechJeb ()` resolve without ambiguity? |
| C++, C-nano | Headers in the client package | Header of the same path, first on the include path. To check: whether any service code is compiled into the library |
| Java | Classes in `krpc-java.jar` | Same class names, first on the classpath. To check |
| JavaScript | In the package's service index | To check |

Phase 4 settles each "To check". A client with no clean way to replace the stubs gets a note in the
repository's docs, and a [tooling gap](#tooling-gaps).

## Documentation

* A Sphinx site on the repository's GitHub Pages, built from kRPC's MechJeb templates by
  `krpc-docgen` for every client language.
* `krpc-servicedefs` also runs on `KRPC.SpaceCenter.dll` from the kRPC release, so the pages can
  link to SpaceCenter members. Those links resolve to kRPC's site through intersphinx.
* The templates drop kRPC's `|MechJeb tested|` substitution and `mods.inc`, and name the pinned
  dev build instead.
* Examples are in Python only, type-checked against the generated module. The other languages
  get API pages with no examples. Compiling examples in four languages costs more than a
  best-effort project carries.
* A page for each change from kRPC's service, generated from the changelog, so a user moving from
  2.15 sees what differs.

On the `krpc` side, one PR adds a link to the repository from the MechJeb entry in
`doc/src/user-guide/mods.rst` and from the MechJeb API page, marked as a separate best-effort
project.

## Tooling Gaps

Expected from reading the tooling. Each phase confirms or drops these entries, and adds new ones.

| Gap | Today | Likely fix in `krpc` |
| --- | --- | --- |
| Compiling a service | Confirmed. The docs say "compile the code and place the DLL in the mod directory". They list no assemblies to reference and no source for them. A plain `net472` `csproj` works, with `Microsoft.NETFramework.ReferenceAssemblies` and references into the release archive and `krpc/ksp-lib` | A *Building a Service* page: the references from the release archive and `krpc/ksp-lib`, a `csproj` template. Maybe reference assemblies on NuGet |
| Generated build files | Confirmed. `ServiceInfo` and the assembly attributes come from `ksp_service` | Document the attributes an external service sets |
| Culture analyzers | Confirmed. In `tools/build/dotnet`, not released, so the repository builds without them | Release them as a NuGet analyzer package, or document the rules |
| `krpc-servicedefs` inputs | The services a service depends on go in as assemblies, and the kRPC and KSP folders as `--reference-dir`. Without `KRPC.SpaceCenter.dll` the error is "Enumeration SpaceCenter.GameMode is unavailable, as its service does not exist" | Name the missing assembly in the error, and document the inputs |
| Installing a service DLL in tests | Confirmed. A `Mod` installs whole GameData folders and replaces them, so it cannot add a DLL to `GameData/kRPC`. The repacked archive works | A `krpc-game` option or `Mod` field for extra kRPC-folder files, in place of a repacked archive |
| Tests with missing bindings | `ensure` fails every test class whose mod binds a stub, with no opt-out. The conftest overrides `KSP.mod_problems` | An option to run with a partial integration, which reports the stubs once |
| Replacing a shipped service's stubs | Undefined in the compiled clients | Per [Client Stubs](#client-stubs) |
| Cross-references to kRPC's pages | `krpc-docgen` writes references to SpaceCenter members, which need intersphinx. Support in the C#, Java and Lua domains is unknown | Publish the inventories, or document what works |
| Pinning a pruned mod build | The registry assumes archives stay up | Nothing in `krpc`. The repository mirrors its pin |

## Phases

| Phase | Work | Depends on |
| --- | --- | --- |
| 1. Skeleton ✅ | Create the repository. Copy the service at kRPC 0.8.0. Build it with `dotnet` against the release archive and `krpc/ksp-lib`. Run `krpc-servicedefs` | — |
| 2. Tests ✅ | `conftest.py`, the repacked kRPC archive, the dev build as a mod. The 2.15 service runs against 2.15.4.0 as the baseline, then against the dev build to list the failures | 1 |
| 3. Port ✅ | Bind the current dev build: PSG ascent ([mechjeb-dev-ascent.md](mechjeb-dev-ascent.md)), the aircraft autopilot removed, the renames. Changelog relative to kRPC's service. Done, with the 2.16 features added | 2 |
| 4. Stubs and docs | Generate the stubs, settle the per-client replacement, build the docs site | 3 |
| 5. First release | `v0.1.0`, published by the user. The `krpc` docs PR with the links. The tooling gap fixes go to `krpc` as their own PRs | 4 |
| Later | A release per dev build that breaks bindings, and per kRPC release that changes the service API. Merge back at MechJeb 2.16 | 5 |

## Costs

* A rebuild for each MechJeb dev change that breaks a binding, and for each kRPC release that
  changes the service API. Dev still changes often: the node executor was rewritten in
  MuMech/MechJeb2#2266 in November 2026.
* Fixes to kRPC's service on `main`, such as #1390, are ported into the repository by hand.
* A user reinstalls the DLL after each kRPC update, as kRPC's archive brings back its own copy.

## Results

| Phase | Result |
| --- | --- |
| 1 | `krpctools` 0.8.0 from PyPI runs `krpc-servicedefs` on the `dotnet` build with no extra setup. Its `KRPC.MechJeb.json` matches the one in kRPC's archive byte for byte |
| 2 | Against 2.15.4.0: 78 of 79 tests pass, and every member binds. `test_advanced_transfer` failed once on a NaN dV from MechJeb, and passed on its own. Against dev-2.16.0.0-2120: 70 members fail to bind, as against 2116. 14 other tests and 85 subtests fail, all but three on a missing member. The three are two changed setting defaults and solar panels that do not report retracted |

## Open Questions

* Whether the repository's CI builds the docs against the kRPC release's `doc/` sources or only its
  own templates.
