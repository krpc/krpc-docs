# C-nano: a string type with a length and a capacity

Status: in progress. Phases 1 to 8 are built as seven commits awaiting a pull request, one per phase with phases 2 to 4 in one. Phases 5 to 8 follow a review of the scheme against other C libraries.

A C-nano string is a null-terminated `char *`. That limits both directions:

* **Results.** A string result is always on the heap. The decoder frees the string the variable holds and allocates one for the new value, so a program cannot receive a string into a stack buffer. On an Arduino, a heap allocation per string fragments the small heap.
* **Arguments.** The encoder takes the length from `strlen`. A substring cannot be passed without copying it or writing a terminator into the buffer, and a string with a zero byte is cut short.

Bytes already carry a length and support a caller's buffer, through the `size` and `capacity` fields of `krpc_bytes_t` (`KRPC_BYTES`, `KRPC_BYTES_FROM_BUFFER`). A `char *` has room for neither, so strings need a type of their own.

The fix for reused results in [client-cnano-defects.md](client-cnano-defects.md) frees the old string before allocating the new one. avr-libc's allocator takes the first free block that fits, so a polled string of the same length or shorter usually gets its old block back.

## Proposal

The decisions are settled, listed under Decided. No questions are open. Where the build departs from this proposal is under Built.

`krpc_string_t` has the layout of `krpc_bytes_t`, as a separate type, so the compiler rejects bytes passed as a string:

```c
typedef struct krpc_string_s {
  size_t size;      // length, not counting a terminator
  char *data;
  size_t capacity;  // the caller's buffer, or 0 for none
  bool owned;       // data is a heap block the library allocated
} krpc_string_t;
```

| Use | Behavior |
| --- | --- |
| Argument | The encoder writes `size` bytes from `data`. No terminator is needed, so `{n, buf + start, 0}` passes a substring in place |
| Result, `capacity > 0` and not `owned` | Decoded into the caller's buffer, never freed. The decoder writes a terminator after the value, so the buffer needs `size + 1` bytes. A value that does not fit fails with `KRPC_ERROR_BUFFER_TOO_SMALL` |
| Result, any other | The decoder frees `data` when `owned` is set, and allocates a block for the new value, setting `owned`. The terminator is written here too. Borrowed data, as from `KRPC_STR`, is left alone |
| Failed decode | The variable is left empty: `size` 0, and a terminator at `data[0]` when it has a buffer. The decoder empties the variable before it reads the length, so a failure at any point leaves it empty. Bytes do the same, so neither leaves a stale value. Truncation is not offered |
| Value too long for the buffer | Fails with `KRPC_ERROR_BUFFER_TOO_SMALL`. The variable is empty with `size` 0, and the `needed_size` of `krpc_get_error_info()` holds the length the value needs |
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
| `krpc_free_string(&s)` | Empties a string. It frees the data only when `owned` is set |

### Heap reuse

`capacity` is the size of the block at `data`, the terminator included, for a heap block and a caller's buffer alike. A value that fits reuses the library's block, so polling a value of the same or a smaller size allocates nothing. A longer value frees the block, then allocates one that fits, so a first-fit allocator can reuse the space. A program that must control every allocation allocates the buffer itself, from the heap or the stack, and passes it with a capacity. The decoder never frees such a buffer.

Collections follow the same rules. A list, set or dictionary has `capacity`, in items, and `owned`. A collection that fits reuses the library's array, and a longer one grows it by `KRPC_ALLOC_BLOCK_SIZE` items. `KRPC_LIST_FROM_BUFFER`, `KRPC_SET_FROM_BUFFER` and `KRPC_DICTIONARY_FROM_BUFFER` wrap an array of the caller's. A collection too long for it skips the rest of the items, counts them, then empties the collection and reports the item count in `needed_size`. Each slot is zeroed before an item is decoded into it, as a caller's array can hold anything.

### Ownership

The library frees only a block it allocated, which `owned` marks. Without the flag, `capacity` 0 meant both a heap block and borrowed data, such as `KRPC_STR` and `krpc_string_from_cstr` give. Returning into a borrowed string, or freeing it, then freed memory the library never allocated. With the flag, a zeroed or hand-built string is borrowed, so it is safe whatever the caller wrote. Bytes take the same flag, so a hand-built `{64, buf}` is no longer freed.

A separate view type for arguments would cover a bare argument, but not the strings inside a collection argument, such as KSA's `Dropdown.Options`. Collections are shared between arguments and results, so the items stay `krpc_string_t`.

### Freeing

Each generated collection, tuple, structure and nullable type gets `krpc_free_<type>`, which frees the values it holds, then its array. The library has `krpc_free_string` and `krpc_free_bytes`. These are functions taking a pointer, which replace the `KRPC_FREE_*` macros. A free empties the value: a caller's buffer is kept and emptied, and every other member is zeroed. It follows the `pb_release` of nanopb and the `free_unpacked` of protobuf-c.

A decode into a collection from an earlier call frees the values its items hold first, with the same functions. A program then never frees nested values by hand, and a reused collection leaks nothing. A null result empties the variable with the same free.

### Macros

A statement macro, such as `KRPC_CHECK`, expands to `do { ... } while (0)`, so it works as the body of an `if` with an `else`. A macro that declares a variable, `KRPC_STRING` and `KRPC_BYTES`, leaves the closing semicolon to the caller.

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
| A heap block size, so a heap string reuses its block | Free then allocate already gets the block back on a first-fit heap. A program that needs control passes its own buffer |
| A separate view type for arguments, for ownership | A collection argument holds `krpc_string_t` items, so a borrowed string there is unmarked. Separate argument collection types would double the generated types |
| One-level `KRPC_FREE_*` macros | A program frees nested strings by hand, and a stale item leaks. A macro evaluates its argument more than once, and its braces break an `if` with an `else` |

## Phases

1. A null result empties the variable for every type, and still sets `returnValueIsNull`. A change to the `return` macro of `cnano.tmpl`, with the goldens and native tests. It brings the top-level null in line with a nested nullable, which is zeroed, and stands apart from the string type.
2. The type, its macros and helpers, `krpc_encode_string` and `krpc_decode_string` on `krpc_string_t` in the library, and native tests with the guard-byte allocator in `//client/cnano:memory`.
3. clientgen emits `krpc_string_t` for string arguments, results, items and members, with the goldens, conformance tests of a substring argument and of a result into a short buffer, the guide and design pages, the doc examples and a **Breaking** changelog entry.
4. The Arduino example receives a string into a stack buffer.
5. An `owned` flag on strings and bytes. The library frees only what it allocated.
6. Generated `krpc_free_<type>` functions, and `krpc_free_string` and `krpc_free_bytes`, in place of the `KRPC_FREE_*` macros. A decode frees the values of the items it reuses.
7. Statement macros in `do { ... } while (0)`.
8. A result too long for the buffer reports the length it needs in the error info.
9. `capacity` records the size of the block a string or bytes holds, and a value that fits reuses the library's block.
10. Lists, sets and dictionaries take `capacity` and `owned`, and the `FROM_BUFFER` macros.

## Decided

* Strings in collections and structs stay on the heap, decoded into zeroed items.
* A failed decode empties a caller's buffer, for strings and bytes alike. The bytes half is done in the reused results fix.
* A null result empties the variable for every type, and keeps the flag.
* `KRPC_STR` takes literals only, checked at compile time. `krpc_string_from_cstr` takes the rest.
* One clean break, with the changelog as the migration note.
* The library stays C only. C++ constructors are [cnano-cpp-strings.md](cnano-cpp-strings.md).
* `KRPC_FREE_BYTES` skips a caller's buffer, done in the reused results fix. `KRPC_FREE_STRING` matches it. Both are replaced in phase 6.
* An `owned` flag marks what the library allocated, in place of a separate argument view type (phase 5).
* Generated recursive frees replace the one-level macros (phase 6).
* Statement macros take the `do { ... } while (0)` form (phase 7).
* A result too long for the buffer reports the length it needs in `needed_size` of the error info, and leaves the variable empty (phase 8). A `size` past the buffer would let a program that ignores the error read past it. A build with `KRPC_ERROR_CODES_ONLY` has no error info, so it gets the code alone.
* Strings, bytes, lists, sets and dictionaries allocate the same way: `capacity` is the block size, `owned` says who frees it, and the library reuses its own block when the value fits (phases 9 and 10).

## Built

* Phases 2 and 3 are one commit, as the library type and the generated stubs cannot build apart.
* Phase 4 is a guide example, `Strings.c`, in place of the Arduino example. The Arduino example makes no string call, and its serial port carries the connection, so it has nowhere to print a string.
* No new conformance test. A buffer and a substring are C-nano API, so native tests cover them. The existing tests of a string with a NUL now run for C-nano, and a null in a string slot is unsupported, as for every other C type.
* A null result frees a collection's array, through its `KRPC_FREE_*` macro, and zeroes a struct or tuple without freeing the strings it holds. Phase 6 frees the struct or tuple's values too.
* In C++, `KRPC_STR` expands to a functional cast, as C++ has no compound literals. The struct stays an aggregate.
* clientgen escapes a service named `String`, as `KRPC_STRING` starts library macros.
* Phase 6 generates a free for nullable types too, as a tuple, structure or collection holds them. A loop over the items or entries is generated only when they hold heap memory. A null result, or a free of a member, calls the free of a string, bytes or generated type, and zeroes a scalar with `memset`.
* `krpc_free_string`, `krpc_free_bytes` and the decoder share one helper that empties a value, so a decode starts from the same state a free leaves.
* Phase 6 forward-declares each free beside the decoder, as the `KRPC` service's info types hold lists of themselves.
* Phases 9 and 10 are two commits added to the branch after its pull request opened.
* A collection allocates its array on the first item, so an empty result allocates nothing.
* A list built by hand as `{size, items}` is borrowed, so a call that returns into it allocates an array of its own and leaves the caller's items alone.
* The conformance testee marks the arrays it allocates for arguments as owned, as their free otherwise leaks them.
* The block rules live in library functions, `krpc_release_block`, `krpc_grow_array` and `krpc_buffer_too_small`, which the decoder and the generated code share. Each generated collection type carries only its item decode, for code size on AVR.
* A collection decodes each item into the item of the earlier call at its position, so the strings inside its items reuse their blocks too. The items past the new size are freed after the decode, on a failure too. A nullable value decodes a present value into the earlier one, so a nullable item reuses its blocks as well. A dictionary entry omits an empty key or value, as protobuf omits an empty field, so the decoder empties a reused key or value the entry did not carry.
