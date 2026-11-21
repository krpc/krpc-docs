# C-nano: streams and events

The C-nano client has no streams or events, on any transport. A program reads a value by calling
its procedure in a loop, one round trip per value. An update arriving on the connection fails the
next call with a protocol error.

A board on TCP/IP needs only a client API to get streams: an ESP32 or a Pico W, or desktop C-nano.
Over serial IO it also needs the server pacing and client credit of
[#1204](https://github.com/krpc/krpc/issues/1204) ([protocol/serial-streams.md](../design/protocol/serial-streams.md),
phases 1 and 2). Its phase 3 is this issue, widened to every transport.

## Proposal

* A stream API with no thread, sized for a microcontroller:
  * Add and remove a stream, set its rate.
  * Each stream's latest value in storage the program provides, with no heap use.
  * A poll function that reads and decodes the updates waiting on the connection, called from the
    program's loop. A call made while updates are waiting decodes them before its response.
* Events, as a stream of a bool server side function. C-nano builds functions already (`functions`
  profile).
* Over serial IO, grant credit with `StreamCredit` once #1204's phase 2 is in, so a slow board reads
  one update at a time. On the other transports, no credit.
* Order the work so TCP/IP lands first. It does not wait on #1204.
* Conformance: add the `streams` and `events` profiles to C-nano's `conformance_test`, with the
  failures listed. Decide whether `callbacks` and `conditions` fit a client with no thread, and list
  what does not in `unsupported.txt`.
* Docs: the C-nano guide's "Streams and Events" section, with an example, and the client design
  page's line saying C-nano has no streams.
