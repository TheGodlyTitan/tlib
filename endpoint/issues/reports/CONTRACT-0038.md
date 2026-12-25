---
id: CONTRACT-0038
title: "`Request.url` can hold a query, and its docstring says it never does"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/request.py:29-129"
symbol: "Request"
files:
  - "src/endpoint/messages/request.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.request-01"
question: ""
answer: ""
note: ""
commits:
  - "1b5d427565ccd2a148a9b454f9bcbbcd7ff332d4"
duplicate_of: ""
---

## Problem

The docstring says "Query parameters are not in it; they are in `params`". That is false for every followed link, next page and redirect, and for a complete URL given to `request`. All of these keep their query in `url`. `Request` is a public name, and it is what someone writing a transport or a signing auth reads. A transport that trusts the text builds a broken URL. A signature made from `params` alone leaves out the query. Endpoint's own code knows this: `complete_url`, `ApiKeyAuth.apply`, `MockRouter.record` and `page_token` all look for a query inside `url`.

## Evidence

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

## Cause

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

## Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

Legacy HUNT-001/messages.request-01 · local/endpoint/hunts/001/findings.md:279 · local/endpoint/hunts/001/modules/messages.request.md:6

`endpoint/src/endpoint/messages/request.py:29-129`, `endpoint/src/endpoint/messages/request.py:34-39`. `Request`, `url` and `params` in the docstring, lines 34-39

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.request.md:5, trace.md:193. Raised medium, verdict revised, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 1b5d427.

## Fix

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

## Test

None can check prose. The behaviour is already tested by the tests of `follow`.

## Verified

revised -- the docstring is false, but no transport or auth outside Endpoint's own, which handle it, meets it Severity was medium when first reported.
