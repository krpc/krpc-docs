# Client timeout values

Status: in progress, on one `krpc` branch, no PR yet.

Every client takes the same rule for its timeouts. The spec already states it for the handshake
and stall timeouts (`test_handshake_timeout_values`, `test_stall_timeout_values`). C++ and Java
broke it, and the TCP/IP connect timeout had no rule.

## The rule

* The language's "absent" or "infinite" value is no limit.
* Zero, negative and NaN are argument errors, for the connect, handshake and stall timeouts.
* A stream, event or update wait takes zero as a poll, and infinity or no argument as no limit.
  Negative and NaN are argument errors.
* Go keeps its recorded exception: `Options` fields follow Go's network settings, zero is the
  default and negative is no limit.

## Audit, 2026-12-16

| Client | No limit, handshake and stall | Zero | Connect timeout |
| --- | --- | --- | --- |
| Python | `None` or `math.inf` | `ValueError` | `None` waits; zero makes a non-blocking connect that fails at once |
| C# | `Timeout.InfiniteTimeSpan` | `ArgumentOutOfRangeException` | `default` (zero) waits |
| C++ | zero | waits forever | zero waits |
| Java | `Duration.ZERO` | waits forever | `Duration.ZERO` waits |
| Rust | `None` | argument error | none, the handshake timeout covers the dial |
| Go | negative | the default | none, the context covers the dial |
| JS | `Infinity` (handshake only) | `RangeError` | none, WebSocket |
| Lua | `false` (handshake only) | error | none |
| C-nano | none | none | none |

Also found:

* C++ `Connection::wait_for_stream_update(double timeout = -1)` takes negative as no limit, and
  an infinite timeout overflows a cast to `int`. The spec has no timeout values test for the
  connection-wide wait.
* C++ and Java shipped "zero waits forever" in 0.8.0, and their 0.8.0 changelogs tell the reader
  to pass zero. Those entries were true of 0.8.0 and stay as they are.

## Decisions

| Client | No limit | Change |
| --- | --- | --- |
| Java | `null`, for `timeout`, `handshakeTimeout` and `stallTimeout` | Zero throws `IllegalArgumentException`. The connect timeout defaults to `null` |
| C++ | `std::nullopt`, the timeouts become `std::optional<std::chrono::milliseconds>` | Zero throws `std::invalid_argument`. A call passing a duration still compiles. `wait_for_stream_update` defaults to infinity and throws for negative or NaN |
| C# | `Timeout.InfiniteTimeSpan` | The connect timeout becomes `TimeSpan?`, `null` the default, which is no limit. Zero throws |
| Python | `None` | The connect timeout is checked as the others are |
| Others | unchanged | |

* Java uses `null` (ruled 2026-12-16): a `Duration` has no infinite value, and `null` matches
  Python and Rust. Leaving the argument out still gives the default, through the overloads.
* The connect timeout is in scope (ruled 2026-12-16), so zero means one thing across a signature.
* A clean break: a zero timeout fails at connect with an argument error, so no program waits
  forever unseen. C++ and Java changelogs get a **Breaking:** entry.

## Spec

* `test_connect_timeout_values`: TCP/IP, zero, negative and NaN raise the argument error, an
  infinite timeout connects. A `connect_timeout` field in the testee's `Connect`. Unsupported in
  clients with no connect timeout.
* `test_wait_for_update_timeout_values`, as the stream and event waits.
* The C++ and Java `[zero]` expected failures go.
