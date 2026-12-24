# Module: messages.request

- Stage: verified
- File: endpoint/src/endpoint/messages/request.py

## messages.request-01: `Request.url` can hold a query, and its docstring says it never does

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/request.py:29-129`, `endpoint/src/endpoint/messages/request.py:34-39`. `Request`, `url` and `params` in the docstring, lines 34-39
- Files: `endpoint/src/endpoint/messages/request.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says "Query parameters are not in it; they are in `params`". That is false for every followed link, next page and redirect, and for a complete URL given to `request`. All of these keep their query in `url`. `Request` is a public name, and it is what someone writing a transport or a signing auth reads. A transport that trusts the text builds a broken URL. A signature made from `params` alone leaves out the query. Endpoint's own code knows this: `complete_url`, `ApiKeyAuth.apply`, `MockRouter.record` and `page_token` all look for a query inside `url`.

### Evidence

A `SyncTransport` written from the docstring, run on 3.12 and 3.14:
```python
from urllib.parse import urlencode
from endpoint import Client, ApiKeyAuth, Response

sent = []
class Mine:
    def send(self, request):
        sent.append(request.url + ("?" + urlencode(request.params) if request.params else ""))
        return Response(200, {}, b"{}", request=request)
    def close(self): pass

api = Client(host="https://a.test", transport=Mine(), auth=ApiKeyAuth("k", "api_key", "query"))
api.follow("https://a.test/x?page=2", dict)
print(sent[-1])
```
Output:
```
https://a.test/x?page=2?api_key=k
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:28-77`:

```python
@dataclass(frozen=True, slots=True)
class Request:
    """One fully resolved HTTP request, ready for a transport.

    Attributes
    ----------
    url : `str`
        The absolute URL, path parameters already substituted and
        encoded. Query parameters are not in it; they are in `params`.
    params : `tuple[tuple[str, str], ...]`
        Query parameters as ordered pairs rather than a mapping, so a
        repeated key survives.
    headers : `Mapping[str, str]`
        Read-only. `with_headers` returns a copy that carries more.
    content : `bytes` | `None`
        The serialised body. `None` sends no body at all, which is not
        the same as an empty one.
    files : `tuple[tuple[str, Any], ...]` | `None`
        Multipart parts as ordered pairs, so a repeated name survives.
        `None` for every other body form.
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration.
    idempotency_key : `str` | `None`
        The key the request carries, already among its headers. Its
        presence makes any method safe to repeat.

    Raises
    ------
    `RequestValidationError`
        If a header's value is not text.

    Notes
    -----
    Headers, parameters, body and the URL's own query and password are
    left out of the `repr`, since each may hold a credential.
    """

    method:  str
    url:     str
    params:  tuple[tuple[str, str], ...] = ()
    headers: Mapping[str, str]           = field(default_factory=dict)
    content: bytes | None                = None
    files:   tuple[tuple[str, Any], ...] | None = None
    timeout: float | None                = None
    idempotency_key: str | None          = None

    def __post_init__(self) -> None:
        for name, value in self.headers.items():
            if not isinstance(value, str):
```

### Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

### Fix

**The verifier's correction. It wins over the first proposal below:**

The docstring fix is right as written.

**First proposal:**

Correct both entries:
```
    url : `str`
        The absolute URL, path parameters already substituted and
        encoded. One an API or a caller supplied keeps the query it came
        with.
    params : `tuple[tuple[str, str], ...]`
        Query parameters to send after any already in `url`. Ordered
        pairs rather than a mapping, so a repeated key survives.
```

**Trade-offs and behavior changes:**

None. Only the docstring changes. The full `tests` folder (1603 passed), ruff and mypy pass with it.

### Test

None can check prose. The behaviour is already tested by the tests of `follow`.

### Verified

revised -- the docstring is false, but no transport or auth outside Endpoint's own, which handle it, meets it Severity was medium when first reported.

## messages.request-02: `with_headers` drops a header whose value is `None` instead of refusing it

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/messages/request.py:109`. `Request.with_headers`, line 109
- Files: `endpoint/src/endpoint/messages/request.py`, `endpoint/tests/test_cache.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Request(headers={"X-Key": None})` raises `RequestValidationError`, as the class docstring promises. `with_headers({"X-Key": None})` does not. `merge_headers` reads `None` as "leave this header out", so the value is gone before `__post_init__` checks it. A custom auth whose key is missing, for example from `os.environ.get`, then sends the request unsigned with no error. It also removes a client default of that name. The type is `Mapping[str, str]`, so a type checker reports it. A caller without one is not told.

### Evidence

Run on 3.12 and 3.14:
```python
from endpoint import Client, Request
from endpoint.testing import MockTransport, Route

H = "https://a.test"
class Missing:
    def apply(self, request): return request.with_headers({"X-Api-Key": None})

r = Request("GET", H, headers={"Authorization": "x", "A": "1"})
print(dict(r.with_headers({"authorization": None, "X-Key": None}).headers))
try: Request("GET", H, headers={"X-Key": None})
except Exception as e: print(type(e).__name__, e)
t = MockTransport([Route.json("GET", "/x", {})])
Client(host=H, auth=Missing(), transport=t).request("GET", "/x", dict)
print("sent", dict(t.last.headers))
```
Output:
```
{'A': '1'}
RequestValidationError header 'X-Key' must be text, got NoneType
sent {}
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:108-110`:

```python
        """
        return replace(self, headers=merge_headers(self.headers, extra))

```

### Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

### Fix

Move the check out of `__post_init__` into a function in this module, and call it in both places. `merge_headers` stays as it is, since `RequestOptions.headers` needs `None` to remove a header.
```python
    def __post_init__(self) -> None:
        check_headers(self.headers)
        headers = MappingProxyType(dict(self.headers))
        object.__setattr__(self, "headers", headers)

    def with_headers(self, extra: Mapping[str, str]) -> Request:
        """...

        Raises
        ------
        `RequestValidationError`
            If a value in `extra` is not text.
        """
        check_headers(extra)
        return replace(self, headers=merge_headers(self.headers, extra))


def check_headers(headers: Mapping[str, str]) -> None:
    """Raise if a header's value is not text."""
    for name, value in headers.items():
        if not isinstance(value, str):
            raise RequestValidationError(
                f"header {name!r} must be text, got {type(value).__name__}",
            )
```

**Trade-offs and behavior changes:**

An auth that passes `None` to remove a header, against the declared type, now raises. Nothing in `src`, `docs` or `examples` does so. The other odd inputs tried give the same result: an `int` value still raises the same error, and an `int` name still raises `AttributeError` from `merge_headers`. Cost, measured twice on 3.14: 6.4 and 6.6 microseconds a call before, 6.6 and 6.5 after. The full `tests` folder (1603 passed), ruff and mypy pass.

### Test

Fails for `None` today and passes with the fix:
```python
@pytest.mark.parametrize("value", [None, 5])
def test_an_added_header_that_is_not_text_is_refused(value):
    with pytest.raises(RequestValidationError, match="'X-Key' must be text"):
        Request("GET", HOST).with_headers({"X-Key": value})
```

The hunt named no test file. `endpoint/tests/test_cache.py` is where tests of this code are now.

### Verified

confirmed -- output rerun; no caller in `src`, `docs` or `examples` passes `None`; the fix alone passes the suite and the test catches it

## messages.request-03: `is_idempotent` says it covers the whole request, but reads only the method

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/request.py:87`. `Request.is_idempotent`, line 87
- Files: `endpoint/src/endpoint/messages/request.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Its docstring is "Return whether repeating this request is safe". The class docstring says that an idempotency key's "presence makes any method safe to repeat". For a `POST` with a key the two disagree: the property returns `False`. Someone who reads this public property to decide whether to send again gets the wrong answer. The value itself is right. `may_repeat` (`engine/attempts.py:140`) adds `or request.idempotency_key is not None` itself, and `renew_key` (`operations/pages.py:140`) needs the answer for the method alone.

### Evidence

Script and output (3.12 and 3.14):
```python
from endpoint import Request
print(Request("POST", "https://a.test", idempotency_key="k").is_idempotent)
```
```
False
```
Making the property count the key breaks `test_a_key_the_caller_wrote_as_a_header_stays_with_the_first_page` (mutation M5), so the docstring is what must change.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:86-88`:

```python
    def is_idempotent(self) -> bool:
        """Return whether repeating this request is safe."""
        return self.method.upper() in IDEMPOTENT_METHODS
```

### Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

### Fix

`"""Return whether the method alone makes a repeat safe."""`

**Trade-offs and behavior changes:**

None. Only the docstring changes. The full `tests` folder (1603 passed), ruff and mypy pass with it.

### Test

Already covered: M5 is caught.

### Verified

confirmed -- `False` for a `POST` with a key, against the class docstring

## messages.request-04: `Request.timeout` does not say it may be infinite

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/request.py:48-50`. `Request`, `timeout` in the docstring, lines 48-50
- Files: `endpoint/src/endpoint/messages/request.py`, `endpoint/tests/test_settings.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`RequestOptions` and `docs/guides/reliability.md` say `math.inf` sets no limit, and that value reaches the transport unchanged. `Request`, which the writer of a transport reads, says only "Seconds to wait" and what `None` means. A transport that passes the number to a socket raises a raw `OverflowError`. Endpoint's own transport handles it in `send_kwargs` (`transports/httpx_messages.py:163-165`).

### Evidence

Run on 3.12 and 3.14:
```python
import socket
from math import inf
from endpoint import Client, RequestOptions, Response

class Mine:
    def send(self, request):
        with socket.socket() as s: s.settimeout(request.timeout)
        return Response(200, {}, b"{}", request=request)
    def close(self): pass

try: Client(host="https://a.test", transport=Mine()).request(
        "GET", "/x", dict, options=RequestOptions(timeout=inf))
except Exception as e: print(type(e).__name__, e)
```
Output:
```
OverflowError timestamp out of range for platform time_t
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:47-51`:

```python
        `None` for every other body form.
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration.
    idempotency_key : `str` | `None`
```

### Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

### Fix

```
    timeout : `float` | `None`
        Seconds to wait for this request. `None` defers to the
        transport's own configuration, and ``math.inf`` sets no limit.
```

**Trade-offs and behavior changes:**

None. Only the docstring changes. The full `tests` folder (1603 passed), ruff and mypy pass with it.

### Test

None can check prose. `tests/test_settings.py:194` covers the HTTPX side.

### Verified

confirmed -- `OverflowError` rerun with a socket-based transport on 3.12 and 3.14

## messages.request-05: Two docstrings name things that are not there

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/messages/request.py:1`, `endpoint/src/endpoint/messages/request.py:106-107`. module docstring, line 1; `Request.with_headers`, lines 106-107
- Files: `endpoint/src/endpoint/messages/request.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The module says it holds "the method it carries". `OpMethod` has its own module, `messages/method.py`. `with_headers` says it is "Used by authentication and middleware". Endpoint has no middleware, and `docs/observers.md:76` says so. The docstring standard also asks a docstring not to name the code that calls it. What a caller does need, that names are compared without case and `extra` wins, is not said.

### Evidence

`grep -rni middleware src docs examples README.md` finds two lines: this docstring, and `docs/observers.md:76`: "defined place in the call, so there is no middleware order to get wrong." This module's `__all__` holds only `Request`.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:1-2`:

```python
"""Holds the request a transport is handed, and the method it carries.

```

`endpoint/src/endpoint/messages/request.py:105-108`:

```python

        Used by authentication and middleware, which add headers without
        owning the rest of the request.
        """
```

### Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Related findings:** messages.request-02, messages.request-06.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

### Fix

```python
"""Holds the request a transport is handed.
```
```python
        """Return a copy carrying `extra` merged over its headers.

        Names are compared without case, and one in `extra` wins.
        """
```

**Trade-offs and behavior changes:**

None. Only docstrings change. The full `tests` folder (1603 passed), ruff and mypy pass with it. It edits the same docstring as messages.request-02, which adds a `Raises` section below this text.

### Test

The merge rule is covered by the tests in messages.request-06.

### Verified

confirmed -- grep finds no middleware and the module exports only `Request`

## messages.request-06: Tests miss who wins in `with_headers`, and which uploads may be repeated

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/messages/request.py:109`, `endpoint/src/endpoint/messages/request.py:97-101`, `endpoint/src/endpoint/messages/request.py:82`, `endpoint/src/endpoint/messages/request.py:126-129`, `endpoint/src/endpoint/messages/request.py:28`. `with_headers` line 109; `is_replayable` lines 97-101; `__post_init__` line 82; `__reduce__` lines 126-129; the decorator, line 28
- Files: `endpoint/tests/test_security.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Eight changes to behaviour that callers depend on pass the whole suite:
- `with_headers` can let the old header win (M15) or compare names with case (M16). With M15 an auth no longer replaces a client's default `Authorization`, so the wrong credential is sent.
- An open file inside a `(name, file)` tuple can count as replayable (M13). `docs/guides/reliability.md` says an upload of an open file is never repeated. The one test uses a bare file.
- A plain multipart field, sent as `(None, "2")`, can count as not replayable (M12), and so can a part with its own headers (M11). Retries then stop without a word.
- The caller's own dictionary can stay live inside the request (M3).
- `__reduce__` can lose the last field, `idempotency_key` (M24).
- `Request` can stop being frozen (M26), so an observer could change its URL.

### Evidence

Each mutation passed all of `tests`: 1603 passed, 1 skipped. The effect of three of them on a client:
```python
from io import BytesIO
from endpoint import Client, BearerAuth, RetryPolicy
from endpoint.testing import MockTransport, Route

t = MockTransport([Route.json("GET", "/x", {}), Route.json("PUT", "/x", {}, 503)])
api = Client(host="https://a.test", transport=t, headers={"Authorization": "default"},
             auth=BearerAuth("tok"), retry=RetryPolicy(max_attempts=3, base_delay=0))
api.request("GET", "/x", dict); print("sent", t.last.headers["Authorization"])
for f in (("a.txt", BytesIO(b"x")), "text"):
    n = len(t.calls)
    try: api.request("PUT", "/x", dict, body={"f": f}, media_type="multipart/form-data")
    except Exception as e: print(type(e).__name__, "attempts", len(t.calls) - n)
```
| Copy | `sent` | attempts, open file in a tuple | attempts, plain field |
|---|---|---|---|
| unmutated | `Bearer tok` | 1 | 3 |
| M12 | `Bearer tok` | 1 | 1 |
| M13 | `Bearer tok` | 3 | 3 |
| M15 | `default` | 1 | 3 |

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| M3 | 82 | `headers` is a view of the caller's dict, not a copy | `tests` | survived | messages.request-06 |
| M11 | 98 | `dict` is not replayable | `tests` | survived | messages.request-06 |
| M12 | 98 | `None` is not replayable | `tests` | survived | messages.request-06 |
| M13 | 100 | A tuple is not looked into, and counts as replayable | `tests` | survived | messages.request-06 |
| M15 | 109 | The request's own header wins over `extra` | `tests` | survived | messages.request-06 |
| M16 | 109 | Names merge with case, by a plain dict merge | `tests` | survived | messages.request-06 |
| M24 | 129 | `__reduce__` drops the last field | `tests` | survived | messages.request-06 |
| M26 | 28 | Not frozen | `tests` | survived | messages.request-06 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/messages/request.py:27-29`:

```python

@dataclass(frozen=True, slots=True)
class Request:
```

`endpoint/src/endpoint/messages/request.py:81-83`:

```python
                )
        headers = MappingProxyType(dict(self.headers))
        object.__setattr__(self, "headers", headers)
```

`endpoint/src/endpoint/messages/request.py:96-102`:

```python
        """
        return all(
            isinstance(item, (str, bytes, dict, type(None)))
            for _, part in self.files or ()
            for item in (part if isinstance(part, tuple) else (part,))
        )

```

`endpoint/src/endpoint/messages/request.py:108-110`:

```python
        """
        return replace(self, headers=merge_headers(self.headers, extra))

```

`endpoint/src/endpoint/messages/request.py:125-129`:

```python
    # A mappingproxy can be neither copied deeply nor pickled.
    def __reduce__(self) -> tuple[Any, ...]:
        values = {spec.name: getattr(self, spec.name) for spec in fields(self)}
        values["headers"] = dict(self.headers)
        return type(self), tuple(values.values())
```

### Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

### Fix

Add the tests under Test. No source change.

**Trade-offs and behavior changes:**

None. The tests pass on the unmutated snapshot, and the full `tests` folder passes with them added.

### Test

Each of the eight mutations fails at least one of these:
```python
def test_a_request_keeps_its_own_copy_of_the_headers():
    given   = {"a": "1"}
    request = Request("GET", HOST, headers=given)
    given["b"] = "2"
    assert dict(request.headers) == {"a": "1"}


@pytest.mark.parametrize("part, again", [
    ((None, "2"), True),
    (("a.txt", b"x", "text/plain", {"X-A": "1"}), True),
    (("a.txt", BytesIO(b"x")), False),
])
def test_a_named_part_is_replayable_unless_it_is_an_open_file(part, again):
    assert Request("PUT", HOST, files=(("f", part),)).is_replayable is again


def test_a_pickled_request_keeps_every_field():
    request = Request(
        "POST", HOST, (("q", "1"),), {"a": "1"}, b"x", (("f", b"y"),), 2.0, "k",
    )
    assert pickle.loads(pickle.dumps(request)) == request


def test_with_headers_replaces_a_name_in_any_case():
    request = Request("GET", HOST, headers={"x-key": "old"})
    assert dict(request.with_headers({"X-Key": "new"}).headers) == {"X-Key": "new"}
```
For M26, add one row to `test_what_clients_share_cannot_be_changed` in `tests/test_security.py`: `(Request("GET", HOST), "url"),`

### Verified

revised -- all eight mutations survive and the tests catch them, but the code is correct today, so this is low like the other test gaps Severity was medium when first reported.

## Considered

- An open file is never replayable, although HTTPX2 rewinds one that can seek (`httpx2/_multipart.py`, `render_data`). A transport need not rewind, and a file that cannot seek would be sent empty. `docs/guides/reliability.md` and `docs/guides/authentication.md` both state the rule.
- `is_replayable` lists the types it accepts instead of looking for `read`. An unknown type then counts as not replayable, which is the safe side. Its one wrong answer from a client is a `bytearray` in a tuple, which cannot be sent today (messages.request-E1 (now engine.parts-01)).
- `hash(request)` raises `TypeError`, although the class is frozen. It holds a mapping, and nothing in `src`, `docs` or `examples` hashes one. `request_key` and `page_token` build their own keys.
- `dataclasses.asdict(request)` raises `TypeError: cannot pickle 'mappingproxy' object`. This is the cost of read-only headers (I-044). Nothing in `src`, `docs` or `examples` calls it, and its output would hold the credentials that `repr` hides.
- `Request(headers={"a": "1", "A": "2"})` keeps both. Every request a client builds goes through `merge_headers`, which keeps one.
- A header name that is not text is not checked. `Request` keeps it, and `with_headers` raises `AttributeError`. The type is `str`, and no caller passes anything else.
- `with_params` does not check its pairs. The types say text, and Endpoint's one caller, `ApiKeyAuth`, passes text. Values from `RequestOptions` do not go through it (messages.options-E1 (now engine.requests-01)).
- `is_idempotent` upper-cases the method, while a declared operation keeps it as written. That mismatch is messages.method-E1 (now operations.base-01), and this side of it is right.
- `__post_init__` runs again on every `replace`, so headers are checked and copied several times a call. Building a request with six or seven headers took 2.6 microseconds on 3.14, which is nothing beside a network call.
- `__reduce__` passes the fields by position. The dataclass makes `__init__` from the same field order, so the two cannot drift apart.
- `__repr__` leaves out `files` and `timeout` too. The `Notes` list what may hold a credential, not every field.
- No entry in `elsewhere.md` is about this module.

Every mutation tried is in `../original/modules/messages.request.md`.

## Minor

- none

## Unproven

- none
