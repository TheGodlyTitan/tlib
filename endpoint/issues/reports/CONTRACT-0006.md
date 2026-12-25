---
id: CONTRACT-0006
title: "Cookies given to a transport go to every host, links and redirects included"
type: contract
severity: medium
status: fixed
where: "src/endpoint/transports/sent_cookies.py:26-39"
symbol: "fixed_jar"
files:
  - "src/endpoint/transports/sent_cookies.py"
  - "src/endpoint/engine/call.py"
  - "docs/guides/authentication.md"
  - "src/endpoint/messages/request.py"
  - "tests/public_interface.txt"
  - "tests/test_transports.py"
depends:
  - "BUG-0016"
  - "BUG-0116"
after: []
known_as:
  - "HUNT-001/transports.sent_cookies-01"
question: "Should a cookie given to `HTTPXTransport(cookies=...)` stay on the client's own site? Recommended: Yes, for clients Endpoint makes, and not for lent ones. Other credentials already stay. It adds a public field to `Request`. A \"no\" documents today's behavior."
answer: "recommended"
note: ""
commits:
  - "ac2c9ccf54c5a2ca3f5c3f6901af1c2f24cb2787"
duplicate_of: ""
---

## Problem

A cookie given as a dict has no domain, so the jar sends it to any host. Endpoint strips credential headers at another origin, but HTTPX adds the jar's cookie again. A session cookie then reaches whatever host a redirect or a followed link names. `docs/guides/authentication.md` says a redirect or link to another origin is sent without credentials, and Endpoint counts a `Cookie` header as one (`CREDENTIAL_HEADERS`). The transport docstring says only "sent with every request".

## Evidence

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

## Cause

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

## Context

- **Callers:** `fixed_jar` is not used elsewhere in the package by name. Found by searching for the name.

Legacy HUNT-001/transports.sent_cookies-01 · local/endpoint/hunts/001/findings.md:109 · local/endpoint/hunts/001/modules/transports.sent_cookies.md:6

`endpoint/src/endpoint/transports/sent_cookies.py:26-39`. `fixed_jar`, lines 26-39, through `HTTPXTransport(cookies=...)` and `AsyncHTTPXTransport(cookies=...)`

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/transports.sent_cookies.md:5, trace.md:293. Raised medium, verdict confirmed, first check failed: incomplete, changes src+test+docs, side effect U-85. Converted scope is historical. Legacy commits ac2c9cc.

## Fix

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

## Test

None for the wording. For the code fix: a transport cookie must not appear in the echo from `/elsewhere`.

## Verified

confirmed -- the cookie reached the other host by redirect and by `follow` on httpx2 2.0.0 and 2.18.1, against "What is guaranteed" in the authentication guide

Migration check on Endpoint tree c7d5a27210954611f2c6e5cfda8f8a4e82c4b60c. Original regression tests passed on Python 3.12 and 3.14. tests.test_sessions.test_no_given_cookie_leaves_the_clients_origin, tests.test_sessions.test_a_given_cookie_goes_to_a_components_host, tests.test_sessions.test_a_lent_clients_cookies_go_where_it_sends_them, tests.test_sessions.test_a_foreign_request_keeps_only_a_cookie_it_names
