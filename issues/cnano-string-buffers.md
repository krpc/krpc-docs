# C-nano: a string type with a length and a capacity

Status: proposal, decisions settled.

A C-nano string is a null-terminated `char *`. That limits both directions:

* **Results.** A string result is always on the heap. The decoder frees the string the variable holds and allocates one for the new value, so a program cannot receive a string into a stack buffer. On an Arduino, a heap allocation per string fragments the small heap.
* **Arguments.** The encoder takes the length from `strlen`. A substring cannot be passed without copying it or writing a terminator into the buffer, and a string with a zero byte is cut short.

Bytes already carry a length and support a caller's buffer, through the `size` and `capacity` fields of `krpc_bytes_t` (`KRPC_BYTES`, `KRPC_BYTES_FROM_BUFFER`). A `char *` has room for neither, so strings need a type of their own.

The fix for reused results in [client-cnano-defects.md](client-cnano-defects.md) frees the old string before allocating the new one. avr-libc's allocator takes the first free block that fits, so a polled string of the same length or shorter usually gets its old block back.

## Proposal

The decisions are settled, listed under Decided. No questions are open.

`krpc_string_t` has the layout of `krpc_bytes_t`, as a separate type, so the compiler rejects bytes passed as a string:

```c
typedef struct krpc_string_s {
  size_t size;      // length, not counting a terminator
  char *data;
  size_t capacity;  // the caller's buffer, or 0 for the heap
} krpc_string_t;
```

| Use | Behavior |
| --- | --- |
| Argument | The encoder writes `size` bytes from `data`. No terminator is needed, so `{n, buf + start, 0}` passes a substring in place |
| Result, `capacity > 0` | Decoded into the caller's buffer, never freed. The decoder writes a terminator after the value, so the buffer needs `size + 1` bytes. A value that does not fit fails with `KRPC_ERROR_BUFFER_TOO_SMALL` |
| Result, `capacity == 0` | The decoder frees `data` and allocates a block for the new value, as a `char *` result does now. The terminator is written here too |
| Failed decode | The variable is left empty: `size` 0 and a terminator at `data[0]`. Bytes do the same, so neither leaves a stale value. Truncation is not offered |
| Null result | The variable is left empty and `returnValueIsNull` is set, as for every type (phase 1). A heap string is freed, with `data` NULL |
| Nullable argument | `const krpc_string_t *`, `NULL` for null, as for bytes: `f(conn, &KRPC_STR("x"))` |

Macros and helpers:

| Name | Does |
| --- | --- |
| `KRPC_STRING(name, n)` | Declares a local buffer for up to `n` characters, `n + 1` bytes |
| `KRPC_STRING_FROM_BUFFER(buffer, size)` | Wraps an existing buffer of `size` bytes, terminator included |
| `KRPC_STRING_NULL` | An empty heap string, for a result |
| `KRPC_STR("literal")` | An argument from a literal, its size from `sizeof` at compile time. A compound literal, so it works inside an argument list and in a file-scope initializer. It expands `"" s ""`, so a `char *` or an array fails to compile in place of sending `sizeof` bytes |
| `krpc_string_from_cstr(s)` | An argument from a null-terminated string, its size from `strlen` |
| `KRPC_FREE_STRING(s)` | Frees a heap string, and skips a caller's buffer |

### Heap reuse

A heap string has no known block size, so each call frees it and allocates anew. A first-fit allocator gives a value of the same length or shorter its old block back. No ownership flag is added. A program that must control every allocation allocates the buffer itself, from the heap or the stack, and passes it with a capacity. The decoder never frees such a buffer.

### Other strings

Only the generated stubs and their `_call` functions change, through `krpc_encode_string` and `krpc_decode_string`. C-nano has no streams. A server error message is decoded in chunks into the library's fixed error buffer. The hand-written API keeps `const char *`: `krpc_connect`'s client name, the addresses and paths of `krpc_open_*`, and the error getters. Those pass a whole string to the OS or the handshake.

### C++ and Arduino

The library stays C only. A C++ program wraps each string argument as a C program does. Constructors that let a C++ call pass a literal unchanged are a separate follow-up, [cnano-cpp-strings.md](cnano-cpp-strings.md).

## Surface

Counted in the generated headers of the 16 services, about 6,800 stubs, `TestService` excluded:

| What | Count | Change |
| --- | --- | --- |
| Stubs returning a string (`char **returnValue`) | 272 | `krpc_string_t *`. A use of `s` becomes `s.data` |
| Stubs taking a string argument (`const char *`) | 310 | `krpc_string_t`. Each call wraps the argument, in C and C++ |
| Stubs returning a list, set or dictionary of strings | 60 | Items become `krpc_string_t`, always on the heap |
| Struct and tuple types with a `char *` member | about 34 | Members become `krpc_string_t` |

Every C program that uses a string breaks once, as a clean break: the `char *` stubs are not kept alongside. The **Breaking** changelog entry is the migration note. Each site fails to compile until changed, so none breaks silently. The change goes in a release that allows a breaking change.

## Alternatives

| Option | Why not |
| --- | --- |
| `krpc_string_t` overloads for results under `__cplusplus`, `char *` kept | Nothing breaks, but plain C gets no buffers and arguments keep `strlen`. Adds 272 inline functions outside `extern "C"`, since C linkage cannot be overloaded |
| C11 `_Generic` stub macros | The library builds as C99, and an Arduino sketch is C++, which has no `_Generic` |
| Casting `&ptr` to `krpc_string_t *` | Reads a size and capacity past `ptr`, which is undefined |
| Keeping the `char *` stubs for a release, deprecated, or behind a switch | About 580 more stubs or an `#ifdef` in each, an untested old form, and a second break when it goes |
| Truncating a result too long for the buffer | An error code makes the truncated text a side effect, and `KRPC_OK` hides it. A `size` past the buffer breaks the struct for reuse as an argument. Cutting needs a UTF-8 boundary. Bytes cannot follow |
| Per-item buffers in collections and structs | Collections would need a capacity too, and every item set up before the call |
| A heap ownership flag, so a heap string reuses its block | Free then allocate already gets the block back on a first-fit heap. A program that needs control passes its own buffer |

## Phases

1. A null result empties the variable for every type, and still sets `returnValueIsNull`. A change to the `return` macro of `cnano.tmpl`, with the goldens and native tests. It brings the top-level null in line with a nested nullable, which is zeroed, and stands apart from the string type.
2. The type, its macros and helpers, `krpc_encode_string` and `krpc_decode_string` on `krpc_string_t` in the library, and native tests with the guard-byte allocator in `//client/cnano:memory`.
3. clientgen emits `krpc_string_t` for string arguments, results, items and members, with the goldens, conformance tests of a substring argument and of a result into a short buffer, the guide and design pages, the doc examples and a **Breaking** changelog entry.
4. The Arduino example receives a string into a stack buffer.

## Decided

* Strings in collections and structs stay on the heap, decoded into zeroed items.
* A failed decode empties a caller's buffer, for strings and bytes alike. The bytes half is done in the reused results fix.
* A null result empties the variable for every type, and keeps the flag.
* `KRPC_STR` takes literals only, checked at compile time. `krpc_string_from_cstr` takes the rest.
* One clean break, with the changelog as the migration note.
* The library stays C only. C++ constructors are [cnano-cpp-strings.md](cnano-cpp-strings.md).
* `KRPC_FREE_BYTES` skips a caller's buffer, done in the reused results fix. `KRPC_FREE_STRING` matches it.
