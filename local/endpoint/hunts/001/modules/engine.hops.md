# Module: engine.hops

- Stage: verified
- File: endpoint/src/endpoint/engine/hops.py

## engine.hops-01: A response fetched after a renewal is cached under the refused credential's key

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/hops.py:105-116`. `follow_hops`, lines 105-116
- Files: `endpoint/src/endpoint/engine/hops.py`, `endpoint/tests/test_execution.py`
- Depends: engine.exchange-01
- Status: open
- Question: none
- Note: none

### Problem

`exchange` builds the cache key with the credentials as they are before the call. After a 401 and a renewal, the request goes out with other credentials, but the reply is still stored, or a stored body returned on 304, under the old key. For an OAuth token the old key is dead, so it is a wasted entry. Where `refresh` switches between accounts (a key pool), the first account later reads the second account's body through a 304, if the API numbers ETags per user.

### Evidence

```python
import httpx2
from endpoint import Client, MemoryCache
from endpoint.transports import HTTPXTransport

class Pool:
    token = "A"
    def apply(self, r): return r.with_headers({"Authorization": self.token})
    def refresh(self, response): self.token = "B"; return True

auth, revoked = Pool(), {"A"}
def handler(r):
    t = r.headers["authorization"]
    if t in revoked: return httpx2.Response(401)
    if r.headers.get("if-none-match") == '"1"': return httpx2.Response(304, headers={"etag": '"1"'})
    return httpx2.Response(200, headers={"etag": '"1"'}, json={"owner": t})

class Api(Client): HOST = "https://api.test"
api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(handler))),
          auth=auth, cache=MemoryCache())
print(api.request("GET", "/me", dict))
auth.token = "A"; revoked.clear()
print(api.request("GET", "/me", dict))
```
Output (second call is signed as A):
```
{'owner': 'B'}
{'owner': 'B'}
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/hops.py:104-117`:

```python
        if runtime.on_response is not None:
            runtime.on_response(head)

        if (head.status_code == 401 and signed and not renewed
                and not call.accepts(401) and request.is_replayable
                and isinstance(runtime.auth, RenewableAuth)):
            if not isinstance(reply, Response):
                reply = yield reply.read
            renewed = yield from runtime.renewal.renew(
                runtime.auth, reply, seen,
            )
            if renewed:
                continue

```

### Context

- **Callers:** `follow_hops` is used at `endpoint/src/endpoint/engine/attempts.py:78`. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- engine.exchange-01 also fixes engine.hops-01, and messages.text-01 fixes messages.response-04. Keep the tests of all four.
- engine.exchange-01 and engine.hops-01. Chosen: One check in `exchange` that compares the cache key with the request that was answered. Why: Fixes both.

**The verifier's correction. It wins over the first proposal below:**

Fixed by the corrected engine.exchange-01, which compares the key with the request that was answered. It also covers a renewal by another thread, and `Response.cacheable` keeps its one meaning (a cookie). Keep this test. The cost stays: a renewed call is not stored. For an ordinary token nothing is lost, since the old key was never used again.

**First proposal:**

A reply that followed a renewal is not cacheable. `exchange` then does not store it, and asks again without the validator after a 304.
```python
            if renewed:
                # The cache key was made with the refused credentials.
                cacheable = False
                continue
```
Tested: full suite, ruff, mypy pass. The script prints `{'owner': 'A'}` for the second call.

**Trade-offs and behavior changes:**

The reply to a renewed call is not stored, so the next call fetches it again in full. A renewed call that had a saved entry and got 304 costs one more request: `[('0','"1"'), ('1','"1"')]` becomes `[('0','"1"'), ('1','"1"'), ('1',None)]`. `Response.cacheable` reads False on such a reply. It does not cover another thread renewing between the key being made and the request being signed.

### Test

The script above: assert the second call returns A's body.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14, but it needs no change of its own

## engine.hops-02: A redirect to a bad port raises `RequestValidationError` after the request was sent

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/engine/hops.py:147-150`. `redirect_request`, lines 147-150
- Files: `endpoint/src/endpoint/engine/hops.py`, `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

From errors.request-E1 (this fault). A `Location` with a port that is not a number is followed, and the transport refuses it with `RequestValidationError`, which is documented as never leaving the process. On a 303 the `POST` has already been made. The docstring says "A malformed address is not followed."

### Evidence

`MAX_REDIRECTS = 3`, handler answers `303` with `Location: https://other.test:notaport/`, over `HTTPXTransport(httpx2.MockTransport)`:
```
RequestValidationError GET https://other.test:notaport/ is not sendable: Invalid port: 'notaport' ['POST']   # ['POST'] = already sent
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/hops.py:146-151`:

```python

    try:
        url = urljoin(request.url, location)
    except ValueError:
        return None
    if not url.lower().startswith(("http://", "https://")):
```

### Context

- **Callers:** `redirect_request` is used at `endpoint/src/endpoint/engine/hops.py:121`. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.request-E1, below.

**errors.request-E1, seen from `errors.request`: A redirect to a bad port raises `RequestValidationError` after the request was sent**

With `MAX_REDIRECTS` above 0, a server can answer with a `Location` whose port is not a number. `redirect_request` follows it, and the transport refuses it. The caller gets `RequestValidationError`, which `errors.request` documents as "never leaves the process and never costs quota". The first request did leave. On a 303 the `POST` has already been made, so a caller who trusts the message may repeat it. The docstring of `redirect_request` also says "A malformed address is not followed."

Verdict: confirmed -- reproduced on 3.12 and 3.14; already covered

Script, same output on 3.12 and 3.14:

    import httpx2
    from endpoint import Client, RequestValidationError
    from endpoint.transports import HTTPXTransport

    sent = []
    def handler(request):
        sent.append(f"{request.method} {request.url}")
        return httpx2.Response(int(status), headers={"location": location})

    class Api(Client):
        HOST = "https://api.test"
        MAX_REDIRECTS = 3

    api = Api(transport=HTTPXTransport(client=httpx2.Client(transport=httpx2.MockTransport(handler))))
    for method, status, location in [
        ("GET", 302, "https://other.test:notaport/"),
        ("POST", 303, "https://other.test:notaport/"),
    ]:
        sent.clear()
        try:
            api.request(method, "/x", dict)
        except RequestValidationError as exc:
            print("RequestValidationError:", exc, "| already sent:", sent)

Output:

    RequestValidationError: GET https://other.test:notaport/ is not sendable: Invalid port: 'notaport' | already sent: ['GET https://api.test/x']
    RequestValidationError: GET https://other.test:notaport/ is not sendable: Invalid port: 'notaport' | already sent: ['POST https://api.test/x']

### Fix

**The verifier's correction. It wins over the first proposal below:**

After the fix, other addresses HTTPX2 refuses still raise `RequestValidationError` after the first request: `https://256.256.256.256/`, `https://[v1.x]/`, a URL holding a control character, and one that is too long. They are rarer, and only the transport knows them, so the port check is enough. Do not claim more in the docstring. More trade-offs: `:-1` and `: 80` (a space) are no longer followed either; HTTPX2 accepts both today.

**First proposal:**

Read the port inside the existing `try`.
```python
from urllib.parse import urljoin, urlsplit

    try:
        url = urljoin(request.url, location)
        urlsplit(url).port  # noqa: B018  # Raises for a port that is not one.
    except ValueError:
        return None
```
Tested: full suite, ruff, mypy pass. The call now raises `HTTPStatusError ... returned 303`.

**Trade-offs and behavior changes:**

A port outside 0-65535 (`:99999`) is now not followed either; before, it went to the transport. Other odd addresses (`https://`, `https://a..b/`, `https://%zz/`) behave as before.

### Test

A 303 to `https://other.test:notaport/` raises `HTTPStatusError` with status 303.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- reproduced on 3.12 and 3.14; the fix is right for a port, but the title of the problem is wider than the fix

## engine.hops-03: Nothing checks that a second expiry renews again

- Severity: medium
- Type: test
- Where: `endpoint/src/endpoint/engine/hops.py:88`. `follow_hops`, line 88 (`seen = runtime.renewal.count`)
- Files: `endpoint/tests/test_renewal.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If `seen` is wrong, `renew` believes another call already renewed and never calls `refresh` again after the first time. Every OAuth client would fail at the second expiry. Every test renews once only.

### Evidence

Mutation `seen = 0` passes all 1603 tests.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 88 | `seen = 0` | tests (all) | survived | hops-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/hops.py:87-89`:

```python
            runtime.on_request(outgoing)
        seen = runtime.renewal.count
        if signed and runtime.auth is not None:
```

### Context

- **Callers:** `follow_hops` is used at `endpoint/src/endpoint/engine/attempts.py:78`. Found by searching for the name.

### Fix

(`Token` and `OK` come from `tests/test_renewal.py`.)
```python
EXPIRED = Route("GET", "/books/1", 401)

def test_each_expiry_renews(mode):
    auth    = Token()
    library = mode.library(mode.mock(EXPIRED, OK, EXPIRED, OK), {"auth": auth})
    for _ in range(2):
        mode.run(lambda: library.books.get(1))
    assert auth.number == 2
```
Passes on the snapshot; fails on the mutant (`assert 1 == 2`).

**Trade-offs and behavior changes:**

None: a new test only; full suite and ruff pass with it.

### Test

The one above.

### Verified

confirmed -- the mutant passes the full suite on 3.14, and the test fails on it. Any client with expiring OAuth tokens needs a second renewal, for example a GitHub App's user token, which lasts eight hours

## engine.hops-04: Nothing checks that a 303 drops the query and the upload

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/hops.py:162-170`. `redirect_request`, lines 162-170
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

If `params = ()` is lost, the query of a `POST`, including a client-wide `QUERY` key, goes to the address in `Location`, which may be another host. If `files = None` is lost, the upload is sent there too.

### Evidence

Removing either line passes all 1603 tests. The GET branch is tested (line 154), the 303 branch is not.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 21 | 166 | 303 keeps `params` | tests (all) | survived | hops-04 |
| 22 | 169 | 303 keeps `files` | tests (all) | survived | hops-04 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/hops.py:161-171`:

```python
    }
    return replace(
        request,
        method  = OpMethod.GET,
        url     = url,
        params  = (),
        headers = headers,
        content = None,
        files   = None,
    )

```

### Context

- **Callers:** `redirect_request` is used at `endpoint/src/endpoint/engine/hops.py:121`. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

Severity low. It takes a `POST` answered by a 303 to another host, redirects on, and a secret in a client's query defaults. The examples that follow redirects keep no secret there, and a key added by `ApiKeyAuth(..., "query")` is never part of `request.params`. The test is right as written.

**First proposal:**

```python
def test_a_303_drops_the_query_and_the_upload(mode):
    transport = mode.mock(
        Route("POST", "/books", 303, b"", {"Location": "https://cdn.test/x"}),
        routes=[Route.json("GET", "/x", {})],
    )
    library = mode.library(transport, {}, MAX_REDIRECTS=1)
    mode.run(lambda: library.request(
        "POST", "/books", dict, params={"q": "1"}, body={"a": b"x"},
        media_type="multipart/form-data",
    ))
    assert (transport.calls[1].query, transport.calls[1].files) == ((), None)
```
Passes on the snapshot; fails on both mutants.

**Trade-offs and behavior changes:**

None: a new test only; full suite and ruff pass with it.

### Test

The one above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

revised -- both mutants pass the full suite and the test catches both, but no real caller meets it Severity was medium when first reported.

## engine.hops-05: Nothing checks a redirected HEAD, or a 401 the call accepts

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/engine/hops.py:153`, `endpoint/src/endpoint/engine/hops.py:108`. `redirect_request` line 153; `follow_hops` line 108
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

HEAD could stop following 301, 302, 307 and 308, and a call that accepts 401 as success could renew and resend, with no test failing.

### Evidence

Mutations `(OpMethod.GET,)` and dropping `not call.accepts(401) and` pass all 1603 tests.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 4 | 108 | drop `not call.accepts(401)` | tests (all) | survived | hops-05 |
| 17 | 153 | HEAD treated as a mutation | tests (all) | survived | hops-05 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/engine/hops.py:107-109`:

```python
        if (head.status_code == 401 and signed and not renewed
                and not call.accepts(401) and request.is_replayable
                and isinstance(runtime.auth, RenewableAuth)):
```

`endpoint/src/endpoint/engine/hops.py:152-154`:

```python
        return None
    if request.method in (OpMethod.GET, OpMethod.HEAD):
        return replace(request, url=url, params=())
```

### Context

- **Callers:** `redirect_request` is used at `endpoint/src/endpoint/engine/hops.py:121`; `follow_hops` is used at `endpoint/src/endpoint/engine/attempts.py:78`. Found by searching for the name.

### Fix

```python
def test_a_head_follows_a_307(mode):
    transport = mode.mock(
        Route("HEAD", "/books/1", 307, b"", {"Location": "/x"}),
        routes=[Route("HEAD", "/x", 200)],
    )
    library = mode.library(transport, {}, MAX_REDIRECTS=1)
    mode.run(lambda: library.request("HEAD", "/books/1", Response))
    assert len(transport.calls) == 2

def test_an_accepted_401_renews_nothing(mode):
    auth      = Token()
    transport = mode.mock(routes=[Route("GET", "/x", 401)])
    library   = mode.library(transport, {"auth": auth})
    request   = Request("GET", "https://library.test/x")
    run       = run_sync if mode is BLOCKING else run_async
    mode.run(lambda: run(library.runtime, Call(request, lambda s: s == 401)))
    assert auth.refused == []
```
Both pass on the snapshot and fail on their mutant.

**Trade-offs and behavior changes:**

None: new tests only; full suite and ruff pass with them.

### Test

The two above.

The hunt named no test file. `endpoint/tests/test_execution.py` is where tests of this code are now.

### Verified

confirmed -- both mutants pass the full suite on 3.14, and each test fails on its own mutant

## Considered

- errors.request-E1 (now engine.hops-02): confirmed, it is engine.hops-02.
- Credentials off origin: `signed` only ever goes from True to False, `auth.apply` acts on a copy (`outgoing`), and `request` never carries what it added. So a custom header or query key from `Auth` cannot follow a redirect.
- A secret in a client `HEADERS` entry with another name does cross origins. `docs/guides/authentication.md` and `CREDENTIAL_HEADERS` define what is stripped (see messages.origins).
- `same_origin` (urlsplit) against the address `httpx2` really connects to: 684 odd `Location` strings (backslashes, `@`, `%`, tabs, full-width and ideographic characters) gave no case where the first says "same" and the second goes elsewhere.
- The `Idempotency-Key` header stays on the GET after a 303. A GET ignores it.
- The 401 resend calls `on_request` again. That is right for a spending cap; the wording is engine.observers-01.
- A 401 resend does not spend a redirect or a retry. `renewed` limits it to one per attempt.

Every mutation tried is in `../original/modules/engine.hops.md`.

## Minor

- none

## Unproven

Checked later. `../original/unproven.md` has the results, and `findings.md` what is left.

* A 303 drops only `Content-Type`. A caller's `Content-Encoding` or `Content-Language` goes out on the bodiless GET (seen with `httpx2.MockTransport`). No server or caller was found that this breaks.
