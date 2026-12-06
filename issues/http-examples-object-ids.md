# HTTP gateway examples read an object as its id

**Status:** done, by [PR #1462](https://github.com/krpc/krpc/pull/1462), merged 2026-12-05.

The JSON over HTTP gateway returns an object as `{"id": ..., "class": ...}`, since the class
bases change ("Report the base of each class in the service definitions", PR #1459). The KSA
example `experimental/ksa/doc/src/scripts/index/LaunchHTTP.py` still took the returned value as a
bare id and put it in a route, and failed in
`test_examples.py::TestLaunch::test_python__index_LaunchHTTP`. The KSA HTTP page showed bare ids in
its curl output and its type table. The KSP example and page were already updated.

The fix reads `["id"]` in the KSA example, and shows the `{id, class}` form on the KSA page.
