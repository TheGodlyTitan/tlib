---
id: SECURITY-0001
title: "Two users whose credentials are set on the HTTPX client can be given each other's cached pages"
type: security
severity: serious
status: fixed
where: "src/endpoint/transports/httpx_messages.py:61"
symbol: "adds_cookie"
files:
  - "src/endpoint/transports/httpx_messages.py"
  - "src/endpoint/messages/response.py"
  - "src/endpoint/engine/exchange.py"
  - "tests/test_sessions.py"
  - "docs/guides/reliability.md"
  - "docs/guides/extending.md"
depends: []
after: []
known_as:
  - "HUNT-002/engine.exchange-01"
question: "A login set on the HTTPX client is not seen by the cache, which the guide already warns about for a client you pass in. Should Endpoint (a) stop caching when HTTPX added an `Authorization`, `Proxy-Authorization`, `Cookie` or `X-Api-Key` header, (b) stop caching when it added any header or parameter, or (c) change nothing in the code and complete the warning? Recommended: (a), because it closes the usual cases and ordinary clients keep their cache; (b) closes all, but also ends caching, silently, for a client with an app header, a version parameter or tracing; (c) costs nobody their cache but leaves the leak to whoever misses the warning."
answer: "recommended"
note: "The change is in `transports.httpx_messages`; the documented limit is in `engine.exchange`"
commits:
  - "ae2f844e65733ee711e7645e3f06765384d8176a"
  - "0b56149377e5a171e126ce0f42c3d220ed1571c8"
duplicate_of: ""
---

## Problem

Two clients share one cache. Each has its user's credential set on the HTTPX client or transport, not on Endpoint. When the API gives both users' pages the same `ETag`, the second user is given the first user's page, with no error.

- **Actual:** bob reads ada's page.
- **Expected:** bob reads his own. The reliability guide says "clients for different users may share a store", then lists this as an exception.
- **Who meets it:** An application using `HTTPXTransport(client)`, `HTTPXTransport(headers=...)` or `HTTPXTransport(auth=...)` with one `SQLiteCache` or `MemoryCache` for several users, and an API whose ETags repeat between users, such as version numbers. Unusual, and the guide warns about part of it, but it is reachable and gives away private data silently, which the scale calls serious.

## Evidence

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

## Cause

- `exchange` makes the key from Endpoint's own request, signed by Endpoint's `auth` (`endpoint/src/endpoint/engine/exchange.py`, `request_key(signed)`).
- HTTPX adds its client's headers, auth and params later, in `build_call` and `client.send`. Both users therefore have one key.
- bob's request carries ada's `ETag`. The API answers 304 for bob's page, and Endpoint returns ada's stored body.
- `build_response` (`httpx_messages.py:57`) marks a response not `cacheable` only when `adds_cookie` sees an added cookie. Nothing looks at other headers or the query.

## Context

- **Known as U-67**, a documented limit. The lead asked whether to refuse or detect it. Detecting works, since `raw.request` shows what HTTPX sent.
- **Wider than the guide says:** options given to `HTTPXTransport(...)` itself have the same fault, not only a client passed in. Client `params=` do too.
- **Callers:** `build_response` alone uses `adds_cookie`, for blocking and async. `follow_hops` and `exchange` already handle `cacheable=False`: nothing is stored, and a 304 is asked again without the validator.
- **Same fault elsewhere:** Streams are never cached. Endpoint's `auth=`, `headers=` and `params=` are in the key and are right (last line of the output).
- **Must keep working:** The cookie tests in `endpoint/tests/test_sessions.py`, above all `test_a_response_says_whether_a_cookie_of_the_clients_own_was_sent`. Plain clients must still get 304s: HTTPX adds `accept`, `accept-encoding`, `connection`, `host`, `user-agent` and the body headers by itself, and these must not count.
- **Useful:** Learning l-eae97d78 records the owner's decision that the cache must keep entries apart by credential.

Legacy HUNT-002/engine.exchange-01 · local/endpoint/hunts/002/findings.md:59 · local/endpoint/hunts/002/modules/engine.exchange.md:6

`endpoint/src/endpoint/transports/httpx_messages.py:61`, `adds_cookie`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits ae2f844 0b56149.

HUNT-001/U-67 · remaining.md:34 · **U-67**, `engine.exchange`: **Documented limit.** A credential set on a lent `httpx2.Client` (its `headers=`; probably its `auth=`, not tried) is not part of the cache key, so two clients with different credentials sharing one store can get each other's answers: bob is given `{'me': 'ada'}`. The reliability guide says so, and to pass the credential to Endpoint or give each such client its own store. Listed as high at first by mistake. Work left: decide whether Endpoint should refuse or detect it. From engine.exchange-01. **Retested.**

## Fix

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

## Test

In `endpoint/tests/test_sessions.py`, blocking and async: two sessions sharing one `MemoryCache`, against a server that answers every `If-None-Match` with 304. Run it with `headers={"Authorization": ...}`, `headers={"X-Api-Key": ...}` and `auth=` (for (b) also `X-Token` and `params=`). Assert that each user reads their own page and that the cache stays empty. Assert also that the second call still carries `If-None-Match` for a plain session and for a `HOST` with a username and password, and for (a) for a session with an `X-App` header. A `HOST` with a password on a session with another `auth=` must not be stored.

## Verified

- Ran the script on 3.12 and 3.14 with httpx2 2.18.1, and on 3.12 with 2.0.0, the oldest supported: the output is as shown. The severity stands by the letter of the scale; that the limit is documented is now part of the question.
- **Changed the fix.** The first one is now answer (b). It ended caching for ordinary lent clients: an app header, a language, a version parameter, or a tracing hook that adds `traceparent`. It also did so for a `HOST` with a password, and its docstring failed ruff (W505).
- **Changed the question** from yes or no to the three choices.
- `transports.httpx_messages-01`, `-02` and `-03` change the same file, in `translate_errors`, not in this function.
