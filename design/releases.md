# Releases and versioning

**Status:** in progress. Proposal 2026-10-26, revised 2026-10-31 (stub packages, labels, `core`
changelog, CKAN and KSP-AVC, version strings), 2026-11-05 (a train per client, one `krpctools`
train, no latest release, release workflows, a docs site per train), 2026-11-24 (the JavaScript
client, stub package names, KSA's own release tooling, milestones dropped now, each release
marked latest, labels as on GitHub, `core` entries per game, trusted publishers per workflow) and
2026-11-25 (a docs section per train, redirects, mod channels, Borea picking the archive by its
full tag, the client guide examples left open), 2026-11-26 (the full-tag pick accepted) and
2026-11-27 (a dev marker per format, the commit in every package's `VERSION.txt`) and
2026-11-28 (`core` at a fixed version with no tags, its changelog merged into the server's, and
KSA's entries in fragments, in phase 1; no `buildenv` changelog) and 2026-12-04 (only game
releases marked latest). Phase 1 merged as PR #1424
(2026-11-28), with `core_version` in PR #1408.
Covers every component. Started for
[kRPC for KSA](ksa/README.md).

| Landed | Where |
| --- | --- |
| The label scheme | [Label migration](#label-migration) |
| `core_version`, the assembly version of `KRPC.Core.dll` | PR #1408 |
| The in-game test framework moved into `krpctools`, as `krpctools.game` | `tools/krpctools/krpctools/game/` |
| KSA releases on its own tags and tooling, `ksa-v0.1.0` to `ksa-v0.3.0` | `experimental/ksa/tools/release/` |
| Every GitHub milestone closed, the last on 2026-11-24 | [Planning without milestones](#planning-without-milestones) |
| The Borea watcher and listing editor pick an archive named after its full tag, 2026-11-26 | [Borea](#borea) |

Everything else is open. `main` is at 0.9.0 (PR #1458), the next release after `v0.8.0`
on 2026-11-20, and the trains split at 1.0 (see [Before the split](#before-the-split)).

## Problem

`config.bzl` holds one version, and every component releases under it:

* **Two games.** A KSA release would bump the KSP mod and every client, and a KSP fix would bump KSA.
* **A new client starts at the shared version.** A Rust client added when the others reach 2.4.1
  would start at 2.4.1.
* **A fix in one client releases every client**, most of them unchanged.
* **The clients lack feature parity.** Bringing the others up to Python's level would bump Python's
  version with no change to Python.
* **A release takes an evening.** Every channel is published in one sitting.

Compatibility no longer depends on release versions. Since 0.7, client and server agree on a
protocol version in the handshake ([protocol-version.md](protocol/protocol-version.md)), so
release versions are free to move apart.

## Release trains

One train per game mod, one per client, and one for the tools:

| Train | Contents | Tag, e.g. | Channels |
| --- | --- | --- | --- |
| KSP | the KSP mod and its services, `krpc.proto`, the KSP stub package of each client, KSP API docs | `ksp-v1.0.3` | GitHub, CKAN, SpaceDock, and each client's channel for its stubs |
| KSA | the KSA mod and its services, `krpc.proto`, `KSA.proto`, the KSA stub package of each client, KSA API docs | `ksa-v0.3.0` | GitHub, SpaceDock, Borea ([borea.md](ksa/borea.md)), and each client's channel for its stubs |
| Python | the Python client | `python-v1.4.2` | PyPI |
| C# | the C# client | `csharp-v1.1.0` | NuGet |
| Java | the Java client | `java-v1.0.1` | Maven Central |
| C++ | the C++ client | `cpp-v1.2.0` | vcpkg (`krpc`), GitHub |
| C-nano | the C-nano client and the Arduino library built from it | `cnano-v1.0.2` | vcpkg (`krpc-cnano`), the `krpc-arduino` repository (indexed by the Arduino Library Manager), GitHub |
| Lua | the Lua client | `lua-v1.0.0` | LuaRocks, GitHub for the source archive the rockspec points at |
| JavaScript | the JavaScript client | `js-v1.0.0` | npm (`@krpc-org/krpc`) |
| Go | the Go client | `go-v1.0.0` | the `krpc-go` repository, which is the Go module ([go-client.md](go-client.md#release-from-a-separate-repository)) |
| Tools | `krpctools`: `clientgen`, `docgen`, `servicedefs`, the `TestServer` and the in-game test framework (`krpctools.game`) | `krpctools-v1.1.0` | PyPI |

The tags are examples. Every train starts at the versions in
[Versions at the split](#versions-at-the-split).

* **Every release is cut from `main`.** A train's release ships every unreleased change to that
  train on `main`, and the `core` on `main` with it. A hotfix branch off a release tag is an
  exception, made only when `main` cannot be released.
* **KSA releases from `main` until the split**, for the 0.8 clients and then the 0.9 ones
  (ruled 2026-12-04). KSA is early pre-alpha, so its updates can wait for `main`. A maintenance
  branch `release/0.8` for KSA was planned and dropped as not worth its merges. The mechanism stays
  in `Release-Guide.md`, "Release Branches", for a series `main` can no longer release.
* **Every tag gets a GitHub release**, which carries the release notes. Assets go only where a
  channel or a manual install needs a download: the mod archives, the C++ and C-nano source
  archives and the Lua source archive. A game release also attaches its C++ and C-nano stub
  archives, which the vcpkg ports download. A package on PyPI, NuGet, npm or Maven Central has no
  GitHub asset.
* **The C# generated sources are a CI artifact.** `krpc-genfiles-<version>.zip` lets the C#
  projects open without Bazel, almost always against `main`. The `linux-build-genfiles` job
  uploads it on every pull request and merge queue run, and releases stop attaching it.
* **The Java jar is a CI artifact.** Maven Central serves the same jar as a direct download for a
  manual install.
* **The protocol is an integer in the handshake**, with no tag or channel of its own. Its schema,
  `krpc.proto`, ships in both mod archives. It is tied to `KRPC.Core`, which ships in the same
  archives.
* **A client runtime carries the `KRPC` and `StdLib` stubs.** Each game's stubs are a separate
  package, versioned with the game (see [Client packages](#client-packages)).
* **A new client starts at its own version**, e.g. a Rust client at `rust-v0.1.0`.
* **`krpctools` is one package.** The `TestServer` and the in-game test framework are bundled in
  it. `clientgen` serves every client, so the tools cannot belong to one client's train.
* **The old Lua tags stay.** `lua-client-v0.1.x` predate the trains, and differ from `lua-v`.
* **`core` is not a train, and has no version of its own.** Each mod builds in `core` from the
  mod's own commit, and `krpctools` ships it for third-party servers in the same way. The mod's
  version and the commit in its `VERSION.txt` identify the `core` it ships. `KRPC.Core.dll` keeps
  a fixed assembly version, `core_version = "1.0.0"` in `config.bzl` (PR #1408), so a service built
  against one `core` binds to any other. It has no changelog and no tags.
* **KSA already releases on its own.** `experimental/ksa/config.bzl` holds `mod_version`, and
  `client_version`, the client release the mod works with. `experimental/ksa/tools/release/` has
  its own steps, from prepare to the Borea listing. The split brings these steps into the shared
  tooling. `client_version` goes, as the KSA mod comes to build and release like the KSP mod.
  Client compatibility follows from the stub packages and the protocol version.
* **A `core` change reaches a game in that game's next release.** It gets a KSP patch release only
  when KSP users would notice it.
* **A breaking protocol change bumps every client's major version and both games**, since every
  client and both servers move to the new version.
* **The docs gain a compatibility table keyed on protocol version**, with one row per client: which
  releases of each client, KSP and KSA speak each version. It is on the unversioned site.
* **Feature parity is tracked by the conformance results**, not by version numbers. The table can
  show the conformance profiles each client release passes.

## Version strings

**A version people read carries a `v`: `v1.2.3`.** A version in a field whose format is a bare
number stays bare: `1.2.3`.

| Form | Where |
| --- | --- |
| `v1.2.3` | Tags (after the train prefix), release titles, changelog headers, archive and file names we choose, docs URL paths and switcher labels, in-game window titles and messages, the CKAN version |
| `1.2.3-dev` | A dev build, in readable places. Each package format takes its own form ([Dev builds](#dev-builds)) |
| `1.2.3` | `config.bzl` and `tools/version.py`, and in a release: assembly versions, the KSP-AVC `VERSION` fields, the SpaceDock version, the version the server reports to clients, and package versions on PyPI, NuGet, Maven, vcpkg, LuaRocks, Arduino and npm |
| Not ours | Borea reads `ksa-v0.2.0` through `tag_prefix = "ksa-v"` and shows `0.2.0` |

Package files keep their ecosystem's name: `krpc-1.2.3.tar.gz`, `KRPC.Client.1.2.3.nupkg`,
`krpc-java-1.2.3.jar`, `krpc-1.2.3-0.rockspec`.

* **Release titles name the train**: "kRPC for KSP v1.0.3", "kRPC for KSA v0.2.0", "kRPC Python
  client v1.4.2", "krpctools v1.1.0".
* **KSP and KSA releases are marked latest when published.** Client and `krpctools` releases
  publish with `--latest=false`. GitHub keeps one latest release per repository, and it stays on
  the last release that set it.
  * The repository sidebar shows the latest release by title. Most visitors to the releases page
    are players looking for a mod, and client users install from their package manager.
  * The latest release moves between KSP and KSA, as both are mods a player wants.
  * Nothing links to `releases/latest`, so the mark only labels a release. Links point at a
    train's tag.

### Dev builds

**The one requirement: a downloaded artifact shows whether it is a dev build or a release.** Dev
builds are never released. They show up only in CI artifacts and local builds, so nothing needs to
order one dev build against another, or against a release.

**`config.bzl` holds one version per train**, the release it works towards. The tags record what
was released.

```starlark
versions = {
    "ksp": "1.0.0",
    "python": "1.0.0",
    ...
    "ksa": "0.4.0",
}
```

**A build is a dev build unless it is a release build.** A release build is one made by the
release scripts, or by CI for a release tag. Every other build, a local one included, is marked.

**The marker is `dev`, in each format's own spelling, on the same x.y.z.** A format that cannot
spell a pre-release carries the plain version, and the package around it carries the marker:

| Format | Release | Dev build |
| --- | --- | --- |
| Readable: `VERSION.txt`, archive names, the version the server reports, `AssemblyInformationalVersion` | `1.0.0` | `1.0.0-dev` |
| Python (PyPI) | `1.0.0` | `1.0.0.dev0` |
| NuGet, npm, Maven, Arduino | `1.0.0` | `1.0.0-dev` |
| .NET `AssemblyVersion`, KSP-AVC `VERSION`, CMake, the LuaRocks rockspec | `1.0.0` | `1.0.0` |

* **A version changes only with `config.bzl`.** A hundred commits that leave the Python client
  alone leave it at `1.0.0.dev0`.
* **Compiled outputs stay cacheable.** No version string changes from one commit to the next.
* **A dev build and its release share an assembly version.** A service built against a dev
  `KRPC.Core` loads with the released one.
* **KSP-AVC sees a dev build as its release**, and offers no upgrade to it. Dev builds are for
  testing.

**The switch is read as Bazel loads the build files**, as it changes file names. A repository
rule writes it into a generated `.bzl`, from `KRPC_RELEASE` in the environment. The release
scripts set `KRPC_RELEASE=1` for every command they run, and the docs workflow does for a tag.

**Every package carries a `VERSION.txt`**, release builds included: the version, then the full
commit sha. The sha maps any archive to the exact commit, the only solid way to identify a dev
build.

| Package | Where |
| --- | --- |
| KSP mod archive | the archive root |
| KSA mod archive | the `kRPC` mod folder, which Borea installs |
| C++, C-nano and Lua source archives, which the vcpkg ports and Arduino library take | the archive's top folder |
| Java jar | a resource |
| Python and krpctools wheels | the package, beside `version.py` |
| NuGet and npm packages | the package root |

* **The sha comes from Bazel's workspace status**, `STABLE_GIT_COMMIT`, from a
  `--workspace_status_command` in `.bazelrc`. Bazel writes it on every build, and only the rule
  that writes `VERSION.txt` reads it. So a new commit reruns that rule and the packaging around
  it, and no compile. `--stamp` stays off, which keeps the linkers and the Java rules from
  stamping.

**A release changes only the planned versions.** The fold commit holds the version being
released, and the tag goes on it. `02-bump-version.py` then sets every train's version to the next
one. KSA's `03-bump-version.py`, after `02-test.py`, does the same above its release commit, and
`update-ksa.py` heads a new unreleased section with the version.

**`core` stays at assembly version 1.0.0**, with the dev marker in its informational version
like every assembly. No release step reads or changes it.

| Alternative | Rejected because |
| --- | --- |
| A `core` version released with a mod when `core/src` changed, tagged `core-vx.y.z` | Bookkeeping in every mod release, a version and tag no user reads, and two release branches can take the same version |
| The commit in `core`'s informational version | Recompiles `core` and everything built on it at every commit. The mod's `VERSION.txt` has the commit |

`core-v1.0.0`, pushed on the `ksa-v0.3.0` commit while the tags were planned, was deleted from
`origin` on 2026-11-28.

### Inconsistencies today

| Place | Today | Consistent |
| --- | --- | --- |
| KSP mod archive (`BUILD.bazel`) | `krpc-0.8.0.zip` | `krpc-ksp-v1.0.0.zip` |
| KSA mod archive (`experimental/ksa/tools/release/30-build.py`) | `krpc-ksa-0.3.0.zip` | `krpc-ksa-v0.3.0.zip` |
| Other release assets | `krpc-cpp-0.8.0.zip`, `krpc-cnano-0.8.0.zip`, `krpc-lua-0.8.0.zip` | `krpc-cpp-v1.2.0.zip` and so on, on its own train's release |
| Docs URL paths | `/0.5.4/` to `/0.8.0/`, and the `/latest/` alias | `/ksp/v1.0.0/`, `/ksa/v0.3.0/`, as [docs-website.md](ksa/docs-website.md) plans. Old snapshots move to `/ksp/v0.7.0/` and so on, behind redirects |
| KSA release readme and docs (`@VERSION@`) | "kRPC for KSA 0.3.0" | "kRPC for KSA v0.3.0", as the release title |
| KSA compatibility popup | "kRPC 0.3.0 was built for KSA ..." | "kRPC v0.3.0 ..." |

Already consistent: the GitHub release titles ("kRPC v0.8.0", "kRPC for KSA v0.3.0"), the changelog
headers, the KSP server window title, the CKAN version, and the README and docs links.

## Client packages

Each client has a runtime package, plus a stub package per game:

| Package | Contents | Version | Example (Python) |
| --- | --- | --- | --- |
| Client | the runtime, with the `KRPC` and `StdLib` stubs | the client's train | `krpc` |
| KSP stubs | the KSP service stubs for this client | KSP train | `krpc-ksp` |
| KSA stubs | the KSA service stubs for this client | KSA train | `krpc-ksa` |

**The `KRPC` and `StdLib` stubs ship in the client runtime**, since both services are part of the
protocol ([protocol-version.md](protocol/protocol-version.md#what-is-versioned)). A breaking change
to either bumps the protocol version. An addition the runtime relies on is a handshake feature, so
a client released before a game, or after it, still connects.

* **Which clients have stubs.** C#, C++, C-nano and Java compile against generated stubs. Python
  and JavaScript build every service at connect time, so their stub packages add types and IDE
  completion: Python's declarations ([python-declarations.md](python-declarations.md)) and the
  TypeScript declarations `clientgen` generates today. Lua has no declarations yet
  ([lua-type-hints.md](../issues/lua-type-hints.md)), and gets a stub package once it does.
* **A new game API reaches users the day the mod ships**, with no client release.
* **A game release publishes the stubs of every client that has them**, under the game's version. A language whose
  stubs did not change still gets the new version.
* **C-nano stubs work across server builds**, since procedure ids come from names
  ([procedure-ids.md](protocol/procedure-ids.md), 0.8).
* **Stubs and server can be out of step.** A stub for a procedure the server lacks fails at call
  time with an error, as a name-based call does.
* **`KSA.proto` for gRPC** stays in the KSA release archive. It is generated from the same service
  definitions ([grpc.md](ksa/grpc.md)).
* **Until the split**, the client packages bundle the KSP stubs as now
  (`tools/krpctools/services.bzl`), and the KSA stubs ship in the KSA release archive, as the
  prototype does. A client package never depends on a stub package, as NuGet, Maven and vcpkg
  reject the cycle.

### Package names

Each stub package takes the client package's name with the game appended, in the casing the
channel uses (proposed):

| Channel | Client | KSP stubs | KSA stubs |
| --- | --- | --- | --- |
| PyPI | `krpc` | `krpc-ksp` | `krpc-ksa` |
| NuGet | `KRPC.Client` | `KRPC.Client.KSP` | `KRPC.Client.KSA` |
| Maven Central | `io.github.krpc:krpc-java` | `io.github.krpc:krpc-java-ksp` | `io.github.krpc:krpc-java-ksa` |
| vcpkg | `krpc`, `krpc-cnano` | `krpc-ksp`, `krpc-cnano-ksp` | `krpc-ksa`, `krpc-cnano-ksa` |
| Arduino | `kRPC` | `kRPC-KSP` | `kRPC-KSA` |
| LuaRocks | `krpc` | `krpc-ksp` | `krpc-ksa` |
| npm | `@krpc-org/krpc` | `@krpc-org/krpc-ksp` | `@krpc-org/krpc-ksa` |

* **Each name was free on its channel** on 2026-11-24. npm's `@krpc-org` scope and Maven's
  `io.github.krpc` namespace are ours.
* **An Arduino library is a repository.** The Library Manager indexes one library per repository,
  so `kRPC-KSP` and `kRPC-KSA` take `krpc-arduino-ksp` and `krpc-arduino-ksa`, each with the
  generated code committed, as `krpc-arduino` has. Each is registered once, by a pull request to
  `arduino/library-registry`.

### Stub package dependencies

A stub package depends on its own client's package, with a version range:

```toml
# krpc-ksp/pyproject.toml
[project]
name = "krpc-ksp"
version = "1.0.3"
dependencies = ["krpc>=1.4,<2"]
```

`pip install krpc-ksp` then installs the stubs and a client recent enough for them. A user never
installs the client package by hand.

* **The lower bound is the client release the stubs were generated against**, that client's latest
  release when the game is tagged. Each language's stubs have their own bounds.
* **The upper bound is the client's next major version.** The interface between generated code and
  the client runtime stays stable within a client major version. A change to it is a breaking
  release of that client.
* **A range, never an exact pin.** Client fixes reach users without a game release, and `krpc-ksp`
  and `krpc-ksa` installed together resolve to one client.
* **Generated code on `main` may need a client runtime change that is not released yet.** That
  client then releases before the game, so the lower bound names a published version. The other
  clients are not involved.
* **Every channel expresses the same range:**

| Channel | Client | Dependency in the stub package |
| --- | --- | --- |
| PyPI | Python | `dependencies = ["krpc>=1.4,<2"]` |
| NuGet | C# | `<PackageReference Include="KRPC.Client" Version="[1.1,2.0)" />` |
| Maven Central, GitHub | Java | `<version>[1.0,2.0)</version>` |
| vcpkg | C++, C-nano | `"dependencies": [{"name": "krpc", "version>=": "1.2.0"}]`, no upper bound |
| Arduino | C-nano | `depends=kRPC (>=1.0.2)`, no upper bound |
| LuaRocks | Lua | `dependencies = {"krpc >= 1.0, < 2"}` |
| npm | JavaScript | `"dependencies": {"@krpc-org/krpc": "^1.0.0"}` |

* **vcpkg and Arduino have no upper bound.** The gap reaches users who upgrade the client to a new
  major without new stubs.
* **A Python stub package installs a subpackage of `krpc`**: `krpc-ksp` installs `krpc.ksp`, and
  `krpc-ksa` installs `krpc.ksa`. The modules are already in `krpc/ksp/` on `main`. The client
  type picks the modules, so the client needs no discovery
  ([python-declarations.md](python-declarations.md#packages)).
* **`krpc.connect()` with no client type picks the game from the installed stub package.** It
  connects with `krpc.ksp.KSPClient` when only `krpc-ksp` is installed, and `krpc.ksa.KSAClient`
  when only `krpc-ksa` is. With both installed it throws an error asking for the client type.
* **The other clients need no discovery.** A program names the stub types it uses, and the build
  links the stub package.

### Client major versions

A client major release breaks that client's stubs for both games. The stubs carry the game's
version, so new stubs would take a game release with no change to the game. This is undesirable,
and no design avoids it outright.

* **A major bump is the last resort.** A client keeps accepting the previous generated interface
  where it can, and drops it at a later major.
* **Open: a stub-only revision.** The stubs could be regenerated against the game's released service
  definitions, published as a packaging revision of the game version. Each channel has a native
  form, but they differ and each needs checking:

| Channel | Game release | Stub revision |
| --- | --- | --- |
| PyPI | `1.0.3` | `1.0.3.post1` |
| NuGet | `1.0.3` | `1.0.3.1` |
| Maven Central | `1.0.3` | `1.0.3-1`, to check how it sorts |
| vcpkg | `1.0.3` | `1.0.3` with `port-version` 1 |
| Arduino | `1.0.3` | to check |
| LuaRocks | `1.0.3-0` | `1.0.3-1`, the rockspec revision |
| npm | `1.0.3` | to check: semver has no revision, and `1.0.3-1` is a prerelease that sorts below `1.0.3` |

  The KSP and KSA releases would attach their service definitions, so a revision needs no checkout
  of the game tag. A revision has no tag of its own, and runs as a manual workflow taking the game
  version and the client.

## Planning without milestones

GitHub milestones are dropped before the split. A pull request often touches several clients
and the server at once, so it fits no single train's milestone. The changelogs record finished work,
and the release plan records future work.

* **The changelogs are the record of what each release holds.** Each entry links its pull request
  or issue. The changelog on the `dev/` docs site shows every unreleased entry, so users can see
  what is coming. A train's next release is everything in its unreleased changelog sections. Changes with no entry,
  such as CI and build changes, are in the commit range between two of the train's tags.
* **Labels mark what a pull request touches.**
* **[RELEASE_PLAN.md](../RELEASE_PLAN.md) tracks future work**, by train and target version. It is
  a living document, and moving work between releases is an edit to it.
* **Every milestone is closed**, and no new ones are made. The last open one, `ksp-v1.0.0`, closed
  on 2026-11-24, and its open issues #905 and #906 left it.
* **The milestone rules are gone from `krpc-docs`.** `RELEASE_PLAN.md` gives each item a release,
  and its GitHub issues need no milestone action.
* **The `krpc` `CLAUDE.md` drops its milestone rules:**
  * *Milestones and labels* becomes *Labels*, without the milestone table and its rules.
  * *Pull requests* says "Assign labels, as below."
  * The `gh pr edit` example drops `--milestone ksp-v0.8.0`.
  * The label table gains the Status row for `blocked`.

## Labels

An issue or pull request takes one kind, at least one component, and the other labels that apply.
The labels and colors on GitHub are the reference, and the table follows them. PR authors read the
rules from the table in the `krpc` `CLAUDE.md`.

| Group | Labels | Rule | Color |
| --- | --- | --- | --- |
| Kind | `bug`, `feature`, `enhancement`, `question` | Exactly one. `feature` is a new capability. `enhancement` improves what exists, and covers dependency updates, refactoring, cleanup and maintenance | `f5a3a3`, `84b6eb`, `a8c8f0`, `cdb4f5` |
| Component | `server`, `protocol`, `service`, `client`, `tools`, `build`, `docs` | `server` covers `core` and each mod's server plugin. `client` covers any client change | `c2e0c6` |
| Game | `ksp`, `ksa` | The game a change is specific to. `core`, client and tool changes take neither | `458a0e`, `b55d00` |
| Language | `python`, `cpp`, `cnano`, `csharp`, `java`, `lua`, `js` | The client a change is specific to, with `client` | `c3d6ea`, `f8c4d6`, `d5d9dd`, `bfe3bd`, `ecd3b6`, `c6c6ee`, `f7e8a0` |
| Mods | `mods` | Added to the kind for a change that concerns another mod | `8fd5c9` |
| Dependencies | `dependencies` | Added to the kind for a dependency update | `d1d9e0` |
| Triage | `needs-triage` | Set on new issues by the issue templates, removed once triaged | `ff0000` |
| Status | `blocked` | An open issue waiting on work by others | `f5a3a3` |
| Changelog | `changelog-checked` | Set by a maintainer to dismiss the `changelog-hints` comment | `ffffff` |

* **`client` and `build` are kept** beyond the base set. Every client change needs a component, and
  CI and build rules need a label apart from `tools`.
* **The language labels map to the client trains.** A pull request carries one for each client it
  changes.
* **`enhancement` is a kind of its own**, added back on 2026-10-31. Labeling an improvement, a
  dependency update or a cleanup `feature` misleads, and leaving it without a kind hides it.
* **`dependencies` is kept** because GitHub's security updates apply it. It goes with `enhancement`.
* **`mods` goes with the kind**, marking a change that depends on another mod's work.
* **No `tests` kind.** A test change takes `enhancement`, or `bug` for a broken test. It can be added
  later if test work needs filtering.
* **Per-service labels are dropped.** `ksp` with `service` covers SpaceCenter, and
  `mods` covers the mod services.

### Label migration

Done on 2026-10-31. Renames kept each label on its issues, and the merges relabeled them.

| Existing | New | How | State |
| --- | --- | --- | --- |
| `enhancement` | `feature` | rename, then `enhancement` added back as its own kind | done |
| `client:python`, `client:cpp`, `client:cnano`, `client:csharp`, `client:java`, `client:lua` | `python`, `cpp`, `cnano`, `csharp`, `java`, `lua` | rename | done |
| `build-scripts` | `build` | rename | done |
| `server:api`, `server:ui` | `server` | merge | done |

* **`ksp` is not added to older issues.** Before KSA, every issue was a KSP one.
* **References:** the pull request rule in the `krpc` `CLAUDE.md` is updated. The feature request
  issue template sets `feature`.


## Changelogs

The per-component files stay. Each train releases the components it owns: a client train its
`client/<language>` component, a game train its server and services, the tools train `tools/krpctools`.

* **A fragment can span trains.** A train's release folds only its own components' sections out of
  each fragment, and deletes a fragment once it is empty. `01-fold-changelogs.py` takes the train.
* **Release notes list one train's components.** Each game site's changelog lists that game's
  components. Each client site has its own changelog.

**`core` changes are logged in each game's server changelog, at pull request time.** KSA builds
`core` at HEAD, so a `core` pull request changes both games. It adds its user-facing entry for each
game, and each game publishes the entry at its next release.

* **The KSP entry goes in the pull request's fragment**, under `## server`.
* **The KSA entry goes in the fragment**, under `## experimental/ksa`. The KSP fold leaves that
  section in the fragment, and the KSA release preparation folds it (phase 1).
* **KSA is one component**, `experimental/ksa`, with its server and services as topics. It splits
  into components if its services grow their own changelogs.
* **A protocol change is logged under a "Protocol" topic** in each game's server changelog, as the
  server implements the protocol. A client's own changes go in its client changelog.
* **`core/CHANGELOG.md` is merged into `server/CHANGELOG.md`**, each version's entries into the
  same version's section, as they shipped in the KSP mod. `core` does not appear in the release
  notes. A KSP release page lists Server, then each service.
* **`changelog-hints` has no hint for `core`.** A `core/` change counts as a `server` change for
  the hint that asks whether an entry is under the wrong component.
* **The root `CHANGELOG.md` groups its links by train.**
* **`tools/buildenv` has no changelog.** No user installs the CI image, and the git log of
  `tools/buildenv/` records its changes. Its version is the image tag in the workflows alone.

| Alternative | Rejected because |
| --- | --- |
| A `core` version train, with each game's notes appending the `core` sections it picked up | Another train to tag and bump, and `core` shown to users as a component |
| One entry in `core/CHANGELOG.md`, copied into each game's notes when that game is tagged | The tag script must track which entries each game has already released |
| Server entries written by hand just before each release | Depends on remembering `core` changes merged months earlier |

## Releasing

**A release is a release pull request, then a tag.** The pull request folds the train's changelog
sections and bumps its version. Pushing the tag runs that train's workflow, which builds, tests and
publishes.

* **Each release is small.** It covers one train and its channels, where today one release covers
  every channel in an evening.
* **Publishing runs in GitHub Actions**, from a `release` environment that holds the credentials and
  requires approval.
* **Trusted publishing where the channel offers it.** PyPI and NuGet accept a GitHub Actions identity,
  so no long-lived token is stored. The other channels keep their credentials as secrets in the
  environment.
* **A game release also publishes each client's stubs** to that client's channel, with the same
  credentials as the client's own release.
* **A trusted publisher binds a package to one workflow and environment**, on PyPI and on NuGet.
  `krpc-ksp` trusts the KSP release workflow and `krpc-ksa` the KSA one, not the Python workflow.
  A new package needs a pending publisher registered before its first upload, in phase 8.

| Train | Publishes to | Credentials |
| --- | --- | --- |
| Python, Tools | PyPI | trusted publishing |
| C# | NuGet | trusted publishing |
| Java | Maven Central | Central Portal token, GPG key |
| C++, C-nano | vcpkg pull request, GitHub; C-nano also the `krpc-arduino` repository | `GITHUB_TOKEN`, and the fine-grained token for the vcpkg fork and the Arduino repositories |
| KSP, KSA stubs | each client's channel; C-nano also `krpc-arduino-ksp` or `krpc-arduino-ksa` | the client's own credentials |
| Lua | LuaRocks, GitHub for the source archive | LuaRocks API key |
| JavaScript | npm | `NPM_TOKEN` to stage, then the maintainer approves with 2FA (`70-stage-npm.py`, `71-approve-npm.py`) |
| Go | the `krpc-go` repository, then the Go module proxy and pkg.go.dev index its tag | the fine-grained token, for the `krpc-go` repository |
| KSP | GitHub, SpaceDock, then CKAN indexes it | `GITHUB_TOKEN`, SpaceDock credentials |
| KSA | GitHub, SpaceDock, Borea indexes it | `GITHUB_TOKEN`, the fine-grained token for the content-index fork, SpaceDock credentials |

* **Every GitHub operation authenticates with a token**, git pushes included, so a release does not
  depend on the machine's git setup. Locally the scripts pass `GITHUB_TOKEN` from the credentials
  file to `gh` and to each `git push`. In a workflow, the built-in `GITHUB_TOKEN` covers
  `krpc/krpc`. A fine-grained token covers the other repositories: the vcpkg fork and its pull
  request, the Arduino repositories and the content-index fork.
* **npm keeps a step outside the workflow.** The workflow stages the package, and the maintainer
  approves it by hand, as today. npm accepts a GitHub Actions identity, which would replace
  `NPM_TOKEN` and its 90-day expiry. Whether `npm stage` works with it is to check.
* **The SpaceDock credentials are the account's username and password**, as SpaceDock has no API
  keys. The `release` environment holds them behind its approval.

| Area | Change |
| --- | --- |
| `config.bzl`, `tools/version.py` | One version per train. `version.py` takes the train |
| `tools/release/*` | Split per train. The shared steps (fold, bump, tag) take the train, and each train has its own publish steps |
| `experimental/ksa/tools/release/*` | Its fold, tag and GitHub steps become the shared ones with the KSA train. Its Borea, SpaceDock and docs steps stay KSA's own |
| `.github/workflows/` | A release workflow per train, triggered by its tag prefix |
| `.github/actions/build-setup/action.yml` | Stamps no version. Every build outside the release scripts and the docs workflow's tag builds is a dev build ([Dev builds](#dev-builds)) |
| `.github/workflows/docs.yml` | Each tag builds its train's snapshot and moves its `latest/`. A game tag also builds that game's HTTP snapshot (see [Docs](#docs)). It stops triggering on bare `v*`. The subpath comes from the trigger, with `/dev/` for `main`, in place of the version's suffix |
| `BUILD.bazel`, `40-build-assets.py`, `73-announcements.py` | Assets per train. The mod archives are `krpc-ksp-v1.0.0.zip` and `krpc-ksa-v0.4.0.zip`, replacing `krpc-0.8.0.zip` and `krpc-ksa-0.3.0.zip`. Announcements are for game releases |
| `tools/release/lib.py` | `TAG = "v" + VERSION` becomes one tag per train |
| `40-build-assets.py`, `doc/src/krpc-development/building.rst`, `doc/src/java.rst` | Drops `krpc-genfiles-<version>.zip`, the Java jar, and the GitHub assets of the PyPI, NuGet and npm packages. `building.rst` points at the genfiles CI artifact, and `java.rst` at the jar on Maven Central |
| `50-release-github.py` | Marks game releases latest, and passes `--latest=false` for client and `krpctools` releases |
| `client/{cpp,cnano}/vcpkg-port/portfile.cmake` | The download URL takes the train's tag and archive name, `cpp-v${VERSION}/krpc-cpp-v${VERSION}.zip` |
| `tools/release/github-changes.tmpl` | Each train's release notes link its own package, in place of one list of every client |
| `client/lua/rockspec.tmpl`, `64-release-lua.py` | The rockspec's source URL is the Lua release's GitHub asset, in place of `s3://krpc/lua/`. The S3 upload and the AWS keys go |
| `experimental/ksa/BUILD.bazel` | The KSA archive gains `krpc.proto` |
| `client/*/BUILD.bazel` | A stub package target per game, and per game a C++ and C-nano stub archive for the release, as a zip ([Borea](#borea)) |
| `69-release-ckan.py` | Waits for `kRPC-v1.0.0.ckan`, named for the CKAN version ([CKAN](#ckan)), not the tag |
| `72-release-spacedock.py`, KSA's `61-release-spacedock.py` | The changelog link goes to the game's frozen docs snapshot ([SpaceDock](#spacedock)) |
| `lib.py`, `30-tag.py`, `mirror.py`, `vcpkg.py`, KSA's `20-borea-listing.py` | Each `git push` authenticates with `GITHUB_TOKEN`, in place of the machine's git setup |
| `tools/release/release-credentials.toml.template` | Loses the AWS keys with the S3 upload, and the note that git pushes use the development git setup. Each channel's credentials leave it as that channel moves into a workflow, and the file goes with the local scripts |

Releases before the split keep their `v*` tags.

## Docs

**Each train has its own section of the site, with a version switcher over that train's
releases.** The trains with sections are the two games, each client and `krpctools`. Pages tied to
no train are unversioned, and describe `main`.

| Section | Switcher | Contents |
| --- | --- | --- |
| `/` | none, built from `main` | Links to each game, client and `krpctools`, with their latest releases. Third-party clients, kRPC development, the client design pages, the client spec and conformance results, the communication protocols, the compatibility table |
| `/ksp/` | KSP releases | Getting started, tutorials, user guides, the service API reference in each language, extending, the KSP changelog |
| `/ksa/` | KSA releases | The same for KSA |
| `/clients/<language>/` | that client's releases | Installing, connecting, the client's own classes, its changelog |
| `/clients/http/` | KSP and KSA releases | The HTTP gateway guide, and the path of each procedure |
| `/tools/` | `krpctools` releases | `clientgen`, `docgen`, `servicedefs`, the `TestServer`, the in-game test framework |

Each section has its own search.

**Each switcher has a snapshot per release, a `latest/` alias and a `dev/` build.** A
`python-v1.4.2` tag builds `/clients/python/v1.4.2/`, and moves `/clients/python/latest/` to it.
Every push to `main` rebuilds each section's `dev/`. `versionadded` and `versionchanged` mark
features within a section. Patch releases get a snapshot too. Releases are infrequent, so a
switcher lists a couple of dozen versions over several years.

**The unversioned pages are for developers**, who need only the current state. Every push to
`main` rebuilds them. Every release does too, to update the latest versions `/` lists. The
conformance results show each client as it stands on `main`.

**The protocol docs are unversioned.** The protocol ships with the servers, but its readers are
client authors working against the latest version. After 1.0 the protocol mostly grows by
addition, and the pages note the protocol version that introduced each part. A breaking change
bumps the protocol version, and is rare after 1.0.

**Every current path redirects to its new place.** The existing snapshots (`/0.5.4/` to
`/0.8.0/`) move into `/ksp/` as `/ksp/v0.5.4/` and so on. `/latest/` and `/dev/` go to
`/ksp/latest/` and `/ksp/dev/`, and `/experimental/ksa/` to `/ksa/latest/`.

* **A page redirects to the page that replaces it**, or to its section's root when no page does.
* **GitHub Pages has no server-side redirects.** Each old path is a stub page with a
  `<meta http-equiv="refresh">` tag and a link to the new page.

**The service API reference belongs to the game.** It is generated from the game's service
definitions, the same source as the stub packages. `/ksp/v1.0.0/` documents exactly what each
`ksp-v1.0.0` stub package contains. A later `docgen` change reaches the reference at the game's
next release.

* **The reference is written in each client's terms, but versioned by the game.** A client release
  that changes how its stubs read can leave a game snapshot out of date. A matrix of client
  against game versions is too complex, and the client APIs are settled at 1.0. The reference
  leaves out client details that may change, which go on the client's section.

**The user guides are on each game's section.** Streams, events, control loops, server-side
functions and object lifetime are explained there, with an example per language in the game's
API. A game-agnostic guide has one source, built into both sections. Its examples are game
specific, and the build swaps them in per game. A game-specific guide exists in that game's tree
only. [docs-website.md](ksa/docs-website.md#mechanics) gives the mechanics.

**A client section covers what does not depend on a game.** That is installing, connecting, the
type mapping, and the client's own classes, such as `Connection`, `Stream` and `Event`, and its
errors. What its examples call is open, in [Client guide examples](#client-guide-examples). A
page that needs a real use links to the user guide of each game.

**The HTTP gateway is listed as a client**, as its users see it. It has no package or train: the
gateway is in `core`, and ships in both mods. Its reference lists the path of each procedure,
generated from a game's services, so it is versioned by the game releases. The switcher lists
both games: `/clients/http/ksp-v1.0.0/`, `ksp-latest/`, `ksp-dev/`, and the same for KSA.

**Links between sections go to `latest/`.** A game page links to `/clients/<language>/latest/`,
and a client page to `/ksp/latest/` and `/ksa/latest/`. Each game snapshot states the minimum
client versions its stubs require.

| Today | Moves to |
| --- | --- |
| Getting started, tutorials, user guides | each game section |
| Client guides: install, connect, the client's classes | `/clients/<language>/` |
| Client guides: worked examples of streams, events and server-side functions | `/clients/<language>/` in game tabs (option A), or the user guides on each game section (option B) |
| HTTP guide | `/clients/http/` |
| Service API reference | each game section |
| Extending | each game section, as [docs-website.md](ksa/docs-website.md) plans |
| `krpctools` | `/tools/` |
| Communication protocols, client spec, client design | `/` |
| Third-party clients | `/` |
| kRPC development | `/` |

**Rejected: one site per game with client pages refreshed in place.** A game snapshot's switcher
shows the game version, and its client pages a newer client version. Each client release would have
to rewrite every game snapshot, or leave the older ones stale.

### Client guide examples

**Open: what the client guides' examples call.** The guides are written as game agnostic, but
their examples are not. 29 of the 33 Python guide examples call `SpaceCenter`, nearly all through
`active_vessel`, and the other clients match. Only the connecting examples call no game. A client
section is versioned by the client, so a game API in it is frozen at the client's release.

| | A) Per-game tabs | B) `KRPC` and `StdLib` only |
| --- | --- | --- |
| Examples | One per game, kept to equivalents: `SpaceCenter.ActiveVessel` beside `KSA.ActiveVehicle`, a vessel's parts, mass and position | Calls to the two core services, which every game ships |
| Reads | A real use, in the reader's game | Correct in every game, but contrived. Few values change over time without a game |
| Game agnostic | No. The client section shows each game's API | Yes |
| Staleness | A game API break leaves older client snapshots wrong. The basic vessel API is unlikely to change | None. A break in `KRPC` or `StdLib` is a major release of every client |
| Tested by | In-game runs of both games at each client release | `TestServer`, with no game |
| Files | Game tabs inside the language tabs, about 460 example files for the current set | About 230, as today |
| Worked examples | Stay in the client guides | Move to the user guides on each game section |

**B covers most of each guide.** `StdLib` is the cleaner interface to show, but it has only static
procedures and structs. `KRPC` adds the classes and the values that change.

| Guide section | Under B |
| --- | --- |
| Calling remote procedures | `StdLib.Sqrt`, `KRPC.GetStatus` |
| Handling errors | `StdLib.VectorNormalize` of a zero vector throws `ArgumentException` |
| Values | Tuples through `StdLib.VectorAdd`, structs such as `KRPC.ClientInfo` and `StdLib.ColorRGB` |
| Remote objects, calling methods | `KRPC.Expression`, built by its static methods, and `KRPC.Type` |
| Streaming data | The statistics in `KRPC.GetStatus`, `KRPC.Paused`, `KRPC.Clients` |
| Server-side functions | `StdLib` math over a `KRPC` value |
| Events, threading | A change to `KRPC.Paused` or to the client count |

**B has three gaps.** Neither service has a flags enumeration, a settable property on an object,
or an instance method. Each gap takes an unrun `code-block`, a small real member in `KRPC`, or a
link to the user guides.

## Mod channels

Each game's mod archive is attached to its GitHub release, and other channels take it from there:

| Game | Channel | How it gets a release | Keyed on |
| --- | --- | --- | --- |
| KSP | SpaceDock, [mod 69](https://spacedock.info/mod/69/kRPC) | `72-release-spacedock.py` uploads the archive | the upload |
| KSP | CKAN | The NetKAN bot indexes the GitHub release. `69-release-ckan.py` waits for it | the tag and an asset pattern |
| KSP | KSP-AVC | The in-game checker reads `kRPC.version` from the archive and from KSP-AVC online | `VERSION` in the file |
| KSA | SpaceDock, [mod 4747](https://spacedock.info/mod/4747/kRPC) | `61-release-spacedock.py` uploads the archive | the upload |
| KSA | Borea | The content-index watcher stamps the GitHub release ([borea.md](ksa/borea.md)). `62-check-borea.py` waits for it | the tag prefix and the archive's name |

CKAN and Borea read the GitHub releases of `krpc/krpc`, which after the split carry every train's
tags. Each needs a filter that picks its game's releases, and its mod archive among the assets.
SpaceDock keeps one mod per game, so it needs neither.

### SpaceDock

* **Both games upload the bare version**, `1.0.0`, as today, so each mod page keeps one style.
  CKAN indexes from GitHub, so it does not read this version.
* **The changelog link moves with the docs.** KSP links
  `https://krpc.github.io/krpc/<version>/changelog.html`, and KSA `/experimental/ksa/changelog.html`.
  They become `/ksp/v1.0.0/changelog.html` and `/ksa/v0.4.0/changelog.html`, the frozen snapshot of
  the release. Each step checks the page exists before uploading, so a release whose docs failed to
  publish stops there.
* **The upload moves into the game's release workflow**, with the account's username and
  password ([Releasing](#releasing)). Its email to followers cannot be recalled, so it runs only
  after the `release` environment's approval.

### CKAN

The KSP train's new tag and archive names break the CKAN indexing. The
[NetKAN entry](https://github.com/KSP-CKAN/NetKAN/blob/master/NetKAN/kRPC.netkan) needs a pull
request to KSP-CKAN/NetKAN, merged before the first `ksp-v` release:

```json
"$kref": "#/ckan/github/krpc/krpc/asset_match/^krpc-ksp-v[0-9]+\\.[0-9]+\\.[0-9]+\\.zip$",
"x_netkan_version_edit": "^ksp-(?<version>v.+)$",
```

* **The current `asset_match` misses the new archive.** `krpc-[0-9]+\.[0-9]+\.[0-9]+\.zip` needs a
  digit after `krpc-`. The indexer skips a release with no matching asset, so it would never index a
  `ksp-v` release.
* **The new pattern is anchored.** The old one would match a Lua `krpc-1.0.0.zip` on a client
  release. Neither `krpc-ksa-v` archives nor client archives match the new one.
* **The version needs its prefix stripped.** CKAN versions the mod from the tag, and takes only the
  KSP compatibility range from the `.version` file (`$vref: ksp-avc`). CKAN compares versions
  Debian-style, and `ksp-v1.0.0` sorts below `v0.7.0`, so CKAN would never offer the upgrade. The
  edit keeps the series going as `v1.0.0`.
* **`version_from_asset` does not help.** It gives `1.0.0`, which also sorts below `v0.7.0`.
* **Rejected: indexing from SpaceDock**, `#/ckan/spacedock/69`. Mod 69 holds only KSP releases, so
  no asset pattern is needed. The bare SpaceDock version `1.0.0` sorts below `v0.7.0`, so it still
  needs a version edit. CKAN would then wait on the SpaceDock upload, the last publish step.

### KSP-AVC

`kRPC.version`, generated in `BUILD.bazel`:

* **`VERSION` and the `ksp-avc.cybutek.net` URL do not depend on the tag.** The manual bump on
  KSP-AVC online stays.
* **`DOWNLOAD` becomes the SpaceDock page**, `https://spacedock.info/mod/69/kRPC`, which always
  shows the newest KSP release. `releases/latest` resolved to `v0.7.0`, and after the split it
  can be any train's release. The fix needs no change at the split, and ships with 1.0 (PR #1415).
* **KSP-AVC online needs the same link.** The version file KSP-AVC fetches from `URL` has its
  own `DOWNLOAD`. The entry there was updated by hand on 2026-11-24.

### Borea

The [listing](https://github.com/KSAModding/content-index/blob/main/listings/kRPC.toml) already
filters with `tag_prefix = "ksa-v"`, so the KSP and client tags never reach the watcher. The
watcher stamps each `ksa-v*` release with the bounds the listing has at the time.

* **The watcher picks the archive by name only when a release has several zips.** With one zip it
  takes that one. With several, it takes `krpc.zip`, `krpc-0.4.0.zip` or `krpc_0.4.0.zip`, named
  after the listing id. With a tag prefix it also takes `<id>-<tag>.zip`, the tag in full, which
  is `krpc-ksa-v0.4.0.zip`. Otherwise it stamps nothing (`_universal` in content-index-releases
  `tools/hosts.py`). Zips named `<archive>-<platform>.zip` are left out of the pick, as platform
  archives.
* **The full-tag candidate was our proposal**,
  [content-manager-design#133](https://github.com/KSAModding/content-manager-design/discussions/133).
  It landed on 2026-11-26 in the watcher (content-index-releases #195) and in Borea's listing
  editor (Borea #1311, released in Borea 0.7.2). It needs no listing change.
* **The C++ and C-nano stub archives stay zips.** A KSA release attaches them for the vcpkg
  ports. The mod archive is the one full-tag match, so the extra zips leave the pick
  unambiguous.
* **The bounds update before each release stays.** `20-borea-listing.py` opens a content-index
  pull request that sets `game_min` and the StarMap `min`. It runs from a fork on the account of
  `GITHUB_TOKEN`, and merges itself.
* **The listing's docs links move with the docs.** `homepage` and the description link
  `/experimental/ksa/`, and become `/ksa/latest/`. A pull request to content-index makes the
  change once `/ksa/latest/` is live, and the redirect covers the links until then.

## Before the split

**1.0 settles each interface whose change forces trains to release together.** After the split,
two kinds of change cost a release of most trains:

| Change | Cost after the split |
| --- | --- |
| A protocol version bump, or a break in the `KRPC` or `StdLib` service | A major release of every client and both games |
| A change to the interface between generated stubs and a client runtime | A major release of that client, and new stubs from both games |
| A break in what the HTTP gateway returns | A major release of both games |

So 1.0 holds the work that fixes these interfaces, and the work it depends on, such as cleanup
before the synchronization work. An addition negotiated in the handshake, or work inside one train,
follows the split on that train. [RELEASE_PLAN.md](../RELEASE_PLAN.md) lists the work.

## Versions at the split

| Train | First version |
| --- | --- |
| Each client, and `krpctools` | `1.0.0` |
| KSP, and the KSP stub packages | `1.0.0` |
| KSA, and the KSA stub packages | the next `0.x` after the last prototype release |

* **kRPC 1.0 is the first release of the KSP train, each client and `krpctools`**, released
  together from one commit.
* **KSA keeps its own schedule.** It may release on the prototype tooling before the split, as KSA
  updates often. Its first release after the split needs no kRPC 1.0 release beside it. The KSA
  stub packages take client `1.0.0` or later.
* **The split leaves `core` as it is**, at assembly version 1.0.0, with no tags.

## Phases

Each phase is one `krpc` pull request unless it says otherwise. Each one merges on its own. Until
the first train release, the `v*` release and KSA's prototype tooling keep working.

| # | Phase | Needs | State |
| --- | --- | --- | --- |
| 1 | [One version per train](#1-one-version-per-train) | none | merged, PR #1424 |
| 2 | [Changelogs per train](#2-changelogs-per-train) | 1 | open |
| 3 | [Release tooling per train](#3-release-tooling-per-train) | 1, 2 | open |
| 4 | [Release workflows](#4-release-workflows) | 3 | open |
| 5 | [Stub packages](#5-stub-packages) | 1 | open |
| 6 | [KSA on the shared tooling](#6-ksa-on-the-shared-tooling) | 3, 5 | open |
| 7 | [Docs sections per train](#7-docs-sections-per-train) | 1, 3 | open |
| 8 | [First train releases](#8-first-train-releases) | all | open |

Phases 5 and 7 are the largest. Both can run beside 2 to 4 once 1 has merged.

Two changes sit outside the phases, and both are done. The KSP-AVC `DOWNLOAD` link
([KSP-AVC](#ksp-avc)) merged as PR #1415, and ships with 1.0. The milestone rules left the `krpc`
`CLAUDE.md` ([Planning without milestones](#planning-without-milestones)) by a direct push to
`main`.

### 1. One version per train

* `config.bzl` holds one version per train, in a `versions` dict keyed by the tag prefix (`ksp`,
  `python`, ..., `krpctools`, `ksa`), as in [Dev builds](#dev-builds). A flat
  `ksp_version` would read as the game's version, beside `ksp_version_max`, and `python_version`
  is the name of a derived form. The derived forms (`python_version`, `nuget_version`,
  `lua_version`, `npm_version`, ...) are functions of a version. KSA's `mod_version` moves into
  `versions`, and a `vx.y.z` release leaves it out. `core_version` stays, fixed at 1.0.0, and the
  release steps that bumped it go.
* `tools/version.py`, in place of `tools/krpc-version.sh`, takes the train.
* Each build rule reads its own train's version: the client packages, the KSP mod archive and
  `kRPC.version`, `krpctools`, the assembly versions.
* A repository rule gives the release switch, and `build-setup` stamps no version. Every package
  gains a `VERSION.txt` with the commit, from the workspace status.
* Every train but KSA starts at 1.0.0, and KSA at 0.4.0.
* `core` leaves `COMPONENTS`, and `core/CHANGELOG.md` merges into `server/CHANGELOG.md`.
  `changelog-hints` drops its `core` hint. The `krpc` `CLAUDE.md` changelog rules say where a
  `core` entry goes, for each game.
* KSA's entries move to fragments, under `## experimental/ksa`, a component outside `COMPONENTS`
  that a fragment can name. The KSP fold takes its own sections out of each fragment, and deletes
  a fragment once it is empty. KSA's `01-prepare.py` folds the KSA sections, and `update-ksa.py`
  writes its "Support KSA" entry in a fragment. The hints count `experimental/ksa/server/` and
  `service/` towards the component, and a fragment change that only removes lines as a fold.
* `tools/buildenv` drops its changelog and `VERSION.txt`.
* Until phase 3, a `vx.y.z` release takes every train at the version of the `ksp` train.
  `02-bump-version.py` sets them, and `10-preflight.py` fails when they differ.

### 2. Changelogs per train

* `changelog.py` maps each component to its train.
* `01-fold-changelogs.py` takes the train, and folds only that train's sections out of each
  fragment. Phase 1 already leaves the KSA sections in place.
* The release notes and the docs changelog page list one train's components.
* The root `CHANGELOG.md` groups its links by train.

### 3. Release tooling per train

The rows of the area table in [Releasing](#releasing), except the workflows, the docs and the stub
archives:

* `lib.py` gives a tag per train (`ksp-v1.0.0`, `python-v1.0.0`, ...) in place of `TAG`.
* The shared steps (`02-bump-version.py`, `10-preflight.py`, `20-build-and-test.py`,
  `30-tag.py`, `50-release-github.py`) take the train. Each publish step (`60` to `72`) runs for its
  train only.
* Release titles name the train, as in [Version strings](#version-strings). Each release's notes
  link its own package (`github-changes.tmpl`), and announcements are for game releases.
* Asset names carry `v`: `krpc-ksp-v1.0.0.zip`, and each client's archive on its own release.
* Releases attach only the assets in [Release trains](#release-trains). genfiles and the Java jar
  stay CI artifacts, and `building.rst` and `java.rst` point at them.
* The Lua source archive moves from S3 to the Lua release. The rockspec points at it, and the AWS
  keys leave `release-credentials.toml.template`.
* `50-release-github.py` marks game releases latest. Client and `krpctools` releases keep
  `--latest=false`.
* The vcpkg portfiles download from the train's tag and archive name.
* The KSA archive ships `krpc.proto`.
* `69-release-ckan.py` waits for `kRPC-v1.0.0.ckan`.
* Every `git push` authenticates with `GITHUB_TOKEN`, as `gh` does.
* `Release-Guide.md` describes a release per train.

### 4. Release workflows

A release workflow per tag prefix, from a `release` environment that requires approval. Possibly
three pull requests:

| Part | Channels |
| --- | --- |
| a | PyPI (Python, `krpctools`) and NuGet, with trusted publishing |
| b | Maven Central, LuaRocks, vcpkg, Arduino, npm (staged, approved by hand) |
| c | KSP: GitHub, SpaceDock, then the wait for CKAN. KSA: GitHub, SpaceDock. KSA's Borea and docs steps move with phase 6 |

* Part a registers a trusted publisher for `krpc`, `krpctools` and `KRPC.Client`, each bound to its
  own workflow.
* `CI-Guide.md` describes the workflows. The local scripts stay runnable until each workflow has
  made a release, and `release-credentials.toml.template` goes with them.

### 5. Stub packages

* Rulings first: the package names in [Package names](#package-names), and the stub-only revision
  (see [Client major versions](#client-major-versions)).
* The generated KSP stubs move out of each client package into a KSP stub package, with its
  dependency range on the client. One pull request per language, Python first.
* The lower bound is the client's latest release when the game is tagged. The release tooling
  fills it in.
* Python's `krpc.connect()` picks the client type from the installed stub package. To check: a
  static return type that follows the installed package, such as `KSPClient | KSAClient` with
  one import unresolved, so a script still type checks with no client type.
* The build makes every stub package, and a C++ and C-nano stub archive per game as a zip. The
  client packages keep bundling the KSP stubs until the split.
* `krpc-arduino-ksp` and `krpc-arduino-ksa` are created, each with its generated code committed.
* The docs install steps name the stub package.

### 6. KSA on the shared tooling

* `experimental/ksa/tools/release/` uses the shared fold, tag and GitHub steps with the KSA train,
  and keeps its Borea, SpaceDock and docs steps.
* `client_version` in `experimental/ksa/config.bzl` goes. The KSA stub packages take their lower
  bounds as the KSP ones do.
* The KSA release publishes the KSA stub packages. The KSA archive keeps `KSA.proto`.
* The version strings in [Inconsistencies today](#inconsistencies-today) gain their `v`.

### 7. Docs sections per train

The sections in [Docs](#docs), and the mechanics in [docs-website.md](ksa/docs-website.md#mechanics).
Several pull requests:

* The unversioned pages, built from `main` and on every release: links to each train's latest
  release, third-party clients, kRPC development, the client design pages, the client spec and
  conformance results, the communication protocols and the compatibility table.
* `/ksp/` and `/ksa/`, with the user guides and the API reference on each. A game-agnostic guide
  has one source, and the build swaps in each game's examples. Each snapshot states the minimum
  client versions its stubs require.
* `/clients/<language>/` and `/tools/`, a snapshot per release.
* The client guide examples, as the option chosen in
  [Client guide examples](#client-guide-examples).
* `/clients/http/`, a snapshot per game release: `ksp-v1.0.0/`, `ksp-latest/`, `ksp-dev/`, and the
  same for KSA.
* A `latest/` alias and a `dev/` build in each section, and a search per section. Links between
  sections go to `latest/`.
* The existing snapshots move into `/ksp/` and gain their `v`, as `/ksp/v0.5.4/` and so on. Each
  current path, `/latest/`, `/dev/` and `/experimental/ksa/` included, gets a redirect page.
* `docs.yml` triggers per tag prefix, and stops on bare `v*`. It takes the subpath from the
  trigger, as a dev build no longer has one `version` to read the suffix from.
* `72-release-spacedock.py` and KSA's `61-release-spacedock.py` link the release's frozen
  changelog page, and check it exists before uploading.
* Once `/ksa/latest/` is live, a pull request to content-index pointing the Borea listing's
  `homepage` and description links at it. It is public, so it waits for approval.

### 8. First train releases

* A pull request to KSP-CKAN/NetKAN with the new `asset_match` and version edit, merged before the
  first `ksp-v` release. It is public, so it waits for approval.
* A pending trusted publisher on PyPI and NuGet for each new stub package, bound to its game's
  workflow, before that game's first upload.
* kRPC 1.0: `ksp-v1.0.0` and the 1.0.0 release of each client and `krpctools`, from one commit,
  once the work in [Before the split](#before-the-split) is in. The clients publish first, so the
  stub packages' lower bounds name published versions.
* The client packages stop bundling the KSP stubs, and `ksp-v1.0.0` publishes the stub packages.
* `krpc-arduino-ksp` registered with the Arduino Library Manager, a public step that waits for
  approval.
* KSA's first release after the split, on its own schedule, at the next `0.x`. It comes after kRPC
  1.0, as its stub packages need client `1.0.0`. `krpc-arduino-ksa` is registered for it.
* The first KSA release with the `krpc-ksa-v` archive name, and the C++ and C-nano stub zips
  beside it. `62-check-borea.py` confirms the watcher stamps the mod archive ([Borea](#borea)).
