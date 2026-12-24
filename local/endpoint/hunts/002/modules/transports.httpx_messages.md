# Module: transports.httpx_messages

- Stage: verified
- File: endpoint/src/endpoint/transports/httpx_messages.py

## transports.httpx_messages-01: A cookie or token in a malformed response is shown in the error

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:140-146`, `translate_errors`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A server sends something that is not valid HTTP: a header line with a space before the colon or a NUL in its value, a header where the status line belongs, or a plain body announced as chunked.
The error raised for it quotes the whole line, so a session cookie or token in it reaches every log that prints the exception.

- **Actual:** `TransportError` holds the raw line, value included, in its text and again in its `__cause__`.
- **Expected:** the error says what was not valid and leaves the line out. `endpoint/src/endpoint/errors/transport.py`, `TransportError`: the cause "is left out where its text may quote a header or a password".
- **Who meets it:** any call through `Client.request`, `AsyncClient.request` or a stream over HTTP/1.1, when the server or a proxy sends such an answer. No live API is known to do so. It is `serious` only because the scale counts any reachable use that shows a secret.

### Evidence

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

### Cause

h11 quotes the line it refuses: `"illegal header line: {!r}"` (`h11/_readers.py:68`, trailers too), `"illegal status line: {!r}"` (`:104`) and `"illegal chunk header: {!r}"` (`:183`).
HTTPX passes that text on as `httpx2.RemoteProtocolError`.
`translate_errors` puts `{exc}` in its own message and chains `exc` at `endpoint/src/endpoint/transports/httpx_messages.py:146`.
Only the text of a refused request header (`:123-134`) and of a URL (`:141-152`) is left out there.

### Context

- Known as U-59. The `Set-Cookie` case, untested until now, is confirmed.
- **Callers:** `endpoint/src/endpoint/transports/httpx.py:95`, `:105`, `:114` and `endpoint/src/endpoint/transports/async_httpx.py:97`, `:107`, `:116` wrap `send`, `stream` and the reading of a stream in `translate_errors`.
- **Same fault elsewhere:** `send` and `stream`, blocking and async, were run. With httpx2 2.0.0 alone, a `Location` whose password holds a `/`, such as `https://user:SECRET/x@h.test/`, is quoted in part as `Invalid URL in location header: Invalid port: 'SECRET'`. A malformed chunk footer quotes two bytes and is left as it is.
- **Must keep working:** useful texts such as `Server disconnected without sending a response.` and `Only Transfer-Encoding: chunked is supported` stay, with their cause. `test_a_broken_exchange_is_a_transport_error` in `endpoint/tests/test_transports.py` asserts a cause for `/garbage` and `/cut-chunk`, which are a bad status line and a bad chunk header; those two must change, the other three paths stay.
- **Order:** All six changes to this file (-01 to -03, engine.hops-02, messages.options-02 and engine.exchange-01), with transports.httpx-01, were applied in two opposite orders and gave the same file. This branch goes first in the `(httpx2.HTTPError, httpx2.StreamError)` clause.
- **Useful:** Endpoint's own log is safe: `endpoint/src/endpoint/engine/hops.py` logs only the error's type name. `httpcore` at `DEBUG` shows the line, which the authentication guide says already. A control character other than NUL is accepted by h11, so it raises nothing.

### Fix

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

### Test

In `endpoint/tests/test_transports.py`, in both modes, whole and streamed: serve each of the five answers from a raw loopback socket. Assert `TransportError`, that `"SECRET"` is not in `"".join(traceback.format_exception(error))`, and that `__cause__` is `None`. Build the answer outside the test's own quoted source lines, as `test_a_refused_url_does_not_show_its_credentials` does. In `test_a_broken_exchange_is_a_transport_error`, expect no cause for `/garbage` and `/cut-chunk`.

### Verified

- Ran twelve malformed answers over a raw socket, in all four call forms, on 3.14 with httpx2 2.18.1 and 3.12 with 2.0.0. The first script showed only the header line.
- **Widened the fix.** It matched `illegal header line` alone, so a cookie quoted as a status line, a token in a body announced as chunked, and on httpx2 2.0.0 part of a password in a `Location` were still shown. Title, Problem, Evidence, Cause and Test follow. The error keeps h11's name for the fault.
- Checked the message, cause, `repr` and full traceback of every case after the fix: no secret. Only `__context__` holds it, as in the other `from None` branches of this function.
- Serious stands by the letter of the scale.

## transports.httpx_messages-02: Over HTTP/2 a broken response raises a raw `h2` error or blames the request

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:123-134` and `endpoint/src/endpoint/transports/httpx_messages.py:154-159`, `translate_errors`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

With HTTP/2 on, a server's response whose body does not match its own `content-length` raises an `h2` error that `except EndpointError` misses.
A response `content-length` that is not a number, or header data that cannot be decoded, is reported as a mistake in the caller's request.

- **Actual:** `h2.exceptions.InvalidBodyLengthError` for the first, `RequestValidationError` for the others.
- **Expected:** `TransportError` for all, as over HTTP/1.1. `docs/guides/errors.md` gives it for "No usable response arrived", and the docstring of `translate_errors` promises the framework's own error for any HTTPX raises.
- **Who meets it:** someone who passes `HTTPXTransport(http2=True)` or lends such a client, and meets a faulty server. HTTP/2 is off by default and needs the `httpx2[http2]` extra, so low.

### Evidence

```python
# Needs: pip install "httpx2[http2]"
import socket, threading, time
import h2.config, h2.connection, h2.events
from endpoint import Client, EndpointError, HTTPXTransport

def serve(length):
    server = socket.create_server(("127.0.0.1", 0))
    def answer():
        peer, _ = server.accept()
        wire = h2.connection.H2Connection(h2.config.H2Configuration(
            client_side=False, validate_outbound_headers=False))
        wire.initiate_connection()
        peer.sendall(wire.data_to_send())
        while data := peer.recv(65536):
            for event in wire.receive_data(data):
                if isinstance(event, h2.events.StreamEnded):
                    wire.send_headers(1, [(":status", "200"), ("content-length", length)])
                    peer.sendall(wire.data_to_send())
                    time.sleep(0.2)
                    wire.send_data(1, b"abc", end_stream=True)
            peer.sendall(wire.data_to_send())
    threading.Thread(target=answer, daemon=True).start()
    return "http://127.0.0.1:%d" % server.getsockname()[1]

for length in ("3", "9", "x9"):
    url = serve(length)
    with Client(host=url, transport=HTTPXTransport(http1=False, http2=True)) as api:
        try:
            print(length, "->", api.request("GET", "/x", bytes))
        except Exception as exc:
            print(length, "->", type(exc).__module__, type(exc).__name__, isinstance(exc, EndpointError),
                  "|", str(exc).replace(url, "URL"))
```

```text
3 -> b'abc'
9 -> h2.exceptions InvalidBodyLengthError False | InvalidBodyLengthError: Expected 9 bytes, received 3
x9 -> endpoint.errors.request RequestValidationError True | GET URL/x is not sendable: its body does not match its Content-Length header
```

Python 3.14.3 with httpx2 2.18.1 and Python 3.12.10 with httpx2 2.0.0: the same output. h2 is 4.4.1 on both. The shared environments have no h2, so it needs one of its own. Blocking, awaited, whole and streamed all do this.
A body that is too long, two different `content-length` headers, and undecodable header data (reported as "a header is not valid HTTP; check for a line break in its value") were run too.

### Cause

- While the body is read, `httpcore2` lets h2's own exception through. It is no `httpx2` error, and the last clause (`endpoint/src/endpoint/transports/httpx_messages.py:157`) knows only the module `h11`, so it is raised again as it is.
- While the head is read, `httpcore2/_sync/http2.py` turns every h2 `ProtocolError` into `LocalProtocolError`, whoever was at fault. `translate_errors` then goes by words: `content-length` (`endpoint/src/endpoint/transports/httpx_messages.py:127`) or `header` (`:129`) is taken as the request's fault. h2 checks `content-length` only on what it receives.
- If the first body bytes arrive together with the head, the wrong length raises `LocalProtocolError` instead and is already a `TransportError`. The script waits 0.2 seconds to avoid that.

### Context

- Known as U-60. It also settles the open doubt that HTTP/2 was never run; see Considered.
- **Callers:** `endpoint/src/endpoint/transports/httpx.py:95`, `:105`, `:114` and `endpoint/src/endpoint/transports/async_httpx.py:97`, `:107`, `:116` wrap `send`, `stream` and the reading of a stream in `translate_errors`. `endpoint/src/endpoint/engine/attempts.py:80` repeats only a `TransportError`, so none of these is repeated today.
- **Same fault elsewhere:** the awaited transport is affected in the same way, through the same function.
- **Must keep working:** `test_a_protocol_error_that_is_not_about_a_header_is_still_repeated` in `endpoint/tests/test_sessions.py:383` (a `LocalProtocolError` with no cause). A refused request header over HTTP/2, such as `TE: gzip`, must stay a `RequestValidationError`. `test_a_wrong_content_length_is_refused` covers h11.
- **Order:** All six changes to this file (-01 to -03, engine.hops-02, messages.options-02 and engine.exchange-01), with transports.httpx-01, were applied in two opposite orders and gave the same file. `is_answer_fault` must be asked before the `content-length` check.
- **Useful:** h2 is optional, so it cannot be imported here. The h11 clause already tells an error by its module.

### Fix

Tell h2's response faults apart before the word checks, and translate h2's own errors in the last clause.

```python
except httpx2.LocalProtocolError as exc:
    text = str(exc).lower()
    if is_answer_fault(exc, text):
        raise TransportError(
            f"{request} failed: the answer is not valid HTTP/2",
        ) from None
    ...
except Exception as exc:
    library = type(exc).__module__.partition(".")[0]
    if library == "h2":
        # Raised for an answer's body only: HTTPX translates the rest.
        raise TransportError(
            f"{request} failed: the answer is not valid HTTP/2",
        ) from None
    if library != "h11":
        raise
    ...

def is_answer_fault(exc: Exception, text: str) -> bool:
    """Return whether h2 refused what the server sent, not the request."""
    source = exc.__cause__ and exc.__cause__.__context__
    return type(source).__module__.partition(".")[0] == "h2" and any(
        part in text
        for part in ("content-length", "decoding header block")
    )
```

- **Tried:** yes. The script then prints `TransportError True` for `9` and `x9`. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean. `TE: gzip` still gives `RequestValidationError`.
- **Behavior changes:** these failures become `TransportError`, so a retry policy may repeat them.
- **Trade-offs:** it depends on h2's wording and on how httpcore2 chains its errors. h2's "Invalid input ConnectionInputs.SEND_HEADERS in state ..." would still be blamed on a header; it could not be produced, see Verified.
- **Rejected:** making every h2 error a `TransportError`; a request header h2 refuses would then be repeated for nothing.

### Test

In `endpoint/tests/test_transports.py`, without needing h2, in both modes through `httpx2.MockTransport`:

- A response stream that raises an exception class whose `__module__` is `"h2.exceptions"`.
- A handler that raises `httpx2.LocalProtocolError(text)` from an error whose `__context__` is such an exception, with the texts `Invalid content-length header: b'x9'` and `Error decoding header block: x`.
- Assert `TransportError` for all, and `RequestValidationError` for `Invalid value for TE header: b'gzip'`.

This was run: the six `TransportError` cases fail on today's code and pass with the sketch; the `TE` case passes on both.

### Verified

- Ran the script on both httpx2 versions, and the six `TransportError` cases and the `TE` case of the test: six fail on today's code, all seven pass with the fix.
- **Removed `send_headers` from the fix.** It was only read in h2's code. A client whose connection had just met such a fault opened a new connection for its next three requests, which succeeded, so the text did not appear.
- Low is right: HTTP/2 is off by default, needs an extra, and the server must be faulty.

## transports.httpx_messages-03: A `Transfer-Encoding` that can never be sent is retried, and the mock accepts it

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:134`, `translate_errors`; `endpoint/src/endpoint/testing/sendable.py:29`, `check_sendable`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/src/endpoint/testing/sendable.py`, `endpoint/tests/test_transports.py`, `endpoint/tests/test_testing.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller sets `Transfer-Encoding` to anything but `chunked`, such as `gzip`. HTTPX can never send that over HTTP/1.1.
Endpoint reports a network failure without naming the header, and a retry policy repeats it. A test with the mock transport passes, so the mistake shows only in production.

- **Actual:** `TransportError` "it is not valid HTTP" after every attempt; the mock answers 200.
- **Expected:** `RequestValidationError` at once from both. The docstring of `translate_errors` gives it "If the URL or a header cannot be sent at all", and `check_sendable` promises to raise "for a request a real transport could not write".
- **Who meets it:** someone who writes this header by hand, usually meaning `Content-Encoding`. Rare, and it fails visibly, so low.

### Evidence

```python
import socket, threading
from endpoint import Client, Request, RequestOptions, Response, RetryPolicy
from endpoint.testing import MockTransport

server  = socket.create_server(("127.0.0.1", 0))
url     = "http://127.0.0.1:%d" % server.getsockname()[1]
options = RequestOptions(headers={"Transfer-Encoding": "gzip"})
tries   = []

with Client(
    host       = url,
    retry      = RetryPolicy(max_attempts=3, base_delay=0.01),
    on_request = tries.append,
) as api:
    try:
        api.request("GET", "/x", bytes, options=options)
    except Exception as exc:
        print(type(exc).__name__, "|", str(exc).replace(url, "URL"), "| attempts", len(tries))

mock = MockTransport(fallback=lambda request: Response(200))
print("mock", mock.send(Request("GET", url, headers=options.headers)).status_code)
```

```text
TransportError | GET URL/x failed: it is not valid HTTP | attempts 3
mock 200
```

Python 3.14.3 with httpx2 2.18.1 and Python 3.12.10 with httpx2 2.0.0: the same output. `gzip, chunked` and `identity` do the same, blocking and awaited. `chunked` in any case is sent.

### Cause

h11 (`h11/_headers.py:198`) says `Only Transfer-Encoding: chunked is supported`. That text holds neither `content-length` nor `header`, the two words `translate_errors` looks for at `endpoint/src/endpoint/transports/httpx_messages.py:127-129`.
It falls to the last line, `:134`, meant for an HTTP/2 connection that ended, whose `TransportError` may be repeated.
`check_sendable` has no rule for this header.

### Context

- Known as U-55.
- **Callers:** `endpoint/src/endpoint/transports/httpx.py:95`, `:105`, `:114` and `endpoint/src/endpoint/transports/async_httpx.py:97`, `:107`, `:116` wrap `send`, `stream` and the reading of a stream in `translate_errors`. `check_sendable` is called at `endpoint/src/endpoint/testing/router.py:119`, for both mock transports.
- **Same fault elsewhere:** the awaited transport, and both mocks, are affected.
- **Must keep working:** `test_the_mock_takes_what_a_transport_sends` in `endpoint/tests/test_testing.py:137` sends `Transfer-Encoding: chunked` beside a `Content-Length`.
- **Order:** All six changes to this file (-01 to -03, engine.hops-02, messages.options-02 and engine.exchange-01), with transports.httpx-01, were applied in two opposite orders and gave the same file. The new branch must stand before the `"header" in text` check.
- **Useful:** over HTTP/2 httpcore2 drops the header and sends the request. The mock follows HTTP/1.1, as its module docstring says.

### Fix

Name the header in its own branch, before the `header` check, and give the mock the same rule.

```python
# translate_errors, in the LocalProtocolError clause
if text.startswith("only transfer-encoding"):
    raise RequestValidationError(
        f"{request} is not sendable: its Transfer-Encoding header "
        f"may only be chunked",
    ) from None

# check_sendable, before length_fits
coding = Headers(request.headers).get("transfer-encoding", "chunked")
if coding.lower() != "chunked":
    raise RequestValidationError(
        f"{request} is not sendable: its Transfer-Encoding header may "
        f"only be chunked",
    )
```

- **Tried:** yes. The script then gives `RequestValidationError` after one attempt, and the mock raises the same. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean.
- **Behavior changes:** the error type changes, and it is no longer repeated. The mock refuses a header it took before; no HTTP/1.1 request with it could be sent.
- **Trade-offs:** a test of an HTTP/2-only client that sets this header would now fail in the mock.
- **Rejected:** making the last line `:134` a `RequestValidationError`; an HTTP/2 connection that ended would stop being repeated.

### Test

- In `endpoint/tests/test_transports.py`, in both modes against the loopback server: `gzip` and `gzip, chunked` raise `RequestValidationError` matching `Transfer-Encoding`.
- In `endpoint/tests/test_testing.py`: add `{"headers": {"Transfer-Encoding": "gzip"}}` to `UNSENDABLE`.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- A response with `Transfer-Encoding: gzip` gives h11's same text as a `RemoteProtocolError`, so it does not reach the new branch and stays a `TransportError`.
- Files is complete: `check_sendable` alone holds the mock's rules, and no guide lists them.

## transports.httpx_messages-04: Over HTTP/2, a wrong `Content-Length` gives a different error than documented

- Severity: low
- Type: docs
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:92`, `translate_errors`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller sets a `Content-Length` that does not match the body, on a transport with `http2=True`.

- **Actual:** the request is sent, the server refuses it, and the caller gets `TransportError`.
- **Expected:** `RequestValidationError`, which `Raises` names for a body that "does not match a `Content-Length` header".
- **Who meets it:** only someone who sets that header by hand over HTTP/2, which is an extra.

### Evidence

```python
import socket, threading
import h2.config, h2.connection, h2.events
from endpoint import Client
from endpoint.transports import HTTPXTransport

def serve(sock):
    while True:
        client, _ = sock.accept()
        wire = h2.connection.H2Connection(h2.config.H2Configuration(client_side=False))
        wire.initiate_connection()
        client.sendall(wire.data_to_send())
        try:
            while data := client.recv(65536):
                for event in wire.receive_data(data):
                    if isinstance(event, h2.events.StreamEnded):
                        wire.send_headers(event.stream_id, [(":status", "200")], end_stream=True)
                client.sendall(wire.data_to_send())
        except Exception as exc:
            print("   the server refuses it:", type(exc).__name__)
            client.sendall(wire.data_to_send())
            client.close()

sock = socket.create_server(("127.0.0.1", 0))
threading.Thread(target=serve, args=(sock,), daemon=True).start()
HOST = f"http://127.0.0.1:{sock.getsockname()[1]}"
for length in ("6", "100"):
    api = Client(HOST, transport=HTTPXTransport(http1=False, http2=True, timeout=3))
    try:
        api.request("POST", "/x", None, body=b"abcdef", media_type="text/plain",
                    headers={"Content-Length": length})
        print(length, "-> sent")
    except Exception as exc: print(length, "->", type(exc).__name__)
```

```text
6 -> sent
   the server refuses it: InvalidBodyLengthError
100 -> TransportError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. It needs the `h2` package. RFC 9113, 8.1.1, tells a server to refuse such a request.

### Cause

Over HTTP/1.1, h11 counts the bytes and refuses. h2 does not count what it sends, so nothing is refused here.

### Context

- **Callers:** both transports
- **Same fault elsewhere:** none
- **Must keep working:** HTTP/1.1 is as documented
- **Useful:** none

### Fix

Say so in `Raises`. Counting the bytes here would repeat h11's work for a header few set.

```python
    `RequestValidationError`
        If the URL or a header cannot be sent at all, or, over HTTP/1.1, the
        body does not match a ``Content-Length`` header.
```

- **Tried:** the wording only, in a scratch copy: ruff and mypy are clean
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** none

### Test

None for wording.

### Verified

- Ran the script on 3.14.3 and 3.12.10: the output is as shown. The environment with the oldest dependencies has no `h2`, so it was not run there.
- No guide mentions `Content-Length`, so the docstring is the only text to change.

## transports.httpx_messages-05: No test guards the message for a line break in a header that mentions `Content-Length`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:127`, `translate_errors`
- Files: `endpoint/tests/test_transports.py`
- Depends: none
- After: transports.httpx_messages-02, transports.httpx_messages-03
- Question: none
- Note: Keep the condition when fixing transports.httpx_messages-02 and -03, which change the same function.
- Verdict: confirmed

### Problem

A header value has a line break and the words `content-length` in it.

- **Actual:** with `and "illegal" not in text` removed, the whole suite still passes (3031 passed), and the error blames the length of the body.
- **Expected:** a test that fails.
- **Who meets it:** whoever changes `translate_errors` next. The class of the error stays right, and no value is shown.

### Evidence

```python
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client

server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"
try: Client(HOST).request("GET", "/x", str, headers={"X-A": "content-length\n"})
except Exception as exc: print(type(exc).__name__, "|", str(exc).replace(HOST, "HOST"))
```

```text
RequestValidationError | GET HOST/x is not sendable: a header is not valid HTTP; check for a line break in its value
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0.

### Cause

h11 quotes a header it refuses, so its message can hold the same words as the message about a wrong length. No test sends one that does.

### Context

- **Callers:** both transports
- **Same fault elsewhere:** none
- **Must keep working:** none
- **Useful:** none

### Fix

Add the test, against the loopback server.

```python
with pytest.raises(RequestValidationError, match="line break"):
    send("GET", "/get", headers={"X-A": "content-length\n"})
```

- **Tried:** the script against a copy without the condition: it says "its body does not match its Content-Length header"
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_transports.py`, against the loopback server: `{"X-A": "content-length\n"}` raises `RequestValidationError` that mentions a line break.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Took the condition out in a scratch copy: the full suite on 3.14 still gives 3031 passed, and the script blames the length of the body.

## Checked

- The doubt that HTTP/2 was only tried against a broken response: settled. `endpoint/tests/test_transports.py` was run against an HTTP/2 front of the suite's own server, on 3.14 with httpx2 2.18.1 and on 3.12 with 2.0.0: 102 passed and 20 failed on each. Four failures (`/truncated`) are -02. The other 16 are `test_a_wrong_content_length_is_refused`, in the first line under Minor.
