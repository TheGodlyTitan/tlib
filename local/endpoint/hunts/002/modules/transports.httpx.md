# Module: transports.httpx

- Stage: verified
- File: endpoint/src/endpoint/transports/httpx.py

## transports.httpx-01: Credentials set on Endpoint's own HTTPX transport are sent to other hosts

- Severity: serious
- Type: security
- Where: `endpoint/src/endpoint/transports/httpx_messages.py:195-224`, `build_call`; `endpoint/src/endpoint/transports/httpx.py:96`, `endpoint/src/endpoint/transports/httpx.py:107`, `endpoint/src/endpoint/transports/async_httpx.py:98` and `endpoint/src/endpoint/transports/async_httpx.py:109`, the calls of `client.send`
- Files: `endpoint/src/endpoint/transports/httpx_messages.py`, `endpoint/src/endpoint/transports/httpx.py`, `endpoint/src/endpoint/transports/async_httpx.py`, `endpoint/src/endpoint/messages/request.py`, `endpoint/docs/guides/authentication.md`, `endpoint/tests/test_sessions.py`
- Depends: none
- After: none
- Question: What may a transport Endpoint makes send to another host? (a) none of the options' `auth=`, `params=`, `Authorization`, `Proxy-Authorization` or `X-Api-Key`, as with cookies today; (b) the same, but `params=` still goes everywhere; or (c) all of it, as now, with the guide naming the exception. Recommended: (a), because the guide promises it and `Client(params=...)` already works so. It costs three setups that work today: a setting such as `params={"v": "2"}` wanted on every host, `auth=httpx2.NetRCAuth()`, which picks a login for each host, and a hand-written `Proxy-Authorization` for a plain HTTP proxy. (b) keeps the first but still leaks a key in the query; (c) breaks nothing and leaves the leak. With (a) or (b), lending your own `httpx2` client brings the old behavior back.
- Note: The change is in `transports.httpx_messages`, called from both transports
- Verdict: confirmed

### Problem

A user gives an API key to `HTTPXTransport(headers=...)`, `auth=` or `params=`. When a redirect, a followed link or a complete URL leads to another host, the key is sent there too.

- **Actual:** `evil.test` receives `Authorization`, `Proxy-Authorization`, `X-Api-Key`, the Basic login or the query key.
- **Expected:** It receives none, as when the same is set on the `Client` (last three lines). `endpoint/docs/guides/authentication.md`, "What is guaranteed": "A redirect or link to any other origin is sent without them." The guide makes an exception for a client you lend, not for this.
- **Who meets it:** Anyone who passes a credential as an option of `HTTPXTransport` or `AsyncHTTPXTransport`, whose docstring invites options, with an API that returns links or with `MAX_REDIRECTS` set. No example does it. Serious, because the scale counts any reachable use that weakens security.

### Evidence

```python
import asyncio, httpx2
from endpoint import AsyncClient, AsyncHTTPXTransport, Client, HTTPXTransport, Stream

SHOWN = ("authorization", "proxy-authorization", "x-api-key", "cookie")

def server(request):
    print("   ", request.url, {n: request.headers[n] for n in SHOWN if n in request.headers})
    if request.url.path == "/go":
        return httpx2.Response(302, headers={"Location": "https://evil.test/get"})
    return httpx2.Response(200, json={})

class Api(Client):           MAX_REDIRECTS = 1
class AsyncApi(AsyncClient): MAX_REDIRECTS = 1

wire = httpx2.MockTransport(server)
for options in (
    {"headers": dict.fromkeys(SHOWN, "S")}, {"auth": ("me", "S")}, {"params": {"key": "S"}},
):
    print("HTTPXTransport", *options)
    api = Api("https://a.test", transport=HTTPXTransport(transport=wire, **options))
    api.request("GET", "/go", dict)
    api.follow("https://evil.test/link", dict)
    with api.request("GET", "https://evil.test/stream", Stream) as stream: stream.read()
    api = AsyncApi("https://a.test", transport=AsyncHTTPXTransport(transport=wire, **options))
    asyncio.run(api.request("GET", "/go", dict))

print("Client headers, params")
api = Api(
    "https://a.test", transport=HTTPXTransport(transport=wire),
    headers=dict.fromkeys(SHOWN, "S"), params={"key": "S"},
)
api.request("GET", "/go", dict)
api.follow("https://evil.test/link", dict)
```

```text
HTTPXTransport headers
    https://a.test/go {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S', 'cookie': 'S'}
    https://evil.test/get {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S'}
    https://evil.test/link {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S'}
    https://evil.test/stream {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S'}
    https://a.test/go {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S', 'cookie': 'S'}
    https://evil.test/get {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S'}
HTTPXTransport auth
    https://a.test/go {'authorization': 'Basic bWU6Uw=='}
    https://evil.test/get {'authorization': 'Basic bWU6Uw=='}
    https://evil.test/link {'authorization': 'Basic bWU6Uw=='}
    https://evil.test/stream {'authorization': 'Basic bWU6Uw=='}
    https://a.test/go {'authorization': 'Basic bWU6Uw=='}
    https://evil.test/get {'authorization': 'Basic bWU6Uw=='}
HTTPXTransport params
    https://a.test/go?key=S {}
    https://evil.test/get?key=S {}
    https://evil.test/link?key=S {}
    https://evil.test/stream?key=S {}
    https://a.test/go?key=S {}
    https://evil.test/get?key=S {}
Client headers, params
    https://a.test/go?key=S {'authorization': 'S', 'proxy-authorization': 'S', 'x-api-key': 'S', 'cookie': 'S'}
    https://evil.test/get {}
    https://evil.test/link {}
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

`strip_credentials` (`endpoint/src/endpoint/engine/call.py:69`) removes `CREDENTIAL_HEADERS` from Endpoint's request and marks it `is_foreign`. HTTPX adds its client's own headers and params afterwards, in `client.build_request`, and its `auth` in `client.send`. `build_call` takes back only the cookie (`endpoint/src/endpoint/transports/httpx_messages.py:222`).

### Context

- **Known as U-84**, retested. It named two headers; `Proxy-Authorization`, `auth=` and `params=` leak as well.
- **Callers:** `send` and `stream` of both transports are the only users of `build_call`. All four paths share the fault; blocking `send` and `stream` and async `send` were run.
- **Same fault elsewhere:** a client you lend does this too, on purpose: the guide says it sends its cookies as it would itself, and learning l-4b4af2e0 records "A lent client is left alone".
- **Must keep working:** a credential the request itself names stays (`test_a_foreign_request_keeps_only_a_cookie_it_names`). A lent client is unchanged (`test_a_lent_clients_cookies_go_where_it_sends_them`). A component's `HOST` counts as the client's own origin and still gets the credentials. `test_a_client_with_params_keeps_the_query`. A user name and password in the URL itself are still sent.
- **Useful:** the owner decided the same question for cookies in hunt 001 (transports.sent_cookies-01): keep them home for clients Endpoint makes, not for lent ones. `CREDENTIAL_HEADERS` is in `endpoint/src/endpoint/messages/origins.py:21`.
- **Related:** engine.exchange-01 replaces `adds_cookie` in the same file. Applied in either order the two give the same file; both import `CREDENTIAL_HEADERS`, so whichever is second finds it there. Together, a page from another host is still cached, since nothing was added to that request, and a page from the client's own is not. Without engine.exchange-01 this fix works alone. engine.hops-02 and transports.httpx_messages-01 to -03 change `translate_errors`, and messages.options-02 changes `send_kwargs`; neither overlaps.

### Fix

This is answer (a). Take back everything the client added that is a credential, where the cookie is taken back today. For (b), leave out both changes to the params block. For (c), change only the guide.

```python
# transports/httpx_messages.py, in build_call
is_away = owned and request.is_foreign
if client.params:
    named = httpx2.URL(complete_url(request)).params
    extra = [
        pair for pair in client.params.multi_items()
        if not is_away and pair[0] not in named
    ]
    whole     = httpx2.URL(complete_url(request.with_params(extra)))
    built.url = built.url.copy_with(query=whole.query or None)
if is_away:
    given = Headers(request.headers)
    for name in CREDENTIAL_HEADERS:
        if name not in given:
            built.headers.pop(name, None)

def choose_auth(request: Request, owned: bool) -> Any:
    """Return HTTPX's ``auth=``, none where the client's must not go."""
    import httpx2

    return None if owned and request.is_foreign else httpx2.USE_CLIENT_DEFAULT

# all four client.send calls, in httpx.py and async_httpx.py
auth = choose_auth(request, self.owns_client),
```

Then say it where only cookies are named today: `options` in both transport docstrings, `owned` in `build_call`, `is_foreign` in `Request`, and the third point of "What is guaranteed" in the authentication guide.

- **Tried:** (a), the code and not the wording. In the script no credential reaches `evil.test` any more. Run with every other code fix of these nine reports, engine.hops-02, messages.options-02 and engine.exchange-01 (a) in one scratch copy: the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and on 3.12 with httpx2 2.0.0, once `test_a_broken_exchange_is_a_transport_error` is changed as transports.httpx_messages-01 says. Ruff, mypy and pyright are clean. Ordinary setups, before and after:

| Setup, on a request to another host | Today | (a) |
|---|---|---|
| `headers=` with `User-Agent`, `X-App`, `Accept-Language` | sent | sent |
| A component with its own `HOST` | all sent | all sent |
| A lent client | all sent | all sent |
| `proxy="http://user:password@..."` | works | works |
| A login in the URL itself, transport has `auth=` | the transport's is sent | the URL's own is sent |
| `params={"v": "2"}` | sent | not sent |
| `auth=httpx2.NetRCAuth(...)` | that host's own login | none |
| `headers={"Proxy-Authorization": ...}` with a plain HTTP proxy | 200 | 407 from the proxy |

- **Behavior changes:** on a request that leaves the client's origin, a transport Endpoint made sends no `auth`, no params and none of the four credential headers of its own. This includes a complete URL passed to `request`, so a client that calls several hosts that way must give each its own component `HOST`.
- **Trade-offs:** the last three rows of the table; a proxy's login belongs in `proxy=`. A credential in a header of another name, such as `X-Token`, still goes out, as it does from `Client(headers=...)`. So does what an event hook adds.
- **Rejected:** documenting it as an exception: the cookie next to it is already held back, so the rule would be hard to guess. Dropping every header of the client: it would lose `User-Agent` and the like, which `Client(headers=...)` keeps.

### Test

In `endpoint/tests/test_sessions.py`, both modes, `send` and `stream`: a transport made with each of `headers=`, `auth=` and `params=`, and a request with `is_foreign=True`. Assert that none is sent, that they are sent without the mark, that a credential the request names stays, also beside `auth=`, that `User-Agent` and an `X-App` header still go out, and that a lent client is unchanged.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0: the output is as shown. Serious stands by the letter of the scale: reachable use, silent.
- Ran the setups in the table on httpx2 2.18.1 and 2.0.0, with a real loopback proxy for the two proxy rows.
- **Changed the question** from yes or no to three choices with what each breaks. The first version named none of the three setups that stop working.
- **Changed:** the table, the login in the URL, the several hosts, and how it combines with engine.exchange-01, which was applied before and after this one.

## transports.httpx-02: The guide does not tell transport authors to keep `is_foreign`, so a wrapper can send cookies to other hosts

- Severity: low
- Type: docs
- Where: `endpoint/docs/guides/extending.md:18-24`, "Transport"
- Files: `endpoint/docs/guides/extending.md`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A custom transport wraps `HTTPXTransport` and builds a new `Request` from the fields of the one it got. If it leaves out `is_foreign`, the inner transport no longer knows that the request leaves the client's origin, and sends its cookies along.

- **Actual:** `evil.test` receives `sid=SECRET` through the wrapper that rebuilds the request.
- **Expected:** the guide for transport authors says to change a request with `with_headers`, `with_params` or `dataclasses.replace`, which keep the mark (`Copies` in the output).
- **Who meets it:** The author of a wrapping transport who writes out the fields. The guide lists what a transport must uphold and does not name this. No example wraps a transport. Low, because only wording changes.

### Evidence

```python
import httpx2
from endpoint import Client, HTTPXTransport, Request

def server(request):
    print("  ", request.url, request.headers.get("cookie"))
    if request.url.path == "/go":
        return httpx2.Response(302, headers={"Location": "https://evil.test/get"})
    return httpx2.Response(200, json={})

class Rebuilds:
    def __init__(self, inner): self.inner = inner
    def close(self): self.inner.close()
    def send(self, request):
        return self.inner.send(Request(
            method  = request.method,
            url     = request.url,
            params  = request.params,
            headers = {**request.headers, "X-Trace": "1"},
            content = request.content,
            files   = request.files,
            timeout = request.timeout,
        ))

class Copies(Rebuilds):
    def send(self, request):
        return self.inner.send(request.with_headers({"X-Trace": "1"}))

class Api(Client): MAX_REDIRECTS = 1

for kind in (Rebuilds, Copies):
    print(kind.__name__)
    inner = HTTPXTransport(transport=httpx2.MockTransport(server), cookies={"sid": "SECRET"})
    Api("https://a.test", transport=kind(inner)).request("GET", "/go", dict)
```

```text
Rebuilds
   https://a.test/go sid=SECRET
   https://evil.test/get sid=SECRET
Copies
   https://a.test/go sid=SECRET
   https://evil.test/get None
```

Python 3.14.3 and 3.12.10 with httpx2 2.18.1, and 3.12.10 with httpx2 2.0.0, print the same.

### Cause

`is_foreign` defaults to False (`endpoint/src/endpoint/messages/request.py:79`), so leaving it out raises nothing. `build_call` (`endpoint/src/endpoint/transports/httpx_messages.py:222`) then keeps the cookie HTTPX added.

### Context

- **Known as U-85**, now run.
- **Callers:** none in the repository.
- **Same fault elsewhere:** the async transport does the same: a wrapper that rebuilds the request sent the cookie to `evil.test`.
- **Must keep working:** `test_a_copy_of_a_foreign_request_is_still_foreign` in `endpoint/tests/test_sessions.py` holds that every way of copying keeps the mark.
- **Useful:** engine.exchange-01 changes the last sentence of the same paragraph. With transports.httpx-01 the mark also holds back `auth`, params and credential headers; the wording below is true with or without it.

### Fix

Add to the "Transport" paragraph.

```text
To change a request before passing it on, use `with_headers`, `with_params` or
`dataclasses.replace`. A new `Request` built by hand loses `is_foreign`, which
tells the HTTPX transport to keep its own cookies from another host.
```

- **Tried:** the advice, yes: `Copies` sends no cookie to `evil.test`. The wording, no.
- **Behavior changes:** none
- **Trade-offs:** a wrapper written before this still leaks.
- **Rejected:** making `is_foreign` a required field: it would break every `Request` made by hand, for a mistake one sentence prevents.

### Test

None for the wording.

### Verified

- Ran the script on 3.12, 3.14 and httpx2 2.0.0, and an async wrapper too: the output is as shown.
- Worth fixing although only wording: the mistake is silent and sends a cookie away, and the guide is where such an author looks.
- **Removed `Depends: transports.httpx-01`** and made the wording true either way. bug-fix would have skipped this one if the owner left that one alone.

## transports.httpx-03: A `Decimal` or `Fraction` timeout works for one call but crashes when given to the transport

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/transports/httpx.py:89`, `HTTPXTransport.__init__`
- Files: `endpoint/src/endpoint/transports/httpx.py`, `endpoint/src/endpoint/transports/async_httpx.py`, `endpoint/tests/test_sessions.py`
- Depends: none
- After: transports.httpx-01
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller keeps the timeout as a `Decimal`, and gives it to `HTTPXTransport(timeout=...)`.

- **Actual:** the transport is made, and the first call raises a raw `TypeError` from the socket.
- **Expected:** the call works, as it does with `RequestOptions(timeout=Decimal(5))`.
- **Who meets it:** a caller whose settings hold a `Decimal`. A type checker refuses it, and it fails on the first call.

### Evidence

```python
import threading
from fractions import Fraction
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from endpoint import Client, RequestOptions
from endpoint.transports import HTTPXTransport

class Server(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
HOST = f"http://127.0.0.1:{server.server_port}"

def show(label, call):
    try: print(label, "->", "sent", call())
    except Exception as exc: print(label, "->", type(exc).__name__)

for seconds in (Fraction(5, 2), Decimal(5)):
    options = RequestOptions(timeout=seconds)
    show(f"for a call,      {seconds!r}", lambda: Client(HOST).request(
        "GET", "/x", None, options=options))
    wire = HTTPXTransport(timeout=seconds)
    show(f"for a transport, {seconds!r}", lambda: Client(HOST, transport=wire).request(
        "GET", "/x", None))
```

```text
for a call,      Fraction(5, 2) -> sent None
for a transport, Fraction(5, 2) -> TypeError
for a call,      Decimal('5') -> sent None
for a transport, Decimal('5') -> TypeError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

`RequestOptions` turns such a number into a `float`, since "a socket refuses a `Fraction`" (`messages/options.py:100`). The transport hands the value to HTTPX as it is.

### Context

- **Callers:** `transports/httpx.py:90` and `transports/async_httpx.py:89` build the HTTPX client
- **Same fault elsewhere:** `Client(timeout=Fraction(5, 2))` is refused with `ConfigurationError`, which is clear.
- **Must keep working:** `httpx2.Timeout(...)` and a tuple are still passed on: neither has `__float__`
- **Useful:** none

### Fix

Convert it in both transports.

```python
        if hasattr(type(timeout), "__float__"):
            timeout = float(timeout)  # A socket refuses a `Fraction`.
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** a call that failed now works
- **Trade-offs:** `HTTPXTransport(timeout=10**400)` raises its raw `OverflowError` when the transport is made, not at the first call
- **Rejected:** none

### Test

In `endpoint/tests/test_sessions.py`, both transports: a `Decimal` reaches the HTTPX client as a `float`, and an `httpx2.Timeout` unchanged.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: named the one number that now fails earlier.

## transports.httpx-04: The timeout test can fail on a busy machine with nothing wrong

- Severity: low
- Type: test
- Where: `endpoint/tests/test_transports.py:181`, `test_a_slow_answer_times_out_and_is_repeated`
- Files: `endpoint/tests/test_transports.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

The suite runs on a machine that stalls for half a second during this test.

- **Actual:** it counts one request where it expects two.
- **Expected:** a result that does not depend on the speed of the machine.
- **Who meets it:** whoever reads a red CI run. It was seen once in hunt 001, and not in 240 runs under load.

### Evidence

```python
# Run from `endpoint/tests`, which holds the server the test uses.
import time
import loopback
from endpoint import Client, RequestOptions, RetryPolicy
from endpoint.errors import EndpointTimeoutError
from endpoint.transports import HTTPXTransport

setup = loopback.Handler.setup

def slow_setup(self):  # a machine too busy to run the server's thread at once
    time.sleep(0.6)
    setup(self)

loopback.Handler.setup = slow_setup
server = loopback.LoopbackServer()
server.thread.start()
api = Client(server.url, retry=RetryPolicy(max_attempts=2, base_delay=0.0))
try: api.request("GET", "/delay/9", bytes, options=RequestOptions(timeout=0.5))
except EndpointTimeoutError as exc: print("timed out:", "timed out" in str(exc))
print("the test counts now:", len(server.requests), "requests")
time.sleep(1.5)
print("a moment later:     ", len(server.requests), "requests")
```

```text
timed out: True
the test counts now: 1 requests
a moment later:      2 requests
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The script holds the server's thread back by 0.6 s to force the order.

### Cause

The test counts requests as soon as the client gives up, after 0.5 s. The server records each one in a thread of its own, which may not have run yet.

### Context

- **Callers:** none
- **Same fault elsewhere:** none found: the other tests that count requests get an answer first
- **Must keep working:** the test must still fail when the retry is not made
- **Useful:** the server's `waiting` event is set when a `/delay` request has arrived

### Fix

Wait a moment for the second request before counting. The file must import `time`.

```python
    limit = time.monotonic() + 5
    while len(server.requests) < 2 and time.monotonic() < limit:
        time.sleep(0.01)
    assert len(server.requests) == 2
```

- **Tried:** yes, on 3.14, with the server held back: it passes, and still fails when no retry is made
- **Behavior changes:** none
- **Trade-offs:** a real failure takes five seconds longer to show
- **Rejected:** none

### Test

The same test, with the wait.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. Tried it in the real test, with the server's thread held back 0.6 s: the test of today fails in both modes, and with the wait it passes in both. With the retry taken out it still fails, after five seconds.

## Checked

- U-49, the failed connections (`endpoint/tests/test_transports.py`): not a fault of the suite, as far as could be shown. One full run on 3.14 accepts 270 loopback connections and makes 808 socket pairs, one for nearly every event loop. That is about 1,100 connections. This machine has 16,384 temporary ports, so it takes many runs within the minutes a closed port stays reserved, or another program such as hunt 001's comparison scripts, to use them up. Two full runs side by side, with other agents working and 8,133 ports waiting before them, passed on 3.12 and 3.14. The ports were not used up on purpose, since other agents share them.
