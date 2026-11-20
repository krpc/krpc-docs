# HTTP gateway performance follow-ups

The benchmarks of the HTTP server (2026-11-20) left these, deferred until after 0.8. Results in
[protocol/http-gateway.md](../design/protocol/http-gateway.md#performance).

* **JSON codec on KSP's Mono.** A round trip with a list of 100 values costs 1.04 ms in game,
  against 0.14 ms in TestServer and 0.21 ms for the Python client in game. Profile the codec in
  game and fix what dominates.
* **Steps for HTTP.** Add HTTP parsing, JSON decoding and encoding, and response building to
  `//tools/benchmarks:testserver -- --steps` and `test_steps.py`, to split a call's cost between
  the server and the client.
* **One turnaround history for every caller.** The HTTP session is one core client, so its call
  wait mixes the turnarounds of every caller. A slow poller beside a fast loop could make the
  server wait less often for the loop. Time each connection on its own if a user hits it.
