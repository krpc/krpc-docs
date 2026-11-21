# C-nano: a Pico SDK library and release

A Raspberry Pi Pico program built with the Pico SDK can only use C-nano by copying its sources into
the project and writing a transport. `communication.h` detects no platform under the Pico SDK, so
no built-in transport compiles. No package installs the client.

The Pico also runs C-nano through the Arduino `mbed_rp2040` and earlephilhower cores, covered by
[cnano-arduino-boards.md](cnano-arduino-boards.md). [micropython-client.md](micropython-client.md)
names C-nano from C on the Pico as its approach D.

## Proposal

* A CMake `INTERFACE` library, `krpc_cnano`, that a Pico SDK project adds with
  `add_subdirectory` or `FetchContent`, in the style of the SDK's own libraries.
* Built-in transports for the Pico SDK, chosen at run time:
  * UART, through `hardware_uart`.
  * USB CDC, through `pico_stdio_usb`.
  * TCP/IP on the Pico W and Pico 2 W, through lwIP and `pico_cyw43_arch`.
* An example project for the Pico W that connects over Wi-Fi and makes one call, compiled in CI for
  the `pico` and `pico2_w` boards.
* A release archive of the library on the GitHub release, as the Pico SDK has no package registry.
* A section in the C-nano guide, with the example.
