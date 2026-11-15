# Detect a dead client and disconnect it

A client that vanishes without closing its connection, such as a laptop that sleeps or drops off the network, leaves a half-open TCP connection for minutes to hours. The server keeps the client, so the disconnect cleanup (#934) never runs: the auto-pilot stays engaged and part forces keep applying. This is a safety issue.

The single connection's stall timeout covers only a partial message. No timeout applies between messages, so an idle dead client is never dropped.

Proposal: a heartbeat in the single-connection protocol. The server pings an idle client, and drops it after missed replies. TCP keepalive is the alternative, but per-OS tuning from Mono is unreliable.

Design: [grpc-support.md](https://github.com/krpc/krpc-docs/blob/main/design/protocol/grpc-support.md), "gRPC features kRPC lacks".
