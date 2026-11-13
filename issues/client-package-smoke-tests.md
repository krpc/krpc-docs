# CI: smoke test each client's release package

CI tests each client from its Bazel targets. The release packages are only built and uploaded. A packaging mistake, such as a missing file or a wrong dependency declaration, shows only when a user installs the release.

## Coverage today

| Client | Release asset | Installed in CI |
|---|---|---|
| C++ | `krpc-cpp-<version>.zip` | Yes, the CMake and vcpkg consumer builds |
| C-nano | `krpc-cnano-<version>.zip` | Yes, the CMake and vcpkg consumer builds |
| Python | `krpc-<version>-py3-none-any.whl` | Partly. `test-tool-packages` installs it as a krpctools dependency |
| C# | `KRPC.Client.<version>.nupkg` | No |
| Java | `krpc-java-<version>.jar` | No |
| JavaScript | `krpc-js-<version>.tgz` | No |
| Lua | `krpc-lua-<version>.zip` | No |

## Proposal

One job per OS, after the Linux client jobs. It downloads the client artifacts and installs each package the way its guide says. Each client then runs a script that connects to a `TestServer` and calls `KRPC.GetStatus`.

* `test-tool-packages` already starts a server through `krpctools.conformance.serverprocess`, so the job can extend it or share its setup.
* The JavaScript check also type-checks a TypeScript import of the package, which tests its `exports` and `types` entries.
* C# and Java resolve their dependencies from the package metadata, through the NuGet and Maven tools.
* Lua installs with LuaRocks.

The client jobs use Bazel's hermetic toolchains, so the job installs each runtime and package tool itself.
