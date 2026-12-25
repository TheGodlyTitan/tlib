---
id: SECURITY-0004
title: "A password with an unencoded `/`, in a complete address given to a call, is printed in errors and logs"
type: security
severity: serious
status: fixed
where: "src/endpoint/messages/origins.py:44"
symbol: "hide_credentials"
files:
  - "src/endpoint/messages/origins.py"
  - "tests/test_messages.py"
depends: []
after:
  - "SECURITY-0003"
known_as:
  - "HUNT-002/messages.origins-02"
question: "Show only `http://...` in errors and logs for an address that has a port, a user name or an IPv6 host, and also an `@` in its path? Today it is shown whole, and with it a password that has an unencoded `/`. Hiding it means an error about a valid address such as `http://localhost:8080/@me` no longer says where the request went, and one test that asks for it must change; leaving it keeps such passwords in logs. Recommended: hide it, since a leaked password costs more than a vaguer error, and no request changes"
answer: "recommended"
note: ""
commits:
  - "13a728721521924bffa54149693cce48d5b436d4"
  - "501f08d3248b42b5c21afb2d377462f997677857"
duplicate_of: ""
---

## Problem

A caller gives `request` a complete address with a password in it, and the password holds a `/` that was not percent-encoded.

- **Actual:** the call fails, and its error shows the password. Logs show it too, since both use `str(request)`.
- **Expected:** it is hidden, as in the first line of the output.
- **Who meets it:** someone whose password starts with `/`, or with digits and then `/`. The call never works, but by then the password is in the log. messages.origins-01 is the same fault for a client's host, and its fix does not reach a call.

## Evidence

```python
import httpx2
from endpoint import Client, Request
from endpoint.transports import HTTPXTransport

def unreachable(request):  # what the network does with a host named "user"
    raise httpx2.ConnectError("getaddrinfo failed")

for url in (
    "http://user:SECRET@h.test/x",
    "http://user:/SECRET@h.test/x",
    "http://user:12/SECRET@h.test/x",
    "http:///SECRET/x@h.test/x",
):
    wire = HTTPXTransport(transport=httpx2.MockTransport(unreachable))
    try: Client("https://api.test", transport=wire).request("GET", url, None)
    except Exception as exc: print(type(exc).__name__, "|", exc)

print(Request("GET", "user:SECRET/x@h.test/x"))
```

```text
TransportError | GET http://h.test/x failed: getaddrinfo failed
TransportError | GET http://user:/SECRET@h.test/x failed: getaddrinfo failed
TransportError | GET http://user:12/SECRET@h.test/x failed: getaddrinfo failed
TransportError | GET http:///SECRET/x@h.test/x failed: getaddrinfo failed
GET user:SECRET/x@h.test/x
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`hide_credentials` takes what stands before `@` and the first `/` as the credentials. Here the `/` comes first, so what follows is read as a path: `http://user:/SECRET@h.test` has the form of `http://a.test:80/@me`.

## Context

- **Callers:** `messages/request.py:127`, `engine/requests.py:237`, `messages/template.py` and others
- **Same fault elsewhere:** none
- **Must keep working:** a request to `http://host:80/@name` is still sent; only what errors show changes. `https://a.test/@me`, `https://a.test:80/x?e=a@b` and a relative path such as `/@me` are still shown
- **Useful:** `hide_credentials` already shows only the scheme where it cannot tell a password from a query. `test_an_at_sign_after_the_host_hides_no_more` in `endpoint/tests/test_messages.py` asks today for `https://a.test:/x@y` to be shown whole, and messages.origins-01 says to keep that, so this fix goes after it

Legacy HUNT-002/messages.origins-02 · local/endpoint/hunts/002/findings.md:62 · local/endpoint/hunts/002/modules/messages.origins.md:106

`endpoint/src/endpoint/messages/origins.py:44`, `hide_credentials`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 13a7287 501f08d.

HUNT-001/U-13 · remaining.md:230 · **U-13**, `messages.origins`: A password that starts with digits and then has `/`, `?` or `#`, or one in a URL with no scheme, still shows in errors.

HUNT-001/U-53 · remaining.md:54 · **U-53**, `messages.origins`: `str(request)` still shows a password that starts with `/`, `?` or `#` (`http://user:/SECRET@h.test/x`), and text from malformed URLs with no `//` authority (`user:SECRET/x@h.test/x`, `http:///SECRET/x@h.test/x`); related to U-13. From transports.httpx_messages-03. **Retested.**

## Fix

Show only the scheme where the text before the first `/` could be a user name and the start of a password.

```python
LATE_PASSWORD = re.compile(
    r"^((?:[^/?#@:]*:)?//)(?:[^/?#]*[:@][^/?#]*)?/[^?#]*@",
)
"""Matches a URL whose path holds an ``@`` that may end a password."""

    # first in hide_credentials
    unsure = LATE_PASSWORD.match(url)
    if unsure:
        return unsure[1] + "..."
```

- **Tried:** yes: the four addresses show no `SECRET`, and only the test named under Context fails
- **Behavior changes:** errors, logs and `repr` show `http://...` for an address with a port, a user name or an IPv6 host, and an `@` in its path
- **Trade-offs:** an error about `http://localhost:8080/@me` no longer says where it went. The last line of the script stays as it is: with no scheme it reads as a relative path, and only a hand-made `Request` can hold it
- **Rejected:** refusing such an address in a call, as messages.origins-01 does for a host: it would stop real requests to `http://localhost:8080/@me`

## Test

In `endpoint/tests/test_messages.py`: add the second, third and fourth addresses to `test_a_credential_in_a_malformed_url_is_hidden`, and change the first case of `test_an_at_sign_after_the_host_hides_no_more` to `https://...`.

## Verified

- Rewrote the script to go through a client, and ran it on 3.14.3, on 3.12.10 and with the oldest dependencies: the output is as shown.
- Severity raised from `low` to `serious`, as for messages.origins-01: it is the same password in the same form, given to a call and not to the client, and the table puts any reachable use that weakens security there, however rare. The problem had said only a hand-made `Request` meets it, which is wrong.
- Nobody had tried a fix, and there was only a comment. Wrote one and tried it: the first four addresses show no `SECRET`. The full suite on 3.14 and 3.12 fails only the case of `test_an_at_sign_after_the_host_hides_no_more` that the question is about. With the oldest dependencies the examples `stripe` and `congress` fail too, with or without the fix. ruff and mypy are clean.
- Changed: title, severity, problem, evidence, cause, fix, test and the question, whose recommendation is now to hide it.
