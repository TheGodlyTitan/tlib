---
id: SECURITY-0012
title: "A value filled into the end of a host name can send the request to another host"
type: security
severity: low
status: unverified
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
answer: ""
note: "STATE: not started. The checker of SECURITY-0011 repeated the three addresses, and found that https://[::1]{p}/x does it too"
commits: []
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
