# Module: engine.exchange

- Stage: verified
- File: endpoint/src/endpoint/engine/exchange.py

## engine.exchange-01: After a redirect, a 304 can return the body of another URL

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/exchange.py:74-92`. `exchange`, lines 74-92
- Files: `endpoint/src/endpoint/engine/exchange.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The key and the stored validator belong to the URL asked for, but a redirected GET keeps `If-None-Match`. An ETag is only unique within one resource (RFC 9110, 8.8.3). If `/latest` moves to a new target whose ETag happens to match, such as a version number, the old target's body is returned as current. It needs `MAX_REDIRECTS > 0` (the github, nws and httpbin examples set it), a cache, and ETags that repeat.

### Evidence

Script, 3.14:

      latest = ["/v/1"]
      def handler(q):
          if q.url.path == "/latest": return httpx2.Response(302, headers={"Location": latest[0]})
          if q.headers.get("If-None-Match") == '"1"': return httpx2.Response(304, headers={"ETag": '"1"'})
          return httpx2.Response(200, json={"at": q.url.path}, headers={"ETag": '"1"'})
      class A(Client): MAX_REDIRECTS = 3
      a = A(host="https://a.test", cache=MemoryCache(),
            transport=HTTPXTransport(httpx2.Client(transport=httpx2.MockTransport(handler))))
      print(a.request("GET", "/latest", dict)); latest[0] = "/v/2"; print(a.request("GET", "/latest", dict))

      {'at': '/v/1'}
      {'at': '/v/1'}

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/exchange.py:73-93`:

```python
        call      = replace(call, request=validated)

    reply = yield from open_attempts(runtime, call, sleep, started)
    head  = head_of(reply)

    if saved is not None and head.status_code == 304:
        if not head.cacheable:
            fresh = replace(call, request=request)
            return (yield from open_attempts(runtime, fresh, sleep, started))
        return replace(
            saved,
            headers = {**saved.headers, **head.headers},
            request = head.request,
            elapsed = head.elapsed,
        )
    if head.status_code == 200 and head.etag and head.cacheable:
        try:
            yield partial(cache.set, key, write_entry(head))
        except Exception as exc:
            LOG.warning("the cache could not be written: %s", type(exc).__name__)
    return reply
```

### Context

- **Callers:** `exchange` is used at `endpoint/src/endpoint/engine/drivers.py:29`, `endpoint/src/endpoint/engine/drivers.py:57`. Found by searching for the name.
- **Related findings:** engine.hops-01.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- engine.exchange-01 also fixes engine.hops-01, and messages.text-01 fixes messages.response-04. Keep the tests of all four.
- engine.exchange-01 and engine.hops-01. Chosen: One check in `exchange` that compares the cache key with the request that was answered. Why: Fixes both.

**The verifier's correction. It wins over the first proposal below:**

Severity: wrong data with no error, but it needs redirects on, a cache, a target that changes, and two resources with the same ETag. No example or named API was found that has all four. Of the examples that follow redirects (github, httpbin, nws), none turns a cache on itself. If an API numbers its ETags, it is a wrong body every time.
Support for the claim: RFC 9110, 15.4 says a client that follows a redirect should remove validators its own cache added, such as `If-None-Match`.
Fix: ask whether the request that was answered is the one the key was made from. That covers a redirect, a renewal, and a renewal by another thread, which engine.hops-01 as written does not. In `exchange.py` (import `merge_headers`, and `Request` under `TYPE_CHECKING`):
```python
    if saved is not None and head.status_code == 304:
        if not (head.cacheable and is_keyed(head.request, key)):
            ...
    if (head.status_code == 200 and head.etag and head.cacheable
            and is_keyed(head.request, key)):

def is_keyed(sent: Request | None, key: str) -> bool:
    """Return whether the request sent last is the one `key` was made from.

    A redirect leads to another resource and a renewal signs with other
    credentials. The answer to either belongs to another key.
    """
    if sent is None:
        return True
    headers = merge_headers(sent.headers, {"If-None-Match": None})
    return request_key(replace(sent, headers=headers)) == key
```
Tested alone: `tests` and `examples` pass, and both scripts give the right body. Extra test: store `/x`, then let `/x` redirect to `/y` with the same ETag; the second call must return `/y`'s body. Trade-off, besides the reviewer's: the check takes about 18 us on each answer that is stored or revalidated, in a call of about 110 us over the mock. An `Auth` that writes a changing value stores nothing, where today it stores entries that are never read.

**First proposal:**

Do not store or reuse a redirected answer. In `exchange`:

      head  = head_of(reply)
      # A redirect leads to another resource, whose ETags are its own.
      moved = head.request is not None and head.request.url != signed.url
      ...
          if moved or not head.cacheable:
      ...
      if head.status_code == 200 and head.etag and head.cacheable and not moved:

  Tried alone: 1603 passed, ruff and mypy clean. The script then prints `/v/1` and `/v/2`.

**Trade-offs and behavior changes:**

A redirected GET is no longer cached, even when the redirect never changes, so it is downloaded each time. An entry stored before a URL began redirecting costs one extra request per call after a redirected 304. An `Auth` that writes a changing value into the URL now stores nothing; its key changed each call, so it was never reused. A custom transport that leaves `Response.request` unset behaves as before. Cached 200 and 304 timings did not change beyond noise (about 53-60 us).

### Test

The script above, asserting the second result is `{"at": "/v/2"}`.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14, and low is right; one check fixes this and engine.hops-01 together

## engine.exchange-02: A 304's `Content-Type` and `Content-Length` replace those of the stored body

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/exchange.py:82-87`. `exchange`, lines 82-87
- Files: `endpoint/src/endpoint/engine/exchange.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Every header of the 304 is laid over the stored response. A server or proxy that puts its own `Content-Type` or `Content-Length: 0` on a 304 then changes how the stored body is read. A call that worked raises `ResponseDecodingError`, or reports a length of 0.

### Evidence

RFC 9111, section 3.2 (https://www.rfc-editor.org/rfc/rfc9111.html#section-3.2): when updating a stored response, a cache must not take `Content-Length` from the newer one, nor fields the stored response needs for processing. Script, 3.14:

      t = MockTransport()
      t.script(Route("GET", "/x", 200, b'{"a":1}', {"ETag": '"1"', "Content-Type": "application/json"}),
               Route("GET", "/x", 304, b"", {"ETag": '"1"', "Content-Type": "text/xml"}))
      a = Client(host="https://a.test", transport=t, cache=MemoryCache())
      print(a.request("GET", "/x", dict)); print(a.request("GET", "/x", dict))

      {'a': 1}
      ResponseDecodingError: response body is not valid XML: not well-formed (invalid token): line 1, column 0

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/exchange.py:81-88`:

```python
            return (yield from open_attempts(runtime, fresh, sleep, started))
        return replace(
            saved,
            headers = {**saved.headers, **head.headers},
            request = head.request,
            elapsed = head.elapsed,
        )
    if head.status_code == 200 and head.etag and head.cacheable:
```

### Context

- **Callers:** `exchange` is used at `endpoint/src/endpoint/engine/drivers.py:29`, `endpoint/src/endpoint/engine/drivers.py:57`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

RFC 9111, 3.2 forbids only `Content-Length`. By default a cache does take the newer `Content-Type`; it may leave out fields whose change would make the stored body unreadable. Leaving out `Content-Type` and `Content-Encoding` is therefore a choice the RFC allows, not a rule. `Content-Encoding` is right for a second reason: the stored body is already decoded. Only `Content-Type` changes a result in the evidence; the other two change `Response.headers`. The code stands as written.

**First proposal:**

In `exchange.py`:

      BODY_HEADERS = frozenset({"content-encoding", "content-length", "content-type"})
      """Headers describing the stored body, which a 304 does not replace."""

          updated = {
              name: value for name, value in head.headers.items()
              if name not in BODY_HEADERS
          }
          return replace(saved, headers={**saved.headers, **updated}, ...)

  Tried alone: 1603 passed, ruff and mypy clean. Both calls then give `{'a': 1}`.

**Trade-offs and behavior changes:**

A server that really relabels an unchanged body on a 304 is ignored. All other 304 headers still replace the stored ones. Timing did not change beyond noise.

### Test

The script above, asserting the second result is `{"a": 1}`.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14, over the mock and `HTTPXTransport`; the fix is right, but the RFC says less than claimed

## engine.exchange-03: No test covers three rules of revalidation

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/exchange.py:54`, `endpoint/src/endpoint/engine/exchange.py:63`, `endpoint/src/endpoint/engine/exchange.py:84`. `exchange`, lines 54, 63 and 84
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Three changes pass the whole suite. A caller's `If-None-Match` spelled with capitals could be overwritten by the stored one. An unsigned call could be keyed with credentials, sharing an entry with signed calls. Stale stored headers could win over a 304's, for example a rate limit count.

### Evidence

Mutations 5, 6 and 13 below survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 5 | 54 | `names   = {name.lower() for name in request.headers}` to `names   = set(request.headers)` | full `tests` | survived | engine.exchange-03 |
| 6 | 63 | `if call.signed and runtime.auth is not None:` to `if runtime.auth is not None:` | full `tests` | survived | engine.exchange-03 |
| 13 | 84 | `headers = {**saved.headers, **head.headers},` to `headers = {**head.headers, **saved.headers},` | full `tests` | survived | engine.exchange-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/exchange.py:53-55`:

```python
    cache   = runtime.cache
    names   = {name.lower() for name in request.headers}
    started = time.monotonic()
```

`endpoint/src/endpoint/engine/exchange.py:62-64`:

```python
    signed = request
    if call.signed and runtime.auth is not None:
        signed = runtime.auth.apply(request)
```

`endpoint/src/endpoint/engine/exchange.py:83-85`:

```python
            saved,
            headers = {**saved.headers, **head.headers},
            request = head.request,
```

### Context

- **Callers:** `exchange` is used at `endpoint/src/endpoint/engine/drivers.py:29`, `endpoint/src/endpoint/engine/drivers.py:57`. Found by searching for the name.
- **Related findings:** engine.bodies-03.

### Fix

Add the tests. No source change.

**Trade-offs and behavior changes:**

None: tests only. All pass on the unchanged source on 3.12 and 3.14.

### Test

With `client` as in engine.bodies-03:

      TAGGED = Route.json("GET", "/api/x", {"id": 1}, headers={"ETag": '"a"', "X-Left": "9"})
      SAME = Route("GET", "/api/x", 304, b"", {"X-Left": "8"})
      ELSEWHERE = Route.json("GET", "/y", {}, headers={"ETag": '"a"'})

      def test_a_callers_validator_bypasses_the_store_in_any_case():
          api, t = client(cache=MemoryCache())
          t.script(TAGGED, TAGGED)
          for _ in range(2):
              api.request("GET", "/x", dict, headers={"If-None-Match": '"z"'})
          assert t.last.headers["If-None-Match"] == '"z"'

      def test_a_304s_headers_replace_the_stored_ones():
          api, t = client(cache=MemoryCache())
          t.script(TAGGED, SAME)
          api.request("GET", "/x", dict)
          assert api.request("GET", "/x", Response).headers["x-left"] == "8"

      def test_an_unsigned_call_is_keyed_unsigned():
          cache = MemoryCache()
          api, _ = client(ELSEWHERE, cache=cache, auth=BearerAuth("ada"))
          api.follow("https://b.test/y", dict)
          other, t = client(ELSEWHERE, cache=cache)
          other.follow("https://b.test/y", dict)
          assert t.last.headers["If-None-Match"] == '"a"'

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- all three mutants pass the full suite on 3.14, and each proposed test fails on its own mutant

## Considered

- The request is signed twice, once for the key and once in `follow_hops`. The comment gives the reason: two users may hold the same ETag for different bodies.
- A `Cache-Control: no-store` response is stored. Caching here is revalidation only, and known.md sends RFC 9111 users to `hishel`.
- `except Exception` around both store calls. A failing store must not lose a response (I-008).
- A response fetched after a renewal is stored under the refused key. Its fix belongs to `hops`: see engine.hops-01. That fix and engine.exchange-01 work together.

Every mutation tried is in `../original/modules/engine.exchange.md`.

## Minor

- none

## Unproven

- none
