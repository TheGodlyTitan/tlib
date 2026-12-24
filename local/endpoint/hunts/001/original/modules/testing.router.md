# testing.router
Verdict: needs work
Verified: 2026-12-23, 4 confirmed, 1 revised, 0 rejected

## testing.router-01: The mock accepts requests the real transport cannot send
- Verdict:   revised -- real, but the fix as written still takes 49 of 951 swept requests the real transport refuses: control characters in the URL, and a Content-Length that does not match the body
- Final severity: medium
- Correction: Rerun over a loopback server on 3.12 and 3.14, httpx2 2.18.1: `BearerAuth("token\n")` works on the mock and raises on `HTTPXTransport`. The fix also needs the URL's control characters, a surrogate in the URL, and `Content-Length`, which the verified transports.httpx_messages-02 makes the real transport refuse with `RequestValidationError` (no h11 import needed here). Put it in its own module, `testing/sendable.py` (one job per module), with the reviewer's two patterns and:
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
- Where:     `MockRouter.record`, lines 96-128
- Type:      bug
- Severity:  medium
- Problem:   A test passes and every real call fails. A common case is a token read from a file with its newline. `BearerAuth("token\n")` works on the mock and raises `RequestValidationError` on `HTTPXTransport`. The same holds for non-ASCII or padded header values, bad header names, a lone surrogate in a query and a bad port. The fix of I-025 is incomplete: it checked only the scheme and that header values are text.
- Evidence:  Run against a loopback server, 3.12 and 3.14.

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
- Fix:       In `router.py`, call `check_sendable(request)` in `record`, after the `is_complete` check. Add `import re`, `urlencode` and `RequestValidationError` to the imports.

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
- Trade-off: An SDK test that sends such a value now fails, which is the point. With the fix, the sweep differs in 3 cases, all network failures (refused port, unresolvable host); in none does the mock refuse what the real one sends. `http://` with no host raises `RequestValidationError`, where the real transport raises `TransportError`. The rules are HTTP/1.1's; HTTP/2 was not compared. `record` goes from 4.2 to 11.6 µs, in tests only. Full `tests` and `examples`, ruff and mypy pass.
- Test:      Fails today, passes with the fix.

```python
def test_the_mock_refuses_a_header_no_transport_could_send():
    transport = MockTransport(fallback=lambda request: Response(200))
    with pytest.raises(RequestValidationError, match="header 'X-A'"):
        transport.send(Request("GET", "https://h.test", headers={"X-A": "t\n"}))
```

## testing.router-02: Recorded headers are case-sensitive, so a "not sent" assertion passes wrongly
- Verdict:   confirmed -- reproduced; with SentHeaders the `not in` assertion is False. This settles messages.headers-E1
- Final severity: low
- Correction: A smaller form was tried: `httpx2.Headers(request.headers)` fails 2 tests in test_settings.py, because it iterates lowercase names. SentHeaders fails none, so keep it. Two names differing only in case (possible only in a hand-built Request) collapse to one.
- Where:     `MockRouter.record`, line 122
- Type:      bug
- Severity:  low
- Problem:   From messages.headers-E1, confirmed. `record` stores `dict(request.headers)` with the sender's spelling. `"Authorization" not in transport.last.headers` is True when `authorization` was sent. `examples/minecraft/tests/test_minecraft.py` lines 356, 366 and 380 and `examples/scrydex/tests/test_scrydex.py` lines 343-344 use that form. `examples/github/tests/test_github.py` lowercases the names itself to avoid it (lines 186, 315).
- Evidence:
```
client headers={"authorization": "Bearer SECRET"}
"Authorization" not in transport.last.headers -> True
```
- Fix:       New module `testing/sent_headers.py` (one class per module). In `router.py` line 122 write `headers = SentHeaders(request.headers),`.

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
- Trade-off: `headers` is no longer a `dict`: `json.dumps(headers)`, `.copy()`, `|` and mutation stop working (`json.dumps` shown to raise `TypeError`). The annotation was already `Mapping`, so the public interface file is unchanged. `==` with a plain dict still compares spelling, as today. Full `tests` and `examples`, ruff and mypy pass.
- Test:      Fails today, passes with the fix.

```python
def test_a_recorded_header_is_found_in_any_case():
    transport = MockTransport([Route("GET", "/x")])
    transport.send(Request("GET", "https://h.test/x", headers={"x-key": "k"}))
    assert "X-Key" in transport.last.headers
```

## testing.router-03: A route that names a host hides the scripted answer
- Verdict:   confirmed -- reproduced on 3.12 and 3.14; with the fix the scripted ConnectionError is raised
- Final severity: low
- Where:     `MockRouter.resolve`, lines 146-151
- Type:      bug
- Severity:  low
- Problem:   `script` promises its answers come "before the plain route". `resolve` tries the host's queue and plain route first, then the hostless queue. With a plain route naming the host, a scripted `Route` without `host=` is never given, and a scripted failure is never raised. A retry test then passes without retrying.
- Evidence:
```python
m = MockTransport([Route.json("GET", "/x", {"ok": 1}, host="https://a.test")])
m.script(ConnectionError("dropped"), Route("GET", "/x", 503))
Client(host="https://a.test", transport=m).request("GET", "/x", dict)
# -> {'ok': 1}; expected: ConnectionError
```
- Fix:       Try both queues before either plain route.

```python
keys   = ((method, f"{origin}{call.path}"), (method, call.path))
queue  = next(filter(None, map(self.queues.get, keys)), None)
route: Any = (
    queue.pop(0) if queue
    else next(filter(None, map(self.routes.get, keys)), None)
)
```
- Trade-off: A queued hostless answer now also goes to a host that has its own plain route. That is what "before the plain route" says. No other difference: without queues the lookup order is the same. Full `tests` and `examples`, ruff and mypy pass.
- Test:      Fails today, passes with the fix.

```python
def test_a_scripted_answer_comes_before_a_hosts_plain_route():
    transport = MockTransport([Route("GET", "/x", host="https://h.test")])
    transport.script(Route("GET", "/x", 503))
    assert transport.send(Request("GET", "https://h.test/x")).status_code == 503
```

## testing.router-04: A fallback's response carries no request
- Verdict:   confirmed -- reproduced, also through a client: response.request is None and links stay relative; the fix fills both
- Final severity: low
- Where:     `MockRouter.resolve`, lines 156-157
- Type:      contract
- Severity:  low
- Problem:   Every real transport and every route sets `Response.request`. A fallback written as `lambda request: Response(200, ...)`, as `tests/library.py` line 115 does, leaves it `None`. `response.links` then stays relative, and error text and `HTTPStatusError.request` are empty, unlike production.
- Evidence:
```python
m = MockTransport(fallback=lambda r: Response(200, {"Link": "</x?page=2>; rel=next"}))
r = m.send(Request("GET", "https://h.test/x"))
r.request, r.links      # (None, {'next': '/x?page=2'}); real: the request, an absolute URL
```
- Fix:       Fill it in where the fallback left it out (`from dataclasses import replace`).

```python
if self.fallback is not None:
    built = self.fallback(request)
    if built.request is not None:
        return built
    return replace(built, request=request)
```
- Trade-off: A test asserting `response.request is None` or relative links would change. Such a response is a new object, not the one the fallback returned. Full `tests` and `examples`, ruff and mypy pass.
- Test:      Fails today, passes with the fix.

```python
def test_a_fallbacks_response_names_its_request():
    transport = MockTransport(fallback=lambda request: Response(200))
    request   = Request("GET", "https://h.test/x")
    assert transport.send(request).request is request
```

## testing.router-05: Nothing checks blank query values, query order, host case, method case or the hidden password
- Verdict:   confirmed -- mutations 8, 9, 11, 16 and 17 pass the full suite and fail the two tests
- Final severity: low
- Where:     `record` lines 109-121, `resolve` lines 144-145
- Type:      test
- Severity:  low
- Problem:   Five documented behaviors can break with the suite green. One of them keeps a password out of an error message.
- Evidence:  Mutations 8, 9, 11, 16 and 17 below survive the full `tests` folder.
- Fix:       Add the two tests. Each mutation was run against them and failed; the unmutated copy passes.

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
- Trade-off: None: tests only; ran them on the unchanged source.
- Test:      The two above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 56 | `route.key: route for route in routes` to `route.key: route for route in routes[:1]` | related | caught |  |
| 2 | 67 | `self.routes[route.key] = route` to `self.routes.setdefault(route.key, route)` | related | caught |  |
| 3 | 85 | `pending.append(answer) continue` to `continue` | related | caught |  |
| 4 | 88 | `queue.extend((*pending, answer))` to `queue.extend((answer, *pending))` | related | caught |  |
| 5 | 89 | `pending = [] if pending` to `if pending` | related | caught |  |
| 6 | 90 | `if pending:` to `if False:` | related | caught |  |
| 7 | 109 | `if not is_complete(request.url):` to `if False:` | related | caught |  |
| 8 | 111 | `f"{hide_credentials(request.url)!r} does` to `f"{request.url!r} does` | related, then full `tests` | survived | testing.router-05 |
| 9 | 115 | `parse_qsl(split.query, keep_blank_values=True)` to `parse_qsl(split.query)` | related, then full `tests` | survived | testing.router-05 |
| 10 | 121 | `(*inline, *request.params)` to `(*request.params,)` | related | caught |  |
| 11 | 121 | `(*inline, *request.params)` to `(*request.params, *inline)` | related, then full `tests` | survived | testing.router-05 |
| 12 | 123 | `content = request.content,` to `content = None,` | related | caught |  |
| 13 | 124 | `files = request.files,` to `files = None,` | related | caught |  |
| 14 | 125 | `timeout = request.timeout,` to `timeout = None,` | related | caught |  |
| 15 | 143 | `rpartition("@")[2]` to `rpartition("@")[0]` | related | caught |  |
| 16 | 144 | `f"{split.scheme}://{host}".lower()` to `f"{split.scheme}://{host}"` | related, then full `tests` | survived | testing.router-05 |
| 17 | 145 | `method = request.method.upper()` to `method = request.method` | related, then full `tests` | survived | testing.router-05 |
| 18 | 147 | `(f"{origin}{call.path}", call.path)` to `(call.path, f"{origin}{call.path}")` | related | caught |  |
| 19 | 149 | `queue.pop(0) if queue` to `queue[0] if queue` | related | caught |  |
| 20 | 149 | `queue.pop(0) if queue` to `queue.pop() if queue` | related | caught |  |
| 21 | 157 | `return self.fallback(request)` to `return self.fallback(None)` | related | caught |  |
| 22 | 159 | `for method, path in sorted(self.routes)` to `for method, path in self.routes` | related, then full `tests` | survived | Only the order of the route list in an error message. |
| 23 | 167 | `{k.lower(): v for k, v in route.headers.items()}` to `dict(route.headers)` | related, then full `tests` | survived | Equivalent: `Response` wraps headers in `Headers`, which lowercases them. |
| 24 | 169 | `request = request, )` to `request = None, )` | related | caught |  |
| 25 | 186 | `return self.calls[-1]` to `return self.calls[0]` | related | caught |  |
| 26 | 190 | `return [call.path for call in self.calls]` to `return [call.path for call in self.calls[-1:]]` | related | caught |  |
| 27 | 194 | `self.calls.clear()` to `pass` | related | caught |  |

The unmutated copy passed. `related` is test_testing, test_inventory, test_execution, test_client, test_declarations and examples/minecraft/tests.

## Considered and kept
- `reset` clears `calls` only. The docstring says "every recorded call, keeping the routes"; queued answers and `streams` are not calls.
- `close` does nothing and a closed mock still answers, though a closed real transport raises. A closed `Client` refuses calls itself, and tests share one mock between several clients.
- Routes match method, host and path, not the query. A second route for one path replaces the first, as `add` says.
- `record` keeps `files` as given and does not read them. Unsendable parts are refused before the transport by `engine.parts`.
- `resolve` matches the path as written, not as HTTPX would normalize it. Endpoint encodes paths itself.

## Unproven
None.
