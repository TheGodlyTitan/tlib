# Module: engine.observers

- Stage: verified
- File: endpoint/src/endpoint/engine/observers.py

## engine.observers-01: `on_request` is also called for the resend after a renewal

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/engine/observers.py:29-33`. `RequestObserver` docstring, lines 29-33
- Files: `endpoint/src/endpoint/engine/observers.py`, `endpoint/tests/test_renewal.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring says "Called once per attempt and once per redirect hop". Since renewal was added, a 401 adds a call that is neither. Someone counting attempts or credits from it is off by one.

### Evidence

A client with a renewable auth, no retry policy and no redirect, whose first reply is 401:
```
on_request calls, no retry and no redirect: 2
```

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/observers.py:28-33`:

```python
type RequestObserver = Callable[[Request], None]
"""Reads one request about to be sent, before credentials are applied.

Raising from it refuses the request, which is how a spending cap is
enforced. Called once per attempt and once per redirect hop.
"""
```

### Context

- **Callers:** not searched: the finding names no single function or class.

### Fix

```python
Raising from it refuses the request, which is how a spending cap is
enforced. Called before each request sent: every attempt, every redirect
hop, and the resend after credentials are renewed.
```

**Trade-offs and behavior changes:**

None: docstring only; checked that no test reads it.

### Test

`tests/test_renewal.py`: assert two `on_request` calls for one renewed call.

### Verified

confirmed -- a renewed call with no retry and no redirect calls `on_request` twice, on 3.12 and 3.14

## Considered

- Observers are synchronous in both modes, as documented.

Every mutation tried is in `../original/modules/engine.observers.md`.

## Minor

- none

## Unproven

- none
