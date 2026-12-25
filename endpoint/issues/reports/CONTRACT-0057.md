---
id: CONTRACT-0057
title: "`statuses` is missing from the class docstring"
type: contract
severity: low
status: fixed
where: "src/endpoint/retry/policy.py:31-56"
symbol: "RetryPolicy"
files:
  - "src/endpoint/retry/policy.py"
depends: []
after: []
known_as:
  - "HUNT-001/retry.policy-02"
question: ""
answer: ""
note: ""
commits:
  - "6d6405091ae4daef6e970cd27b876169f27b11a8"
duplicate_of: ""
---

## Problem

`Attributes` lists every public field except `statuses`. `docs/reference.md` sends readers to `pydoc` for parameters. The name does not say that leaving out 429 also turns off retries for a 403 read as a `RateLimitError`; only the `should_retry_error` docstring says it.

## Evidence

`RetryPolicy.__doc__.count("statuses")` prints `0`. With `RetryPolicy(statuses=frozenset({503}))`, `should_retry_error(Response(403, ...), RateLimitError)` prints `False`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/retry/policy.py:30-62`:

```python
class RetryPolicy:
    """How often to repeat a failed attempt, and how long to wait.

    Attributes
    ----------
    max_attempts : `int`
        Attempts in total, the first included.
    base_delay : `float`
        Upper bound in seconds of the first wait, doubled for each one
        after. The wait itself is drawn at random below the bound.
    max_delay : `float`
        Longest wait in seconds. A ``Retry-After`` beyond it ends the
        call instead of being shortened.
    budget : `RetryBudget` | `None`
        Shared limit on retries. `None` limits each call alone.
    reset_after : `Callable[[Response], float | None]` | `None`
        Returns the seconds until a spent allowance resets, or `None`
        where a response does not say, such as `RateLimitReset`. Asked
        only where there is no ``Retry-After``, and limited by
        `max_delay` in the same way. `None` never asks.

    Raises
    ------
    `ConfigurationError`
        If `max_attempts` is below one, or a delay is negative, infinite or
        not a number.
    """

    max_attempts: int                = 3
    base_delay:   float              = 0.5
    max_delay:    float              = 30.0
    statuses:     frozenset[int]     = RETRY_STATUSES
    budget:       RetryBudget | None = None
```

## Context

- **Callers:** `RetryPolicy` is used at `endpoint/src/endpoint/clients/base.py:127`, `endpoint/src/endpoint/clients/options.py:48`, `endpoint/src/endpoint/engine/runtime.py:127`. Found by searching for the name.
- **Related findings:** retry.policy-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`.

Legacy HUNT-001/retry.policy-02 · local/endpoint/hunts/001/findings.md:351 · local/endpoint/hunts/001/modules/retry.policy.md:111

`endpoint/src/endpoint/retry/policy.py:31-56`, `endpoint/src/endpoint/retry/policy.py:61`. `RetryPolicy`, lines 31-56 (field at line 61)

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/retry.policy.md:53, trace.md:271. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 6d64050.

## Fix

add the entry:

      statuses : `frozenset[int]`
          Statuses repeated, `RETRY_STATUSES` by default. Leaving out 429
          also leaves out every other status read as a `RateLimitError`.

**Trade-offs and behavior changes:**

None. Docstring only; ruff, mypy and full `tests` pass (tested together with retry.policy-01; the two edits do not touch).

## Test

none; docstring.

## Verified

confirmed -- `statuses` is not in the class docstring
