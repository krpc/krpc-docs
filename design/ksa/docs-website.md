# Documentation website

**Status:** proposal, 2026-10-26, revised 2026-10-31 (`v` in snapshot paths). Part of [kRPC for KSA](README.md).

## Problem

The site documents KSP only. The KSA prototype has its own tree in `experimental/ksa/doc`, published
at `/experimental/ksa/`.

The game-agnostic pages are agnostic in prose only. Their examples call the KSP API:

| Pages | Examples using `space_center` |
| --- | --- |
| Python client guide | 18 of 20 (28 of 32 on 2026-11-25) |
| C++ client guide | 9 of 11 |
| Extending | 9 of 35 |
| Communication protocols | 0 of 7 |

The KSA client guides are short as a result. The Python one is 47 lines against KSP's 781. Since
PR #1223 the KSA tree has short user guides of its own, written apart from the KSP ones. Game-neutral examples are not an option, as the `KRPC`
service has nothing worth streaming.

## Design

One source tree, built once per game. Each game gets its own site:

| URL | Contents |
| --- | --- |
| `/` | Links to each game and client, and the unversioned pages ([releases.md](../releases.md#docs)) |
| `/ksp/dev/`, `/ksp/v1.0.0/` | KSP build |
| `/ksa/dev/`, `/ksa/v0.2.0/` | KSA build |

| Part | KSP build | KSA build |
| --- | --- | --- |
| Getting started, tutorials | KSP pages | KSA pages |
| User guides, including streams, events and server-side functions | shared prose, KSP examples | shared prose, KSA examples |
| API reference | SpaceCenter and the mod services | `KSA` |
| Extending | shared prose, KSP mod examples | shared prose, StarMap and Harmony specifics |
| Changelog | KSP | KSA |

* **The shared prose is written once.** Copying the KSP guides into a KSA tree would give two copies
  that drift apart.
* **Each build has its own search**, so a KSA reader gets no KSP results.
* **Rejected: one site with a game tab in each example.** Six language tabs become twelve, and each
  page still mixes two games.

## Mechanics

* **One flag per build.** Sphinx runs with `-t ksp` or `-t ksa`. `.. only::` covers small
  differences in prose, and a substitution gives the game's name.
* **An example directive.** `.. example:: client/Streaming1` resolves
  `scripts/<game>/client/Streaming1.*` and emits one tab per language. This also replaces the
  six-tab `literalinclude` block repeated on every page.
* **Examples are checked per game.** KSA examples compile and type-check against the KSA stubs, in
  the existing `//doc:compile-scripts`.
* **A shared page with no KSA example is left out of the KSA build.** It is never shown with KSP
  code. The KSA build can launch with a core set (connecting, calls, streams, events, server-side
  functions) and grow.
* **`//doc:html` builds both sites.** `//doc:spelling` and `//doc:check-documented` run on each.

## Versioning

* **Snapshots follow the release trains** ([releases.md](../releases.md)): a `ksp-v*` tag freezes
  `/ksp/v<version>/`, a `ksa-v*` tag freezes `/ksa/v<version>/`. `main` updates both `dev/` builds.
* **The client guides and `krpctools` move to sections of their own**, versioned by their own
  trains ([releases.md](../releases.md#docs)). The protocol pages are unversioned. The worked
  examples in today's client guides move into the user guides above.
* **The existing snapshots move into `/ksp/`** (`/ksp/v0.5.4/`, `/ksp/v0.7.0/`, ...), and every
  current path redirects to its new place ([releases.md](../releases.md#docs)).
  `/experimental/ksa/` redirects to `/ksa/latest/`.
* **Paths and switcher labels carry the `v`**, as the tags do
  ([releases.md](../releases.md#version-strings)). The existing snapshots gain the `v` as they move.

This extends [versioned-docs-website.md](../build-tools/versioned-docs-website.md), which built the
current single-game switcher.

## Cost

The work is KSA versions of the examples in the shared pages. That is about 20 user-guide
examples per language, across six languages, plus the extending examples. The core set can go first.
