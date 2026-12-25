---
id: SECURITY-0011
title: "A value filled into the port of an address can send the request to another host"
type: security
severity: low
status: fixed
where: "src/endpoint/messages/addresses.py:73"
symbol: "_fill_path"
files:
  - "src/endpoint/messages/addresses.py"
  - "tests/test_security.py"
depends: []
after: []
known_as:
  - "HUNT-002/messages.addresses-01"
question: "Refuse an `@` in a value placed in the port of an address? Today it sends the request to the host named after the `@`. Refusing breaks only an address whose placeholder after the `:` holds a password and the host together; leaving it trusts whoever fills in a port. Recommended: leave it, since nobody writes a placeholder in a port"
answer: "Fix it: refuse an @ in the port"
note: "Legitimate: a value meant for a port can choose the host that receives the request."
commits:
  - "6dba355d3176a400f09a4bb43a6b208453c0a574"
duplicate_of: ""
---

## Problem

A caller writes a placeholder in the port of a complete URL and fills it from text they do not control.

- **Actual:** the value `@evil.test` turns the host into a user name, and the request goes to `evil.test` with its body and the caller's own headers.
- **Expected:** a refusal.
- **Who meets it:** nobody: no caller, example or guide has a placeholder in a port. The client's own credential is not sent.

## Evidence

```python
from endpoint import Client, Response
from endpoint.testing import MockTransport

def answer(request):
    print(request.url)
    return Response(200, {}, b"", request)

api = Client("https://api.test", transport=MockTransport(fallback=answer))
for port in ("8080", "@evil.test"):
    api.request("GET", "https://api.test:{port}/x", None, path_params={"port": port})
```

```text
https://api.test:8080/x
https://api.test:@evil.test/x
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

A path value may hold `@`, which is harmless in a path. Before the first `/` it ends the user name.

## Context

- **Callers:** `clients/base.py:342` and `components/base.py:244`
- **Same fault elsewhere:** a placeholder inside a host name is followed by the rest of the name, so it cannot do this
- **Must keep working:** a user name or password from a placeholder may hold `@` and works today
- **Useful:** none

Legacy HUNT-002/messages.addresses-01 · local/endpoint/hunts/002/findings.md:118 · local/endpoint/hunts/002/modules/messages.addresses.md:6

`endpoint/src/endpoint/messages/addresses.py:73`, `_fill_path`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-08 · remaining.md:228 · **U-08**, `messages.addresses`: A value for a port placeholder can name another host.

## Fix

After filling in the address, fill in its port alone, and refuse an `@` there.

```python
PORT = re.compile(r"https?://[^/@]*?:([^/@]*)(?:/|$)", re.IGNORECASE)
"""Matches a complete URL with no user name, up to the end of its port."""

    # the end of _fill_path
    given  = {**bound, **values}
    filled = template.render(given)
    port   = PORT.match(template.template)
    if port and "@" in PathTemplate(port[1]).render(given):
        raise RequestValidationError(
            f"path {hide_credentials(template.template)!r} cannot be filled "
            f"in: a port cannot hold '@'",
        )
    return filled
```

- **Tried:** yes: the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** such a value is refused
- **Trade-offs:** an address such as `https://{user}:{rest}/x`, with the host inside `rest`, works today and would be refused
- **Rejected:** none

## Test

In `endpoint/tests/test_security.py`: the second call of the script raises, and `8080` is sent.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Severity stays `low`: it takes an address nobody writes. Values with `@`, `#`, `/` or a backslash in a placeholder at the start of a host name did not change the host.
- Nobody had tried the fix, and its sketch used a name that does not exist. Wrote one and tried it: `@evil.test` is refused, also after `:80`. `8080`, a user name or password with `@`, a whole host given as `u:p@h.test`, and `@` in a path all still work. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. With the source undone 16 tests fail. Over 8,972 address and value pairs and 8 callers no way past the port was found, and no address was refused whose host was the literal one. It also covers addresses with a user name, which the tried fix skipped. A value at the end of a host name is separate, in SECURITY-0012. Integrated baseline at a591f8908b52b757be12e780c4bf91e14e37c29a: 3986 passed, 22 skipped on 3.12.10; 4007 passed, 1 skipped on 3.14.3; ruff, mypy, pyright and docstrings clean.
