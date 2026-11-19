# CI: compile the Arduino library with an Arduino toolchain

No build compiles the Arduino library, so a packaging mistake reaches users. The library failed to compile from 0.5.4 to 0.7.0: the nanopb sources included their headers by bare name, and the release step moved the headers to `src/krpc_cnano/`. An installed Nanopb library hid the error on the maintainer's machine.

The 0.8.0 release step rewrites those includes. The fix was checked by hand only.

## Proposal

Phase 2 of [cnano-arduino.md](../design/cnano-arduino.md):

* `//client/cnano:arduino` packages the library as a zip, with the include rewrite, the `.cpp` renames and `PB_NO_ERRMSG` in a genrule. `63-release-arduino.py` keeps only the commit and tag.
* `client/cnano/test-arduino.sh ARCHIVE [BOARD]` compiles the example sketch, a sketch including every service header and a ports sketch, in a fresh `ARDUINO_DIRECTORIES_USER`, so no other library can supply a header.
* The CI job `linux-build-client-cnano-arduino`, beside the vcpkg job, with a pinned `arduino-cli` and a cached `~/.arduino15`.
* The release step runs the test before it pushes.

## Checked by hand

`doc/src/scripts/cnano/ConnectingArduino.ino` compiled with arduino-cli 1.5.1 on 2026-11-19, against the library the 0.8.0 release step builds:

| Core | Board | Result |
| --- | --- | --- |
| `arduino:avr` 1.8.8 | `uno`, `leonardo`, `mega` | builds |
| `arduino:samd` 1.8.14 | `mkrzero` | builds |
| `arduino:renesas_uno` 1.6.0 | `minima` | builds |
| `arduino:sam` 1.6.12 | `arduino_due_x` | builds |

With the includes not rewritten, the Uno build fails on `pb_common.h`. The design's other boards (`nona4809`, `nano33ble`, `pico`) are not checked, as their cores are not installed.
