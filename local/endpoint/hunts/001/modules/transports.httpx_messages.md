# Module: transports.httpx_messages

- Stage: verified
- File: endpoint/src/endpoint/transports/httpx_messages.py

## transports.httpx_messages-01: A client's own `params` replace the whole query of every request

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:152-167`. `send_kwargs`, lines 152-167, used by `send` and `stream` in `httpx.py` and `async_httpx.py`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/src/endpoint/transports/httpx.py`, `endpoint/src/endpoint/transports/async_httpx.py`, `endpoint/tests/test_settings.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Endpoint writes the query into the URL (`complete_url`). HTTPX replaces the URL's query when the client has `params`. So every parameter of the call, every query API key and the query of every followed link are dropped with no error. It meets anyone who lends a session with default `params` (`docs/guides/clients.md` says to set options on the session), or passes `params=` to `HTTPXTransport`.

### Evidence

Real loopback server. Same output on httpx2 2.0.0 and 2.18.1, blocking, awaited and streamed.
```python
with httpx2.Client(params={"api_version": "2"}) as session:
    with Client(host=url, auth=ApiKeyAuth("k", "key", "query"), transport=HTTPXTransport(session)) as api:
        print(api.request("GET", "/get", dict, params={"page": "3"})["args"])
with Client(host=url, transport=HTTPXTransport(params={"api_version": "2"})) as api:
    print(api.request("GET", "/get", dict, params={"page": "3"})["args"])
```
```
{'api_version': '2'}
{'api_version': '2'}
```
`page` and `key` are gone. The cause is `httpx2/_client.py` `_merge_queryparams` followed by `URL(url, params=...)`, which replaces the query.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/httpx_messages.py:151-167`:

```python
def send_kwargs(request: Request) -> dict[str, Any]:
    """Return the keyword arguments one request becomes for HTTPX."""
    kwargs: dict[str, Any] = {
        "method":  request.method,
        "url":     complete_url(request),
        "headers": dict(request.headers),
    }

    if request.content is not None:
        kwargs["content"] = request.content
    if request.files is not None:
        kwargs["files"] = list(request.files)
    if request.timeout is not None:
        # HTTPX writes no limit as `None`, and a socket refuses infinity.
        kwargs["timeout"] = None if isinf(request.timeout) else request.timeout

    return kwargs
```

### Context

- **Callers:** `send_kwargs` is used at `endpoint/src/endpoint/transports/async_httpx.py:96`, `endpoint/src/endpoint/transports/async_httpx.py:105`, `endpoint/src/endpoint/transports/httpx.py:94`, `endpoint/src/endpoint/transports/httpx.py:103`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_settings.py`.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- Start with transports.httpx_messages-01, the most harmful problem found. Use the corrected fix: the first one breaks `base_url`.

**The verifier's correction. It wins over the first proposal below:**

Severity: the result is wrong data with no error, but it needs client `params`. No example, test or page sets them (Endpoint has its own `params=` and `QUERY_PARAMS`), though `docs/guides/clients.md` says to set "any other option on the session itself". That is a plausible case, not ordinary use. Fix it first among the mediums.
Documentation: HTTPX2's "Merging of configuration" (docs/advanced/clients.md) says query parameters of client and request "are combined together". It says nothing about a query already in the URL. Plain httpx2 drops that one too, so the fault is in how Endpoint hands the query over.
Fix: `built.url = httpx2.URL(complete_url(...))` replaces the whole URL. For a transport used directly with a relative URL and a session with `base_url`, `https://a.test/v1/x` becomes `/x`, which cannot be sent. Replace only the query:
```python
def build_call(
    client:  httpx2.Client | httpx2.AsyncClient,
    request: Request,
) -> httpx2.Request:
    """Return the HTTPX request for `request`, the client's params added.

    HTTPX replaces a URL's own query where the client has params, and the
    call's parameters are in the URL.
    """
    import httpx2

    built = client.build_request(**send_kwargs(request))
    if client.params:
        named = httpx2.URL(complete_url(request)).params
        extra = [
            pair for pair in client.params.multi_items() if pair[0] not in named
        ]
        whole     = httpx2.URL(complete_url(request.with_params(extra)))
        built.url = built.url.copy_with(query=whole.query)
    return built
```
The rest of the fix stands. Checked with it: the call's own query is byte for byte the one sent without client params (30,000 random queries, httpx2 2.0.0 and 2.18.1); `tests` and `examples` pass on 2.0.0 and 2.18.1. Per call: 77 -> 78 us without client params, 119 -> 173 us with them. A subclass of `httpx2.Client` that overrides `request` is no longer called for whole calls; streams already used `send`.
Add to the test, awaited as well: a session with `base_url="https://a.test/v1"` and `params={"v": "2"}` sends `Request("GET", "/x", params=(("b", "1"),))` to `https://a.test/v1/x?b=1&v=2`.

**First proposal:**

Add to `httpx_messages.py` (and to `__all__`):
```python
def build_call(client, request) -> httpx2.Request:
    """Return the HTTPX request for `request`, the client's params added."""
    import httpx2

    built = client.build_request(**send_kwargs(request))
    if client.params:
        named = httpx2.URL(complete_url(request)).params
        extra = [
            pair for pair in client.params.multi_items() if pair[0] not in named
        ]
        built.url = httpx2.URL(complete_url(request.with_params(extra)))
    return built
```
In both transports, `send` calls `self.client.send(build_call(self.client, request), follow_redirects=False)` in place of `self.client.request(...)`, and `stream` uses `built = build_call(self.client, request)`.

**Trade-offs and behavior changes:**

No public signature changes. With no client `params` the request is built as before. With them, the call's own parameters and the URL's query are now kept, and a client parameter of the same name gives way to the call's. Client parameters still go to every origin, as today. `client.request` is `build_request` plus `send`; a lent client's `auth` still applies (checked). `MockTransport` timing per call, 5,000 calls, best of 7: without client params 126 -> 113 us (noise); with them 195 -> 261 us, from parsing the URL a second time. Full `tests` and `examples`, ruff and mypy pass.

### Test

```python
def test_a_client_with_params_keeps_the_query(server):
    with httpx2.Client(params={"v": "2"}) as session:
        with BLOCKING.client(host=server.url, transport=HTTPXTransport(session)) as api:
            assert api.request("GET", "/get?a=1", dict, params={"b": "3"})["args"] == {"a": "1", "b": "3", "v": "2"}
            found = api.request("GET", "/get", BLOCKING.stream, params={"b": "3"}).read()
            assert found.json()["args"] == {"b": "3", "v": "2"}
```

The hunt named no test file. `endpoint/tests/test_settings.py` is where tests of this code are now.

### Verified

revised -- reproduced on httpx2 2.0.0 and 2.18.1, lent and own client, whole, streamed, awaited and followed links; but the fix breaks a lent client's `base_url`, and the severity is one step too high Severity was high when first reported.

## transports.httpx_messages-02: A wrong `Content-Length` header lets a raw `h11` error escape

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:114-134`. `translate_errors`, lines 114-134
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Elsewhere entry errors.transport-E1 (this fault), confirmed. A body that does not match a caller's `Content-Length` header raises `h11._util.LocalProtocolError`. It is not an `httpx2` error, so it is not translated and `except EndpointError` misses it.

### Evidence

Loopback server, httpx2 2.0.0 and 2.18.1, whole and streamed.
```python
for n in ("1", "100"):
    api.request("POST", "/post", bytes, body=b"abcdef",
                options=RequestOptions(headers={"Content-Length": n}))
```
```
h11._util LocalProtocolError, isinstance EndpointError: False, Too much data for declared Content-Length
h11._util LocalProtocolError, isinstance EndpointError: False, Too little data for declared Content-Length
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/httpx_messages.py:113-135`:

```python

    try:
        yield
    except httpx2.TimeoutException as exc:
        raise EndpointTimeoutError(f"{request} timed out") from exc
    except httpx2.LocalProtocolError as exc:
        # HTTP/2 also raises this for a connection that ended, which may pass.
        if "header" in str(exc).lower():
            raise RequestValidationError(
                f"{request} is not sendable: a header is not valid HTTP; "
                f"check for a line break in its value",
            ) from None
        raise TransportError(f"{request} failed: it is not valid HTTP") from None
    except UnicodeEncodeError:
        raise RequestValidationError(
            f"{request} is not sendable: a header may hold ASCII only, and a "
            f"query text that UTF-8 can write",
        ) from None
    except (httpx2.HTTPError, httpx2.StreamError) as exc:
        raise TransportError(f"{request} failed: {exc}") from exc
    except httpx2.InvalidURL as exc:
        raise RequestValidationError(f"{request} is not sendable: {exc}") from exc

```

### Context

- **Callers:** `translate_errors` is used at `endpoint/src/endpoint/transports/async_httpx.py:94`, `endpoint/src/endpoint/transports/async_httpx.py:104`, `endpoint/src/endpoint/transports/async_httpx.py:113`, `endpoint/src/endpoint/transports/httpx.py:92`, `endpoint/src/endpoint/transports/httpx.py:102`, `endpoint/src/endpoint/transports/httpx.py:111`. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.transport-E1, below.

**errors.transport-E1, seen from `errors.transport`: A wrong `Content-Length` header lets a raw `h11` error escape**

`translate_errors` catches `httpx2` errors, but a body that does not match a caller's `Content-Length` header raises `h11._util.LocalProtocolError`, which is not one. It reaches the caller of `Client.request` and is not an `EndpointError`. `except EndpointError` misses it.

Verdict: confirmed -- a raw `h11` error for both lengths, on 3.12 and 3.14; already covered

Python 3.12 and 3.14, httpx2 2.18.1. `serve` is the helper in errors.transport-01.
```python
url = serve(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n", 1)
for n in ("1", "100"):
    with Client(host=url, timeout=0.5) as api:
        try:
            api.request("POST", "/x", bytes, body=b"abcdef",
                        options=RequestOptions(headers={"Content-Length": n}))
        except Exception as e:
            print(n, type(e).__module__, type(e).__name__, isinstance(e, EndpointError), e)
```
```
1 h11._util LocalProtocolError False Too much data for declared Content-Length
100 h11._util LocalProtocolError False Too little data for declared Content-Length
```

### Fix

**The verifier's correction. It wins over the first proposal below:**

On Emscripten httpx2 2.18.1 does not install httpcore2, so h11 is missing too (its `Requires-Dist` markers). `import h11` in `translate_errors` would then fail every request there. This is read from the package metadata, not run. Know the error by its module, as the last clause:
```python
except Exception as exc:
    # HTTPX lets h11's own through while it writes a body. Known by its
    # module, since httpx2 does not install h11 on every platform.
    if type(exc).__module__.partition(".")[0] != "h11":
        raise
    raise RequestValidationError(
        f"{request} is not sendable: its body does not match its "
        f"Content-Length header",
    ) from None
```
The test passes with it in both modes, on 2.0.0 and 2.18.1; the full suite passes on both.

**First proposal:**

In `translate_errors`, `import h11` beside `import httpx2` (h11 comes with `httpx2` through `httpcore2`), then:
```python
except h11.LocalProtocolError:
    # HTTPX passes h11's own through while it writes a body.
    raise RequestValidationError(
        f"{request} is not sendable: its body does not match its "
        f"Content-Length header",
    ) from None
```

**Trade-offs and behavior changes:**

The raw error becomes `RequestValidationError`, which is not retried (the raw one was not either). The code now imports a dependency of a dependency. h11's text is not passed on. Full `tests` and `examples`, ruff and mypy pass.

### Test

```python
@pytest.mark.parametrize("length", ["1", "100"])
def test_a_wrong_content_length_is_refused(mode, server, length):
    options = RequestOptions(headers={"Content-Length": length})
    # make the POST above in both modes
    with pytest.raises(RequestValidationError, match="Content-Length"):
        ...
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

revised -- the raw `h11` error is real on httpx2 2.0.0 and 2.18.1, but the fix imports a package that is not always installed

## transports.httpx_messages-03: The refusal of a bad URL can quote part of its password

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:133-134`. `translate_errors`, lines 133-134
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`
- Depends: messages.origins-01
- Status: open
- Question: none
- Note: none

### Problem

For a URL whose password holds an unencoded `/` or `#`, HTTPX reads the start of the password as the port and quotes it. The message goes into the error text and the `__cause__`. This is apart from messages.origins-01, which is about `str(request)`.

### Evidence

```python
HTTPXTransport().send(Request("GET", "http://user:pa/ss@h.test/x"))
```
```
RequestValidationError GET http://user:pa/ss@h.test/x is not sendable: Invalid port: 'pa'
```
`'pa'` is the first part of the password `pa/ss`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/httpx_messages.py:132-135`:

```python
        raise TransportError(f"{request} failed: {exc}") from exc
    except httpx2.InvalidURL as exc:
        raise RequestValidationError(f"{request} is not sendable: {exc}") from exc

```

### Context

- **Callers:** `translate_errors` is used at `endpoint/src/endpoint/transports/async_httpx.py:94`, `endpoint/src/endpoint/transports/async_httpx.py:104`, `endpoint/src/endpoint/transports/async_httpx.py:113`, `endpoint/src/endpoint/transports/httpx.py:92`, `endpoint/src/endpoint/transports/httpx.py:102`, `endpoint/src/endpoint/transports/httpx.py:111`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- messages.origins-01 before transports.httpx_messages-03. Use its corrected pattern: the first one prints a password that is hidden today.

**The verifier's correction. It wins over the first proposal below:**

Needs both changes: this one, and messages.origins-01 with its corrected first line `r"^([^/?#@:]*:/+|//)?"`, which owns what `str(request)` shows. Together, `http://user:SEC/RET@h.test/x` (also with `#` and `?`) gives `GET http://h.test/x is not sendable`, with no cause. Add the `#` URL and `caught.value.__cause__ is None` to the test.

**First proposal:**

Before the existing raise:
```python
except httpx2.InvalidURL as exc:
    if "@" in request.url:
        # HTTPX quotes the part it refuses, which may be a password.
        raise RequestValidationError(f"{request} is not sendable") from None
    raise RequestValidationError(f"{request} is not sendable: {exc}") from exc
```

**Trade-offs and behavior changes:**

An invalid URL with an `@` anywhere, path or query included, loses the reason and the cause. Without `@` the message is unchanged (checked with `http://h.test:port/`). The full URL in `str(request)` is fixed by messages.origins-01. Full `tests` and `examples`, ruff and mypy pass.

### Test

```python
def test_a_refused_url_does_not_show_its_password():
    with pytest.raises(RequestValidationError) as caught:
        HTTPXTransport().send(Request("GET", "http://user:pa/ss@h.test/x"))
    assert "'pa'" not in str(caught.value)
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- HTTPX's text and the `__cause__` hold `'pa'`; with the fix neither does

## transports.httpx_messages-04: A transport that made and closed its own client says to lend it an open one

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:43-46`. `check_open`, lines 43-46
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`check_open` runs for the transport's own client too. Closing a `Client` closes its transport, so a second `Client` sharing it, or direct use after `close()`, is told to "lend it an open one" though nothing was lent.

### Evidence

```python
t = HTTPXTransport(); t.close(); t.send(Request("GET", url))
```
```
ConfigurationError the transport's HTTPX client is closed; lend it an open one
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/httpx_messages.py:42-47`:

```python
    """
    if client.is_closed:
        raise ConfigurationError(
            "the transport's HTTPX client is closed; lend it an open one",
        )

```

### Context

- **Callers:** `check_open` is used at `endpoint/src/endpoint/transports/async_httpx.py:93`, `endpoint/src/endpoint/transports/async_httpx.py:103`, `endpoint/src/endpoint/transports/httpx.py:91`, `endpoint/src/endpoint/transports/httpx.py:101`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- The first ones, up to adapters.dumping-01, and transports.httpx_messages-04 change code or messages. The rest are wording only, which Haiku can do.

**First proposal:**

Drop the advice: `"the transport's HTTPX client is closed"`.

**Trade-offs and behavior changes:**

Someone who did lend a client loses the hint. No test matches the removed words (full `tests` pass).

### Test

```python
def test_a_closed_transport_says_so():
    transport = HTTPXTransport()
    transport.close()
    with pytest.raises(ConfigurationError, match="closed$"):
        transport.send(Request("GET", "https://a.test/"))
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- a transport that lent nothing says "lend it an open one"; the shorter text is true in both cases

## transports.httpx_messages-05: No test covers a response header that arrives twice

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:53`, `endpoint/src/endpoint/transports/httpx_messages.py:90`. `build_response`, line 53 (and `build_head`, line 90)
- Files: `endpoint/tests/test_sessions.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`raw.headers.items()` joins repeated headers with ", ". Changing to `multi_items()` keeps only the last value, and every test passes. A repeated `Link` header would then lose a page relation.

### Evidence

Mutation 36 survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 36 | 53 | `'{k.lower(): v for k, v in raw.headers.items()},\n        cont' -> 'dict(raw.headers.multi_items()),\n       '` | related, then full `tests` | survived | httpx_messages-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/transports/httpx_messages.py:52-54`:

```python
        status_code = raw.status_code,
        headers     = {k.lower(): v for k, v in raw.headers.items()},
        content     = raw.content,
```

`endpoint/src/endpoint/transports/httpx_messages.py:89-91`:

```python
        request     = request,
        raw         = raw,
    )
```

### Context

- **Callers:** `build_response` is used at `endpoint/src/endpoint/transports/async_httpx.py:99`, `endpoint/src/endpoint/transports/httpx.py:97`; `build_head` is used at `endpoint/src/endpoint/transports/async_httpx.py:117`, `endpoint/src/endpoint/transports/httpx.py:114`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_sessions.py`.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None; it is one test, which passes on the current code and fails on the mutant (run).

### Test

```python
def test_a_repeated_header_keeps_every_value():
    mock = httpx2.MockTransport(lambda request: httpx2.Response(
        200, headers=[("Link", "<a>; rel=prev"), ("Link", "<b>; rel=next")],
    ))
    found = HTTPXTransport(transport=mock).send(Request("GET", "https://a.test/"))
    assert found.headers["link"] == "<a>; rel=prev, <b>; rel=next"
```

The hunt named no test file. `endpoint/tests/test_sessions.py` is where tests of this code are now.

### Verified

confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it

## transports.httpx_messages-06: No test reads the headers of a stream

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:90`. `build_head`, line 90
- Files: `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`build_head` can drop every header and the tests pass. Redirects of a stream read `Location` from these headers (`engine/hops.py`), and callers read them from `Stream.response`.

### Evidence

Mutation 41 survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 41 | 88 | `'headers     = {k.lower(): v for k, v in raw.headers.items()}' -> 'headers     = {},\n        request     = '` | related, then full `tests` | survived | httpx_messages-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/transports/httpx_messages.py:89-91`:

```python
        request     = request,
        raw         = raw,
    )
```

### Context

- **Callers:** `build_head` is used at `endpoint/src/endpoint/transports/async_httpx.py:117`, `endpoint/src/endpoint/transports/httpx.py:114`. Found by searching for the name.

### Fix

Add the test. No source change.

**Trade-offs and behavior changes:**

None; one test, run against the current code (passes) and the mutant (fails).

### Test

```python
def test_a_stream_has_the_headers_that_came(server):
    with HTTPXTransport() as transport:
        with transport.stream(Request("GET", f"{server.url}/get")) as stream:
            assert stream.response.headers["x-served-by"] == "loopback"
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- mutation rerun: the full `tests` folder still passes, and the proposed test fails on it

## Considered

- `LocalProtocolError` is split on the word "header". HTTP/2 also raises it for an ended connection (recorded decision).
- `complete_url` encodes the query itself instead of passing `params=` (recorded decision).
- A negative or NaN `timeout` raises a raw `ValueError` from the socket. messages.options-01 owns it: the client's own settings are already checked.
- `build_head` sets no `elapsed` or `cacheable`. HTTPX has no time for an open response, and a stream is never stored.
- A lent client's own `headers`, `cookies` and `auth` also go to other origins. They are the session's settings, set by the caller, and the credential guarantee is about Endpoint's.
- `adds_cookie` compares the sent `Cookie` header with the request's. `tests/test_sessions.py` covers it, and mutation 39 was caught.

Every mutation tried is in `../original/modules/transports.httpx_messages.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* HTTP/2 was not run (`h2` is not installed), so the "header" split for it was not checked.
