# Flaky tests seen in the 0.8 cycle

Three tests failed once and passed on a rerun, with no change in between. Each needs its cause found and fixed, or its wait made robust.

**SCANsat `TestScanSat::test_state_out_of_range`** (in-game). Failed in three full mod runs, on 2026-11-12, 2026-11-13 and 2026-11-30, and passed on rerun each time. The state read `off` each time. SCANsat stops a scanner whose vessel is short of electric charge, and retries every 30 ticks. The craft holds 850 charge and its RTG gives 0.75/s. `test_scan` draws 1.75/s for an hour, and this test's scanner 2.5/s, so the batteries can be flat. Confirmed in game on 2026-12-14: the hour of scanning took the charge from 850 to 0, and the scanner then read `off` in 137 of 148 samples. After a refill it read out of range in all 149. Fixed by #1510, which fills the batteries before each test. Waiting for the state would hide the cause, as `Scanner.State` also reads out of range before SCANsat's first update.

**FAR `TestFlightAeroFAR::test_simulate_aerodynamic_wrench_reference_frames`** (in-game). Failed late in long runs on 2026-10-15 and 2026-11-13, and passed on rerun both times. On 2026-10-15 the force differed by about 65 kN between reference frames, against a tolerance of 55 N. The stock variant has not failed. Suspect FAR state carried over from earlier tests in the same game: run the class after the rest of the FAR tests, and compare.

**C++ `test_concurrency.py::test_wait_on_condition_object`** (client conformance, local socket). Failed once in `//:test` on 2026-11-13 with a `BrokenPipeError` as the driver wrote to the testee, and passed on rerun. Python lists the same test as `@flaky` for a dispatcher race, which may or may not be the C++ cause. Until it is fixed, it takes `@flaky` in `client/cpp/conformance/expected-failures.txt`.

**Tests.** Each fixed test passes in repeated runs: the in-game ones in a few full mod runs, and the conformance one under `--runs_per_test`.

Labels: `bug`, `tools`, plus `ksp` and `mods` for the in-game tests, and `client` and `cpp` for the conformance test. Milestone: none, as repo tooling.
