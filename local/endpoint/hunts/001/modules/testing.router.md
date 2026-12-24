# Module: testing.router

- Stage: verified
- File: endpoint/src/endpoint/testing/router.py

## testing.router-01: The mock accepts requests the real transport cannot send

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/testing/router.py:96-128`. `MockRouter.record`, lines 96-128
- Files: `endpoint/src/endpoint/testing/router.py`, `endpoint/tests/test_testing.py`, `endpoint/src/endpoint/testing/sendable.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

A test passes and every real call fails. A common case is a token read from a file with its newline. `BearerAuth("token\n")` works on the mock and raises `RequestValidationError` on `HTTPXTransport`. The same holds for non-ASCII or padded header values, bad header names, a lone surrogate in a query and a bad port. The fix of I-025 is incomplete: it checked only the scheme and that header values are text.

### Evidence

Run against a loopback server, 3.12 and 3.14.

```python
for transport in (MockTransport([Route.json("GET", "/x", {})]), HTTPXTransport()):
    api = Client(host=base, transport=transport, auth=BearerAuth("token\n"))
    api.request("GET", "/x", dict)      # mock: {} | real: RequestValidationError
```
```
nonascii header mock -> {}       real !! RequestValidationError ... a header may hold ASCII only
newline header mock -> {}        real !! RequestValidationError ... a header is not valid HTTP
bad header name mock -> {}       real !! RequestValidationError
surrogate query mock -> {}       real !! RequestValidationError
trailing space header mock -> {} real !! RequestValidationError
http://h:abc/x mock -> 200       real !! RequestValidationError ... Invalid port
```
A sweep of 799 header names, header values, URLs and query pairs through both found 152 the mock takes and the real transport refuses.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/router.py:95-129`:

```python

    def record(self, request: Request) -> RecordedCall:
        """Append `request` to `calls` and return the recorded form.

        Query pairs already inside the URL are recorded alongside the
        ones in `Request.params`, so a test asserts a query the same way
        whether an operation built it or a followed URL carried it.

        Raises
        ------
        `ConfigurationError`
            If the URL has no ``http`` or ``https`` scheme, which a real
            transport could not send either.
        """
        if not is_complete(request.url):
            raise ConfigurationError(
                f"{hide_credentials(request.url)!r} does not start with "
                f"http:// or https://, so no transport could send it",
            )
        split  = urlsplit(request.url)
        inline = tuple(parse_qsl(split.query, keep_blank_values=True))

        call = RecordedCall(
            method  = request.method,
            url     = request.url,
            path    = split.path,
            query   = (*inline, *request.params),
            headers = dict(request.headers),
            content = request.content,
            files   = request.files,
            timeout = request.timeout,
        )
        self.calls.append(call)
        return call

```

### Context

- **Callers:** `MockRouter` is used at `endpoint/src/endpoint/testing/async_transport.py:23`, `endpoint/src/endpoint/testing/manifest.py:24`, `endpoint/src/endpoint/testing/transport.py:22`. Found by searching for the name.
- **Related findings:** transports.httpx_messages-02.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- testing.router-01 goes in a new `testing/sendable.py`. Use the corrected fix. The first one still accepted 49 of 951 requests that the real transport refuses.

**The verifier's correction. It wins over the first proposal below:**

Rerun over a loopback server on 3.12 and 3.14, httpx2 2.18.1: `BearerAuth("token\n")` works on the mock and raises on `HTTPXTransport`. The fix also needs the URL's control characters, a surrogate in the URL, and `Content-Length`, which the verified transports.httpx_messages-02 makes the real transport refuse with `RequestValidationError` (no h11 import needed here). Put it in its own module, `testing/sendable.py` (one job per module), with the reviewer's two patterns and:
```python
def check_sendable(request: Request) -> None:
    try:
        split = urlsplit(request.url)
        split.port
        request.url.encode()
        urlencode(request.params)
    except ValueError:
        raise RequestValidationError(
            f"{request.method} request is not sendable: its URL or port is "
            f"not valid, or it holds text UTF-8 cannot write",
        ) from None
    if not split.hostname:
        raise RequestValidationError(f"{request} is not sendable: no host")
    if any(c.isascii() and not c.isprintable() for c in request.url):
        raise RequestValidationError(
            f"{request.method} request is not sendable: its URL holds a "
            f"control character",
        )
    ...  # the header loop, as the reviewer wrote it
    length = Headers(request.headers).get("content-length")   # endpoint.messages
    if (
        length is not None
        and request.files is None
        and not (length.isdigit() and int(length) == len(request.content or b""))
    ):
        raise RequestValidationError(
            f"{request} is not sendable: its body does not match its "
            f"Content-Length header",
        )
```
With it the 951-case sweep (header names and values, URL paths, query values, Content-Length) has no difference. Still taken by the mock: a URL over 65536 characters, an unresolvable or bad IDNA host (a network failure), a wrong Content-Length with `files`, and `Transfer-Encoding` values h11 refuses. Without the check, `http://[zz]/x` leaks a raw `ValueError` from the mock today.

**First proposal:**

In `router.py`, call `check_sendable(request)` in `record`, after the `is_complete` check. Add `import re`, `urlencode` and `RequestValidationError` to the imports.

```python
# What HTTP/1.1 writes, as the real transports check it.
HEADER_NAME  = re.compile(r"[-!#$%&'*+.^_`|~0-9A-Za-z]+")
HEADER_VALUE = re.compile(r"(?:[^\x00\s]+(?:[ \t]+[^\x00\s]+)*)?", re.ASCII)


def check_sendable(request: Request) -> None:
    """Raise for a request a real transport could not write.

    Raises
    ------
    `RequestValidationError`
        If its port, query or a header cannot be sent. The header's value
        is left out, since it may be a credential.
    """
    try:
        split = urlsplit(request.url)
        split.port
        urlencode(request.params)
    except ValueError:
        raise RequestValidationError(
            f"{request.method} request is not sendable: its port is not a "
            f"number, or its query holds text UTF-8 cannot write",
        ) from None
    if not split.hostname:
        raise RequestValidationError(f"{request} is not sendable: no host")
    for name, value in request.headers.items():
        if not (
            HEADER_NAME.fullmatch(name)
            and value.isascii()
            and HEADER_VALUE.fullmatch(value)
        ):
            raise RequestValidationError(
                f"{request} is not sendable: header {name!r} is not valid "
                f"HTTP; check for a line break, a space at either end or a "
                f"character outside ASCII",
            )
```

**Trade-offs and behavior changes:**

An SDK test that sends such a value now fails, which is the point. With the fix, the sweep differs in 3 cases, all network failures (refused port, unresolvable host); in none does the mock refuse what the real one sends. `http://` with no host raises `RequestValidationError`, where the real transport raises `TransportError`. The rules are HTTP/1.1's; HTTP/2 was not compared. `record` goes from 4.2 to 11.6 µs, in tests only. Full `tests` and `examples`, ruff and mypy pass.

### Test

Fails today, passes with the fix.

```python
def test_the_mock_refuses_a_header_no_transport_could_send():
    transport = MockTransport(fallback=lambda request: Response(200))
    with pytest.raises(RequestValidationError, match="header 'X-A'"):
        transport.send(Request("GET", "https://h.test", headers={"X-A": "t\n"}))
```

The hunt named no test file. `endpoint/tests/test_testing.py` is where tests of this code are now.

### Verified

revised -- real, but the fix as written still takes 49 of 951 swept requests the real transport refuses: control characters in the URL, and a Content-Length that does not match the body

## testing.router-02: Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/router.py:122`. `MockRouter.record`, line 122
- Files: `endpoint/src/endpoint/testing/router.py`, `endpoint/tests/test_settings.py`, `endpoint/src/endpoint/testing/sent_headers.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From messages.headers-E1 (this fault), confirmed. `record` stores `dict(request.headers)` with the sender's spelling. `"Authorization" not in transport.last.headers` is True when `authorization` was sent. `examples/minecraft/tests/test_minecraft.py` lines 356, 366 and 380 and `examples/scrydex/tests/test_scrydex.py` lines 343-344 use that form. `examples/github/tests/test_github.py` lowercases the names itself to avoid it (lines 186, 315).

### Evidence

```
client headers={"authorization": "Bearer SECRET"}
"Authorization" not in transport.last.headers -> True
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/router.py:121-123`:

```python
            query   = (*inline, *request.params),
            headers = dict(request.headers),
            content = request.content,
```

### Context

- **Callers:** `MockRouter` is used at `endpoint/src/endpoint/testing/async_transport.py:23`, `endpoint/src/endpoint/testing/manifest.py:24`, `endpoint/src/endpoint/testing/transport.py:22`. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.headers-E1, below.

**messages.headers-E1, seen from `messages.headers`: A recorded call's headers are case-sensitive, so a "not sent" assertion can pass wrongly**

`MockRouter.record` stores `dict(request.headers)`, which keeps whatever spelling the sender used. `Response.headers` ignores case, but `transport.last.headers` does not. A test that asserts `"Authorization" not in transport.last.headers` passes even though `authorization` was sent. `examples/github/tests/test_github.py` works around this by lowercasing the names itself (lines 186, 299, 312, 315). `examples/minecraft/tests/test_minecraft.py` uses the bare `not in` form (lines 356, 366). Note for the fix: `headers = Headers(request.headers)` alone is not enough. `Headers` yields lowercase names and compares case-sensitively with a plain dict. That one-line change failed 30 tests in `tests` and `examples`. The fix needs a mapping that ignores case for lookup and keeps (or also ignores, in `==`) the sent spelling.

Verdict: confirmed -- output rerun on 3.12 and 3.14; testing.router-02 covers it with the same evidence

Script, run on 3.12 and 3.14 with `PYTHONPATH=snapshot/src`:
```python
from endpoint import Client
from endpoint.testing import MockTransport, Route

t = MockTransport([Route.json("GET", "/x", {})])
api = Client(host="https://a.test", transport=t, headers={"authorization": "Bearer SECRET"})
api.request("GET", "/x", dict)
print("recorded:", t.last.headers)
print('"Authorization" not in last.headers ->', "Authorization" not in t.last.headers)
```
Output:
```
recorded: {'authorization': 'Bearer SECRET'}
"Authorization" not in last.headers -> True
```

### Fix

**The verifier's correction. It wins over the first proposal below:**

A smaller form was tried: `httpx2.Headers(request.headers)` fails 2 tests in test_settings.py, because it iterates lowercase names. SentHeaders fails none, so keep it. Two names differing only in case (possible only in a hand-built Request) collapse to one.

**First proposal:**

New module `testing/sent_headers.py` (one class per module). In `router.py` line 122 write `headers = SentHeaders(request.headers),`.

```python
class SentHeaders(Mapping[str, str]):
    """Sent headers, looked up without regard to case, spelled as sent."""

    def __init__(self, items: Mapping[str, str]) -> None:
        self._items = {
            name.lower(): (name, value) for name, value in items.items()
        }

    def __getitem__(self, name: str) -> str:
        return self._items[name.lower()][1]

    def __iter__(self) -> Iterator[str]:
        return (name for name, _ in self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def __repr__(self) -> str:
        return repr(dict(self))
```

**Trade-offs and behavior changes:**

`headers` is no longer a `dict`: `json.dumps(headers)`, `.copy()`, `|` and mutation stop working (`json.dumps` shown to raise `TypeError`). The annotation was already `Mapping`, so the public interface file is unchanged. `==` with a plain dict still compares spelling, as today. Full `tests` and `examples`, ruff and mypy pass.

### Test

Fails today, passes with the fix.

```python
def test_a_recorded_header_is_found_in_any_case():
    transport = MockTransport([Route("GET", "/x")])
    transport.send(Request("GET", "https://h.test/x", headers={"x-key": "k"}))
    assert "X-Key" in transport.last.headers
```

### Verified

confirmed -- reproduced; with SentHeaders the `not in` assertion is False. This settles messages.headers-E1 (this fault)

## testing.router-03: A route that names a host hides the scripted answer

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/testing/router.py:146-151`. `MockRouter.resolve`, lines 146-151
- Files: `endpoint/src/endpoint/testing/router.py`, `endpoint/tests/test_testing.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`script` promises its answers come "before the plain route". `resolve` tries the host's queue and plain route first, then the hostless queue. With a plain route naming the host, a scripted `Route` without `host=` is never given, and a scripted failure is never raised. A retry test then passes without retrying.

### Evidence

```python
m = MockTransport([Route.json("GET", "/x", {"ok": 1}, host="https://a.test")])
m.script(ConnectionError("dropped"), Route("GET", "/x", 503))
Client(host="https://a.test", transport=m).request("GET", "/x", dict)
# -> {'ok': 1}; expected: ConnectionError
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/router.py:145-152`:

```python
        method = request.method.upper()
        route: Any = None
        for path in (f"{origin}{call.path}", call.path):
            queue = self.queues.get((method, path))
            route = queue.pop(0) if queue else self.routes.get((method, path))
            if route is not None:
                break
        if isinstance(route, Exception):
```

### Context

- **Callers:** `MockRouter` is used at `endpoint/src/endpoint/testing/async_transport.py:23`, `endpoint/src/endpoint/testing/manifest.py:24`, `endpoint/src/endpoint/testing/transport.py:22`. Found by searching for the name.

### Fix

Try both queues before either plain route.

```python
keys   = ((method, f"{origin}{call.path}"), (method, call.path))
queue  = next(filter(None, map(self.queues.get, keys)), None)
route: Any = (
    queue.pop(0) if queue
    else next(filter(None, map(self.routes.get, keys)), None)
)
```

**Trade-offs and behavior changes:**

A queued hostless answer now also goes to a host that has its own plain route. That is what "before the plain route" says. No other difference: without queues the lookup order is the same. Full `tests` and `examples`, ruff and mypy pass.

### Test

Fails today, passes with the fix.

```python
def test_a_scripted_answer_comes_before_a_hosts_plain_route():
    transport = MockTransport([Route("GET", "/x", host="https://h.test")])
    transport.script(Route("GET", "/x", 503))
    assert transport.send(Request("GET", "https://h.test/x")).status_code == 503
```

The hunt named no test file. `endpoint/tests/test_testing.py` is where tests of this code are now.

### Verified

confirmed -- reproduced on 3.12 and 3.14; with the fix the scripted ConnectionError is raised

## testing.router-04: A fallback's response carries no request

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/testing/router.py:156-157`. `MockRouter.resolve`, lines 156-157
- Files: `endpoint/src/endpoint/testing/router.py`, `endpoint/tests/test_testing.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Every real transport and every route sets `Response.request`. A fallback written as `lambda request: Response(200, ...)`, as `tests/library.py` line 115 does, leaves it `None`. `response.links` then stays relative, and error text and `HTTPStatusError.request` are empty, unlike production.

### Evidence

```python
m = MockTransport(fallback=lambda r: Response(200, {"Link": "</x?page=2>; rel=next"}))
r = m.send(Request("GET", "https://h.test/x"))
r.request, r.links      # (None, {'next': '/x?page=2'}); real: the request, an absolute URL
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/router.py:155-158`:

```python
        if route is None:
            if self.fallback is not None:
                return self.fallback(request)
            known = "\n  ".join(
```

### Context

- **Callers:** `MockRouter` is used at `endpoint/src/endpoint/testing/async_transport.py:23`, `endpoint/src/endpoint/testing/manifest.py:24`, `endpoint/src/endpoint/testing/transport.py:22`. Found by searching for the name.

### Fix

Fill it in where the fallback left it out (`from dataclasses import replace`).

```python
if self.fallback is not None:
    built = self.fallback(request)
    if built.request is not None:
        return built
    return replace(built, request=request)
```

**Trade-offs and behavior changes:**

A test asserting `response.request is None` or relative links would change. Such a response is a new object, not the one the fallback returned. Full `tests` and `examples`, ruff and mypy pass.

### Test

Fails today, passes with the fix.

```python
def test_a_fallbacks_response_names_its_request():
    transport = MockTransport(fallback=lambda request: Response(200))
    request   = Request("GET", "https://h.test/x")
    assert transport.send(request).request is request
```

The hunt named no test file. `endpoint/tests/test_testing.py` is where tests of this code are now.

### Verified

confirmed -- reproduced, also through a client: response.request is None and links stay relative; the fix fills both

## testing.router-05: Nothing checks blank query values, query order, host case, method case or the hidden password

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/testing/router.py:109-121`, `endpoint/src/endpoint/testing/router.py:144-145`. `record` lines 109-121, `resolve` lines 144-145
- Files: `endpoint/tests/test_testing.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Five documented behaviors can break with the suite green. One of them keeps a password out of an error message.

### Evidence

Mutations 8, 9, 11, 16 and 17 below survive the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 111 | `f"{hide_credentials(request.url)!r} does` to `f"{request.url!r} does` | related, then full `tests` | survived | testing.router-05 |
| 9 | 115 | `parse_qsl(split.query, keep_blank_values=True)` to `parse_qsl(split.query)` | related, then full `tests` | survived | testing.router-05 |
| 11 | 121 | `(*inline, *request.params)` to `(*request.params, *inline)` | related, then full `tests` | survived | testing.router-05 |
| 16 | 144 | `f"{split.scheme}://{host}".lower()` to `f"{split.scheme}://{host}"` | related, then full `tests` | survived | testing.router-05 |
| 17 | 145 | `method = request.method.upper()` to `method = request.method` | related, then full `tests` | survived | testing.router-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/testing/router.py:108-122`:

```python
        """
        if not is_complete(request.url):
            raise ConfigurationError(
                f"{hide_credentials(request.url)!r} does not start with "
                f"http:// or https://, so no transport could send it",
            )
        split  = urlsplit(request.url)
        inline = tuple(parse_qsl(split.query, keep_blank_values=True))

        call = RecordedCall(
            method  = request.method,
            url     = request.url,
            path    = split.path,
            query   = (*inline, *request.params),
            headers = dict(request.headers),
```

`endpoint/src/endpoint/testing/router.py:143-146`:

```python
        host   = split.netloc.rpartition("@")[2]
        origin = f"{split.scheme}://{host}".lower()
        method = request.method.upper()
        route: Any = None
```

### Context

- **Callers:** `MockRouter` is used at `endpoint/src/endpoint/testing/async_transport.py:23`, `endpoint/src/endpoint/testing/manifest.py:24`, `endpoint/src/endpoint/testing/transport.py:22`. Found by searching for the name.

### Fix

Add the two tests. Each mutation was run against them and failed; the unmutated copy passes.

```python
def test_the_mock_records_and_matches_as_documented():
    transport = MockTransport([
        Route.json("GET", "/x", {}, host="https://api.test"),
    ])
    transport.send(Request("get", "https://API.test/x?a=1&b=", (("c", "2"),)))
    assert transport.last.query == (("a", "1"), ("b", ""), ("c", "2"))


def test_a_refused_url_keeps_its_password():
    with pytest.raises(ConfigurationError) as error:
        MockTransport().send(Request("GET", "ftp://u:hunter2@h.test/x"))
    assert "hunter2" not in str(error.value)
```

**Trade-offs and behavior changes:**

None: tests only; ran them on the unchanged source.

### Test

The two above.

The hunt named no test file. `endpoint/tests/test_testing.py` is where tests of this code are now.

### Verified

confirmed -- mutations 8, 9, 11, 16 and 17 pass the full suite and fail the two tests

## Considered

- `reset` clears `calls` only. The docstring says "every recorded call, keeping the routes"; queued answers and `streams` are not calls.
- `close` does nothing and a closed mock still answers, though a closed real transport raises. A closed `Client` refuses calls itself, and tests share one mock between several clients.
- Routes match method, host and path, not the query. A second route for one path replaces the first, as `add` says.
- `record` keeps `files` as given and does not read them. Unsendable parts are refused before the transport by `engine.parts`.
- `resolve` matches the path as written, not as HTTPX would normalize it. Endpoint encodes paths itself.

Every mutation tried is in `../original/modules/testing.router.md`.

## Minor

- none

## Unproven

- none
