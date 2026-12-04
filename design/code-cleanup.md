# Code cleanup sweep

**Status:** in progress. Wave 1 (`core`) is merged: the pilot and units 1 and 2 as #1439 to #1441
(2026-11-30), units 3 to 6 as #1445 to #1448 (2026-12-01), after the performance PRs #1442 to
#1444. Wave 2, the KSP and KSA servers, is merged as #1451 and #1452 (2026-12-02). No
`release/0.8` is cut (ruled 2026-12-04): KSA releases from `main`. Later units are picked up between
features.

A component-by-component pass over the `krpc` tree to remove the code smell built up by recent,
largely agent-written work. It is a quality sweep: no behavior changes, no API changes and no bug
fixes. It follows the shape of the [TODO / FIXME sweep](todo-fixme-sweep.md): a catalog of
findings per area, a disposition for each, and small PRs merged one at a time.

## Problem

Since 2026-09-01 the tree took about 1,580 commits, adding 494k lines and removing 163k. Most of
it went through `/code-review`, which hunts correctness bugs, and rarely through `/simplify`, which
hunts duplication, dead code and wrong abstraction. The smell that review style leaves is
predictable:

 * Near-copies of a helper, written in place of extending it.
 * Dead code left behind by a rewrite: members, parameters, fallbacks, settings, tests.
 * Defensive code for states that cannot occur, and swallowed exceptions.
 * Flags and special cases that patch a structure in place of fixing it.
 * Pass-through wrappers, and interfaces with one implementation and no test seam.
 * Sibling files that solve the same problem in different ways.
 * Comments that restate the code, narrate its history, or run a paragraph over one line.

The tree holds about 400k lines of source in six languages:

| Area | Lines | Safety net |
| --- | ---: | --- |
| `core/src` | 34k | `//core:test`, then every server and client test |
| `server/src` | 4k | Service definitions, goldens, the `//:krpc` build, in-game tests and a smoke test of the server window; it has no unit tests |
| `service/SpaceCenter` | 64k | in-game tests |
| Other services (13) | 32k | in-game tests, with mods |
| `client/*` (7 clients + conformance + http) | 93k | conformance suite, native tests |
| `tools/krpctools` (incl. `game`) | 24k | goldens, `krpctools` tests |
| `tools/build`, `release`, `deps`, `TestServer` | 15k | `//:test`, gates |
| `experimental/ksa` | 32k | KSA tests |

## Rules

| # | Rule | Why |
| --- | --- | --- |
| 1 | **Behavior is preserved.** Each unit names an invariant, checked against a baseline taken before the first commit (see [Invariants](#invariants)). | Makes a large refactor reviewable without re-deriving behavior. |
| 2 | **A bug found is recorded, not fixed, in the cleanup commits.** It goes in the matching `issues/` file (`client-<lang>-defects.md`, a service issue) or a new one, or an `expected-failures.txt` line. The user rules which to fix in the unit's branch: each after the cleanup commits, in a commit of its own with a test that fails before it and its changelog entry. The rest wait for a PR of their own. | Keeps the cleanup commits free of behavior change. |
| 3 | **An API smell is recorded, not fixed.** The documented API is what the docs site documents: a public member it does not document was never meant for third parties, and may go. Public RPCs, the wire format, generated client code and client runtime API go to [client-breaking-fixes-before-1-0.md](../issues/client-breaking-fixes-before-1-0.md) or a new issue, for the 1.0 rulings. | Breaking changes are release-gated. |
| 4 | **Test before restructuring.** Code to be restructured that no test exercises gets a test first, in its own commit, passing on the unchanged code. | The tests are the safety net only where they reach. |
| 5 | **Prefer, in order: delete, reuse an existing helper, move to the right layer, rename, restructure.** A new abstraction needs two users today. | Stops the cleanup adding its own smell. |
| 6 | **Judge a change by maintainability, not line count.** Most cleanups shrink the code, and the findings file records each unit's line count as a signal. A change that adds lines is right when it reads better, such as a long method split in two or an explicit branch in place of a clever one. | Line count is a proxy, and chasing it gives dense code. |
| 7 | **Formatting stays with the formatters.** No hand reformatting, no renames for taste. | Diff noise hides the real changes. |
| 8 | **Clean code as it is now, even where a planned design rewrites it.** At unit start, check `RELEASE_PLAN.md` and the unmerged branches. A cleanup that changes code a design doc describes updates the doc; an unmerged branch rebases onto the cleanup. | A planned rewrite may be late or change, and the design docs are cheap to update. |
| 9 | **Stay inside the design pages.** A cleanup that contradicts `doc/src/client-design*` is a proposed change to the page, raised with the user. | The pages record decisions an audit can mistake for smell. |
| 10 | **Mind the target framework.** KSP code builds for net472 on Mono. A "simpler" modern API must exist there. | Agent suggestions default to current .NET. |

### Invariants

| Unit kind | Invariant against the baseline |
| --- | --- |
| `core` | Unit tests pass; `<assembly>.json` service definitions (from `service/build.bzl`) byte-identical for every service; clientgen and docgen goldens unchanged |
| `server` | No unit tests exist. Service definitions byte-identical, goldens unchanged, `//:krpc` builds; the in-game tests that reach the changed code pass, and the server window passes a smoke test by hand |
| A service | Its `<assembly>.json` byte-identical; the in-game test files covering the touched code pass |
| `krpctools` | Goldens unchanged (`bazel run //:update-goldens` leaves no diff); `//doc:html` output unchanged for the API pages |
| A client | Its `:conformance` and native tests pass; its generated code for the real services unchanged |
| Tooling | `//:test` passes; a tool's output on a fixed input unchanged where it has one |

## Smell catalog

The audit rubric. Each finding carries a category, `file:line`, a proposed fix, a rough line count
removed, and a risk: **mechanical**, **structural** or **api** (rule 3).

| Category | Signals | Typical fix |
| --- | --- | --- |
| Dead code | Unused members, parameters, settings, branches, fallbacks; tests of removed behavior | Delete |
| Duplication | Near-copies in one file or across siblings; a variant of an existing helper | Extend the helper, delete the copy |
| Bypassed mechanism | Hand-written equality, `FieldInfo`/`MethodInfo`, `ReadTag` outside `Encoder`, per-language equivalents | Use `Equatable`/`Hash`, `Accessor`/`ModAPI`, `Encoder` |
| Wrong altitude | A flag or special case patching a caller; logic in the wrong layer | Fix the structure ("Fix the cause") |
| Defensive noise | Null checks for impossible states, catch-and-ignore, validation repeated at each layer | Validate once at the boundary |
| Indirection | One-use wrappers, pass-through layers, interfaces with one implementation | Inline |
| Inconsistency | Siblings solving one problem differently, naming drift | Pick the better one, apply to both |
| Oversize | Methods over ~60 lines, files over ~800 lines mixing concerns, long parameter lists | Split along the concerns |
| Comment smell | Restates the code, history, paragraph over a line, anthropomorphism, emdashes | Rewrite to the *Code comments* rules, or delete |
| Test smell | Duplicate tests, native tests duplicating conformance, wall-clock sleeps | After the code, in its own PR |
| Build smell | Unused deps in `BUILD.bazel` or `.csproj`, visibility wider than its users | Trim |

**Reflection hides users.** A member that looks dead may be found by name: `[KRPC*]` attributes
read by the scanner, Unity messages (`Awake`, `Update`), `ModAPI` bindings, clientgen templates,
KSA's assembly scanning, Python `getattr`. The verify step checks each dead-code finding against
these.

## Units and order

Bottom-up by dependency, so each audit sees the cleaned helpers below it. A unit is 2k to 8k
lines, small enough for one audit and one reviewable PR. Large areas split at audit time along
their folders.

| | Wave | Unit | Notes |
| --- | --- | --- | --- |
| ✅ | 0 | Pilot: `core/src/Utils`, `IO`, `Configuration.cs` (~4.7k) | Smallest well-tested unit; tunes the process |
| ✅ | 1 | `core/src/Server`: HTTP and WebSockets | Takes in [shared-http-parsing.md](../issues/shared-http-parsing.md) |
| ✅ | 1 | `core/src/Server`: TCP, LocalSocket, SerialIO, Message, ProtocolBuffers, base classes | |
| ✅ | 1 | `core/src/Service`: Scanner, `TypeUtils`, `TypeSpec`, messages | Invariant: every `<assembly>.json` |
| ✅ | 1 | `core/src/Service`: `KRPC` service, `Expression`, streams, events | High churn: `KRPC.cs` 31 commits, `Expression.cs` 20 |
| ✅ | 1 | `core/src/Core.cs`, `CallWait`, `FrameBudget` | Tick control rewrites the update loop: update its design docs (rule 8) |
| ✅ | 2 | `server/src` | Branch `cleanup-server`: the cleanup, six moves into `core`, then four bug fixes (ruled); 1093 in-game tests pass, and the server window passed a smoke test by hand. [Findings](../analysis/code-cleanup/server.md); merged as #1451 (2026-12-02) |
| ✅ | 2 | `experimental/ksa` server | Branch `cleanup-ksa-server`: the cleanup, the client-owned objects and the connection prompt moved into `core` for both games, then four ruled bug fixes, with the unreadable settings file redesigned as a window prompt. Verified in both games, by tests and by hand. [Findings](../analysis/code-cleanup/ksa-server.md); merged as #1452 (2026-12-02) |
| ⬜ | 3 | `tools/krpctools` clientgen, docgen, servicedefs | Goldens; the inheritance stack rebases onto it (rule 8) |
| ⬜ | 3 | `tools/TestServer` | |
| ⬜ | 4 | One unit per client: Python, C#, JavaScript, C++, Java, C-nano, Lua | Read the client's design page and `*-defects.md` issue first |
| ⬜ | 4 | `client/conformance` and `client/http` | After the clients |
| ⬜ | 5 | `service/SpaceCenter`, about eight units by folder | In-game tests per unit; ask before each run |
| ⬜ | 5 | MechJeb, UI, Drawing | One unit each |
| ⬜ | 5 | The other ten services, in two units | Mod sets group the in-game runs |
| ⬜ | 6 | `experimental/ksa` services, `tools/build`, `tools/release`, `tools/deps`, `tools/krpctools/game`, `doc/src/scripts` | |

Wave 1 goes in order, one PR at a time, as every later unit builds on `core`. From wave 3 on,
units are independent leaves off `main`: several slots can audit and fix at once, and their PRs
queue together.

The sweep runs between features, one unit at a time. A unit is audited and fixed in one go, so
its findings do not go stale against a moving `main`. Each PR is small: one unit, or less when
a unit's fixes split cleanly.

### Before the `release/0.8` cut

The cut was dropped on 2026-12-04, so the ordering below no longer constrains anything. Ruled
2026-11-30. `release/0.8` carries what KSA needs for 0.8 clients: `core/`,
`experimental/ksa/`, clientgen and the protocol. Cleanup there after the cut would conflict when
the branch merges forward at 1.0. So the pilot and all of wave 1 (`core`) land on `main` before
the cut, and `core` then matches on both branches. The cut, and with it the first 1.0 break, waits
for them. Each unit stacks on the one before and goes up one at a time.

| | # | Unit | Lines | Branch | Status |
| --- | --- | --- | ---: | --- | --- |
| ✅ | 0 | Pilot: `core/src/Utils`, `Configuration.cs`, the `KRPC.Scheduling` and `KRPC.Mods` moves | 2.8k | `cleanup-core-utils` | Merged as #1439 (2026-11-30), 13 commits; in game 514 of 518 passed (one known SCANsat flake, passed on rerun) on every `ModAPI` integration and server side functions |
| ✅ | 1 | `Server/HTTP`, `Server/WebSockets`, with [shared-http-parsing.md](../issues/shared-http-parsing.md) | 3.5k | `cleanup-core-server-http` | Merged as #1440 (2026-11-30), 28 commits, two rounds of rulings; 110 in-game tests pass |
| ✅ | 2 | The other transports and the top-level `Server` files; fix the unbounded handshake read in `Message.Connection` (B5 of [core-server-http-defects.md](../issues/core-server-http-defects.md)) and share the `HalfClose` fallback (D7 of unit 1) | 6.6k | `cleanup-core-server-transports` | Merged as #1441 (2026-11-30), 24 commits: the cleanup, then eleven of its thirteen bugs fixed (ruled); 710 in-game tests pass |
| ✅ | 3 | `Service`: Scanner, Messages, Attributes, `TypeUtils` and the top-level files | 8.0k | `cleanup-core-service` | Merged as #1445 (2026-12-01), 29 commits: the cleanup, then eleven of its fourteen bugs fixed (ruled); 753 in-game tests pass |
| ✅ | 4 | `Service/KRPC`: the expression builder, with B4 of unit 3 (one value walker) | 6.7k | `cleanup-core-service-expression` | Merged as #1446 (2026-12-01), 26 commits, no behavior change; 753 in-game tests pass |
| ✅ | 5 | `Service/KRPC`: the `KRPC` service, with D6, F17, G9 of unit 3 and E7 of unit 4 for `Type.cs` and `KRPC.cs` | 1.8k | `cleanup-core-service-krpc` | Merged as #1447 (2026-12-01), 12 commits: the cleanup, then two bug fixes (ruled) and a client fix review asked for; 753 in-game tests pass |
| ✅ | 6 | `Core.cs`, `CallWait`, `FrameBudget`, with F7 of unit 2 and the origins downcasts of unit 1; tick control rewrites it, so its design docs follow (rule 8) | 1.5k | `cleanup-core-core` | Merged as #1448 (2026-12-01), 19 commits: the cleanup, then three bug fixes (ruled); 765 in-game tests pass |

### KSP-only stack

KSP-only code is not on `release/0.8`, so it can run before or after the cut, on top of wave 1.
UI, Drawing and InfernalRobotics are cleaned as they are, and the inheritance stack rebases onto
them (rule 8).

| | # | Unit | Lines |
| --- | --- | --- | ---: |
| ✅ | 1 | `server/src`, merged as #1451 | 4.1k |
| ⬜ | 2 | SpaceCenter `AutoPilot/` | 4.1k |
| ⬜ | 3 | SpaceCenter `ExtensionMethods/`, `ExternalAPI/`, `Lifetime/` | 4.7k |
| ⬜ | 4-5 | SpaceCenter `Services/Parts/`, two units | 11.7k |
| ⬜ | 6-8 | SpaceCenter `Services/`, the rest, about three units | 17k |
| ⬜ | 9 | MechJeb | 6.4k |
| ⬜ | 10-11 | KAC, KER, RemoteTech, ScanSat, Trajectories, DockingCamera, LiDAR, RasterPropMonitor, Debug, two units | 12k |
| ⬜ | 12-13 | UI; Drawing and InfernalRobotics | 8.6k |

## Per-unit procedure

| Step | What | Output |
| --- | --- | --- |
| 1. Prepare | Branch `cleanup-<unit>` off `main`. List unmerged branches and `RELEASE_PLAN.md` rows touching the unit; note the design docs a cleanup must update (rule 8). Read the unit's open issues. Take the invariant baseline. | Header of the findings file |
| 2. Audit | Read-only. Reviewers over the unit, one per ~1.5k lines, each with the rubric and the `krpc/CLAUDE.md` *Code* and *Code comments* rules. One more reviewer reads the unit's file list and public members whole, for duplication across files that per-file reviewers miss. | Raw findings |
| 3. Verify | Each finding checked against the code by a reviewer that did not raise it: is it real, is the member reached by reflection (above), does a design page or a comment explain it. | `analysis/code-cleanup/<unit>.md` |
| 4. Rule | Mechanical findings proceed. The user rules on structural and api ones. | Disposition per finding |
| 5. Fix | Tests first (rule 4). Then one commit per category, or per finding when structural. Targeted tests after each commit. | Commits |
| 6. Check | Invariants against the baseline. `/simplify` and `/code-review` on the branch diff. In-game tests for KSP-facing units, asked for each time. `tools/gates.py`. | Green gates |
| 7. Docs | The *Keeping the docs current* table, chiefly the client design pages that name internals. | Doc edits in the same commits |
| 8. PR | Labels `enhancement` plus components. No changelog fragment: removing or narrowing an undocumented public member is no user-facing change. Record the PR here and in the findings file. | PR |

**Findings file.** Each finding ends as **fixed** (PR), **deferred** (issue or expected failure)
or **rejected** (reason). Rejected findings stay listed, so the next audit does not raise them
again. Code whose reason an audit missed gets a short comment saying it.

**Tooling.** `/simplify` and `/code-review` review a diff, so they serve step 6. The audit (steps
2 and 3) needs its own fixed prompt, so each slot runs the same rubric. Phase 0 puts the rubric
and the procedure in a `cleanup-audit` skill under `~/.claude/skills/`, beside `update-ksa`.
Optional aids, run from the scratchpad and never gates: the C# unused-member analyzers
(`IDE0051`, `IDE0052`) in a one-off `dotnet build`, `vulture` for Python, `jscpd` for
duplication across languages, and `git log` churn to rank files.

## Pilot notes

From the [core utilities pilot](../analysis/code-cleanup/core-utils.md) (#1439):

 * **Yield.** Three audit reviewers on 2.8k lines raised about 35 findings. The verify step
   dropped few, and the user ruled on four. Source shrank by 160 lines.
 * **Review catches what the fixes add.** `/simplify` found closures allocating on per-frame UI
   paths. `/code-review` found a changed log message.
 * **Log text is behavior** under rule 1. A general fix that rewords a warning is a change.
 * **Check that the invariant compares something.** The first service definition check matched
   no files and passed. The skill carries a script that counts what it compares.
 * **Undocumented public members are not API.** They were never meant for third parties, so
   removing one takes no changelog entry (ruled 2026-11-30).

From [unit 1](../analysis/code-cleanup/core-server-http.md) (#1440), HTTP and WebSockets:

 * **Yield.** Four reviewers on 3.5k lines raised about 50 findings; the user ruled on seven,
   all accepted. Source shrank by 130 lines while a shared HTTP layer was added.
 * **A merged issue brings behavior changes.** Pin the current behavior with tests first, then
   change it in its own commit, so the diff of the tests shows each change.
 * **Check the in-game invariant through the doc examples.** The JavaScript examples reach the
   WebSockets server and `index/LaunchHTTP` the HTTP server; run them with `-n 12`.
 * **The gates can fail on the network.** `test_unknown_host` times out when the DNS server
   takes over 10 s to refuse `krpc.invalid`.
 * **Show the user what review skipped.** The first pass skipped suggestions that changed pinned
   behavior. Shown with a recommendation each, the user took all five and five of six bugs, a
   second round of 14 commits.
 * **Each changelog entry goes in the commit that makes its change.** A fragment written last can
   be split back with a rebase that rewrites the fragment after each commit.
 * **False positives.** None of the about 50 unit 1 findings failed verification, and review
   rejected two of its own. PR size: the pilot 37 files (+414 -495), unit 1 37 files
   (+1467 -1180, of which tests +689 -248).

From [unit 2](../analysis/code-cleanup/core-server-transports.md) (#1441), the transports:

 * **Yield.** Six reviewers on 6.6k lines raised about 85 findings; three failed verification
   (a used constructor, a qualified name that avoids an ambiguity, a helper that saves nothing).
   The user ruled on 13, all as recommended but one. Source shrank by 240 lines while three
   shared pieces were added.
 * **Review the ruled behavior change as hard as the cleanup.** `/simplify`'s altitude reviewer
   found the new 64 KiB limit missed fragmented WebSockets requests, and `/code-review` found a
   serial case it refuses wrongly.
 * **Fold review fixes with `git commit --fixup`; a later commit that rewrites the same lines
   conflicts on the autosquash.** Check the final tree against the one before the rebase.

From [unit 3](../analysis/code-cleanup/core-service.md) (#1445), the Service layer:

 * **Yield.** Seven reviewers on 8.0k lines raised about 95 findings; one failed verification
   (D8, which a test could not reach without disturbing shared fixtures). The user ruled on 13,
   all as recommended; two went to the `KRPC` service unit. The cleanup shrank source by 680
   lines. Of fourteen bugs, eleven were fixed in the branch (ruled), one with a conformance test.
 * **Batches of fixes by agents.** Four sequential agents (mechanical, call path, scanner, larger
   moves) with one brief carrying the rules and the three checks, each diff read before the
   next. The checks after every commit caught nothing late.
 * **Moving validation is an error-order change.** Validating once at the boundary shifts which
   error a double fault reports: which of two faults in one member is named first. Ruled a
   non-issue (2026-11-30): record such cases in the findings file, with no ruling needed.
 * **Invalid fixtures need their own assembly.** Every type in `core/test` is scanned, and its
   scan must report no errors, so tests of scan errors live in `core/test-scan`.
 * **Check a type's access before calling it API.** The audit kept `RPCException`'s constructors
   as documented service-author API: the class is internal, and the docs name the
   `KRPCException` attribute. Grep the declaration, not the name.
 * **An overload in a shared test fixture breaks tests that look a member up by name.** A test
   needing one gets its own fixture, or the finding goes.

From [unit 4](../analysis/code-cleanup/core-service-expression.md) (#1446), the expression builder:

 * **Yield.** Seven reviewers on 6.7k lines raised about 75 findings, none failing verification;
   one was rejected (D2, below). The user ruled on four questions, one against the
   recommendation: the null argument checks the RPC boundary makes went. Source shrank by 240
   lines while a new partial took 520 moved ones.
 * **The unit tests run on net10 only.** A finding that changes reflection over BCL overloads,
   such as an `Enumerable.GetMethods ()` filter, is unchecked on Mono until the game runs it.
 * **A fixup to code a later commit moves conflicts.** After a pure move commit, review fixes to
   the moved code go in new commits at the tip.
 * **Read memory against the workspace rules.** A run of the game went ahead on a remembered
   exception that the user withdrew (2026-12-01): ask before each run.

From [unit 5](../analysis/code-cleanup/core-service-krpc.md) (#1447), the `KRPC` service:

 * **Yield.** Two reviewers on 1.8k lines raised 13 findings, none failing verification; one
   (A7, a table for the scene chain) was rejected at fix time as longer than the chain. Core
   source shrank by 350 lines, most of it the `Messages` copy layer.
 * **A copy layer with no wire test needs one made for it.** A temporary test dumped the
   `GetServices` reply before and after the fold, and compared the bytes.
 * **Review can reverse a bug ruling.** The first event ruling made events disagree with `If`
   and `While`; shown that, the user took the other option. A server check clients reach also
   brought a conformance requirement, which found three clients storing a refused value.

From [unit 6](../analysis/code-cleanup/core-core.md) (#1448), `Core`:

 * **Yield.** Two reviewers on 1.5k lines raised about 33 findings, none failing verification.
   The user ruled on four questions, all as recommended. Most of the change is shape: one
   record per client, five partial files, and host glue (server start, auto-accept, the "Limited
   by" rule) moved from both games into `Core`.
 * **Moving host glue into `core` meets the log rule twice.** Two games logging one event in
   two wordings must lose one; put the chosen line in the ruling question.
 * **A changed failure path in a tool needs its exit code checked.** `StartAll` returning its
   failures in place of throwing turned TestServer's exit code to 0, found by `/code-review`.
 * **Check a split by its lines.** The pure move was checked by sorting the lines of the file
   before and the five after; the check caught a dropped `</summary>`.

From [wave 2's `server/src`](../analysis/code-cleanup/server.md), the KSP server plugin:

 * **Yield.** Five reviewers on 4.1k lines raised about 110 findings, none failing
   verification. The user ruled on four questions, one against the recommendation (drop the
   settings reloads), which brought a fifth ruling on what replaced their retry. Six pieces
   of logic both games carried moved into `core`.
 * **A unit with no unit tests leans on the game.** The core moves brought their own tests; the
   rest was checked by the service definitions, the build, 1093 in-game tests and a smoke test
   of the window by hand. The smoke test found a defect from #1448 that no test reaches.
 * **Check each commit's diff, not only the tree.** A failed `&&` chain skipped an edit and
   committed only its changelog entry; `/simplify`'s altitude reviewer caught it.
 * **A ruled behavior change can drop a side effect.** The reloads also retried an unreadable
   file; the fixer reported it, and it went back to the user.

From submitting the stack of units 3 to 6, one PR at a time:

 * **Add the PR number in a commit at the branch tip.** The changelog suffixes then leave the
   commits under it alone, and the units above rebase onto `main` once the PR merges, with no
   conflict.
 * **Restack after each merge with one `git rebase --update-refs`** from the top branch, upstream
   the merged unit's last commit before the PR-number commit. The tree after it differs from the
   one before only by the merged suffixes.

## Phases

| | Phase | Scope | Done when |
| --- | --- | --- | --- |
| ✅ | 0 | `cleanup-audit` skill; the pilot unit through all eight steps | Pilot merged; this doc updated with its finding yield, false-positive rate, PR size and any rubric changes |
| 🚧 | 1 | Waves 1 and 2: `core`, `server`, KSA server | All units merged |
| ⬜ | 2 | Waves 3 and 4: `krpctools`, clients | All units merged |
| ⬜ | 3 | Waves 5 and 6: services and tooling | All units merged |
| ⬜ | 4 | Test smell: one PR per area the earlier phases found test findings in. Needs the [code coverage](build-tools/code-coverage.md) tool for the area's languages first | Each PR leaves the area's coverage no lower; decide then whether any audit aid becomes a gate |

## Risks

| Risk | Mitigation |
| --- | --- |
| Rebase pain for the unmerged branches (18 today) | Units with no overlap first; one `core` PR at a time; the branch owner rebases |
| "Dead" code reached by reflection or by name | Verify step; in-game tests; invariants on the service definitions |
| The cleanup adds its own smell | Rule 5; `/simplify` on every unit diff |
| Review load on the maintainer | Units of 2k to 8k lines; mechanical findings need no ruling; deletion-heavy diffs read fast |
| A cleaned API idiom unavailable on net472 or Mono | Rule 10; the build and in-game tests |

## Decisions

 * **Not scheduled.** Features come first, and units are picked up as time allows. Units done
   before the 1.0 split also feed their API smells into the 1.0 rulings.
 * **Small PRs.** One PR per unit at most, split further when the fixes allow.
 * **Line count is a signal, not a requirement** (rule 6).
 * **The core tests wait for phase 4** (ruled 2026-12-01). `core` does not change on
   `release/0.8`, so cleaning `core/test` on `main` while that branch exists makes no conflict
   at the 1.0 merge. The core units recorded their test findings for that phase.
 * **Coverage before the test cleanup** (ruled 2026-12-01). The
   [code coverage](build-tools/code-coverage.md) tool comes first, for the languages of the
   area. A test cleanup takes a coverage baseline, like the invariants of rule 1, and must not
   lower it.

From the [KSA server unit](../analysis/code-cleanup/ksa-server.md), wave 2:

 * **A ruled behavior change needs its own hand check.** The settings redesign passed the gates
   and the core tests, but broke KSP's startup order. Only the game run showed it.
 * **Drive the connection prompt from a script.** A Python client with a name and a hold time
   makes each prompt case repeatable, and the client's result and the server log give the
   evidence.
 * **The launchers write the settings file.** To start a game with an unreadable file, set the
   file's mtime to a known old value, then lock it as soon as the launcher's copy changes it.

