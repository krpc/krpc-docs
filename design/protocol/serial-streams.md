# Streams and events over serial IO

**Status:** proposal, for [#1204](https://github.com/krpc/krpc/issues/1204). Nothing is built yet.

Since the [single connection](single-connection.md), stream updates share the connection with
responses. Over serial IO, the server accepts the stream and event RPCs, but streams are
unsupported. C-nano fails a call with a protocol error when an update arrives, so a
microcontroller has to poll instead.

## The problem

| Direction | Who overruns whom | Today |
| --- | --- | --- |
| Server to its port | The game writes updates faster than the line carries them | The send buffer fills, the session is dropped, and the server stops |
| Line to the microcontroller | The server sends faster than the sketch reads | An Arduino Uno's 64-byte receive buffer fills in about 5.5 ms at 115200 baud. Bytes are lost and decoding fails |
| Microcontroller to the server | The client sends requests | Never overruns: the server is a PC |

Responses are paced by the client already. The server sends one only in answer to a request, so a
client that reads each response before sending the next request cannot be overrun. Stream updates
arrive unasked, and this design is about them.

## Hardware flow control is not enough

RTS/CTS is a server setting, from the work that found a 1 MB response stopping a Linux server. It
stops a USB adapter dropping bytes at high baud rates, with the server and a PC client on one
cable. It does not solve this problem:

 * Many boards wire only TX and RX. The client end then has no RTS line to assert.
 * Holding the line still fills the server's send buffer. The game keeps producing updates.

## Rejected: XON/XOFF with an escaped encoding

Plain XON/XOFF cannot be used, as 0x11 and 0x13 occur in the binary messages. Byte-stuffing, as
SLIP and HDLC do, would escape them, with about 1% overhead on random data and 2x at worst. It is
rejected:

 * **XOFF comes too late from a sketch.** It has to be sent from the receive interrupt, which means
   changing the Arduino core. A sketch that sees its buffer filling has already lost bytes.
 * **It changes the framing for every serial client**, for a problem only stream updates have.
 * **The server cannot detect the mode.** The handshake is framed too, so it would be a server
   setting that the client must match, like the baud rate.

## Proposal

Two layers. The first needs no change to the protocol.

### 1. The server paces stream updates by its send backlog

Stream values are latest-wins, and event firings already coalesce
([stream and event improvements](stream-and-event-improvements.md)). So a serial connection sends an
update only while its send backlog is below a threshold, such as one update's size. Otherwise it
marks the streams changed and sends their latest values once the backlog drains.

 * The send buffer is bounded by one update plus responses, however fast the game runs.
 * A stream's ending (removed, or an error) is never coalesced away. It goes out after the latest
   value.
 * Updates run at most at line rate. A slow line sees fewer, newer values, not a growing queue.
 * The same pacing suits any transport whose port is slower than the game, but serial IO is the
   only one that needs it.

### 2. Credit from the client, opt-in

A client that cannot absorb updates at line rate grants credit. A new client-to-server message
carries a count of updates, and the server sends at most that many `StreamUpdate` messages before
the next grant. The pacing from layer 1 holds the latest values meanwhile.

```protobuf
message StreamCredit {
  uint32 updates = 1;  // added to the connection's credit
}
```

 * A connection that never sends `StreamCredit` gets layer 1 alone. Desktop clients need nothing
   new.
 * A C-nano sketch grants one update when its loop is ready, then reads it. That suits a polling
   client with no threads.
 * Credit covers stream updates only. Responses stay paced by requests.

## Phases

| Phase | Work | Wire change |
| --- | --- | --- |
| 1 | Layer 1 in the serial connection, with core tests for coalescing, endings and the bounded buffer | none |
| 2 | `StreamCredit` in the server and the protocol docs, and a conformance requirement under the `serialio` profile | additive message |
| 3 | A C-nano stream API sized for a microcontroller: decode updates in the read loop, grant credit, no thread. Replaces the protocol error on an update. Tracked for every transport by [cnano-streams-and-events.md](../../issues/cnano-streams-and-events.md), TCP/IP first | none |
| 4 | Docs: the serial IO protocol page, the C-nano guide and the client design pages | none |

## Open questions

| Question | Options |
| --- | --- |
| Opting in to credit | The first `StreamCredit` switches the connection to credit mode, or a `ConnectionRequest` field asks for it up front |
| Credit unit | Updates (simple, as each is at least one stream) or bytes (a bound on the sketch's buffer) |
| Layer 1 on other transports | Serial IO only, or every connection, where TCP's own buffer would hide it |
| Testing on hardware | Layer 1 and phase 2 can use the conformance tests over socat. A board on a two-wire link needs a manual check |
