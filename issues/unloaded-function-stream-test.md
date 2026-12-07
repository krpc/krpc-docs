# Test: the unloaded function stream test streams a call

**Status:** in progress. Fixed by #1470.

`TestServerSideFunctionsOverUnloadedObjects.test_a_function_that_does_not_catch_not_loaded_ends`
in `service/SpaceCenter/test/test_server_side_functions.py` fails on main (540d901b4). It times out
waiting for the stream to end.

## Cause

The test streams `lambda: part.temperature`. The Python client's `add_stream` treats a lambda of
one remote call as that call, so the stream is a procedure stream, not a function stream. A
procedure stream holds on `ObjectNotLoadedException`, and keeps its last value. In the failing
run the stream held 312.36 for 10 s after the pod unloaded, while a direct read of the same
property raised `ObjectNotLoadedException`.

## Fix

Stream a function that is more than one call, such as `lambda: part.temperature + 0.0`, so the
test covers what its docstring says: a function stream ends on an object that is not loaded.
The sibling test that catches the exception already compiles a `def` with a `try`, so it is a
function stream.
