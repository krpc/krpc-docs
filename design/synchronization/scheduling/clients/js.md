# JavaScript

**Status:** settled 2026-11-24. Sections and shared rules in the [index](README.md).

Today's API, which this extends: every call returns a `Promise`. `conn.addStream(() =>
flight.getMeanAltitude())` runs the function to capture the call, without sending it, and resolves
with a `Stream<T>`. A `Stream` has `get()`, `value`, `wait()`, `rate`, `setRate()`, `addCallback`
and `remove()`. `addEvent`, `compile` and `run` take a server side function, either a compiled one
or a JavaScript function and the values it captures.

**Getters and setters.** A property is a pair of methods, `getPitch()` and `setPitch(value)`, so
every construct that takes a call captures one, as `addStream` does today:

```js
const pitch = await conn.addReverseStream((p) => control.setPitch(p));
pitch.update(0.5);
```

JavaScript is single threaded. Callbacks and promise reactions run on the event loop, between other
tasks, so no construct here has a thread of its own.

## 1. Phases and Tick Numbers

Generated from the `KRPC` service. `TickPhase` is a `RemoteFlags`, so `union` combines phases:

```js
const { TickPhase } = conn.krpc;
const phases = TickPhase.beforePhysics.union(TickPhase.afterPhysics);

const tick = await conn.krpc.getCurrentTick();   // bigint, null before the first tick
```

A tick is a `bigint`, as every `uint64` is. `getCurrentPhase()` is useful only inside a server side
function.

## 2. Streams and Events with Settings

A stream starts at `beforeInput` with no rate limit, as today:

```js
const alt = await conn.addStream(() => flight.getMeanAltitude());
```

To start a stream with other settings, pass an object of them first:

```js
const alt = await conn.addStream(
  { phases: TickPhase.afterInput, rate: 10 },
  () => flight.getMeanAltitude(),
);
const landed = await conn.addEvent({ phases: TickPhase.afterInput }, isLanded);
```

* The settings are `phases`, `rate` and `changesOnly`, each optional. `addEvent` takes no
  `changesOnly`.
* The settings lead because the second argument already holds the captured values of a JavaScript
  function, as in `addStream(({ flight }) => flight.meanAltitude, { flight })`. A settings object
  after the call could not be told apart from them.
* `addStream`, `addEvent`, `addReverseStream` and `submit` all take the settings first, in every
  call form.
* `changesOnly: false` sends an update every evaluation (section 3).

The phases can change while the stream runs, like the rate:

```js
await alt.setPhases(TickPhase.beforeInput.union(TickPhase.paused));
```

`setPhases` calls `SetStreamPhase`, and `phases` reads them. `Event` gains both through its stream.

## 3. The Tick and Phase of a Value

`get()` and `value` give the value, as today. `sample()` gives the value with the tick and phase
of its update, as one consistent object:

```js
const { value, tick, phase } = await alt.sample();
```

* A sample is a frozen object with `value`, `tick` and `phase`, as a structure is. `latest` is the
  synchronous form, as `value` is of `get()`.
* `tick` is a `bigint` and `phase` a `TickPhase`. Both are null from an older server and before the
  game's first tick.
* `sample()` waits for the first value, as `get()` does, and rejects with the stream's error.

A stream at several phases reports each phase's value in turn. To keep the value from one phase,
read it in a callback:

```js
const before = new Map();
alt.addSampleCallback(({ value, tick, phase }) => {
  if (phase.equals(TickPhase.beforePhysics)) before.set(tick, value);
});
```

`addCallback` keeps passing the value alone, and `addSampleCallback` passes the sample. Both follow
today's callback rules, so a callback that returns a `Promise` skips the values until it settles.

## 4. A Lockstep Loop

In 1.0 the loop awaits the generated procedures:

```js
const pitch = await conn.addStream(
  { phases: TickPhase.afterInput, changesOnly: false },
  () => flight.getPitch(),
);
try {
  for (;;) {
    const tick = await conn.krpc.waitForPhase(TickPhase.afterInput, true);
    const s = await pitch.sample();
    console.assert(s.tick === tick);
    await control.setPitch(controlLaw(s.value));
  }
} finally {
  await conn.krpc.releaseTick();
}
```

**Later: a loop helper.** An async iterator, so `for await` releases the hold itself:

```js
for await (const tick of conn.ticks(TickPhase.afterInput, { hold: true })) {
  await control.setPitch(controlLaw(pitch.value));
}
```

* `break`, `return` and an exception each call the iterator's `return()`, which calls
  `ReleaseTick`.
* A gap in the tick numbers writes a warning with `console.warn`. An `onMissed` setting takes a
  function in its place, called with the number of ticks missed.

## 5. Reverse Streams

**Of a procedure.** The function's parameters are the arguments each update gives. Other arguments
are fixed at registration:

```js
const pitch = await conn.addReverseStream((p) => control.setPitch(p));
pitch.update(0.5);                     // returns at once, latest wins

const group = await conn.addReverseStream(
  (state) => control.setActionGroup(5, state),
);
group.update(true);
```

* The client runs the function under capture, as `addStream` does, with a placeholder for each
  parameter. The call it builds is a template, and each update fills the placeholders' positions.
* Each parameter is used once, as an argument of the one call. Any other function is an error,
  such as `(p) => control.setPitch(p * 2)`. The error names both fixes: compute the argument
  before `update`, as in `pitch.update(p * 2)`, or compile the function (below).
* In TypeScript, `update` takes the function's parameter types. Each parameter needs an
  annotation, `(p: number) => control.setPitch(p)`, as TypeScript cannot infer it from the call.
* The settings lead, as for a stream: `addReverseStream({ phases: TickPhase.afterInput }, ...)`.

**Of a server side function.** A compiled function with parameters. Each update gives all of them:

```js
const steer = await conn.compile(
  ({ control }, p, y) => {
    control.pitch = p;
    control.yaw = y;
  },
  { control },
  [types.float, types.float],
);
const rs = await conn.addReverseStream(
  { phases: TickPhase.afterInput }, steer,
);
rs.update(0.1, 0);
```

A JavaScript function compiles to a block, so one reverse stream writes several properties in the
same tick.

**The `ReverseStream` object:**

| Member | Does |
| --- | --- |
| `update(...)` | Sends the latest arguments, and returns nothing. Throws the error that ended the stream |
| `phases`, `setPhases()` | The phases it applies at, as on a stream |
| `addEndCallback(cb)` | Called with the error once, as on a stream |
| `remove()` | Calls `RemoveStream`. Also `[Symbol.asyncDispose]`, for `await using` |

`update` returns no `Promise`, so a loop of updates never waits on the server. An update sent after
the stream ended throws at the next `update`.

**Sending, and reverse stream batches.** As in [Python](python.md#5-reverse-streams) (D42,
D43). A reverse stream batch is an object with an explicit send, as a call batch is:

```js
const updates = conn.newReverseStreamBatch();
updates.update(pitch, 0.1);
updates.update(yaw, 0);
updates.send();
```

## 6. Calls While Paused, and the Auto-pilot at a Phase

All generated, set like any property:

```js
await conn.krpc.setCallsWhilePaused(true);
await autoPilot.setPhase(TickPhase.afterInput);
```

A manual auto-pilot, `setPhase(TickPhase.none)`, computes when the loop calls `update()`.

## 7. `submit` and Futures

1.0 (D40). Every call already returns a `Promise` and sends at once, so a plain call is a
non-blocking one. `submit` adds what a `Promise` lacks, for the calls that need it:

```js
const staged = conn.submit(() => control.activateNextStage());
for await (const tick of conn.ticks(TickPhase.afterInput, { hold: true })) {
  await steer();
  if (staged.settled) break;
}
const newVessels = await staged;
```

* `submit` returns a `Future<T>`, a `Promise<T>` subclass with `cancel()`, `settled` and `sample`.
  `cancel()` stops an operation ([operations.md](../operations.md)), and does nothing for a plain
  call, as the server has no cancel for one. `sample` gives the value with the tick and phase where
  the call completed.
* A `signal` setting takes an `AbortSignal`, the JavaScript form of cancellation, which calls
  `cancel()`: `conn.submit({ signal }, () => control.activateNextStage())`.
* A plain call of an operation, `await control.activateNextStage()`, resolves when the operation
  completes, as today. It has no cancel.
* `submit(steer, 0.1, 0)` runs a compiled function once, as `run` does.
* JavaScript needs no async twins. The generated methods are the async form.

## 8. Batches

After the split. A batch sends its calls in one request:

```js
const batch = conn.newBatch({ phase: TickPhase.afterInput });
const alt = batch.submit(() => flight.getMeanAltitude());
batch.submit(() => control.setPitch(0.1));
await batch.send();
console.log(await alt);
```

`phase`, operations in a batch and pacing a loop of batches are as in
[Python](python.md#8-batches). `send()` is explicit, as in C# and Java, and resolves once the
request is written. A batch never sent is never run.

An update inside a batch, and the rule against nesting, are as in [Python](python.md#8-batches).

## 9. Fire-and-forget

After the split. `noResponse` is a setting, so it leads with the others:

```js
conn.submit({ noResponse: true }, () => control.setPitch(0.1));
batch.send({ noResponse: true });
```

`submit` with `noResponse` returns undefined. The futures of a batch sent that way never settle.
The rest is as in [Python](python.md#9-fire-and-forget).

## 10. Async Integration

The client is asynchronous already, so this section is a check:

| An async program needs | Built from | Gap |
| --- | --- | --- |
| A call that does not block | Every call | None |
| A write with no reply | Reverse stream `update`, `noResponse` | None |
| Awaiting a stream's next value | `stream.wait()` | None |
| Awaiting an event | `event.wait()` | None |
| A lockstep loop | `waitForPhase`, `releaseTick` in a `finally` | `for await` helper later (section 4) |
| Cancelling | `Future.cancel`, an `AbortSignal` | Plain calls run on |
| Connecting | `connect()` | None |

## Settled

2026-11-24: a settings object leads, in every construct that takes a call. Reverse streams of a
procedure by capture, with placeholders. A function the capture cannot build is an error naming
both fixes.
