# Module: engine.exchange

- Stage: verified
- File: endpoint/src/endpoint/engine/exchange.py

## engine.exchange-01: Two users whose credentials are set on the HTTPX client can be given each other's cached pages

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:61`, `adds_cookie`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/src/endpoint/messages/response.py`, `endpoint/src/endpoint/engine/exchange.py`, `endpoint/tests/test_sessions.py`, `endpoint/docs/guides/reliability.md`, `endpoint/docs/guides/extending.md`
- Depends: none
- After: none
- Question: A login set on the HTTPX client is not seen by the cache, which the guide already warns about for a client you pass in. Should Endpoint (a) stop caching when HTTPX added an `Authorization`, `Proxy-Authorization`, `Cookie` or `X-Api-Key` header, (b) stop caching when it added any header or parameter, or (c) change nothing in the code and complete the warning? Recommended: (a), because it closes the usual cases and ordinary clients keep their cache; (b) closes all, but also ends caching, silently, for a client with an app header, a version parameter or tracing; (c) costs nobody their cache but leaves the leak to whoever misses the warning.
- Note: The change is in `transports.httpx_messages`; the documented limit is in `engine.exchange`
- Verdict: confirmed

### Problem

Two clients share one cache. Each has its user's credential set on the HTTPX client or transport, not on Endpoint. When the API gives both users' pages the same `ETag`, the second user is given the first user's page, with no error.

- **Actual:** bob reads ada's page.
- **Expected:** bob reads his own. The reliability guide says "clients for different users may share a store", then lists this as an exception.
- **Who meets it:** An application using `HTTPXTransport(client)`, `HTTPXTransport(headers=...)` or `HTTPXTransport(auth=...)` with one `SQLiteCache` or `MemoryCache` for several users, and an API whose ETags repeat between users, such as version numbers. Unusual, and the guide warns about part of it, but it is reachable and gives away private data silently, which the scale calls serious.

### Evidence

```python
import asyncio, httpx2
from endpoint import AsyncClient, Client
from endpoint.auth import BearerAuth
from endpoint.cache import MemoryCache
from endpoint.transports import AsyncHTTPXTransport, HTTPXTransport

HOST = "https://api.test"

def server(request):
    """Numbers its ETags, so every user's first page is "1"."""
    if request.headers.get("If-None-Match") == '"1"':
        return httpx2.Response(304, headers={"ETag": '"1"'})
    user = (request.headers.get("Authorization") or request.headers.get("X-Token")
            or request.url.params.get("key"))
    return httpx2.Response(200, headers={"ETag": '"1"'}, text=user)

wire = httpx2.MockTransport(server)

def lent(**options): return HTTPXTransport(httpx2.Client(transport=wire, **options))
def made(**options): return HTTPXTransport(transport=wire, **options)
def awaited(**options): return AsyncHTTPXTransport(httpx2.AsyncClient(transport=wire, **options))

ways = {
    "headers=":       lambda user: {"headers": {"Authorization": user}},
    "own header":     lambda user: {"headers": {"X-Token": user}},
    "auth=":          lambda user: {"auth": (user, "")},
    "params=":        lambda user: {"params": {"key": user}},
}
for way, options in ways.items():
    for build in (lent, made, awaited):
        cache, seen = MemoryCache(), []
        for user in ("ada", "bob"):
            kind = AsyncClient if build is awaited else Client
            page = kind(HOST, transport=build(**options(user)), cache=cache).request("GET", "/me", str)
            seen.append(asyncio.run(page) if build is awaited else page)
        print(f"{way:11} {build.__name__:8} ada and bob read: {seen}")

cache = MemoryCache()
print("Endpoint's auth=      ada and bob read:", [
    Client(HOST, transport=lent(), auth=BearerAuth(user), cache=cache).request("GET", "/me", str)
    for user in ("ada", "bob")
])
```

```text
headers=    lent     ada and bob read: ['ada', 'ada']
headers=    made     ada and bob read: ['ada', 'ada']
headers=    awaited  ada and bob read: ['ada', 'ada']
own header  lent     ada and bob read: ['ada', 'ada']
own header  made     ada and bob read: ['ada', 'ada']
own header  awaited  ada and bob read: ['ada', 'ada']
auth=       lent     ada and bob read: ['Basic YWRhOg==', 'Basic YWRhOg==']
auth=       made     ada and bob read: ['Basic YWRhOg==', 'Basic YWRhOg==']
auth=       awaited  ada and bob read: ['Basic YWRhOg==', 'Basic YWRhOg==']
params=     lent     ada and bob read: ['ada', 'ada']
params=     made     ada and bob read: ['ada', 'ada']
params=     awaited  ada and bob read: ['ada', 'ada']
Endpoint's auth=      ada and bob read: ['Bearer ada', 'Bearer bob']
```

`lent` is a client passed in, `made` is one Endpoint makes from the transport's options, `awaited` is async. Python 3.14 and 3.12 with httpx2 2.18.1 print the same.

### Cause

- `exchange` makes the key from Endpoint's own request, signed by Endpoint's `auth` (`endpoint/src/endpoint/engine/exchange.py`, `request_key(signed)`).
- HTTPX adds its client's headers, auth and params later, in `build_call` and `client.send`. Both users therefore have one key.
- bob's request carries ada's `ETag`. The API answers 304 for bob's page, and Endpoint returns ada's stored body.
- `build_response` (`httpx_messages.py:57`) marks a response not `cacheable` only when `adds_cookie` sees an added cookie. Nothing looks at other headers or the query.

### Context

- **Known as U-67**, a documented limit. The lead asked whether to refuse or detect it. Detecting works, since `raw.request` shows what HTTPX sent.
- **Wider than the guide says:** options given to `HTTPXTransport(...)` itself have the same fault, not only a client passed in. Client `params=` do too.
- **Callers:** `build_response` alone uses `adds_cookie`, for blocking and async. `follow_hops` and `exchange` already handle `cacheable=False`: nothing is stored, and a 304 is asked again without the validator.
- **Same fault elsewhere:** Streams are never cached. Endpoint's `auth=`, `headers=` and `params=` are in the key and are right (last line of the output).
- **Must keep working:** The cookie tests in `endpoint/tests/test_sessions.py`, above all `test_a_response_says_whether_a_cookie_of_the_clients_own_was_sent`. Plain clients must still get 304s: HTTPX adds `accept`, `accept-encoding`, `connection`, `host`, `user-agent` and the body headers by itself, and these must not count.
- **Useful:** Learning l-eae97d78 records the owner's decision that the cache must keep entries apart by credential.

### Fix

This is answer (a). Widen `adds_cookie` from the cookie to every header in `CREDENTIAL_HEADERS`, the list Endpoint already strips on a redirect, and rename it. `build_response` calls the new name.

```python
from base64 import b64encode
from endpoint.messages import CREDENTIAL_HEADERS, Headers, Response


def adds_credential(raw: httpx2.Response, request: Request) -> bool:
    """Return whether HTTPX sent a credential `request` does not name.

    Read from what was sent, so it covers a cookie the client kept, its
    ``auth``, a header set on it, and one an event hook added. HTTPX makes
    an ``Authorization`` of a password in the URL, which `request` names.
    """
    own  = Headers(request.headers)
    url  = raw.request.url
    pair = f"{url.username}:{url.password}".encode()
    for name in CREDENTIAL_HEADERS:
        value = raw.request.headers.get(name)
        if value is None or value == own.get(name):
            continue
        if url.userinfo and value == f"Basic {b64encode(pair).decode('ascii')}":
            continue
        return True
    return False
```

Update the `cacheable` entry in `Response`, the last note of `exchange`, "An `httpx2` client you pass in may add" in the reliability guide, and the transport paragraph in the extending guide. The guide must still warn about a key in a header of another name or in `params=`, and say that options given to `HTTPXTransport(...)` count too.

For answer (b), return True for any sent header that differs from the request's, except the ones HTTPX adds by itself (`accept`, `accept-encoding`, `connection`, `content-length`, `content-type`, `host`, `transfer-encoding`, `user-agent`), and for a query that differs from that of `complete_url(request)`. Keep the exception for a password in the URL. For answer (c), change only the two guides.

- **Tried:** Yes, (a) and (b), each with the other trial fixes. With (a), the `headers=` and `auth=` lines of the script are right and `own header` and `params=` still print ada twice; with (b) all twelve are right. The URL exception was run in (a) only. For (a), the full suite on 3.14 and 3.12 fails only the test engine.exchange-02 replaces, and ruff, mypy and pyright are clean. Three calls over a real connection gave:

| Client | Today | (a) | (b) |
|---|---|---|---|
| Plain, or lent with nothing set | 200, 304, 304 | the same | the same |
| Lent with `X-App`, `Accept-Language`, `params={"v": "2"}` or a tracing hook | 200, 304, 304 | the same | 200, 200, 200 |
| Password in `HOST` | 200, 304, 304 | the same | 200, 200, 200 without the exception |
| Lent with `auth=` or `Authorization` | 200, 304, 304 | 200, 200, 200 | 200, 200, 200 |

- **Behavior changes:** With (a), a client whose HTTPX client or transport carries its own `auth` or one of the four headers is no longer cached, even with one user. Results stay right. Moving the credential to Endpoint restores the cache.
- **Trade-offs:** With (a), a key in a header such as `X-Token`, or in the client's `params=`, still leaks, and stays a documented limit.
- **Rejected:** Adding the client's settings to the key: they are applied during sending, after the key is needed, and an HTTPX auth can depend on the response. Refusing such a client with an error: it breaks uses that share nothing.

### Test

In `endpoint/tests/test_sessions.py`, blocking and async: two sessions sharing one `MemoryCache`, against a server that answers every `If-None-Match` with 304. Run it with `headers={"Authorization": ...}`, `headers={"X-Api-Key": ...}` and `auth=` (for (b) also `X-Token` and `params=`). Assert that each user reads their own page and that the cache stays empty. Assert also that the second call still carries `If-None-Match` for a plain session and for a `HOST` with a username and password, and for (a) for a session with an `X-App` header. A `HOST` with a password on a session with another `auth=` must not be stored.

### Verified

- Ran the script on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0, the oldest supported: the output is as shown. The severity stands by the letter of the scale; that the limit is documented is now part of the question.
- **Changed the fix.** The first one is now answer (b). It ended caching for ordinary lent clients: an app header, a language, a version parameter, or a tracing hook that adds `traceparent`. It also did so for a `HOST` with a password, and its docstring failed ruff (W505).
- **Changed the question** from yes or no to the three choices.
- `transports.httpx_messages-01`, `-02` and `-03` change the same file, in `translate_errors`, not in this function.

## engine.exchange-02: With an auth that picks between several keys, one user's page can be cached as another's

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/engine/exchange.py:142`, `answers_key`
- Files: `endpoint/src/endpoint/engine/exchange.py`, `endpoint/tests/test_execution.py`, `endpoint/docs/guides/reliability.md`
- Depends: none
- After: none
- Question: Revalidation signs a request again to save traffic for an auth whose signature covers `If-None-Match`, and that lets an auth that varies its key store one user's page as another's. Should Endpoint (a) drop that, so the cache no longer helps such signatures, (b) keep it but compare the known credential headers and the query first, which leaves the leak for a key in another header, or (c) keep it and document that `apply` must give one credential per call? Recommended: (a), because results stay right, it removes code, and a signature with a time or random number in it was never reused anyway.
- Note: Answer (a) goes against learning l-048d512e, which kept this branch to save a request; replace the learning with the fix
- Verdict: confirmed

### Problem

An auth picks one of several API keys for each request, to spread the load. Its client shares a cache with a client that uses only one of those keys. A page fetched with one key can be stored under the other, and the second client is then given it.

- **Actual:** ada, who uses only her own key, reads bob's page.
- **Expected:** "A response is stored, or a stored body used, only where the request it answers is the one the key was made from" (docstring of `exchange`).
- **Who meets it:** A custom `Auth`, which the authentication guide invites, whose `apply` can return different credentials for one call, such as `random.choice(keys)`. It also needs a shared store, users with different pages, and ETags that repeat between them. Rare, but reachable, silent, and it gives away private data, which the scale calls serious. An auth that takes its keys in turn did not trigger it with two or three different keys, but did with a weighted turn such as ada, bob, bob.

### Evidence

```python
import asyncio, random, httpx2
from endpoint import AsyncClient, Client
from endpoint.cache import MemoryCache
from endpoint.transports import AsyncHTTPXTransport, HTTPXTransport

HOST    = "https://api.test"
version = "1"

def server(request):
    """Its ETag is the page's version, the same for every user."""
    if request.headers.get("If-None-Match") == version:
        return httpx2.Response(304, headers={"ETag": version})
    return httpx2.Response(200, headers={"ETag": version}, text=request.headers["Authorization"])

class Pool:
    """Spreads calls over several keys."""
    def __init__(self, *keys): self.keys = keys
    def apply(self, request):
        return request.with_headers({"Authorization": random.choice(self.keys)})

def read(auth, cache):
    wire = HTTPXTransport(transport=httpx2.MockTransport(server))
    return Client(HOST, transport=wire, auth=auth, cache=cache).request("GET", "/me", str)

def read_async(auth, cache):
    wire = AsyncHTTPXTransport(transport=httpx2.MockTransport(server))
    return asyncio.run(AsyncClient(HOST, transport=wire, auth=auth, cache=cache).request("GET", "/me", str))

random.seed(1)
for ask, runs in ((read, 2000), (read_async, 500)):
    wrong = 0
    for _ in range(runs):
        cache, version = MemoryCache(), "1"
        ask(Pool("ada"), cache)         # ada's page is stored
        version = "2"
        ask(Pool("ada", "bob"), cache)  # another client, with both keys, shares the store
        wrong += ask(Pool("ada"), cache) == "bob"
    print(f"{ask.__name__}: ada, using only her own key, read bob's page {wrong} times in {runs}")
```

```text
read: ada, using only her own key, read bob's page 135 times in 2000
read_async: ada, using only her own key, read bob's page 30 times in 500
```

The choice is random with a fixed seed. Python 3.14 and 3.12 with httpx2 2.18.1 print the same. The expected rate is 1 in 16.

### Cause

One revalidation calls `apply` four times:

- 1: `exchange` makes the key. Gives ada.
- 2: `follow_hops` signs the request that is sent. Gives bob, so the answer is bob's.
- 3 and 4: `answers_key` signs both requests again (line 142 on) to see whether a signature covers the validator. If 3 gives bob and 4 gives ada, both comparisons hold, and it returns True.

`exchange` then stores bob's body under ada's key. For a 304 it returns ada's stored body as the answer to bob's request. The code takes for granted that `apply` gives the same credential each time.

### Context

- **Known as U-72.**
- **Callers:** `exchange` calls `answers_key` twice: before using a stored body, and before storing one. Both modes share it.
- **Same fault elsewhere:** None. The first comparison in `answers_key` looks at what was really sent, and is safe.
- **Must keep working:** `test_a_redirects_target_is_never_answered_with_another_body`, `test_a_header_named_in_two_cases_does_not_stop_caching` and `test_a_renewed_calls_answer_is_not_kept_for_the_refused_credential`, all in `endpoint/tests/test_execution.py`.
- **Useful:** A changed signature and a changed credential look the same from outside, so no check made after sending can tell them apart.

### Fix

This is answer (a). Trust only the request that was sent. Delete the second half of `answers_key` and the parameters it alone used (`runtime`, `call`, `request`).

```python
def answers_key(key: str, sent: Request) -> bool:
    headers = {
        name: value for name, value in sent.headers.items()
        if name.lower() != "if-none-match"
    }
    return request_key(replace(sent, headers=headers)) == key
```

Add to the reliability guide that a signature covering `If-None-Match` prevents reuse too.

For answer (b), pass `signed` to `answers_key` and return False before the second half unless `sent` and `signed` have the same URL, params and `CREDENTIAL_HEADERS` values. For answer (c), change only the authentication guide, `endpoint/docs/guides/authentication.md`.

- **Tried:** Yes, (a) and (b), in scratch copies with the other trial fixes. With (a) the script prints 0 in 2000 and 0 in 500, also with the key in an `X-Token` header. The full suite on 3.14 and 3.12 fails only `test_a_signature_covering_the_validator_still_revalidates`, in both modes. With (b) all of `test_execution.py` passes, that test included, and the script prints 0, but with `X-Token` it still prints 135 and 30. Ruff and mypy are clean for both, pyright for (a).
- **Behavior changes:** With (a) and a signature that covers `If-None-Match`, a 304 is followed by a second, plain request: that test's three calls send 5 requests, not 3. Once the page changes, its new version is never stored, so every later call downloads it in full. The results stay right.
- **Trade-offs:** With (a), the cache costs such a signature traffic and saves none. With (b), so does one placed in `Authorization` or in the query.
- **Rejected:** Signing more times to detect a change: a random choice can pass any number of checks. Keeping today's saving for every signature and closing the leak for every auth: a changed signature and a changed key look the same from outside.

### Test

In `endpoint/tests/test_execution.py`, both modes: an auth whose `apply` returns a fixed sequence, ada, bob, bob, ada, on a store holding ada's page, with a transport answering 200 and a new ETag. Then ada's own client reads through a transport that answers 304, and must not get bob's page. Change `test_a_signature_covering_the_validator_still_revalidates` to assert the results and 5 calls, and rename it.

### Verified

- Ran the script on 3.12 and 3.14: the output is as shown. Read the learning and the test: an agent, not the owner, chose the branch, only to save one request per revalidation. No auth in Endpoint, its examples or its guides needs it.
- Kept serious, which the scale gives to any reachable use that weakens security. It needs an unusual auth, so the question offers to document it instead.
- **Changed:** the question now has three choices. Added answer (b), the unstored new version under Behavior changes, the weighted turn, and the guide to Files.
- **Removed `Depends: engine.exchange-01`.** The fix does not need it, and bug-fix would have skipped this one if the owner left that one alone. Sharing `exchange.py` already keeps the two apart.

## engine.exchange-03: With a cache, answers of "not modified" never refill the retry budget, so after an outage retries can stay switched off

- Severity: medium
- Type: bug
- Where: `endpoint/src/endpoint/engine/attempts.py:85`, `open_attempts`
- Files: `endpoint/src/endpoint/engine/attempts.py`, `endpoint/tests/test_reliability.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A client has both a cache and a `RetryBudget`. An outage spends the budget. The API comes back, and most answers are 304.

- **Actual:** a 304 refills nothing, so the client goes on without retries for as long as its data does not change.
- **Expected:** each success earns a fraction back, says the `RetryBudget` docstring (`endpoint/src/endpoint/retry/budget.py`). The caller sees a success here: the stored body.
- **Who meets it:** a client using the two documented features together (both are in `endpoint/docs/guides/reliability.md`) against an API that sends `ETag`. The GitHub and PokéAPI examples are used with a cache against such APIs. It is silent, and shows only at the next fault.

### Evidence

```python
from endpoint import Client, MemoryCache, Response, RetryBudget, RetryPolicy
from endpoint.testing import MockTransport

def answer(request):  # a server whose data has not changed since the first call
    if any(name.lower() == "if-none-match" for name in request.headers):
        return Response(304, {"etag": '"a"'}, b"", request)
    head = {"etag": '"a"', "content-type": "application/json"}
    return Response(200, head, b"1", request)

for cache in (None, MemoryCache()):
    budget = RetryBudget(capacity=10, refill=1)
    budget.tokens = 0  # as an outage leaves it
    api = Client(
        "https://library.test", transport=MockTransport(fallback=answer),
        cache=cache, retry=RetryPolicy(budget=budget),
    )
    for _ in range(5):
        api.request("GET", "/books", int)
    print("with a cache" if cache else "without     ", "->", budget.tokens, "tokens")
```

```text
without      -> 5 tokens
with a cache -> 1 tokens
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`conditional` requests go through `open_attempts`. It earns only where `call.accepts(status)`, and 304 is not a status the operation accepts. The exchange turns the 304 into the stored body later, in `engine/exchange.py`, where the budget is not seen.

### Context

- **Callers:** `engine/exchange.py`, for a validated call and for one made again without its validator
- **Same fault elsewhere:** both client modes share this code. `RetryPolicy` has no other place that earns.
- **Must keep working:** a 4xx or 5xx must still earn nothing: `tests/test_reliability.py`. A policy that names 304 in `statuses` still retries one.
- **Useful:** none

### Fix

Count a 304 as a success where the budget earns, and only there.

```python
        accepted = head is not None and call.accepts(head.status_code)
        if policy is not None and policy.budget is not None and (
            # The cache holds the body of a 304, so it is a success too.
            accepted or head is not None and head.status_code == 304
        ):
            policy.budget.earn()
        if not accepted and policy is not None and may_repeat(call) and (
            ...  # as today
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** a 304 earns a token. What is retried stays the same
- **Trade-offs:** a 304 nobody asked for, which the caller sees as an error, earns too. The API did answer
- **Rejected:** earning in the exchange, which would need the policy there and could count one call twice

### Test

In `endpoint/tests/test_reliability.py`: a mock that answers 200 once and then 304, a cache, and an empty budget with `refill=1`. After five calls the budget holds five tokens. A second case: a policy with `statuses={304}` still retries a 304.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Severity stays `medium`: it is silent, and the two examples meet it. It is not `high`, since it takes an outage first, and any answer that is not a 304 still earns.
- The first fix also stopped a policy that names 304 in `statuses` from retrying one: a server that answered 304 once and then 200 gave `1` before it and `NotModifiedError` after it. Rewrote the fix so that only the earning changes, and that case gives `1` again.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.

## Checked

- Every problem looked at here became a finding or proved wrong.
