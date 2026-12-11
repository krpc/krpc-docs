# C-nano

**Status:** settled 2026-11-24. Sections and shared rules in the [index](README.md).

Today's API, which this extends: each procedure is a generated `static inline` function taking
the connection, an out parameter for the result, and the arguments. Each also has a `_call` form
filling a `krpc_schema_ProcedureCall` and a `_call_template` form, for server side functions.
`krpc_run_function` returns encoded bytes, as C has no generics. The client is single threaded
and blocking, and has no streams or events. It reads from the transport only while a call waits
for its response, and targets microcontrollers as well as desktops.

**Getters and setters.** A property is a getter, `krpc_SpaceCenter_Control_Pitch`, and a setter,
`krpc_SpaceCenter_Control_set_Pitch`, each with its `_call` form. A construct that takes a call
takes the `_call` form, as `krpc_run_function` takes an expression.

## 1. Phases and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a flags enumeration, so `|` combines phases,
as for other generated flags:

```c
krpc_KRPC_TickPhase_t phases =
    KRPC_KRPC_TICKPHASE_BEFOREPHYSICS | KRPC_KRPC_TICKPHASE_AFTERPHYSICS;

uint64_t tick;
bool none;
// none before the first tick
krpc_KRPC_CurrentTick(conn, &tick, &none);
```

The nullable tick takes the value and a null flag, as other nullable results do.
`CurrentPhase` is useful only inside a server side function.

## 2. Streams and Events with Settings

None. The client has no streams, and this work adds none. A loop polls with a call, or holds the
tick (section 4).

## 3. The Tick and Phase of a Value

None, as for section 2. A value read in a lockstep loop comes from the held tick and phase.

## 4. A Lockstep Loop

The loop calls the generated procedures directly:

```c
krpc_error_t err;
while (true) {
  uint64_t tick;
  err = krpc_KRPC_WaitForPhase(conn, &tick,
                               KRPC_KRPC_TICKPHASE_AFTERINPUT, true);
  if (err != KRPC_OK) break;
  float pitch;
  if ((err = krpc_SpaceCenter_Flight_Pitch(conn, &pitch, flight)))
    break;
  if ((err = krpc_SpaceCenter_Control_set_Pitch(
           conn, control, control_law(pitch))))
    break;
}
krpc_KRPC_ReleaseTick(conn);
```

* Every call in the held phase reads and writes that tick, so the loop needs no stream.
* C has no destructors, so the program releases the hold on every exit. A sketch that resets
  without a release relies on the hold's timeout.
* No loop helper. A macro hiding the release would hide the exits it misses.

## 5. Reverse Streams

None. A reverse stream reports its error as a stream update, and the client has no streams to
read one. A loop writes with calls, which land in the held phase during a hold.

## 6. Calls While Paused, and the Auto-pilot at a Phase

Generated, set like any property:

```c
krpc_KRPC_set_CallsWhilePaused(conn, true);
krpc_SpaceCenter_AutoPilot_set_Phase(conn, auto_pilot,
                                     KRPC_KRPC_TICKPHASE_AFTERINPUT);
```

A manual auto-pilot, phase `KRPC_KRPC_TICKPHASE_NONE`, computes when the loop calls
`Update`.

## 7. `submit` and Handles

1.0 (D40). `krpc_submit` takes the `_call` form and returns a handle at once:

```c
krpc_schema_ProcedureCall call;
krpc_SpaceCenter_Control_ActivateNextStage_call(conn, &call, control);
krpc_handle_t staged;
krpc_submit(conn, &staged, &call);
krpc_free_procedure_call(&call);

bool done = false;
while (!done) {
  krpc_KRPC_WaitForPhase(conn, &tick, KRPC_KRPC_TICKPHASE_AFTERINPUT,
                         true);
  steer();
  krpc_done(conn, &done, staged);
}
krpc_KRPC_ReleaseTick(conn);

krpc_bytes_t result;
krpc_result(conn, &result, staged);
```

* The result is encoded bytes, as from `krpc_run_function`. The program decodes it at the type it
  knows.
* `krpc_result` reads until the handle's response, and returns the call's error.
* `krpc_done` reads what has already arrived, without blocking.
* `krpc_cancel` stops an operation, and reports false for a plain call.
* Responses read past wait in a fixed table of pending handles, sized at compile time by
  `KRPC_MAX_PENDING`. A full table fails `krpc_submit` with an error code of its own. A
  response that arrives for no handle in the table is dropped.
* `krpc_free_handle` drops a handle and its response, read or not.

## 8. Batches

After the split. A batch is the same pattern with one send:

```c
krpc_batch_t batch;
krpc_batch_init(&batch, KRPC_KRPC_TICKPHASE_AFTERINPUT);
krpc_batch_submit(&batch, &alt, &alt_call);
krpc_batch_submit(&batch, &set, &pitch_call);
krpc_batch_send(conn, &batch);
```

`phase`, operations in a batch and pacing are as in [Python](python.md#8-batches). A batch never
sent is never run.

## 9. Fire-and-forget

After the split. A flag on the submit:

```c
krpc_submit_no_response(conn, &pitch_call);
krpc_batch_send_no_response(conn, &batch);
```

No handle and no table entry, which suits a microcontroller writing every tick. The rest is as in
[Python](python.md#9-fire-and-forget).

## 10. Async Integration

None. C has no event loop, and the transports block. A sketch interleaves work with `krpc_done`.

## Settled

2026-11-24: no streams, events or reverse streams. `submit` is in 1.0, and a handle's result is
encoded bytes, as from `krpc_run_function`, with no generated form per procedure. The `KRPC`
service's names keep the service part, as `krpc_KRPC_WaitForPhase`
(ruled 2026-12-11, [cnano-krpc-service-prefix.md](../../../../issues/cnano-krpc-service-prefix.md)).
