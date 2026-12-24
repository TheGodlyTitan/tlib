# engine.observers
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## engine.observers-01: `on_request` is also called for the resend after a renewal
- Verdict:   confirmed -- a renewed call with no retry and no redirect calls `on_request` twice, on 3.12 and 3.14
- Final severity: low
- Where:     `RequestObserver` docstring, lines 29-33
- Type:      contract
- Severity:  low
- Problem:   The docstring says "Called once per attempt and once per redirect hop". Since renewal was added, a 401 adds a call that is neither. Someone counting attempts or credits from it is off by one.
- Evidence:  A client with a renewable auth, no retry policy and no redirect, whose first reply is 401:
  ```
  on_request calls, no retry and no redirect: 2
  ```
- Fix:
  ```python
  Raising from it refuses the request, which is how a spending cap is
  enforced. Called before each request sent: every attempt, every redirect
  hop, and the resend after credentials are renewed.
  ```
- Trade-off: None: docstring only; checked that no test reads it.
- Test:      `tests/test_renewal.py`: assert two `on_request` calls for one renewed call.

## Elsewhere
None.

## Mutations
None. The module holds two type aliases and no behaviour.

## Considered and kept
- Observers are synchronous in both modes, as documented.

## Unproven
None.
