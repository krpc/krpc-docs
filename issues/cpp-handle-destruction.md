# C++: what destroying the last handle to a stream or call does

**Status:** proposal, not scheduled. Revisit after 1.0 of the C++ client.

A `Stream` destroyed with its last copy leaves the stream running on the server, until `remove()`
or the connection closes. The scheduling constructs follow it
([cpp.md](../design/synchronization/scheduling/clients/cpp.md)):

```cpp
{
  auto pitch = control.set_pitch_reverse_stream();
  pitch.update(0.5f);
}  // the reverse stream stays registered
```

* A `ReverseStream` left running keeps applying its last update at its phases.
* A `Future` destroyed before it completes leaves the call or operation running, and its result is
  dropped.

RAII would remove the stream, and cancel an operation, when the last copy is destroyed. That
matches C++ habits and frees the server's stream. It changes `Stream` as well, a breaking change,
and a stream added only for its callbacks would need a copy kept alive.

To decide: keep the current rule, or remove on the last destruction for all three, with a
`detach()` to keep one running.
