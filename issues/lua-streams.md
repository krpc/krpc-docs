# Lua: streams, events and reverse streams

**Status:** proposal, not scheduled. After 1.0.

The Lua client has no streams or events. Its 1.0 scheduling constructs leave out sections 2, 3
and 5 for that reason
([lua.md](../design/synchronization/scheduling/clients/lua.md)). Reverse streams wait for forward
streams, as a reverse stream reports its error as a stream update.

The client is single threaded and reads from the socket only while a call waits. A stream then
needs one of:

* **Reading during calls.** Each call keeps the stream updates it reads past. A loop that makes
  no calls sees no new values, so the client adds a `conn:poll()` that reads what has arrived.
* **A coroutine reader.** It needs a non-blocking transport, and a scheduler such as copas the
  client does not pick.

With streams in place, the rest follows the other clients:

* `add_stream` and `add_event` with a leading settings table, as `submit` takes one.
* `sample()` giving the value, tick and phase.
* `add_reverse_stream` with fixed leading arguments, updates merged per D42 and sent before the
  next request, and the error raised at the next `update`.
* Function streams and events, from the expression API.
