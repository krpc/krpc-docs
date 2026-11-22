# CI: generate ci.yml from the Bazel build

`.github/workflows/ci.yml` names its Bazel targets by hand, so it can drift from the build without
any check failing. A target that no job names is never built or tested in CI.

## Where it drifts today

| In the build | Kept by hand in `ci.yml` | Missed change |
| --- | --- | --- |
| The suites in `//:test` | The `build` and `test` targets of each job | A new suite in `//:test`, with no job |
| The entries of `//doc:compile-scripts` | The non-C++ targets of `test-docs-examples` | A new example language, such as the Go client's `compile-scripts-go` |
| `CPP_SHARDS` in `doc/BUILD.bazel` | One `test-docs-examples-cpp-<n>` job per shard | A raised shard count: the extra shards run nowhere, and their examples are never clang-tidied |
| The jobs of `ci.yml` itself | The `needs` of `all-checks-passed` | A new job, which then gates nothing |
| The artifacts the jobs upload | The steps of `copy-artifacts` | A new artifact, missing from the push run |
| The Linux matrix | The Windows matrix, which mirrors it | An entry added on one platform only |

Comments at each place, and `CI-Guide.md` under "Changing CI", list these by hand. Nothing checks
them.

## Proposal

* A Bazel target writes `ci.yml` from a template and from what the build declares: the suites of
  `//:test`, the doc example targets, the shard count, and the jobs and artifacts.
* A test in `//:test` fails when the checked-in `ci.yml` differs from the generated one, and a
  fix target rewrites it, in the way `//:buildifier` and its fix target work.
* The hand-written parts stay in the template: the caches, the containers, the consumer builds and
  the daily conditions.

## Open questions

* The template's form: a Python generator writing YAML, or a templated YAML file. The workflow
  should stay readable in its generated form, as GitHub shows it in run logs.
* How a job maps to targets: one per package suite, as most jobs are today, or declared in the
  `BUILD` files.
* A cheaper first phase: a test that only checks coverage, such as every suite of `//:test` and
  every entry of `//doc:compile-scripts` being named by a job, before generating anything.
