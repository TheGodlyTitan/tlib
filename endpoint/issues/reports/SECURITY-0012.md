---
id: SECURITY-0012
title: "A value filled into the end of a host name can send the request to another host"
type: security
severity: low
status: fixed
where: "src/endpoint/messages/addresses.py:125"
symbol: "_fill_path"
files:
  - "src/endpoint/messages/addresses.py"
  - "tests/test_security.py"
depends: []
after:
  - "SECURITY-0011"
known_as:
  - "submission/ep17-host-name-end"
question: "Refuse an `@` in a value placed at the end of a host name, as is now done for a port? A host given whole, such as `https://{host}/x` filled with `u:p@h.test`, must keep working. Recommended: refuse it only where literal host text comes before the placeholder and nothing but a port or path follows it."
answer: "Apply the recommendation. (Owner, 2026-12-26)"
note: "STATE: not started. The checker of SECURITY-0011 repeated the three addresses, and found that https://[::1]{p}/x does it too"
commits:
  - "34a7a19e9934851f68ad640c0746cb3cb3f40381"
duplicate_of: ""
---

## Problem

A complete URL with a placeholder at the end of its host name, filled with `@evil.test`, is sent to `evil.test`.

- **Actual:** `https://api.test{tail}/x`, `https://api.test{tail}:443/x` and `https://api.{tld}/x` (with `test@evil.test`) give a URL whose host is `evil.test`.
- **Expected:** a refusal.
- **Who meets it:** nobody known: no caller, example or guide writes such an address.

## Evidence

```python
from endpoint import Client

api = Client("https://api.test")
print(api.url_for("https://api.{tld}/x", {"tld": "test@evil.test"}))
```

```text
https://api.test@evil.test/x
```

`httpx2.URL(...).host` of that is `evil.test`. Python 3.12.10, the same before and after the SECURITY-0011 fix.

## Cause

A path value may hold `@`, and before the first `/` it ends the user name. SECURITY-0011 refuses it in the port only.

## Context

- **Callers:** `url_for` and `request` of clients and components
- **Same fault elsewhere:** SECURITY-0011 says a placeholder inside a host name cannot do this; that holds only where literal name follows it
- **Must keep working:** a whole host from a placeholder, and `@` in a user name or password
- **Useful:** none

## Fix

Not tried.

## Test

In `tests/test_security.py`: the three addresses above raise, and `https://{host}/x` with `u:p@h.test` is filled.

## Verified

Not independently verified.

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. Reproduced from the evidence at f513489. The new test failed before the change and passes after it on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. The full suite, mypy, pyright, ruff, the coverage gate and the package check pass on the finished branch, but for TEST-0119 with the oldest dependencies. Checked by the session that made the change, not by a separate checker.
