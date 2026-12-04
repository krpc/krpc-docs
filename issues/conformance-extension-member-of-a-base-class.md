# Conformance: extension members of a base class in the generated clients

`test_objects.py::test_extension_member_of_a_base_class` is an expected failure in every client
with generated stubs: Go, C++, C#, Java and Rust. The dynamic clients pass it.

The test has the testee call `TestService.Circle_Shout` on a `Circle`. `TestServiceExtensions`
adds `Shout` to the base class `Shape`, so the server holds `Shape_Shout` and no `Circle_Shout`. A
client passes by giving `Circle` the member of its base, which calls `Shape_Shout`.

## Why the generated clients fail

| Client | Stubs from the extended definitions | Dispatch entry for `Circle_Shout` |
| --- | --- | --- |
| Go, C++, C#, Java | No: built from the definitions without `TestServiceExtensions` | No |
| Rust | Yes: `extensions = True` in `client/rust/BUILD.bazel` | No |

1. **Stubs.** The test stubs of Go, C++, C# and Java are generated without the extension, so
   `Shape` has no `Shout`.
2. **Dispatch.** The generated dispatch has one entry per procedure in the definitions. A member a
   class gets from its base, with no procedure of its own, has no entry, so the testee reports it
   cannot call `Circle_Shout`. This holds for Rust too, whose stubs do have `Shape::shout`.

## Fix

1. Generate each client's test stubs and dispatch from the extended definitions,
   `clientgen_services(..., extensions = True)` and `clientgen_dispatch(..., extensions = True)`,
   as Rust does.
2. In `DispatchGenerator`, add an entry for each instance member a class gets from a base class
   and has no procedure for. The entry copies the base's procedure, with `this` typed as the
   derived class. Go and Rust look the member up in the declaring class's stubs, which the derived
   class reaches through embedding or `Deref`. C++, C# and Java call it through inheritance.
3. Check each client's stubs give the derived class the member, then remove the expected
   failures.

A prototype of step 2 passed the test for Rust, with Go's results unchanged. It was dropped from
the Rust client's branch, so the fix lands in all five clients at once.
