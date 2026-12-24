# Module: testing.sendable

- Stage: verified
- File: endpoint/src/endpoint/testing/sendable.py

## testing.sendable-01: The mock accepts a wrong `Content-Length` on a file upload, which the real transport refuses

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/sendable.py:86-95`, `length_fits`
- Files: `endpoint/src/endpoint/testing/sendable.py`, `endpoint/tests/test_testing.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A `Content-Length` set by hand on a request with `files` is not compared with the body.
The test passes; in production the real transport raises `RequestValidationError`.

- **Actual:** the mock answers 200 for any digits.
- **Expected:** `RequestValidationError` from both. `check_sendable` promises to raise "for a request a real transport could not write".
- **Who meets it:** someone who sets `Content-Length` by hand on an upload. Rare, and production fails visibly: low, as for transports.httpx_messages-03.

### Evidence

```python
import io
import socket, threading

def serve():
    server = socket.create_server(("127.0.0.1", 0))
    def talk():
        while True:
            peer, _ = server.accept()
            peer.settimeout(1)
            try:
                peer.recv(65536)
                peer.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
            peer.close()
    threading.Thread(target=talk, daemon=True).start()
    return "127.0.0.1:%d" % server.getsockname()[1]

from endpoint import HTTPXTransport, Request, Response
from endpoint.testing import MockTransport


def both(request):
    mock = MockTransport(fallback=lambda request: Response(200))
    for name, transport in (("real", HTTPXTransport()), ("mock", mock)):
        try:
            print("  ", name, transport.send(request).status_code)
        except Exception as exc:
            print("  ", name, type(exc).__name__, "|", str(exc).replace(host, "HOST"))

host = serve()
url  = f"http://{host}/x"
for label, given in (
    ("files",    {"files": (("f", ("a.txt", b"hello")),)}),
    ("files=()", {"files": ()}),
    ("BytesIO",  {"content": io.BytesIO(b"hello")}),
):
    print(label, "with Content-Length: 3")
    both(Request("POST", url, headers={"Content-Length": "3"}, **given))
```

```text
files with Content-Length: 3
   real RequestValidationError | POST http://HOST/x is not sendable: its body does not match its Content-Length header
   mock 200
files=() with Content-Length: 3
   real RequestValidationError | POST http://HOST/x is not sendable: its body does not match its Content-Length header
   mock 200
BytesIO with Content-Length: 3
   real RequestValidationError | POST http://HOST/x is not sendable: its body does not match its Content-Length header
   mock 200
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0: the same output. The awaited transports and `AsyncMockTransport` do the same.

### Cause

`length_fits` returns `True` when `request.files is not None` or `content` is not `bytes` (`sendable.py:88-94`): "Only a body of known size can disagree". HTTPX does know the size of a multipart body, and h11 holds the header to it.
`files=()` is not `None`, so an empty list of files skips the check too. The script's `BytesIO` row is the same skip, but `Request.content` is typed `bytes | None`, so it is left alone.

### Context

- Known as U-32, which includes U-56.
- **Callers:** `check_sendable` is called only by `endpoint/src/endpoint/testing/router.py:119`, for both mock transports.
- **Same fault elsewhere:** A multipart part with `read` and no `seek` or `fileno` has no size before it is read; the real transport still refuses a wrong length, and the mock keeps accepting it. A file object as `content`, outside its type, is also left.
- **Must keep working:** A correct length on an upload (169 bytes for one `a.txt` holding `hello`), with a given boundary too; `files` beside `content`, where HTTPX sends `content`; a `BytesIO` as `content` read part way, which the real transport sends with the length of the rest; the cases of `test_the_mock_takes_what_a_transport_sends`. A file's position must not move.
- **Useful:** `httpx2.Request` computes the header without reading the body. transports.httpx_messages-03 adds a `Transfer-Encoding` branch to `check_sendable` that uses `Headers`. Neither must come first; if this finding's sketch removes the last other use of `Headers`, keep the import for that branch. Both sketches were run together.

### Fix

Ask HTTPX for the length of a multipart body, without the hand-set header. This version also joins two spellings, which is testing.sendable-02.

```python
def length_fits(request: Request) -> bool:
    """Return whether a ``Content-Length`` given by hand can be sent."""
    given: list[str]      = []
    other: dict[str, str] = {}
    for name, value in request.headers.items():
        if name.lower() == "content-length":
            given.append(value)
        else:
            other[name] = value
    if not given:
        return True
    # One length may be repeated, by commas or by another spelling.
    values = {part.strip(" \t") for part in ",".join(given).split(",")}
    value  = values.pop()
    if values or not CONTENT_LENGTH.fullmatch(value):
        return False
    # A chunked body is not counted.
    if any(name.lower() == "transfer-encoding" for name in other):
        return True
    # HTTPX sends `content` where there is both.
    content = request.content
    if content is None and request.files:
        size = multipart_length(request, other)
        return size is None or int(value) == int(size)
    if not isinstance(content, (bytes, type(None))):
        return True
    return int(value) == len(content or b"")


def multipart_length(request: Request, headers: dict[str, str]) -> str | None:
    """Return the length HTTPX gives the multipart body, if it can."""
    import httpx2

    # HTTPX seeks to measure a file, so nothing is read.
    built = httpx2.Request(
        request.method,
        "http://h",
        files   = list(request.files or ()),
        headers = headers,
    )
    return built.headers.get("content-length")
```

- **Tried:** yes. The script then prints `RequestValidationError` for the mock for `files` and `files=()`, and still `200` for `BytesIO`. See Verified. `Headers` is left unused unless transports.httpx_messages-03's branch is in; drop the import if it is not.
- **Behavior changes:** the mock now refuses requests the real transport refuses.
- **Trade-offs:** an unseekable part and a file object as `content` are still accepted. HTTPX builds the body's framing a second time, only when such a header is set.
- **Rejected:** computing the multipart length by hand, which repeats HTTPX's rules. Measuring `content` through HTTPX too: on httpx2 2.0.0 it gives a part-read `BytesIO` its whole size, so the mock would refuse a request the real transport sends.

### Test

In `endpoint/tests/test_testing.py`: add to `UNSENDABLE` a `files` request with `Content-Length: 3` and one with `files: ()` and `3`. Add a `files` request with its true length to `test_the_mock_takes_what_a_transport_sends`.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown. The guide and `test_testing.py` show no reason for the mock to take these.
- **Fix corrected.** The first sketch also passed `content` to HTTPX. On 2.0.0 a `BytesIO` read to byte 2 with `Content-Length: 3` is sent by the real transport, while HTTPX's own figure is 5. Only multipart bodies are measured now.
- Applied this, -02 and transports.httpx_messages-03 in both orders: the same rules. Compared mock and real over loopback on 1232 requests (headers against every body form), blocking and awaited, on httpx2 2.18.1 and 2.0.0: **no request the real transport sent was refused by the mock**. What the mock still takes and the real refuses is the unseekable part, the file object as `content`, and a few connection errors of the test server.
- A file's position does not move. Full suite on 3.12, 3.14 and httpx2 2.0.0, ruff, mypy, pyright, lint_docs: clean.

## testing.sendable-02: The mock accepts a header named twice in different case that the real transport refuses

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/sendable.py:73-74`, `length_fits`, and `:55-63`, `check_sendable`
- Files: `endpoint/src/endpoint/testing/sendable.py`, `endpoint/tests/test_testing.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A hand-built `Request` carries `Content-Length` and `content-length` with different values, or two spellings of `Transfer-Encoding` or `Host`.
The mock answers 200; the real transport refuses the request.

- **Actual:** the mock keeps the last `Content-Length` and does not count the others.
- **Expected:** `RequestValidationError`, as the real transport raises. `check_sendable` promises that for what a transport could not write.
- **Who meets it:** a test that builds a `Request` itself, or an `auth=` or transport wrapper that builds a new headers dict. `Request.with_headers` and the client's merging cannot produce two spellings. Production fails visibly: low.

### Evidence

```python
import socket, threading

def serve():
    server = socket.create_server(("127.0.0.1", 0))
    def talk():
        while True:
            peer, _ = server.accept()
            peer.settimeout(1)
            try:
                peer.recv(65536)
                peer.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
            peer.close()
    threading.Thread(target=talk, daemon=True).start()
    return "127.0.0.1:%d" % server.getsockname()[1]

from endpoint import HTTPXTransport, Request, Response
from endpoint.testing import MockTransport


def both(request):
    mock = MockTransport(fallback=lambda request: Response(200))
    for name, transport in (("real", HTTPXTransport()), ("mock", mock)):
        try:
            print("  ", name, transport.send(request).status_code)
        except Exception as exc:
            print("  ", name, type(exc).__name__, "|", str(exc).replace(host, "HOST"))

host = serve()
for headers in (
    {"Content-Length": "9", "content-length": "5"},
    {"Transfer-Encoding": "chunked", "transfer-encoding": "chunked"},
    {"Host": "a", "host": "b"},
):
    print(headers)
    both(Request("POST", f"http://{host}/x", headers=headers, content=b"hello"))
```

```text
{'Content-Length': '9', 'content-length': '5'}
   real RequestValidationError | POST http://HOST/x is not sendable: its body does not match its Content-Length header
   mock 200
{'Transfer-Encoding': 'chunked', 'transfer-encoding': 'chunked'}
   real RequestValidationError | POST http://HOST/x is not sendable: a header is not valid HTTP; check for a line break in its value
   mock 200
{'Host': 'a', 'host': 'b'}
   real RequestValidationError | POST http://HOST/x is not sendable: a header is not valid HTTP; check for a line break in its value
   mock 200
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0: the same output. Both modes. Two `Transfer-Encoding`s of `gzip` and `chunked` give `TransportError` on the real transport and 200 on the mock. `05` beside `5` and `x` beside `5` are refused by the real transport only.

### Cause

`length_fits` reads `Headers(request.headers)`, a dict keyed by lowercase name, so all but the last spelling are dropped. h11 sees every one: it refuses differing `Content-Length`s, and any second `Host` or `Transfer-Encoding`.

### Context

- Known as U-54.
- **Callers:** `check_sendable` is called only by `endpoint/src/endpoint/testing/router.py:119`, for both mock transports.
- **Same fault elsewhere:** Two spellings of another header (`X-A`, `x-a`) are both sent by the real transport, and the mock takes them: leave them. transports.httpx_messages-03's sketch reads `Transfer-Encoding` through `Headers` too, so `gzip` then `chunked` passes it; the count below catches that.
- **Must keep working:** `{"Content-Length": "5", "content-length": "5"}` and `"5, 5"` beside `"5"` are sent by the real transport.
- **Useful:** transports.httpx_messages-03 adds a `Transfer-Encoding` branch to `check_sendable` that uses `Headers`. Neither must come first; if this finding's sketch removes the last other use of `Headers`, keep the import for that branch. Both sketches were run together.

### Fix

Count the two single headers, and join every `Content-Length` before comparing (testing.sendable-01's `length_fits` holds the second part; either can be applied first).

```python
# check_sendable, before length_fits
names = [name.lower() for name in request.headers]
for single in ("host", "transfer-encoding"):
    if names.count(single) > 1:
        raise RequestValidationError(
            f"{request} is not sendable: it names {single!r} twice",
        )

# length_fits
lengths = [v for n, v in request.headers.items() if n.lower() == "content-length"]
if not lengths:
    return True
values = {part.strip(" \t") for part in ",".join(lengths).split(",")}
```

- **Tried:** yes. The script then prints `RequestValidationError` for the mock in all three, and equal repeats still pass. See Verified.
- **Behavior changes:** the mock refuses these; the real transport already does.
- **Trade-offs:** over HTTP/2 a second `Host` may be handled otherwise; the mock follows HTTP/1.1, as its module docstring says.
- **Rejected:** merging headers in `Request`; it changes what every transport and auth sees.

### Test

In `endpoint/tests/test_testing.py`: add the three header pairs to `UNSENDABLE`, and `{"Content-Length": "5", "content-length": "5"}` to `test_the_mock_takes_what_a_transport_sends`.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- Ran the fix as testing.sendable-01's Verified says, with `{"X-A", "x-a"}`, equal and differing lengths, and two `Host` and `Transfer-Encoding` spellings: nothing the real transport sends is refused.
- Low, and kept though only a hand-built request meets it: the join comes with -01's rewrite and the count is five lines.

## Checked

- Every problem looked at here became a finding or proved wrong.
