# Docs: publish the Go and Rust Sphinx domains as packages

**Status:** done. Published as `sphinx-go` and `sphinx-rs` 0.1.0 on 2026-12-10. The Go and Rust
clients use them in place of `doc/sphinx_go` and `doc/sphinx_rust`, with the pages below updated,
since #1504 and #1505 (2026-12-13).

The Go and Rust API pages that `krpc-docgen` writes use two Sphinx domains, `sphinx_go` and
`sphinx_rust`. They live in the kRPC source, in `doc/sphinx_go` and `doc/sphinx_rust`, and are not
published. A mod author documenting a service for Go or Rust has to copy them from the source and
add them to `sys.path`, as the "Sphinx Setup" section of `extending/docgen.rst` says. The C# and
Java domains are on PyPI, as `sphinx-csharp` and `sphinx-java`.

## Proposal

Move each domain to its own repository and publish it on PyPI, as `sphinx-java` was:
`sphinx-go` and `sphinx-rust`.

- Each package keeps the directives and roles `docgen` emits, with its own tests.
- kRPC pins both in `tools/deps/deps.toml` and `tools/build/python/requirements.in`, and removes
  `doc/sphinx_go` and `doc/sphinx_rust` with their targets in `doc/BUILD.bazel`.

Pages to update in `doc/src/`:

- `extending/docgen.rst`, "Sphinx Setup": list both with the other extensions, as PyPI links, and
  drop the paragraph on copying the folders.
- `client-design/rust.rst`, "API Reference": the pages use the `sphinx-rust` package in place of
  a local domain.
- `client-design/go.rst` does not name its domain. It gains the same point as Rust's page, naming
  `sphinx-go`.

The design docs in this repository, `design/go-client.md` and `design/rust-client.md`, record the
move as done.

The two domains share a skeleton: the Rust domain copies about 130 lines from the Go one, which
repeats the KSA gRPC domain's. A shared base is worth weighing while splitting them out, either a
third package or one package with both domains.
