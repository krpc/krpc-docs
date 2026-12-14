# Lua: defects found writing the design doc

Writing the client's design doc turned up these defects. Paths are relative to `client/lua/`, and known conformance failures are in `conformance/expected-failures.txt`.

Each was confirmed by running it against a TestServer, except where marked as read from code.

* `Client:_receive_response` treats a `stream_update` as a protocol error. A public procedure returning an `Event`, such as `TestService.OnTimer` or one in a mod's service, ends the connection at the first update.
* `class.properties` stores a value on the table when a member has no setter. `vessel.met = 5` raises no error, sends nothing, and every later read returns the stored 5.
* `encoder.encode` orders dictionary keys with `tablex.sort`. Two or more enumeration, object or bool keys, or a null key beside a string, raise `attempt to compare`.
* `Client:_build_request` coerces only an argument that is not already a `List`. `List{{1, 2}}` for a list of lists raises `attempt to call a nil value (method 'iter')` in `encoder.encode`.
* `Client` has no `__close`, so `local conn <close> = krpc.connect()` raises on Lua 5.4. A program that omits `close()` ends with no `disconnect`, unlike the last release in the C++ client.
* `compat.tointeger` returns its argument on Lua 5.1 and 5.2. A fractional value for an integer parameter is truncated and sent, where 5.3 and 5.4 raise an error. Confirmed on Lua 5.1.
* On Lua 5.1, `_encode_varint` writes `math.huge` as 2^63 - 1 for any unsigned parameter, and `_decode_varint` reads a real 2^63 - 1 as `inf`. Confirmed on Lua 5.1.
* A `__gc` finalizer that makes a call can run between the write and the read of another call. The finalizer's call reads the wrong response, and the connection ends with `Response with an unknown id`. Confirmed with a collection forced at that point.

## From the parity audit and the client guide rewrite

Still open from the client API parity audit (2026-07-21) and the client guide rewrite (2026-10-29), re-checked against `main` on 2026-11-09.

* **The encoder does not check a value against its parameter.** An enumeration takes any number (`test_undeclared_enum_value`), a number out of its type's range is sent (`test_out_of_range[...]`), and arguments past the last parameter are dropped (`test_too_many_arguments[...]`).
* **No stall timeout** (`test_stall`). The guide leaves it out until the API exists.

## From the client errors review

Found reviewing the `client-errors` branch (2026-11-11). Each predates it.

* **A failed transport connect leaves the socket open.** `connect_using` in `krpc/init.lua` closes the transport when the handshake fails, but not when `transport:connect()` fails, so the socket lasts until the garbage collector finalizes it.
