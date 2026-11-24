# Lua

**Status:** settled 2026-11-24. Sections and shared rules in the [index](README.md).

Today's API, which this extends: the stubs are built at connect time, with no generated code. A
property is a `get_x` and a `set_x` on its class, also reached as `obj.x`. `conn:get_call(proc,
...)` and `conn:get_call_template(proc)` build a `ProcedureCall` from a stub, and `conn:run(func,
...)` runs a server side function built with the expression API. The client is single threaded
and blocking, and has no streams or events. It reads from the socket only while a call waits for
its response.

**Getters and setters.** A call is a stub and its arguments, as `get_call` takes them. The stub
of a property is its getter or setter, given the object first:

```lua
local alt = conn:submit(Flight.get_mean_altitude, flight)
conn:submit(Control.set_pitch, control, 0.1)
```

## 1. Phases and Tick Numbers

From the `KRPC` service, as every procedure is. `TickPhase` is a `RemoteFlags`, so `union`
combines phases:

```lua
local TickPhase = conn.krpc.TickPhase
local phases = TickPhase.before_physics:union(TickPhase.after_physics)

local tick = conn.krpc.current_tick   -- nil before the first tick
```

A tick is an integer on Lua 5.3 and 5.4, and a double on 5.1 and LuaJIT, exact to 2^53 as other
`uint64` values are. `current_phase` is useful only inside a server side function.

## 2. Streams and Events with Settings

None. The client has no streams, and this work adds none. A loop polls with a call, or holds the
tick (section 4).

## 3. The Tick and Phase of a Value

None, as for section 2. A value read in a lockstep loop comes from the held tick and phase.

## 4. A Lockstep Loop

In 1.0 the loop calls the procedures directly:

```lua
local krpc = conn.krpc
local ok, err = pcall(function()
  while true do
    local tick = krpc.wait_for_phase(TickPhase.after_input, true)
    control.pitch = control_law(flight.pitch)
  end
end)
krpc.release_tick()
if not ok then error(err, 0) end
```

Every call in the held phase reads and writes that tick, so the loop needs no stream.

**Later: a loop helper.** An iterator for a generic `for`:

```lua
for tick in conn:ticks(TickPhase.after_input, { hold = true }) do
  control.pitch = control_law(flight.pitch)
end
```

* On Lua 5.4 the iterator returns a to-be-closed value as its fourth result. `break`, `return` and
  an error each close it, which calls `ReleaseTick`.
* Lua 5.1 to 5.3 and LuaJIT have no to-be-closed values. There the hold is released by the next
  `ticks` loop, by `conn:release_tick()`, or by the hold's timeout.
* A gap in the tick numbers writes a warning to standard error, as deprecation warnings do. An
  `on_missed` setting takes a function in its place, called with the number of ticks missed.

## 5. Reverse Streams

None in 1.0. A reverse stream reports its error as a stream update, and the client has no streams
to read one. Reverse streams follow forward streams in a later client release, in [lua-streams.md](../../../../issues/lua-streams.md). Until then a loop
writes with calls, which land in the held phase during a hold.

## 6. Calls While Paused, and the Auto-pilot at a Phase

From the services, set like any property:

```lua
conn.krpc.calls_while_paused = true
vessel.auto_pilot.phase = TickPhase.after_input
```

A manual auto-pilot, `phase = TickPhase.none`, computes when the loop calls `update()`.

## 7. `submit` and Handles

1.0 (D40). `submit` sends the call and returns a handle at once:

```lua
local alt = conn:submit(Flight.get_mean_altitude, flight)
conn:submit(Control.set_pitch, control, 0.1)
print(alt:result())
```

`submit` of an operation starts it ([operations.md](../operations.md)):

```lua
local staged = conn:submit(Control.activate_next_stage, control)
while not staged:done() do
  krpc.wait_for_phase(TickPhase.after_input, true)
  steer()
end
krpc.release_tick()
local new_vessels = staged:result()
```

* A handle has `result()`, `done()` and `cancel()`. `result()` reads messages until the call's
  response, keeping the others for their handles, and raises the call's error.
* `done()` reads what has already arrived, without blocking. Any later call also reads responses,
  so a handle completes while the program makes other calls.
* `cancel()` stops an operation, and returns false for a plain call, as the server has no cancel
  for one.
* `conn:submit(func, ...)` runs a compiled function once, as `run` does, without waiting.
* A handle left unread keeps its response on the connection until it is read or collected.
* With no streams, there is no `sample()`.

## 8. Batches

After the split. A batch sends its calls in one request:

```lua
local batch = conn:batch(TickPhase.after_input)
local alt = batch:submit(Flight.get_mean_altitude, flight)
batch:submit(Control.set_pitch, control, 0.1)
batch:send()
print(alt:result())
```

`phase`, operations in a batch and pacing a loop of batches are as in
[Python](python.md#8-batches). `send()` is explicit, as in the other clients. A batch never sent is
never run.

## 9. Fire-and-forget

After the split. A settings table leads:

```lua
conn:submit({ no_response = true }, Control.set_pitch, control, 0.1)
batch:send({ no_response = true })
```

`submit` with `no_response` returns nil. The rest is as in [Python](python.md#9-fire-and-forget).

## 10. Async Integration

Lua has coroutines, with no standard event loop. The client blocks on its socket, so a coroutine
scheduler such as copas would need a non-blocking transport. Out of scope until a user asks.

| An async program needs | Built from | Gap |
| --- | --- | --- |
| A call that does not block | `submit`, `done()` | None |
| A write with no reply | `no_response` | Reverse streams later |
| Awaiting a value or an event | Polling with calls | No streams |
| A lockstep loop | `wait_for_phase`, `release_tick` | `ticks` later |
| Cancelling | Handle `cancel()` | Plain calls run on |
| Coroutines | None | Needs a non-blocking transport |

## Settled

2026-11-24: no streams, events or reverse streams in 1.0, revisited in
[lua-streams.md](../../../../issues/lua-streams.md). `submit` takes a stub and its arguments, as
`get_call` does, and returns a handle read on demand. Settings lead in a table.
