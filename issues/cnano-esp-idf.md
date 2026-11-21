# C-nano: an ESP-IDF component and release

An ESP32 program built with ESP-IDF can only use C-nano by copying its sources into the project and
writing a transport. `communication.h` detects no platform under ESP-IDF, so no built-in transport
compiles, and the program supplies a `krpc_transport_t` of its own. No package installs the client.

The Arduino core for ESP32 is a separate route, covered by
[cnano-arduino-boards.md](cnano-arduino-boards.md).

## Proposal

* Package `client/cnano` as an ESP-IDF component: a `CMakeLists.txt` calling
  `idf_component_register`, and an `idf_component.yml` with the version and license.
* Built-in transports for ESP-IDF, chosen at run time as on the other platforms:
  * UART, through the `uart_read_bytes` and `uart_write_bytes` driver calls.
  * TCP/IP, through lwIP's sockets API. Check first whether the POSIX socket transport builds
    against it unchanged.
* An example project that connects over Wi-Fi and makes one call, compiled in CI with the ESP-IDF
  Docker image.
* A release step publishing the component to the ESP Component Registry, beside the Arduino and
  vcpkg steps.
* A section in the C-nano guide, with the example.
