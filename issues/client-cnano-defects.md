# C-nano: defects found writing the design doc

Writing the client's design doc turned up these defects. Paths are relative to `client/cnano/`, and known conformance failures are in `conformance/expected-failures.txt`.

* **No CI job compiles the Arduino library.** The library did not build from 0.5.4 to 0.7.0, and the 0.8.0 release step fixes the includes. Tracked by [cnano-arduino-ci.md](cnano-arduino-ci.md).
* **A closed connection can be used again.** A connection is a value, so nothing marks it closed. After `krpc_close`, `krpc_invoke` still writes to the handle. A second `krpc_disconnect` does nothing since #1523.
* **`krpc_open_serial` leaves the POSIX terminal mode alone.** In a terminal's default mode, the line discipline turns a written `0x0A` into `0x0D 0x0A` and a read `0x0D` into `0x0A`. The guide mentions only baud rate and framing, and the conformance tests use a raw `socat` port.
* **A `krpc_error_handler` that returns reports success.** The stub carries on after each `KRPC_CHECK`, so a failed call runs the handler twice and returns `KRPC_OK`. An `assert` under `NDEBUG` behaves the same, read from the macro.
* **Library options cannot apply to a prebuilt library.** `krpc_error_handler` and `krpc_get_error_message` exist only if the library was compiled with their macro, and the CMake build and vcpkg port have no option for it. A vcpkg user defining either gets a link error.
* **`krpc_float64_to_float32` returns NaN for some finite values.** A value from `2^128` up to `2^129`, such as `4e38`, keeps its mantissa with the infinity exponent. A value below `2^-127` stays a subnormal, where the comment in `src/utils.c` says it rounds to zero. Only AVR calls this.

## From the parity audit and the client guide rewrite

Still open from the client API parity audit (2026-07-21) and the client guide rewrite (2026-10-29), re-checked against `main` on 2026-11-09.

* **No timed read,** so there is no handshake or stall timeout (`test_handshake_timeout[none]`, `test_stall`). A serial session cannot retry silently either: a `MALFORMED_MESSAGE` or `TIMEOUT` answer to a resumed handshake returns an error for the program to retry (`test_serialio_no_answer[*]`). The guide keeps the retry by hand, after 3 seconds, until the API exists.
* **`krpc_disconnect` sends the `disconnect` and closes, with no half-close or drain** (`test_close`). By design in the single connection, but the spec makes the drain a MUST.
* **`krpc_get_error_message` is cut to `KRPC_ERROR_MESSAGE_LENGTH`**, 256, which cuts the stack trace (`test_whole_message[*]`). The library is built on that fixed buffer, and the guide says so.

## From the client errors review

Found reviewing the `client-errors` branch (2026-11-11). Each predates it.

