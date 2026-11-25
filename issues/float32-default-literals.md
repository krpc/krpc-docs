# Float defaults written in exponent form

A `float` parameter's default is written in exponent form in the generated stubs and the API
reference. `Drawing.AddDirectionFromCom` defaults `length` to 10, which reads `1e+01`:

| Where | Text |
| --- | --- |
| C++ and C# stubs | `float length = 1e+01f` |
| Python stubs | `length: float = 1e+01` |
| C++, C#, JavaScript, Lua, Python and Rust API reference | `length = 1e+01f`, `length=1e+01`, "Defaults to `1e+01`" |

The other `float` defaults written so are `1e+05` and `2e+01`. Each is a valid literal, so the
values are right, and only the text is odd.

**Cause.** `float32_literal` in `tools/krpctools/krpctools/lang/language.py` takes the shortest
`"%.*g"` text that rounds to the same 32-bit float. With one significant digit, `%g` writes 10 as
`1e+01`. C++, C#, JavaScript, Lua, Python and Rust each write `float` defaults through it. C-nano
and Java do not, and are not affected.

**Fix.** Keep the search for the fewest significant digits, then write the value found as Python's
`repr` writes a float, which gives `10.0`, `100000.0` and `20.0`, and keeps an exponent only for
large or small values such as `3.403e+38`. The goldens that hold a `float` default change with it.
