# C-nano: C++ conveniences for `krpc_string_t`

Status: proposal. Follows [cnano-string-buffers.md](cnano-string-buffers.md), which keeps the library C only.

With `krpc_string_t` for string arguments, a C++ program wraps each argument as a C program does: `f(conn, KRPC_STR("Kerbin"))`. Most Arduino sketches pass a literal, so each of those call sites changes. A constructor under `#ifdef __cplusplus` would let `f(conn, "Kerbin")` compile again.

## Proposal

Under `#ifdef __cplusplus` in `types.h`, `krpc_string_t` gets three constructors:

| Constructor | For |
| --- | --- |
| Default | `krpc_string_t s;` and `= {}` |
| `(size_t size, char *data, size_t capacity)` | Brace initialization: `KRPC_STRING`, `KRPC_STRING_FROM_BUFFER`, `KRPC_STRING_NULL` and `{n, buf + start, 0}` |
| `(const char *)` | A literal or `char *` as an argument, its size from `strlen` |

A struct with a constructor of its own is no longer an aggregate in C++, so all three are needed. One constructor from `const char *` alone breaks every brace initialization.

* The struct keeps a standard layout and stays trivially copyable, so C and C++ share it and `memset` on collection items stays valid.
* Generated structs and tuples holding a `krpc_string_t` stay aggregates.
* Narrowing is the same as for an aggregate. The macros cast to `size_t`.

## Caveat

A string built for an argument has a `capacity` of 0, which marks a heap string when used as a result. `krpc_string_t s = "abc";` followed by `&s` as a result frees the literal. The implicit conversion never applies to a pointer, so this takes a deliberate misuse. The guide warns about it.

## Open

* A constructor from the Arduino `String` class, under `#ifdef ARDUINO`, so `f(conn, myString)` compiles. The `String` outlives the call.
* Other C++ conveniences found while building phase 2 of [cnano-string-buffers.md](cnano-string-buffers.md) go here.
