# Module: transports.sent_cookies

- Stage: verified
- File: endpoint/src/endpoint/transports/sent_cookies.py

## transports.sent_cookies-01: Cookies given to a transport go to every host, links and redirects included

- Severity: medium
- Type: contract
- Where: `endpoint/src/endpoint/transports/sent_cookies.py:26-39`. `fixed_jar`, lines 26-39, through `HTTPXTransport(cookies=...)` and `AsyncHTTPXTransport(cookies=...)`
- Files: `endpoint/src/endpoint/transports/sent_cookies.py`, `endpoint/src/endpoint/engine/call.py`, `endpoint/docs/guides/authentication.md`, `endpoint/src/endpoint/messages/request.py`, `endpoint/tests/public_interface.txt`, `endpoint/tests/test_transports.py`
- Depends: transports.httpx_messages-01, transports.sent_cookies-02
- Status: open
- Question: Should a cookie given to `HTTPXTransport(cookies=...)` stay on the client's own site? Recommended: Yes, for clients Endpoint makes, and not for lent ones. Other credentials already stay. It adds a public field to `Request`. A "no" documents today's behavior.
- Note: none

### Problem

A cookie given as a dict has no domain, so the jar sends it to any host. Endpoint strips credential headers at another origin, but HTTPX adds the jar's cookie again. A session cookie then reaches whatever host a redirect or a followed link names. `docs/guides/authentication.md` says a redirect or link to another origin is sent without credentials, and Endpoint counts a `Cookie` header as one (`CREDENTIAL_HEADERS`). The transport docstring says only "sent with every request".

### Evidence

Two loopback servers, one reached as `localhost`. httpx2 2.0.0 and 2.18.1.
```python
class Api(Client): MAX_REDIRECTS = 3
with Api(host=a.url, transport=HTTPXTransport(cookies={"session": "s3cr3t"})) as api:
    print(api.request("GET", "/elsewhere", dict)["headers"]["Cookie"])  # 302 to the other host
    print(api.follow(other + "/get", dict)["headers"].get("Cookie"))
```
```
session=s3cr3t
session=s3cr3t
```
An `httpx2.Cookies` entry with `domain="127.0.0.1"` was not sent (`None`). `Client(headers={"Cookie": ...})` was not sent either (`None`).

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/sent_cookies.py:25-39`:

```python

def fixed_jar(cookies: Any) -> CookieJar:
    """Return a new jar holding `cookies`, which no response adds to.

    Parameters
    ----------
    cookies
        Anything HTTPX accepts as ``cookies=``. It is copied, not changed.
    """
    import httpx2

    jar = CookieJar(SentCookies())
    for cookie in httpx2.Cookies(cookies).jar:
        jar.set_cookie(cookie)
    return jar
```

### Context

- **Callers:** `fixed_jar` is not used elsewhere in the package by name. Found by searching for the name.

### Fix

**Decided when all findings were combined. This wins over the rest:**

- D2: build the code fix described in the `Correction` of transports.sent_cookies-01, for clients Endpoint makes only. It comes last.

**The verifier's correction. It wins over the first proposal below:**

The documentation fix is right as far as it goes, but the cookie still leaks. A code fix was built and run; it changes three places and builds on transports.httpx_messages-01:
1. `Request` gets a field, for example `is_foreign: bool = False`.
2. `strip_credentials` in `engine/call.py` sets it, which covers redirects, followed links and pages.
3. `build_call` removes what the jar added: `if request.is_foreign: built.headers.pop("cookie", None)`.
With it the cookie goes to the client's own origin only, on both httpx2 versions. mypy passes, and the one test that fails is `test_the_public_interface_is_the_recorded_one`, because of the new field. The `Cookie: ""` idea in Trade-off is worse: it breaks 15 tests. As written, step 3 also holds back a lent `httpx2.Client`'s cookies, those meant for the other host included; to leave lent clients alone, do it only where the transport made its own client.

**First proposal:**

State it where the option is documented, in both transport docstrings (and the same sentence in `docs/guides/authentication.md`):
```
A cookie with no domain goes to every host, links and redirects
included; for one origin only, use the client's ``headers``.
```

**Trade-offs and behavior changes:**

Documentation only, so the cookie still travels. Full `tests`, ruff and mypy pass with the docstrings. A code fix needs a decision and `engine.call`: the transport does not know the client's origin, but `strip_credentials` could set `Cookie: ""`, which stops HTTPX adding the jar's (checked with `MockTransport`: the second request carried `''`). That would send an empty header to the other origin, break `test_no_credential_reaches_another_origin` as written, and also hold back a lent client's cookies meant for that host.

### Test

None for the wording. For the code fix: a transport cookie must not appear in the echo from `/elsewhere`.

### Verified

confirmed -- the cookie reached the other host by redirect and by `follow` on httpx2 2.0.0 and 2.18.1, against "What is guaranteed" in the authentication guide

## transports.sent_cookies-02: A server can remove a cookie the caller gave

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/transports/sent_cookies.py:18-23`, `endpoint/src/endpoint/transports/sent_cookies.py:36`. `SentCookies`, lines 18-23, and `fixed_jar`, line 36
- Files: `endpoint/src/endpoint/transports/sent_cookies.py`, `endpoint/tests/test_transports.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The jar "no response adds to" still lets a response delete. `set_ok` is not asked about `Max-Age=0`; `CookieJar` removes the cookie itself. Later requests go without it. It needs a cookie with a domain, as one saved from a login has.

### Evidence

Loopback server answering the first request with `Set-Cookie: session=; Max-Age=0; Path=/`.
```python
jar = httpx2.Cookies(); jar.set("session", "mine", domain="127.0.0.1", path="/")
t = HTTPXTransport(cookies=jar)
for _ in range(3): t.send(Request("GET", url))
```
```
['session=mine', None, None]      # same awaited, httpx2 2.0.0 and 2.18.1
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/transports/sent_cookies.py:17-24`:

```python

class SentCookies(DefaultCookiePolicy):
    """Sends the cookies a jar already holds and accepts no others."""

    def set_ok(self, cookie: Cookie, request: Request) -> bool:
        """Return False, so nothing a server sets is kept."""
        return False

```

`endpoint/src/endpoint/transports/sent_cookies.py:35-37`:

```python

    jar = CookieJar(SentCookies())
    for cookie in httpx2.Cookies(cookies).jar:
```

### Context

- **Callers:** `SentCookies` is used at `endpoint/src/endpoint/transports/sent_cookies.py:36`; `fixed_jar` is not used elsewhere in the package by name. Found by searching for the name.

### Fix

**The verifier's correction. It wins over the first proposal below:**

None to the code. It needs a cookie with a domain; one given as a dict is not removed.

**First proposal:**

Make the jar itself read nothing, in place of the policy:
```python
class SentCookies(CookieJar):
    """Sends the cookies it holds; no response adds or removes one."""

    def extract_cookies(self, response: Any, request: Request) -> None:
        """Read nothing from a response."""
```
and `jar = SentCookies()` in `fixed_jar`.

**Trade-offs and behavior changes:**

`SentCookies` changes base class. It is in the module's `__all__` but not exported by `endpoint.transports` or `endpoint`, and nothing else uses it (grep). The output above becomes `session=mine` three times. A caller who relied on a server's logout clearing the cookie would now keep sending it. Full `tests` and `examples`, ruff and mypy pass.

### Test

```python
def test_a_server_cannot_remove_a_given_cookie():
    jar = httpx2.Cookies()
    jar.set("session", "mine", domain="a.test", path="/")
    seen = []

    def answer(request):
        seen.append(request.headers.get("cookie"))
        return httpx2.Response(200, headers={"Set-Cookie": "session=; Max-Age=0; Path=/"})

    transport = HTTPXTransport(cookies=jar, transport=httpx2.MockTransport(answer))
    for _ in range(2):
        transport.send(Request("GET", "https://a.test/"))
    assert seen == ["session=mine", "session=mine"]
```

The hunt named no test file. `endpoint/tests/test_transports.py` is where tests of this code are now.

### Verified

confirmed -- `['session=mine', None, None]` on httpx2 2.0.0 and 2.18.1; `session=mine` three times with the fix

## Considered

- `fixed_jar` copies the given jar, so the caller's is not changed (`tests/test_sessions.py`).
- The given jar's own policy is not kept. The new jar decides what is sent with the default rules.

Every mutation tried is in `../original/modules/transports.sent_cookies.md`.

## Minor

- none

## Unproven

- none
