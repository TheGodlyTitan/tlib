---
id: CONTRACT-0018
title: "A `TransportError` from `refresh` is retried and need not reach the caller"
type: contract
severity: low
status: fixed
where: "src/endpoint/auth/renewable.py:37-50"
symbol: "RenewableAuth.refresh"
files:
  - "src/endpoint/auth/renewable.py"
depends: []
after: []
known_as:
  - "HUNT-001/auth.renewable-01"
question: ""
answer: ""
note: ""
commits:
  - "61b6ae928b2be380c0ff4311b69547ed0e87ab5f"
duplicate_of: ""
---

## Problem

`RenewableAuth.refresh` says "Whatever it raises reaches the caller." A `TransportError` (a token endpoint called through an Endpoint client) is caught by `open_attempts` like any failed attempt: with a retry policy the call is repeated, `refresh` runs again, and the error is lost if that works. Retrying is reasonable, so the docstring is what to change: say that a `TransportError` counts as a failed attempt.

## Evidence

`refresh` raises `TransportError` the first time only; `retry=RetryPolicy(base_delay=0)`; 401 until the token changes:
```
refresh raised, call returned {} refreshes 2
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/auth/renewable.py:36-50`:

```python

    def refresh(self, response: Response) -> bool | Awaitable[bool]:
        """Renew the credentials, and return whether to send again.

        Called when a signed request is answered with a 401, and may do
        I/O. An `AsyncClient` awaits it where it is a coroutine function.
        One client runs it once at a time, and calls refused meanwhile use
        what it renewed. Whatever it raises reaches the caller.

        Parameters
        ----------
        response
            The 401, its body read.
        """
        ...
```

## Context

- **Callers:** `RenewableAuth` is used at `endpoint/src/endpoint/engine/hops.py:109`, `endpoint/src/endpoint/engine/renewal.py:42`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_renewal.py`.

Legacy HUNT-001/auth.renewable-01 · local/endpoint/hunts/001/findings.md:176 · local/endpoint/hunts/001/modules/auth.renewable.md:6

`endpoint/src/endpoint/auth/renewable.py:37-50`. `RenewableAuth.refresh`

Baseline e69ba4588b2f. Recorded outcome fixed. See combined finding, see original/elsewhere.md, trace.md:77. Raised -, verdict -, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 61b6ae9.

## Fix

**The verifier's correction. It wins over the first proposal:**

In `RenewableAuth.refresh`, replace "Whatever it raises reaches the caller." with:
```
What it raises reaches the caller, but a `TransportError` counts as a failed attempt, which a retry policy may repeat.
```

## Test

See the correction or evidence above for the test, if one was written.

## Verified

confirmed -- `refresh` raised, the call was repeated and returned `{}`, on 3.12 and 3.14. No finding in auth.renewable covers it, so this entry owns the docstring change

First reported as engine.renewal-E1, from `engine.renewal`.

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. The docstring says a `TransportError` counts as a failed attempt. A first refresh that raised one was repeated and the call succeeded, in both forms. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
