# Module: engine.hops

- Stage: verified
- File: endpoint/src/endpoint/engine/hops.py

## engine.hops-01: A form or job sent with its own `Content-Length` fails when the API answers with a 303

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/hops.py:168`, `redirect_request`
- Files: `endpoint/src/endpoint/engine/hops.py`, `endpoint/tests/test_execution.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller sends a `POST` with a `Content-Length` header and the API answers 303 "see other". Endpoint turns the request into a `GET` with no body but keeps the length. The `GET` always fails, although the `POST` was accepted.

- **Actual:** `RequestValidationError: GET ... is not sendable: its body does not match its Content-Length header`. `Content-Encoding` and similar headers are also sent on the bodiless `GET`, harmlessly here.
- **Expected:** The `GET` is sent with no header that describes the dropped body. RFC 9110, section 15.4, says to remove content-specific headers when the method becomes GET, and names `Content-Length`.
- **Who meets it:** A client with `MAX_REDIRECTS` above 0 (the github, nws and httpbin examples set it) that sets a length by hand on a `POST`, `PUT`, `PATCH` or `DELETE` answered 303. Rare, and it fails visibly, so low.

### Evidence

```python
import asyncio, json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import AsyncClient, Client

class Jobs(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(303)
        self.send_header("Location", "/jobs/1")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):  # answers with the body headers the GET arrived with
        kept = [n for n in self.headers if n.lower().startswith("content-")]
        body = json.dumps(kept).encode()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError: pass  # the client has gone

server = ThreadingHTTPServer(("127.0.0.1", 0), Jobs)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"

class Api(Client): MAX_REDIRECTS = 2
class AsyncApi(AsyncClient): MAX_REDIRECTS = 2

def ask(api, headers):
    return api.request("POST", "/jobs", list, headers=headers, body=b"12345", media_type="text/plain")

async def ask_async(headers):
    async with AsyncApi(HOST) as api: return await ask(api, headers)

def ask_sync(headers):
    with Api(HOST) as api: return ask(api, headers)

for headers in ({}, {"Content-Length": "5"}, {"Content-Encoding": "identity"}):
    for run in (ask_sync, lambda headers: asyncio.run(ask_async(headers))):
        try: result = run(headers)
        except Exception as exc: result = f"{type(exc).__name__}: {exc}".replace(HOST, "HOST")
        print(headers, "->", result)
```

```text
{} -> []
{} -> []
{'Content-Length': '5'} -> RequestValidationError: GET HOST/jobs/1 is not sendable: its body does not match its Content-Length header
{'Content-Length': '5'} -> RequestValidationError: GET HOST/jobs/1 is not sendable: its body does not match its Content-Length header
{'Content-Encoding': 'identity'} -> ['Content-Encoding']
{'Content-Encoding': 'identity'} -> ['Content-Encoding']
```

Each pair is the blocking client, then the async one. Python 3.14 and 3.12 with httpx2 2.18.1 print the same.

### Cause

- `follow_hops` (`endpoint/src/endpoint/engine/hops.py:123`) calls `redirect_request`.
- For a 303 it sets `content=None` and `files=None`, and copies the headers.
- The copy at line 168 leaves out only `content-type`, so every other header about the old body stays.
- h11 then refuses a request that promises bytes and has none.

### Context

- **Known as U-57.**
- **Callers:** `follow_hops` is the only one, for both client modes and for streams.
- **Same fault elsewhere:** GET and HEAD keep their body on a redirect (line 162), so their headers still fit. No other code drops a body.
- **Must keep working:** `test_only_a_303_redirects_a_mutation` and `test_a_303_drops_the_query_and_the_upload` in `endpoint/tests/test_execution.py`.
- **Useful:** `MockTransport` does not check lengths, so a mock test must look at the headers. HTTPX drops `Content-Length` and `Transfer-Encoding` in the same place.

### Fix

Leave out every header that describes the body, where the body is dropped.

```python
headers = {
    name: value for name, value in request.headers.items()
    if not name.lower().startswith(("content-", "transfer-encoding"))
}
```

- **Tried:** Yes, in a scratch copy with the trial fixes of engine.hops-02, engine.exchange-01 and engine.exchange-02. All six lines above then print `[]`. The full suite on 3.14 and 3.12 fails only the test engine.exchange-02 replaces.
- **Behavior changes:** `Content-Encoding`, `Content-Language`, `Content-MD5` and `Transfer-Encoding` no longer go out on the `GET` after a 303.
- **Trade-offs:** A caller's own header whose name starts with `Content-` is dropped on that `GET` too.
- **Rejected:** Dropping only `Content-Length`. The other headers describe a body that is gone too.

### Test

In `endpoint/tests/test_execution.py`, beside `test_a_303_drops_the_query_and_the_upload`, in both modes: `POST` with `Content-Length`, `content-encoding` and `X-Team` headers to a route answering 303. Assert that the second call has `X-Team` and no name starting `content-`.

### Verified

- Ran the script on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0: the output is as shown.
- Ran the fix: six times `[]`, the full suite as stated, and ruff, mypy and pyright clean. Added the trade-off; nothing else changed.

## engine.hops-02: A malformed redirect address from the server raises a bare `ValueError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:94`, `translate_errors`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`
- Depends: none
- After: none
- Question: none
- Note: The change is in `transports.httpx_messages`, not `engine.hops`; its findings -01, -02 and -03 change the same function
- Verdict: confirmed

### Problem

A server answers with a redirect to an address such as `:a:b@h.test/x`. The call raises a `ValueError` from inside HTTPX. Code that catches `EndpointError` misses it.

- **Actual:** `ValueError: URL must be absolute to have an origin`. It happens for every method, and also with redirects switched off, which is the default.
- **Expected:** An `EndpointError`. `translate_errors` promises "the framework's own error for any HTTPX raises inside".
- **Who meets it:** Anyone calling a server that sends such a `Location`. Only a broken or hostile server does, and it fails visibly, so low.

### Evidence

```python
import asyncio, httpx2
from endpoint import AsyncClient, Client
from endpoint.errors import EndpointError
from endpoint.transports import AsyncHTTPXTransport, HTTPXTransport

def answer(request):
    return httpx2.Response(302, headers={"Location": ":a:b@h.test/x"})

wire = httpx2.MockTransport(answer)

class Following(Client): MAX_REDIRECTS = 2

def show(label, call):
    try: call()
    except Exception as exc: print(label, isinstance(exc, EndpointError), f"{type(exc).__name__}: {exc}")

for kind in (Client, Following):
    api = kind("https://api.test", transport=HTTPXTransport(transport=wire))
    for method in ("GET", "POST"):
        show(f"{kind.__name__} {method}", lambda: api.request(method, "/start", dict))
api = AsyncClient("https://api.test", transport=AsyncHTTPXTransport(transport=wire))
show("AsyncClient GET", lambda: asyncio.run(api.request("GET", "/start", dict)))
```

```text
Client GET False ValueError: URL must be absolute to have an origin
Client POST False ValueError: URL must be absolute to have an origin
Following GET False ValueError: URL must be absolute to have an origin
Following POST False ValueError: URL must be absolute to have an origin
AsyncClient GET False ValueError: URL must be absolute to have an origin
```

The second column is whether the error is an `EndpointError`. Python 3.14 and 3.12 with httpx2 2.18.1 print the same. With httpx2 2.0.0, the oldest supported, the fault does not occur: every line is `True HTTPStatusError: ... returned 302`.

### Cause

- `HTTPXTransport.send` calls `client.send(..., follow_redirects=False)`.
- HTTPX still prepares the next request for any 3xx with a `Location` (`httpx2/_client.py:1055`, async at 1897).
- That reads `url.origin` (`_client.py:526`), which raises a plain `ValueError` for a URL its parser calls relative after joining (`_urls.py:459`).
- `translate_errors` has no branch for it. The last `except Exception` re-raises whatever is not from h11.
- `redirect_request` is never reached, so nothing in `engine.hops` can prevent this.

### Context

- **Known as U-58.** It was listed under `engine.hops`; the traceback shows it comes from the transport.
- **Callers:** `send` and `stream` of `HTTPXTransport` and of `AsyncHTTPXTransport` all use `translate_errors`.
- **Same fault elsewhere:** Blocking, async, `Stream`, `GET` and `POST` are all affected. Twelve other odd values (`:x`, `https:`, `//`, `mailto:a@b.test`, `https://[v1.a]/x` and so on) raise an `EndpointError` already.
- **Must keep working:** A `ValueError` raised by a caller's own HTTPX event hook or auth must still come through unchanged. `UnicodeEncodeError` is a `ValueError` too, and its branch must stay first.
- **Useful:** The server may have acted on the request, so `RequestValidationError` ("not sendable") would be wrong. `TransportError` says exactly that it may have.

### Fix

Recognise this one error and translate it. Put the branch after the `UnicodeEncodeError` one.

```python
except ValueError as exc:
    # HTTPX builds the request a redirect asks for even when told not to
    # follow it, and lets this through for some that do not parse.
    if "to have an origin" not in str(exc):
        raise
    raise TransportError(
        f"{request} failed: it was redirected to an address that is not valid",
    ) from None
```

- **Tried:** Yes, with the other trial fixes. All five lines above become `True TransportError`. The full suite on 3.14 and 3.12 shows no failure from it.
- **Behavior changes:** A `TransportError` instead of a `ValueError`. A retry policy may now repeat the call where the request allows it.
- **Trade-offs:** The error differs by HTTPX2 version, `HTTPStatusError` on 2.0.0. It matches HTTPX's text, so a new wording brings the old behavior back; the test will show that. The 3xx response itself is lost, because HTTPX closes it.
- **Rejected:** Translating every `ValueError`, which would hide mistakes in a caller's own hooks. Checking the address in `redirect_request`, which runs too late.

### Test

In `endpoint/tests/test_transports.py`, blocking and async, for `send` and `stream`: an `httpx2.MockTransport` answering 302 with `Location: :a:b@h.test/x`. Assert `TransportError` where `httpx2` raises, and allow a returned 302, which httpx2 2.0.0 gives; or call through a client and assert `EndpointError`, which holds on both. A second case with a request event hook raising `ValueError("mine")` asserts that it comes through unchanged.

### Verified

- Ran the script on 3.12 and 3.14, and `send` and `stream` in both modes: a bare `ValueError` each time. With the fix, `TransportError` each time.
- Checked that the new branch takes nothing else: no `httpx2` or h11 error is a `ValueError`, a hook's own `ValueError` still comes through, and eight malformed request URLs give the same errors as before.
- Ruff, mypy and pyright are clean on the fix, and the full suite is as stated.
- **Changed:** added that httpx2 2.0.0 does not have the fault, and made the test allow for it.

## engine.hops-03: A redirect to an address that is not valid is reported as a mistake in the caller's request

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/engine/hops.py:152`, `redirect_request`
- Files: `endpoint/src/endpoint/engine/hops.py`, `endpoint/tests/test_execution.py`
- Depends: none
- After: engine.hops-02
- Question: none
- Note: none
- Verdict: confirmed

### Problem

With `MAX_REDIRECTS` set, a broken server redirects to an IP address that cannot exist.

- **Actual:** `RequestValidationError: ... is not sendable`, though the caller sent nothing wrong.
- **Expected:** `HTTPStatusError` for the 302, as a bad port gives: "An address that does not parse ... is not followed", says the docstring of `redirect_request`.
- **Who meets it:** only a client that follows redirects, against a server with a broken `Location`. It fails visibly.

### Evidence

```python
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client

PLACES = {
    "/port": "https://h.test:abc/x",
    "/ipv4": "https://1.2.3.999/x",
    "/ipv6": "https://[v1.a]/x",
}

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        self.send_response(302)
        self.send_header("Location", PLACES[self.path])
        self.send_header("Content-Length", "0")
        self.end_headers()

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"

class Api(Client): MAX_REDIRECTS = 2

for path in PLACES:
    try: Api(HOST).request("GET", path, str)
    except Exception as exc: print(type(exc).__name__, "|", str(exc).replace(HOST, "HOST"))
```

```text
HTTPStatusError | GET HOST/port returned 302
RequestValidationError | GET https://1.2.3.999/x is not sendable: Invalid IPv4 address: '1.2.3.999'
RequestValidationError | GET https://[v1.a]/x is not sendable: Invalid IPv6 address: '[v1.a]'
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. With httpx2 2.0.0 all three lines are a `TransportError`, because that version reads the `Location` itself. The fix changes nothing there.

### Cause

`redirect_request` checks the port, and `urlsplit` accepts both of these hosts. HTTPX refuses them later, when the next request is built, where the error means a bad request.

### Context

- **Callers:** `engine/hops.py:123`, `follow_hops`
- **Same fault elsewhere:** engine.hops-02 is about an address `same_origin` cannot read; its fix does not reach these. An international name that is not valid (`https://é..x/`) and an address over 65,536 characters give the same wrong error, and this fix does not reach them: only HTTPX can tell.
- **Must keep working:** `https://[::1]/` and `https://1.2.3.4/` are still followed
- **Useful:** none

### Fix

Read the host in the same `try` that reads the port. `AddressValueError` is a `ValueError`, which it already catches.

```python
        name = urlsplit(url).hostname or ""
        if host.startswith("["):
            IPv6Address(name)
        elif DOTTED.fullmatch(name):  # re.compile(r"[0-9]+(?:\.[0-9]+){3}")
            IPv4Address(name)
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** the rarer addresses under Context stay as they are
- **Rejected:** none

### Test

In `endpoint/tests/test_execution.py`, beside the test of a bad port: both addresses give `HTTPStatusError`, and a redirect to a valid IPv6 address is followed.

### Verified

- Ran the script on 3.14.3 and 3.12.10: the output is as shown. With httpx2 2.0.0 all three are `TransportError`, with and without the fix.
- Gave 26 addresses to `redirect_request`. The fix stops the wrong IP addresses, one with a port or a user name included, and `[::1]`, `1.2.3.4`, `[fe80::1%eth0]` and `1.2.3` are still followed. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: named the addresses the fix does not reach, and the pattern takes ASCII digits only, as HTTPX's does.

## engine.hops-04: A `Host` header you set is sent on to a different server after a redirect

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/hops.py:132`, `follow_hops`
- Files: `endpoint/src/endpoint/engine/hops.py`, `endpoint/tests/test_execution.py`
- Depends: none
- After: engine.hops-02
- Question: Drop a `Host` header the caller set when a redirect leads to another origin? Today it is sent on, so another server is asked for the wrong name. Dropping it breaks a redirect to another port or scheme of the same IP address, where the name is still needed; keeping it can bring the answer of the wrong site. Recommended: drop it, as HTTPX does
- Note: none
- Verdict: confirmed

### Problem

A caller sets `Host` by hand, for a server behind an IP address or a proxy. The server redirects to another host.

- **Actual:** the second server is asked for the first one's name, so it can answer for the wrong site.
- **Expected:** the name of the server being asked. RFC 9110, 15.4, says a client should replace the `Host` it made when it follows a redirect, and HTTPX's own redirects replace any.
- **Who meets it:** nobody was found in this workspace: it takes `MAX_REDIRECTS`, a `Host` header set by hand and a redirect to another origin.

### Evidence

```python
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        body = f'"{self.headers["Host"]}"'.encode()
        self.send_response(302 if self.path == "/away" else 200)
        self.send_header("Location", f"http://localhost:{port}/end")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
port   = server.server_port
threading.Thread(target=server.serve_forever, daemon=True).start()

class Api(Client): MAX_REDIRECTS = 2

for headers in ({}, {"Host": "api.test"}):
    host = Api(f"http://127.0.0.1:{port}").request("GET", "/away", str, headers=headers)
    print(headers, "-> localhost was asked for host", host.replace(str(port), "PORT"))
```

```text
{} -> localhost was asked for host "localhost:PORT"
{'Host': 'api.test'} -> localhost was asked for host "api.test"
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`redirect_request` copies the headers. For another origin `strip_credentials` removes only `CREDENTIAL_HEADERS`, and `Host` is not one.

### Context

- **Callers:** `engine/hops.py:123`
- **Same fault elsewhere:** both client modes share this code. `strip_credentials` is also used at `engine/call.py:65`, where the caller's own `Host` must stay, so it is not the place.
- **Must keep working:** a redirect on the same origin keeps the header
- **Useful:** none

### Fix

Drop `Host` where the credentials are dropped.

```python
            following = strip_credentials(following)
            following = replace(following, headers={
                name: value for name, value in following.headers.items()
                if name.lower() != "host"
            })
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the header is not sent to another origin
- **Trade-offs:** a server reached by its IP address, which redirects to another port or scheme of that same address, no longer gets the name the caller set
- **Rejected:** none

### Test

In `endpoint/tests/test_execution.py`: a request with `Host` is redirected to another origin, and the second request has none; on the same origin it stays.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- With the fix, a redirect on the same origin keeps the header, and one to another host, or from `https` to `http` on the same host, drops it. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: added the question. The caller chose this header, and a redirect to another port or scheme of the same server can depend on it today.

## engine.hops-05: A redirected GET that uploads from an object that can be read only once sends an empty file the second time

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/hops.py:162`, `redirect_request`
- Files: `endpoint/src/endpoint/engine/hops.py`, `endpoint/tests/test_execution.py`
- Depends: none
- After: none
- Question: Stop at a redirect when a GET uploads from an object that can be read only once? Today the second request carries an empty file and the call succeeds. Stopping makes that call fail with the redirect's status, even where the server does not need the file again; leaving it sends the empty file silently. Recommended: leave it, since nobody was found who uploads a file by GET
- Note: none
- Verdict: confirmed

### Problem

A GET with a multipart file is redirected. The file is an object with a `read` and no `seek`, such as a wrapper around a download.

- **Actual:** the second request arrives with the file empty, and the call succeeds.
- **Expected:** the redirect is not followed, since the body cannot be sent again.
- **Who meets it:** nobody: an upload by GET is unusual, and a POST never repeats its upload.

### Evidence

```python
import io
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        if "Content-Length" in self.headers:
            body = self.rfile.read(int(self.headers["Content-Length"]))
        else:
            body = b""
            while size := int(self.rfile.readline(), 16):
                body += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
        print("  ", self.path, "file arrived:", b"DATA" in body)
        self.send_response(302 if self.path == "/a" else 200)
        self.send_header("Location", "/b")
        self.send_header("Content-Length", "0")
        self.end_headers()

class Pipe:  # it can be read once, and not rewound
    def __init__(self): self.left = io.BytesIO(b"DATA")
    def read(self, size=-1): return self.left.read(size)

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()

class Api(Client): MAX_REDIRECTS = 2

for file in (io.BytesIO(b"DATA"), Pipe()):
    print(type(file).__name__)
    Api(f"http://127.0.0.1:{server.server_port}").request(
        "GET", "/a", None, body={"file": file}, media_type="multipart/form-data",
    )
```

```text
BytesIO
   /a file arrived: True
   /b file arrived: True
Pipe
   /a file arrived: True
   /b file arrived: False
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`redirect_request` keeps the body of a GET or HEAD. HTTPX rewinds a file with `seek`, and sends what is left of one without.

### Context

- **Callers:** `engine/hops.py:123`
- **Same fault elsewhere:** a real pipe from `os.pipe` fails visibly on the second request, with `RequestValidationError`. `may_repeat` in `engine/attempts.py` asks `is_replayable` before a retry, so retries are safe.
- **Must keep working:** a `BytesIO` upload is sent whole again, as the script shows. `is_replayable` is false for it too, so testing that would stop redirects that work.
- **Useful:** none

### Fix

Return `None` for a GET or HEAD with a part that cannot be read again.

```python
    if request.method in (OpMethod.GET, OpMethod.HEAD):
        if any(
            is_spent(item)
            for _, part in request.files or ()
            for item in (part if isinstance(part, tuple) else (part,))
        ):
            return None

def is_spent(item: object) -> bool:
    """Return whether a part, once sent, cannot be read again."""
    if not hasattr(item, "read"):
        return False
    seekable = getattr(item, "seekable", None)
    return not (hasattr(item, "seek") if seekable is None else seekable())
```

- **Tried:** yes: the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the call fails with the redirect's status
- **Trade-offs:** a call that seems to succeed today fails
- **Rejected:** none

### Test

In `endpoint/tests/test_execution.py`: such a GET gives `HTTPStatusError` for its 302, and one with a `BytesIO` is followed.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. Tried it: the object of the script, alone and in a tuple, gives `HTTPStatusError` for its 302, and a `BytesIO` is sent whole twice. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the title spoke of a pipe or socket, but a real pipe (`os.pipe`) already fails with `RequestValidationError` on the second request. The first sketch asked only for `seek`, which Python's own file objects have even when they cannot use it, so the fix asks `seekable()`. The question said the check costs time on every redirect, which it does not: it runs only for a GET or HEAD with files.

## Checked

- Every problem looked at here became a finding or proved wrong.
