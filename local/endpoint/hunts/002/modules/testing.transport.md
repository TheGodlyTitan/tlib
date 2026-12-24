# Module: testing.transport

- Stage: verified
- File: endpoint/src/endpoint/testing/transport.py

## testing.transport-01: The mock transport crashes with a raw `ValueError` on a URL whose user name or password holds a bracket

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/router.py:120` and `:148`, `MockRouter.record` and `MockRouter.resolve`
- Files: `endpoint/src/endpoint/testing/router.py`, `endpoint/tests/test_testing.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A test hands a mock transport a `Request` whose URL has user information with `[`, `]`, or a full-width `／`, `？`, `＃`. The real transport sends it; the mock raises a bare `ValueError`.
For the full-width characters the message quotes the user name and password.

- **Actual:** `ValueError: Invalid IPv6 URL`, or `netloc '...' contains invalid characters under NFKC normalization`.
- **Expected:** the request is recorded and answered, as the real transport sends it. The docstring of `MockRouter.record` (`testing/router.py:105-113`) names only `ConfigurationError` and `RequestValidationError`.
- **Who meets it:** only a test that builds a `Request` itself and passes it to the mock. A client refuses such a URL as a host (`ConfigurationError`) and as a full URL in `request()` (`RequestValidationError`), so it fails visibly and needs unusual input: low. Not `serious`, though the full-width message quotes the password: the only route is a password with such a character typed unencoded into a URL, in a `Request` built by hand for the mock. No real password is shown to travel that way, and the fix removes the text in any case.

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
for user in ("a[b:pw", "u:p[w", "u:SECRET\uff0f"):
    print(user)
    both(Request("GET", f"http://{user}@{host}/x"))
```

```text
a[b:pw
   real 200
   mock ValueError | Invalid IPv6 URL
u:p[w
   real 200
   mock ValueError | Invalid IPv6 URL
u:SECRET／
   real 200
   mock ValueError | netloc 'u:SECRET／@HOST' contains invalid characters under NFKC normalization
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0: the same output. Both mock transports do it; `MockRouter` is shared.

### Cause

`record` checks the URL with `check_sendable`, which reads it with `httpx2.URL` and accepts it.
It then splits it again with the stdlib `urlsplit` (`router.py:120`), which refuses brackets and NFKC look-alikes anywhere in the authority, user information included. `resolve` does the same at `:148`.

### Context

- Known as U-31.
- **Callers:** `MockTransport.send`/`stream` and `AsyncMockTransport.send`/`stream` all go through `resolve`.
- **Same fault elsewhere:** A bracket in the host (`http://a[b]/x`) gives the same raw `ValueError`; the real transport fails there with `TransportError` (no such host). `]`, `u:[x]` and `／` in the user name were run too.
- **Must keep working:** `call.url` keeps the whole URL; `call.path`, `call.query` and host matching are unchanged. `test_a_refused_url_keeps_its_password` and `test_a_route_may_name_its_host`.
- **Useful:** `resolve` already drops the user information with `rpartition("@")`.

### Fix

Split the URL without its user information, in one function both use.

```python
def split_url(request: Request) -> SplitResult:
    """Return the request's URL split, its user name and password left out."""
    # `urlsplit` refuses a "[" there, which HTTPX sends.
    try:
        return urlsplit(re.sub(r"//[^/?#]*@", "//", request.url, count=1))
    except ValueError:
        raise RequestValidationError(
            f"{request} is not sendable: its URL is not valid",
        ) from None

# record:  split = split_url(request)
# resolve: split = split_url(request)
#          origin = f"{split.scheme}://{split.netloc}".lower()
```

- **Tried:** yes. The script then prints `mock 200` three times, and `http://a[b]/x` gives `RequestValidationError`. Run with every code and docstring sketch of this area in one scratch copy: the full suite passes on 3.14 (3031 passed) and, with transports.httpx_messages-03's `check_sendable` branch added too, on 3.12 (3023 passed). Mypy and pyright are clean. Ruff is clean.
- **Behavior changes:** these URLs are now recorded and answered; a bracketed host raises `RequestValidationError` instead of `ValueError`.
- **Trade-offs:** for a bracketed host the mock says `RequestValidationError` where the real transport says `TransportError`.
- **Rejected:** catching `ValueError` around `urlsplit` alone; the mock would still refuse a request the real one sends.

### Test

In `endpoint/tests/test_testing.py`, both modes: send `http://a[b:pw@h.test/x` and `http://u:p\uff0f@h.test/x` and assert the call is recorded with `path == "/x"`. Send `http://a[b]/x` and assert `RequestValidationError`.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown.
- Checked whether a password can get there through a client: with `host=` and with a full URL in `request()` the refusal hides it, and a redirect is read inside a `try` that drops such an address. A direct `send` of a hand-built `Request` shows it in the traceback.
- **Severity kept at low, with the reason added.** By the letter of "any reachable use" it could be read as `serious`; this is a judgement the owner may overrule.
- With the fix: the three URLs are recorded with path `/x`, `http://a[b]/x` gives `RequestValidationError`, a full-width host is still refused by `check_sendable`, and `@` in a path or `[` in a query are unaffected. Full suite on 3.12, 3.14 and httpx2 2.0.0, ruff, mypy, pyright: clean.

## Checked

- U-32 (and U-56): real. The change is in `testing/sendable.py`, so it is testing.sendable-01.
