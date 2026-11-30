# Cleanup: HTTP and WebSockets servers

Unit 1 of the [code cleanup sweep](../../design/code-cleanup.md), with
[shared-http-parsing.md](../../issues/shared-http-parsing.md).

**Status:** built and reviewed on branch `cleanup-core-server-http`, 28 commits on `cleanup-core-utils`,
not pushed. Gates pass on 4363e25fcc. In game, 110 tests passed on 12 games after the second
round: the non-slow JavaScript examples over WebSockets and `index/LaunchHTTP` over HTTP
(2026-11-30).

## Scope

| In | Out |
| --- | --- |
| `core/src/Server/HTTP` (2.4k lines), `core/src/Server/WebSockets` (1.1k), `core/src/Server/AllowedOrigins.cs` | `Message/`, `Delimited/` and the other transports: unit 2 |

**Overlapping work.** `inheritance` (and the two branches above it) rewrites the class handling in
`Codec.cs` (`EncodeObject`, the `Class` cases, `CheckFields`) and `ObjectSchema` in `OpenApi.cs`.
Under rule 8 as revised (2026-11-30), the cleanup changes them as they are, and `inheritance`
rebases onto it. No other unmerged branch touches the unit.

**Invariants.** `//core:test`, `//client/http:client`, `//client/js:conformance` (the WebSockets
client), and the 14 service definition files byte-identical. All pass on the baseline.

## Rulings

 * **Shared HTTP layer.** The full merge. The WebSockets upgrade takes the HTTP parser's rules and
   the 431 limit, in their own commits after the cleanup, with a changelog entry. Tests pinning
   the current behavior come first.
 * **API.** All four: `HTTP.Server` takes `IServer<IByteStream>`, origins required, the
   `AllowedOrigins` members internal, unused exception constructors deleted. The last sets the
   rule for later units.
 * **Structural.** All three: the codec name cache, `Routes.Entries` to `Json`, the split of
   `WebSockets.Connection.Read`.

## Findings

Ids are those of the four reviewers: A (HTTP server files), B (JSON codec), C (WebSockets),
D (cross-file). Duplicates merged.

| Id | Where | Category | Finding | Disposition |
| --- | --- | --- | --- | --- |
| D1, D2, A15 | Both servers | Duplication | Two request types, two parsers, two end-of-headers scans, two response writers, three reason tables, three exception types | Fix |
| D3, A13 | `HTTP.Server` constructor | Inconsistency | Takes `TCPServer`, using only `IServer<IByteStream>` members, so no core test can drive it | Fix |
| D4, A12, C5 | Both server constructors | Dead code | `origins = null` and its fallback: every caller passes origins | Fix |
| D5 | `AllowedOrigins.Any`, `Local`, `IsValid`; the servers' `AllowedOrigins` | Build smell | Public, used only inside core and its tests, undocumented | Fix |
| D6 | Unused standard exception constructors | Dead code | `RequestException`, `HandshakeException`, `MalformedHttpRequestException`, `FramingException` | Fix: the rule for later units |
| D7, C4 | `HalfClose` fallback | Duplication | Written in WebSockets, Delimited and HTTP | Deferred to unit 2: lands in `Message/` |
| C7, C10 | WebSockets `ConnectionRequest`, `HttpRequest` | Inconsistency, dead code | Culture compare, dead operand | Fixed by D1, which replaced the code |
| C13 | WebSockets request and response tests | Test smell | Dead assignment, typo | Fixed by D1, which replaced the tests |
| B2 | `Codec` | Wrong altitude | `Naming.SnakeCase` (a regex) per field and enum value on each call | Fix, tests first |
| A1 | `Routes.Entries` | Wrong altitude | Builds JSON objects for 46 callers in `OpenApi` and `Server` | Fix (textual conflict with `inheritance`) |
| C3 | `WebSockets.Connection.Read` | Oversize | 100 lines: checks, fragment assembly, dispatch | Fix |
| B1 | `Codec.Name` | Dead code | 46 lines, used only by an unreachable `default` | Fix |
| B3 | `Codec` | Duplication | Lookup key `Service + "." + Name` five times | Fix |
| B4 | `Codec.Write` | Defensive noise | Null check both callers make first | Fix |
| B5 | `Codec.Decode` | Inconsistency | `ToByteArray` copy; `Encoder` uses `CreateCodedInput` | Fix |
| B6 | `Codec.ToInteger` | Defensive noise | Null carried through two ternaries | Fix |
| B7 | `Codec` | Comment smell | "nothing", anthropomorphism, an unparsable line | Fix |
| B8 | `Codec.EncodeObject` | Bypassed mechanism | Writes a uint64 by hand, where `Encoder` does it | Fix (`inheritance` rewrites it; rule 8 as revised) |
| A16 | `OpenApi.ObjectSchema` | Duplication | Repeats the uint64 schema of `TypeSchema` | Fix (as B8) |
| A2 | `Routes` constructor | Bypassed mechanism | Hand get-or-add | Fix (the header lookups go with D1) |
| A3, A4 | `OpenApi.Describe` | Duplication | Empty-text check at five callers; `$ref` wrap twice | Fix |
| A5 | `OpenApi` | Duplication | `%SERVER%` written raw and pre-quoted | Fix |
| A6 | `Routes`, `Server`, `OpenApi` | Duplication | "Returns a value" test three times | Fix |
| A7 | `Routes.Create` | Defensive noise | `Type == null` and `Count < first` cannot happen | Fix |
| A8 | `Routes.Find` | Duplication | `Methods` computed twice | Fix |
| A9 | `Server` | Duplication | `ErrorBody` with three empty strings, three times | Fix |
| A10 | `HTTP.Connection` | Duplication | Failed-send handling twice | Fix, log texts kept |
| A11 | `Server.ParseBody` | Variant of a helper | New strict `UTF8Encoding` per request; `Text` has one | Fix |
| A14 | `HTTP.Connection.ended` | Comment smell | Comment wrong about when it is set | Fix |
| C1, C2 | `WebSockets.Connection.Read` | Duplication | UTF-8 fragment check twice; op code worked out twice | Fix |
| C6 | `AllowedOrigins.Allows` | Defensive noise | Lowercases for an ignore-case set | Fix |
| C8 | `Header`, `Frame`, `Connection` | Duplication | Four hand byte-reversals around `BitConverter` | Fix: shifts |
| C9 | `OpCode` | Dead code | `[Serializable]` | Fix |
| C11, C12 | WebSockets | Comment smell | Two wrong comments, typos, stray `*/` | Fix |

### D1: the shared HTTP layer

A namespace `KRPC.Server.HttpProtocol` (folder `HttpProtocol/`, as `Http` collides with `HTTP` on
case-insensitive file systems) holding one `HttpRequest`, one parser (`HeaderEnd`, `Parse`), one
`HttpResponse` with one reason table, and `RequestException`. Body framing, keep-alive and the
JSON response headers stay in `HTTP`; the upgrade checks stay in `ConnectionRequest`.
`AllowedOrigins` stays in `KRPC.Server`, as `ProtocolDescriptor` uses it.

The WebSockets upgrade answers differently from the HTTP parser today:

| Behavior | WebSockets | HTTP | Pinned by |
| --- | --- | --- | --- |
| Method case | `get` accepted | exact | `ValidConnectionRequestCaseInsensitive` |
| Version case | `http/1.1` accepted | exact, else 505 | none |
| Empty version | 400 | 505 | parser test only |
| Target | `Uri` resolve: `http://h/` accepted, malformed 400 | must start with `/`, else 400 | 404 and query pinned |
| Repeated field | 400 | joined with `", "` | `InvalidConnectionRequestDuplicateFields` |
| Empty value | 400 | accepted | parser test only |
| Bare CR or LF | kept in the value | 400 | HTTP `test_bare_line_feed_in_a_header` |
| Error order | whole request (400) before 505, 404, 405 | request line, version, headers | none |
| Header size | no limit, 3 s timeout only | 431 at 16 KiB | HTTP `test_header_too_large` |
| Error body | none, or plain text with no `Content-Length` | JSON with `Content-Length` | every `ServerTest` string |

The issue's question: an upgrade request with no blank line is buffered with no limit, and
rescanned from the start on each update, until the 3 s handshake timeout.

## Bugs

Recorded in [core-server-http-defects.md](../../issues/core-server-http-defects.md), not fixed here.

## Rejected

| Finding | Why |
| --- | --- |
| The codec writing protobuf itself, past `Encoder` | It maps JSON through `Schema.KRPC.Type`, with no CLR type; it uses generated parsers, no `ReadTag` |
| The hand-written JSON parser | net472 has no `System.Text.Json`, and core takes no JSON dependency |
| `JsonNumber` keeping its text | 64-bit integers must not pass through a double |
| Near-copies of the list and set cases in `Codec.Write` | A helper saves two lines and adds a jump |
| `Codec` shared buffers in a singleton | Requests are handled only from `Update`, on the main thread |
| Hand `Equals` in `Session` | Reference equality, as `Message.Client`; `Equatable` is for values |
| `OrderBy` on `Route.Parameters` | Dictionary order is not guaranteed |
| `OpenApi.Text` re-parsing XML | Runs once per process, in the game load |
| `version ?? string.Empty` in `OpenApi.Document` | TestServer can leave the version unset |
| `HTTP.Server` duplicating `Message.Server` plumbing | One session in place of one client per connection |
| Static shared `SHA1` in `ConnectionRequest` | The upgrade runs only on the main thread |
| `Frame.MaskedPayload`, `Binary (payload, key)` | The tests build client frames with them |
| `Thread.Sleep` in the stalled-fragment test | Tests the stall timer, which has no clock seam |
| 1002 for a close reason that is not UTF-8 | RFC 6455 allows it |
| Merging the two `CheckOrigin` methods | HTTP allows same-origin and records the origin for CORS |
| Merging the two `Protocol` classes | The `PortProtocol` pattern, as TCP |
| `Core.cs` downcasts for the origins log | Changes logged text, and `Core.cs` is dead-code only (unit 6) |

## Review

`/simplify` (four reviewers) and `/code-review` at high ran on the branch diff.

| Finding | Outcome |
| --- | --- |
| The shared request kept a list per header field and joined it on each lookup, for one caller's repeated-field check | Fixed: joined values and a `RepeatedField` flag |
| Callers added the 4 bytes of the blank line themselves; both servers stripped the query by hand | Fixed: `HttpRequest.Read` with `Length`, and `Path` |
| The codec kept its names in dictionaries parallel to the definitions | Fixed: one entry per definition with its names |
| `ToBytes` built an extra string; then sized the array by characters, which leaves a NUL for a non-ASCII value | Fixed: the ASCII byte count |
| A header within the limit got 431 when a read split its blank line (the HTTP server had it, the branch carried it to WebSockets) | Fixed: refuse at the limit plus 4 bytes, with a test |
| An empty `Host` passed the upgrade, once empty values were allowed | Fixed: 400, as before |
| The changelog lacked `experimental/ksa`, and joined two changes | Fixed |
| Fold `HandshakeException` into `RequestException` | Rejected: puts the parser's message in WebSockets refusal bodies, which are empty and pinned |
| Shared body framing; `BuildResponse` returning the response | Rejected: one user; header order is pinned |
| A token helper for comma lists | Rejected: would change how `KeepAlive` matches |
| Whitespace before a field's colon is accepted | Pre-existing: recorded as a defect |

### Second round

Ruled 2026-11-30 after the first review: the skipped review suggestions S1 to S5 and the bugs
B1 to B4 and B6 done now, B5 (the TCP handshake size limit) in unit 2.

| Item | Outcome |
| --- | --- |
| S1 | `RequestException` carries its response headers; `HandshakeException` deleted; every WebSockets refusal gives its reason as the body |
| S2, S3 | `HttpRequest.Values` and `HasToken`; `KeepAlive`, `Expect` and the upgrade checks read token lists |
| S4 | The HTTP server builds an `HttpResponse`; the connection adds `Connection: close` |
| S5 | `HttpRequest.ReadBody` frames the body |
| B1 | A one-byte close payload gets 1002; the close status checks have tests |
| B2 | A partial frame stays masked; text messages are refused at their first frame (ruled), which deletes the partial UTF-8 check and `Text.IsValidTruncatedUTF8` |
| B3, B6 | A field name must be a token |
| B4 | Repeated set elements, flags names and list-form dictionary keys are refused |

The review of the round found the flags repeat (ruled in) and the `Expect` comparison; both fixed.
Rejected: `0` and `-0` float keys pass the repeat check (distinct JSON values), and a refusal
body with no `Content-Length` (a close-delimited body is valid HTTP/1.1).

## Result

37 files, +1467 -1180 lines: source +749 -931, tests +689 -248. Two test commits came first: no
core test reached the HTTP server, and none reached the codec's names. The user-facing changes,
each ruled in, have changelog entries for both mods, each in the commit that makes it.
