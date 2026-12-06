# C++: add a stream through a typed `_call`, and drop the `_stream` members

**Status:** done, by [PR #1464](https://github.com/krpc/krpc/pull/1464), merged 2026-12-05.

The C++ stubs generate four functions for each member:

```cpp
flight.mean_altitude();                // the call
flight.mean_altitude_stream();         // a Stream<double>
flight.mean_altitude_call();           // a schema::ProcedureCall
Flight::mean_altitude_call_template(); // the call template
```

Problems:

* A class with 50 members lists 200 functions in the API reference.
* The extra suffixes meet member names, as in `count_call_template_stream()` in the clientgen
  goldens.
* `_call` returns an untyped `schema::ProcedureCall`. `Stream<T>(conn, call)` exists, but you
  have to write `T` yourself.

The Go and Rust clients in 0.9 generate three functions per member. The middle one returns a typed
call that a stream is added from. C++ should match:

```cpp
auto altitude = flight.mean_altitude_call().stream();
```

Proposal:

* `x_call()` returns a `krpc::Call<T>`. It holds the client and the `schema::ProcedureCall`.
  `Call<void>` covers void procedures.
* `Call<T>::stream()` adds the stream and returns a `Stream<T>`.
* `Call<T>` converts to `const schema::ProcedureCall&`. Expression trees built from `x_call()`
  then compile unchanged, such as `Expression::call(conn, x.foo_call())`.
* `static x_call_template()` stays as it is.
* `x_stream()` is removed. Breaking, with no deprecated alias, as for the 0.8 client renames.
* The deprecation attribute stays on `x_call()` and `x_call_template()`.

`Bound` keeps its current shape, with none of the extra forms. C-nano already has only `_call` and
`_call_template`.

Pages to update in `krpc`:

* `doc/src/client-design.rst`: the per-member functions for C++ and C-nano, the C++ row of the
  stream and call table, the `Bound` paragraph and the deprecation paragraph.
* `doc/src/client-design/cpp.rst` and `doc/src/cpp.rst`.
* The C++ doc examples under `doc/src/scripts/` that use `_stream()`: 12 files, 17 calls.
* The C++ clientgen goldens, and the C++ client's native tests and conformance testee.

In `krpc-docs`, the C++ tick control page ([scheduling/clients/cpp.md](../design/synchronization/scheduling/clients/cpp.md)) changes with it:

* Its examples use `_stream`.
* `add_stream<T>(settings, call)` takes `T` because a `ProcedureCall` has no type. With `Call<T>` the type comes from the call, as `call.stream(settings)` or `add_stream(settings, call)`.
* The same holds for `submit` and `add_reverse_stream`. The template argument and its check when the stream is added go away.

`Call<T>` holds the connection strongly, as services and objects do since
[cpp-client-lifetime.md](cpp-client-lifetime.md) (#1285, #1286).
