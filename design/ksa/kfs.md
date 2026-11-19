# kFS: Audit and kRPC API

**Status:** in progress. Phases 1 and 2 are done and tested in game. Of phase 3, the `AutoPilot`
rule and a tutorial are done. Audited 2026-11-19 against KSA build 2026.11.16.5901, from the
decompiled game. Part of [kRPC for KSA](README.md). The
[service rules](api/README.md#service-rules) apply.

kFS ("kitten Flight Software") is a flight computer that runs player programs inside the game.
Build 5901 ships it as a prototype: 415 types under `KSA.Kfs.*`, about 30,000 lines. This doc
summarizes how it works, then proposes what kRPC exposes: program upload and control, and a
two-way channel between a running program and a kRPC client.

## How kFS Works

### Parts

| Part | Namespace | Does |
| --- | --- | --- |
| kC compiler | `Kfs.KC`, `Kfs.Compiler` | Compiles a C subset (`.c`, `.h`) to a VM image. Ships `math.h`, `vecmat.h` and a generated `vehicle.h` |
| kASM assembler | `Kfs.KAsm` | Assembles `.kasm` files. kC calls kASM functions through generated headers |
| kVM | `Kfs.Vm` | A stack machine with a cycle budget per tick, tasks, traps, a profiler and a NaN watch |
| Vehicle host | `Kfs.Host`, `KfsVehicleHost` | Runs one computer per vehicle in the physics step, in place of the stock flight computer |
| Services | `KfsServices` | The program's system calls: staging, attitude holds, throttle, burns |
| Workbench | `Kfs.Host.Workbench` | Build, load, start, stop, peek and poke. Also runs a bench machine with no vehicle |
| UI | `KfsEditorWindow`, `KfsDebugWindow`, `KfsReferenceWindow` | An editor, a debug window with a flame graph, and a reference |
| Console | `KfsConsoleCommands` | The `kfs` command, with 36 verbs |

### The Gate

* kFS is off unless `KFS_PROTOTYPE=1` is set, `kfs on` is typed in the console, or the kFS Debug
  window turns it on. The flag is `KfsPrototype.Enabled`, a public static setter.
* The release build carries all of it. The 5901 notes call it a prototype, with the stock GNC
  blocks removed "until interfaces are established".
* Turning the flag off stops every computer and hands each vehicle back to the pilot.

### A Vehicle's Computer

* `Vehicle.KfsHost` is null until a program is loaded onto the vehicle. `KfsVehicleHost.For`
  creates it.
* Each vehicle has one computer, a `VehicleComputer`. It runs the bench part, a Mk2. The catalogue
  lists five computer parts, from an 8-bit sequencer to the radiation-hardened Mk3. None is a
  vehicle part yet.
* **The game does not save a computer.** A reload or a change of system drops the program.
* A program runs at a fixed tick rate of 5 to 100 Hz, 50 by default, at 1 MHz of cycles per
  second. A tick past its budget overruns. Up to 16 tasks share the ticks.
* `ComputerState` is `NoSoftware`, `Standby`, `Boot`, `Running`, `Idle` or `Halted`. A trap
  (divide by zero, bad address, stack overflow, ...) halts it. The trap records the code, the
  task and the program counter, which the debug info maps to a source line.

### Control Modes

`ControlMode` comes from the program:

| Mode | Set by | The vehicle is flown by |
| --- | --- | --- |
| `Pilot` | The default | The stock flight computer. The program asks it for attitude holds, throttle and burns through services |
| `FullControl` | `#pragma kfs claim ALLOCATION` | The program. It writes thruster pulses, engine throttles and gimbal angles to its command block. The stock computer does not run |

`PhysicsBubble` calls `KfsDispatch.TryComputeControl` in place of `FlightComputer.ComputeControl`.
Any exit (stop, kill, trap, fault, a new load, flag off) hands control back: burn mode manual,
zero-rate hold, engines off.

### The Program's Interface

| Interface | Direction | Contents |
| --- | --- | --- |
| System block | Host to program | Tick, time, cycles used, budget, overruns, mission elapsed time, reset cause |
| Bus messages | Both | Ten fixed messages, subscribed and published by `#pragma kfs subscribe/publish`. The host publishes navigation, flight data, vehicle properties, burn status, pilot input, flight computer settings and the burn plan |
| Services | Program to host | 20 system calls: `log`, `trace`, `halt`, two sleeps, `stage`, attitude holds and profile, throttle, engine switch, `translate`, two burn planners, burn start and abort. The sleeps and `translate` are not serviced yet |
| Command block | Program to host | Actuator commands, in full control only |
| Console log | Program to host | `kfs_logf` lines, at most 10 per game second |
| Trace channels | Program to host | `trace(channel, v)` floats, up to 64 channels of 2,048 samples |

The message catalogue is fixed and embedded in the game. A program can only publish and subscribe
the catalogue's messages, and a program cannot define its own.

### Host Access

* The workbench loads with `Computer.Enqueue(c => c.Load(image, layout))`. The compiler is
  `Compiler.Compile(CompileInput)`, which takes the source files as a name to text map. The
  workspace folder is `Documents/My Games/Kitten Space Agency/kfs`.
* `Enqueue` runs an action on the physics thread at the vehicle's next dispatch, between ticks.
  A vehicle is dispatched only while it is in the physics bubble and the game is not paused.
* `HostComputer.Snapshot` is published for the UI. It holds the state, tasks, trap, profile and
  performance figures, and a copy of RAM once `WantRam` is called.
* `HostComputer.Leaves` lists every scalar in the program's globals by path, such as
  `mailbox.args[2]`, with its address, kind and size. It comes from the image's debug info.
* `KvmMachine.ReadRam` and `WriteRam` read and write that memory. `kfs peek` and `kfs poke` use
  them.

## Interplay With kRPC Control

| kRPC call | Pilot mode | Full control |
| --- | --- | --- |
| `Control` inputs (`ManualControlInputs`) | Fly the vehicle as the pilot's do. The program sees them in `MSG_PILOT_INPUT` | Not applied. The program still sees them in `MSG_PILOT_INPUT` |
| `AutoPilot`, flight computer settings | Applied. `KfsServices` records the change as the pilot's | Not applied |
| `Control.Throttle` during a program's `set_throttle` | Takes the throttle back from the program | Not applied |

The table is from the code. Each row needs an in-game check before kRPC documents it.

A program's services also need the vehicle under control. On a vehicle with no crew or powered
probe core, the game rejects `set_throttle` and `engines_on` ("the service override doesn't
apply while the vehicle isn't controllable"), though kRPC's `Control` inputs still fly it.

## Proposed API

A second service, `KFS`, beside `KSA`. `KFS.Available` is the prototype flag, as a mod service's
`Available` is the mod. The API is expected to change with each game build, and a separate
service keeps that churn out of `KSA`. KSA is in early access, so it is shipped anyway, marked
as following a prototype.

### Programs

```python
computer = conn.kfs.computer(vessel)
result = computer.load({'main.c': source})
for d in result.diagnostics:
    print(d.file, d.line, d.message)
computer.start()
```

| Member | Game counterpart |
| --- | --- |
| `KFS.Available` | `KfsPrototype.Enabled`. Returns the flag, and sets it as `kfs on` and `off` do |
| `KFS.Computer(vehicle)` | `KfsVehicleHost.For` |
| `Computer.Load(files)` → `BuildResult` | `Compiler.Compile` (or the assembler, by extension), then `VehicleComputer.Load` |
| `Computer.LoadFile(path)` | A project in the kFS workspace, as `kfs load --vehicle` |
| `BuildResult.Ok`, `Diagnostics` | `AssembleOutcome`. `Diagnostic` has severity, code, file, line, column and message |
| `Computer.Start()`, `Stop()`, `Reset()`, `Kill()` | `TryStart`, `Stop`, a `Player` reset, `KillSwitch` |
| `Computer.State`, `Mode`, `UnderControl` | `ComputerState`, `ControlMode`, `UnderKfsControl` |
| `Computer.TickRate`, `CyclesUsed`, `CycleBudget`, `Overruns` | The snapshot |
| `Computer.Trap` → `Trap` | `TrapSnapshot`: code, function, file, line. `null` when not trapped |
| `Computer.Fault` | `HostFault`, a host exception that halted the computer |
| `Computer.Log(since)`, `Computer.Headers` | `ConsoleLog` lines with their times, and the generated `vehicle.h` |

### Shared Globals

The program declares the channel in kC:

```c
struct { uint32_t seq; float heading; float pitch; } command;
struct { uint32_t ack; float error_rad; } status;
```

The client writes the command and waits for the program to acknowledge it:

```python
computer.write_globals({'command.heading': 90.0,
                        'command.pitch': 45.0,
                        'command.seq': seq})
ack = conn.add_stream(computer.read_global, 'status.ack')
```

| Member | Game counterpart |
| --- | --- |
| `Computer.Globals` | `Leaves` paths |
| `Computer.ReadGlobal(path)` → `double` | `GlobalLeaf.Read` on the snapshot's RAM. Streamable |
| `Computer.WriteGlobals(values)` | One `Enqueue` that writes every value, so the program sees all of them on one tick |
| `Computer.TraceChannels`, `Computer.Trace(channel)` | `TraceStore`: the channels, and the latest sample |

## Two-Way Channels

kRPC-MechJeb called MechJeb's own methods by reflection. kFS has no method to call: the program
runs in a VM, and talks to the host only through the interfaces above. The options:

| Channel | Direction | Game change | Verdict |
| --- | --- | --- | --- |
| Shared globals, read and written by path | Both | None | **Proposed.** Any data, with a sequence number for message semantics. kRPC events and streams wait on the program's side |
| Console log | Program to client | None | **Proposed**, for status text. Rate-limited, so poor for data |
| Trace channels | Program to client | None | **Proposed**, for named floats |
| `MSG_PILOT_INPUT` | Client to program | None | Works now through `Control`: six axes, throttle, engine switch, stage presses. Documented, no new API |
| A host message for kRPC | Both | A catalogue entry, or a range of free message ids | Would be the clean form. The `MESSAGE` wake event already exists for it. To raise with the KSA developers |
| A kRPC system call from the program | Program to client | A service id, and a hook in `VehicleComputer` | Not possible now. The shared globals give the same effect: the program posts a request, the client serves it and acknowledges |

Writes land between ticks, so a program never sees half of a `WriteGlobals`. Reads come from the
latest snapshot, so one read call sees one tick.

## Other kFS APIs

| API | Use | Priority |
| --- | --- | --- |
| Burn status and handles | A program's burns, from `MSG_BURN_STATUS` | Later. `KSA.Burn` already covers the burns |
| Profiler and performance | Per-function cycles, host time per tick | Later. The debug window shows them |
| The bench machine | Runs a program with no vehicle, n ticks at a time. Tests for players' programs, run from a client | Later |
| Computer parts | The catalogue's five parts and their limits | When a part exists on vehicles |
| Bus messages | Read any catalogue message by field | Later. Shared globals cover a program's own data |
| Frame budget | `kfs budget` | Left out. It is a global debug setting |

## Decisions

| Question | Decision |
| --- | --- |
| Waiting for the physics thread | The calls that change the computer wait until it applies the change, however long that takes. A call fails if the vehicle is destroyed while it waits |
| Lost on reload | Accepted. The client loads the program again |
| Control conflicts | `AutoPilot` throws on any change while a program controls the vehicle, in either mode. `Control` inputs are not yet checked in game |
| Thread safety | Reads go through the game's snapshot, log and trace store, which lock or publish a copy. Writes are queued for the physics thread. The in-game tests pass with this, with no sign of a race |

## Phases

| Phase | Adds | Tested in game with |
| --- | --- | --- |
| 1. Programs | The service, `Computer`, load with diagnostics, start, stop, reset, kill, state, trap, log | One of the game's examples. A divide by zero for the trap |
| 2. Shared globals | `Globals`, `ReadGlobal`, `WriteGlobals`, trace channels | A mailbox program that echoes a value. A stream of the acknowledgment |
| 3. Control | The interplay table checked, the `AutoPilot` rule, a tutorial | A pilot-mode hold, then a full control program, against `Control` and `AutoPilot`. The `AutoPilot` rule and the tutorial are done |
| 4. Extras | Headers, the bench machine, profiling | As each one needs |

## Built Differently

| Phase | Change | Why |
| --- | --- | --- |
| 1 | `Computer.Build(files)` gives the diagnostics, and `Load(files)` throws on errors, in place of a `BuildResult` | A list of structures is simpler for every client than a structure holding a list |
| 1 | No `LoadFile(path)` | The game's workbench builds a workspace file with side effects on its editor. A client reads the file itself |
| 1 | `Log` is the console's lines, with `ClearLog` | A client clears the log, then reads what follows |
| 1 | `Diagnostic` and `Trap` are structures, and `TrapCode` an enumeration | Snapshots read in one call |
| 1 | No `Headers` | Left for phase 4 |

## Tutorial

"Launching with kFS", in the kRPC for KSA tutorials, launches the Rocket with a kC program flying
the ascent in pilot mode. The program reports its phase, altitude, apoapsis, pitch and available
thrust in a `telemetry` global. The script writes a `request` global to lift off, and to stage
when the reported thrust drops to zero. The program acknowledges a staging once the next stage
has thrust, so the script never asks twice for one stage.

| Finding | Effect on the tutorial |
| --- | --- |
| The Rocket is the only stock launcher. Gemini7 starts in orbit, and Hunter, Banjo and Polaris are kittens on EVA | The tutorial uses the Rocket |
| The Rocket's first stage reaches an apoapsis of 200 km, and runs dry at about 357 km | The target apoapsis is 400 km, so the script always stages |
| The Rocket launches with an empty seat, so its control state is `NoCrew` | The script seats a kitten. The game updates the control state at its next frame, so the script waits for it |
| `.c` files under the docs' scripts are compiled as C-nano examples | The docs build leaves the kC program out of that check |

The in-game test runs the script, and checks its output for the staging request and the
program's "staged 1" log line. The flight takes about three and a half minutes.
