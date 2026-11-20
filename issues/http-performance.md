# HTTP gateway performance follow-ups

The benchmarks of the HTTP server (2026-11-20) left these, deferred until after 0.8. Results in
[protocol/http-gateway.md](../design/protocol/http-gateway.md#performance). The slow JSON codec it
also listed was fixed before the PR: each list item allocated a 4 KiB protobuf output stream.

* **Steps for HTTP.** Add HTTP parsing, JSON decoding and encoding, and response building to
  `//tools/benchmarks:testserver -- --steps` and `test_steps.py`, to split a call's cost between
  the server and the client.
* **One turnaround history for every caller.** The HTTP session is one core client, so its call
  wait mixes the turnarounds of every caller. A slow poller beside a fast loop could make the
  server wait less often for the loop. Time each connection on its own if a user hits it.
