# Module: auth.renewable

- Stage: verified
- File: endpoint/src/endpoint/auth/renewable.py

## auth.renewable-01: A `TransportError` from `refresh` is retried and need not reach the caller

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/auth/renewable.py:37-50`. `RenewableAuth.refresh`
- Files: `endpoint/src/endpoint/auth/renewable.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`RenewableAuth.refresh` says "Whatever it raises reaches the caller." A `TransportError` (a token endpoint called through an Endpoint client) is caught by `open_attempts` like any failed attempt: with a retry policy the call is repeated, `refresh` runs again, and the error is lost if that works. Retrying is reasonable, so the docstring is what to change: say that a `TransportError` counts as a failed attempt.

### Evidence

`refresh` raises `TransportError` the first time only; `retry=RetryPolicy(base_delay=0)`; 401 until the token changes:
```
refresh raised, call returned {} refreshes 2
```

### Cause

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

### Context

- **Callers:** `RenewableAuth` is used at `endpoint/src/endpoint/engine/hops.py:109`, `endpoint/src/endpoint/engine/renewal.py:42`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_renewal.py`.

### Fix

**The verifier's correction. It wins over the first proposal:**

In `RenewableAuth.refresh`, replace "Whatever it raises reaches the caller." with:
```
What it raises reaches the caller, but a `TransportError` counts as a failed attempt, which a retry policy may repeat.
```

### Test

See the correction or evidence above for the test, if one was written.

### Verified

confirmed -- `refresh` raised, the call was repeated and returned `{}`, on 3.12 and 3.14. No finding in auth.renewable covers it, so this entry owns the docstring change

First reported as engine.renewal-E1, from `engine.renewal`.

## Considered

- Any auth object with a `refresh` attribute counts as renewable, whatever its signature. The guide says to add `refresh` for this, and a runtime protocol cannot check signatures.
- "One client runs it once at a time" is exact: two clients sharing one auth object each renew on their own.
- The docstring does not list the cases that skip renewal (an open file, another origin). The guide does.

Every mutation tried is in `../original/modules/auth.renewable.md`.

## Minor

- none

## Unproven

- none
