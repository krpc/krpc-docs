# C-nano: more Arduino boards

The Arduino library is checked on six boards from four official cores, by hand
([cnano-arduino-ci.md](cnano-arduino-ci.md)). Many users run a board from a core outside that list,
such as an ESP32 or a Raspberry Pi Pico. Whether the library compiles on those cores is unknown.

## Proposal

Check each board locally with `client/cnano/test-arduino.sh`, fix what fails, then add it to the
CI board list from [cnano-arduino.md](../design/cnano-arduino.md) phase 2.

| Core | Boards | Notes |
| --- | --- | --- |
| `arduino:megaavr` | `nona4809` (Nano Every) | In the phase 2 list, not yet checked |
| `arduino:mbed_nano` | `nano33ble` | In the phase 2 list, not yet checked |
| `arduino:mbed_rp2040` | `pico` | In the phase 2 list, not yet checked |
| `esp32:esp32` | `esp32`, `esp32s3`, `esp32c3` | Third-party core. Also a TCP/IP transport over the core's `WiFiClient`, which is a `Stream` |
| `rp2040:rp2040` (earlephilhower) | `rpipico`, `rpipicow` | Third-party core, more widely used than `mbed_rp2040`. `WiFiClient` on the Pico W |
| `teensy:avr` | `teensy41` | Third-party core, from PJRC's board index |
| `STMicroelectronics:stm32` | a Nucleo board | Third-party core (STM32duino) |

A third-party core needs its board index URL in the CI's `arduino-cli` config. The C-nano guide
lists the checked boards as the supported ones.

`WiFiClient` derives from `Stream`, so `krpc_open_stream` may already work over Wi-Fi on the ESP32
and Pico W. If it does, the work is an example and a guide section.
