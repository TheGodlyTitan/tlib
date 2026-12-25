---
id: SECURITY-0007
title: "A cookie or token in a malformed response is shown in the error"
type: security
severity: serious
status: fixed
where: "src/endpoint/transports/httpx_messages.py:140-146"
symbol: "translate_errors"
files:
  - "src/endpoint/transports/httpx_messages.py"
  - "tests/test_transports.py"
depends: []
after: []
known_as:
  - "HUNT-002/transports.httpx_messages-01"
question: ""
answer: ""
note: ""
commits:
  - "7df74f0edb7dfd9aeeec6c3194d8bba91fac9a64"
duplicate_of: ""
---

## Problem

A server sends something that is not valid HTTP: a header line with a space before the colon or a NUL in its value, a header where the status line belongs, or a plain body announced as chunked.
The error raised for it quotes the whole line, so a session cookie or token in it reaches every log that prints the exception.

- **Actual:** `TransportError` holds the raw line, value included, in its text and again in its `__cause__`.
- **Expected:** the error says what was not valid and leaves the line out. `endpoint/src/endpoint/errors/transport.py`, `TransportError`: the cause "is left out where its text may quote a header or a password".
- **Who meets it:** any call through `Client.request`, `AsyncClient.request` or a stream over HTTP/1.1, when the server or a proxy sends such an answer. No live API is known to do so. It is `serious` only because the scale counts any reachable use that shows a secret.

## Evidence

```python
import socket, threading
from endpoint import Client

def serve(answer):
    server = socket.create_server(("127.0.0.1", 0))
    def talk():
        peer, _ = server.accept()
        peer.recv(65536)
        peer.sendall(answer)
        peer.close()
    threading.Thread(target=talk, daemon=True).start()
    return "http://127.0.0.1:%d" % server.getsockname()[1]

OK = b"HTTP/1.1 200 OK\r\n"
CHUNKED = OK + b"Transfer-Encoding: chunked\r\n\r\n"
for answer in (
    OK + b"Set-Cookie: sid=SECRET\x00\r\nContent-Length: 0\r\n\r\n",
    OK + b"X-Token : SECRET\r\nContent-Length: 0\r\n\r\n",
    b"Set-Cookie: sid=SECRET\r\n\r\n",
    CHUNKED + b"2\r\n{}\r\n0\r\nX-Token : SECRET\r\n\r\n",
    CHUNKED + b'{"access_token": "SECRET"}\r\n\r\n',
):
    url = serve(answer)
    with Client(host=url) as api:
        try:
            api.request("GET", "/x", bytes)
        except Exception as exc:
            print(type(exc).__name__, "|", str(exc).replace(url, "URL"))
            print("   cause:", repr(exc.__cause__)[:60])
```

```text
TransportError | GET URL/x failed: illegal header line: bytearray(b'Set-Cookie: sid=SECRET\x00')
   cause: RemoteProtocolError("illegal header line: bytearray(b'Set-Co
TransportError | GET URL/x failed: illegal header line: bytearray(b'X-Token : SECRET')
   cause: RemoteProtocolError("illegal header line: bytearray(b'X-Toke
TransportError | GET URL/x failed: illegal status line: bytearray(b'Set-Cookie: sid=SECRET')
   cause: RemoteProtocolError("illegal status line: bytearray(b'Set-Co
TransportError | GET URL/x failed: illegal header line: bytearray(b'X-Token : SECRET')
   cause: RemoteProtocolError("illegal header line: bytearray(b'X-Toke
TransportError | GET URL/x failed: illegal chunk header: bytearray(b'{"access_token": "SECRET"}\r\n')
   cause: RemoteProtocolError('illegal chunk header: bytearray(b\'{"ac
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0: the same output. The cause is cut to 60 characters here; it holds the whole line. `send` and `stream`, blocking and async, all do it.

## Cause

h11 quotes the line it refuses: `"illegal header line: {!r}"` (`h11/_readers.py:68`, trailers too), `"illegal status line: {!r}"` (`:104`) and `"illegal chunk header: {!r}"` (`:183`).
HTTPX passes that text on as `httpx2.RemoteProtocolError`.
`translate_errors` puts `{exc}` in its own message and chains `exc` at `endpoint/src/endpoint/transports/httpx_messages.py:146`.
Only the text of a refused request header (`:123-134`) and of a URL (`:141-152`) is left out there.

## Context

- Known as U-59. The `Set-Cookie` case, untested until now, is confirmed.
- **Callers:** `endpoint/src/endpoint/transports/httpx.py:95`, `:105`, `:114` and `endpoint/src/endpoint/transports/async_httpx.py:97`, `:107`, `:116` wrap `send`, `stream` and the reading of a stream in `translate_errors`.
- **Same fault elsewhere:** `send` and `stream`, blocking and async, were run. With httpx2 2.0.0 alone, a `Location` whose password holds a `/`, such as `https://user:SECRET/x@h.test/`, is quoted in part as `Invalid URL in location header: Invalid port: 'SECRET'`. A malformed chunk footer quotes two bytes and is left as it is.
- **Must keep working:** useful texts such as `Server disconnected without sending a response.` and `Only Transfer-Encoding: chunked is supported` stay, with their cause. `test_a_broken_exchange_is_a_transport_error` in `endpoint/tests/test_transports.py` asserts a cause for `/garbage` and `/cut-chunk`, which are a bad status line and a bad chunk header; those two must change, the other three paths stay.
- **Order:** All six changes to this file (-01 to -03, engine.hops-02, messages.options-02 and engine.exchange-01), with transports.httpx-01, were applied in two opposite orders and gave the same file. This branch goes first in the `(httpx2.HTTPError, httpx2.StreamError)` clause.
- **Useful:** Endpoint's own log is safe: `endpoint/src/endpoint/engine/hops.py` logs only the error's type name. `httpcore` at `DEBUG` shows the line, which the authentication guide says already. A control character other than NUL is accepted by h11, so it raises nothing.

Legacy HUNT-002/transports.httpx_messages-01 · local/endpoint/hunts/002/findings.md:65 · local/endpoint/hunts/002/modules/transports.httpx_messages.md:6

`endpoint/src/endpoint/transports/httpx_messages.py:140-146`, `translate_errors`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 7df74f0.

HUNT-001/U-59 · remaining.md:63 · **U-59**, `transports.httpx_messages`: A response with a malformed header line raises a `TransportError` that quotes the raw line in its message and cause; a malformed `Set-Cookie` would probably be quoted too (not tested). From transports.httpx_messages-02.

## Fix

In the clause that adds the text, keep only the part before the quoted line, and leave the cause out.

```python
except (httpx2.HTTPError, httpx2.StreamError) as exc:
    # These quote what the server sent, which may hold a cookie or a token.
    kind = str(exc).partition(":")[0]
    if kind.startswith(("illegal ", "Invalid URL in location")):
        raise TransportError(
            f"{request} failed: the server sent an {kind.lower()}",
        ) from None
    ...
```

- **Tried:** yes. The script then prints `the server sent an illegal header line` (or `status line`, `chunk header`) and `cause: None`, and no traceback holds the secret. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean.
- **Behavior changes:** the message no longer shows the line, and `__cause__` is `None` for these. The type stays `TransportError`, so it is still repeated.
- **Trade-offs:** whoever debugs such a server must look at the wire. The match depends on h11's wording. `__context__` still holds the original, which a normal traceback does not print, as in the other `from None` branches here.
- **Rejected:** dropping the text of every `RemoteProtocolError`; it loses useful reasons such as a server that disconnected.

## Test

In `endpoint/tests/test_transports.py`, in both modes, whole and streamed: serve each of the five answers from a raw loopback socket. Assert `TransportError`, that `"SECRET"` is not in `"".join(traceback.format_exception(error))`, and that `__cause__` is `None`. Build the answer outside the test's own quoted source lines, as `test_a_refused_url_does_not_show_its_credentials` does. In `test_a_broken_exchange_is_a_transport_error`, expect no cause for `/garbage` and `/cut-chunk`.

## Verified

- Ran twelve malformed answers over a raw socket, in all four call forms, on 3.14 with httpx2 2.18.1 and 3.12 with 2.0.0. The first script showed only the header line.
- **Widened the fix.** It matched `illegal header line` alone, so a cookie quoted as a status line, a token in a body announced as chunked, and on httpx2 2.0.0 part of a password in a `Location` were still shown. Title, Problem, Evidence, Cause and Test follow. The error keeps h11's name for the fault.
- Checked the message, cause, `repr` and full traceback of every case after the fix: no secret. Only `__context__` holds it, as in the other `from None` branches of this function.
- Serious stands by the letter of the scale.
