---
id: CONTRACT-0078
title: "A retry setting with an enormous number fails with a raw Python error"
type: contract
severity: low
status: fixed
where: "src/endpoint/retry/policy.py:74"
symbol: "RetryPolicy.__post_init__"
files:
  - "src/endpoint/retry/policy.py"
  - "src/endpoint/retry/budget.py"
  - "tests/test_settings.py"
depends: []
after: []
known_as:
  - "HUNT-002/retry.policy-02"
question: ""
answer: ""
note: ""
commits:
  - "6bcf514f6369ad055aaab0debd03f750de1aab05"
duplicate_of: ""
---

## Problem

A caller gives `RetryPolicy` or `RetryBudget` a number no `float` can hold: a huge `int` or `Fraction`, positive or negative, or `Decimal("sNaN")`.

- **Actual:** a raw `OverflowError`, or `ValueError` for `sNaN`.
- **Expected:** `ConfigurationError`, which `Raises` in both docstrings names for a value that cannot be used.
- **Who meets it:** nobody realistic: the number needs more than 308 digits, or is a signalling NaN. It fails visibly, when the setting is made.

## Evidence

```python
from endpoint import RetryBudget, RetryPolicy

for label, make in {
    "RetryBudget(capacity=-1)": lambda: RetryBudget(capacity=-1),
    "RetryBudget(capacity=10**400)": lambda: RetryBudget(capacity=10 ** 400),
    "RetryPolicy(base_delay=-1)": lambda: RetryPolicy(base_delay=-1),
    "RetryPolicy(base_delay=10**400)": lambda: RetryPolicy(base_delay=10 ** 400),
    "RetryPolicy(max_delay=10**400)": lambda: RetryPolicy(max_delay=10 ** 400),
}.items():
    try: print(label, "->", "accepted", type(make()).__name__)
    except Exception as exc: print(label, "->", type(exc).__name__)
```

```text
RetryBudget(capacity=-1) -> ConfigurationError
RetryBudget(capacity=10**400) -> OverflowError
RetryPolicy(base_delay=-1) -> ConfigurationError
RetryPolicy(base_delay=10**400) -> OverflowError
RetryPolicy(max_delay=10**400) -> OverflowError
```

Python 3.14.3 and 3.12.10, and 3.12 with the oldest supported versions: the same.

## Cause

Both check the number with `math.isfinite`, which turns it into a `float` first and raises when it cannot.

## Context

- **Callers:** every client with a retry policy or a budget
- **Same fault elsewhere:** `RetryBudget.__init__` in `endpoint/src/endpoint/retry/budget.py`. A time limit is messages.options-03.
- **Must keep working:** a `Decimal` or `Fraction`, which `RetryBudget` keeps in its own type
- **Useful:** none

Legacy HUNT-002/retry.policy-02 · local/endpoint/hunts/002/findings.md:135 · local/endpoint/hunts/002/modules/retry.policy.md:98

`endpoint/src/endpoint/retry/policy.py:74`, `RetryPolicy.__post_init__`; `endpoint/src/endpoint/retry/budget.py:35`, `RetryBudget.__init__`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 6bcf514.

## Fix

Take the error as a refusal in both places, and add it to both `Raises` docstrings. The message leaves the number out, since Python will not write one of over 4,300 digits.

```python
            try:
                is_usable = isfinite(value) and value >= 0
            except (OverflowError, ValueError):  # No `float` can hold it.
                raise ConfigurationError(
                    f"RetryBudget {name} is not a number a float can hold",
                ) from None
            if not is_usable:
                ...  # The error raised today.
        # `RetryPolicy.__post_init__`: the same, with `wait` for `value`.
```

- **Tried:** yes, in a scratch copy, on its own: each raw error becomes `ConfigurationError`, the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed), and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** none

## Test

In `endpoint/tests/test_settings.py`, beside `test_a_retry_budget_must_be_a_real_amount`: each value in the script, and `Decimal("sNaN")` for both classes, raises `ConfigurationError`.

## Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Ran `-1`, `0`, `inf`, NaN, huge `int` and `Fraction`, and `Decimal` values through every setting before and after: only the raw errors changed, and accepted values stay accepted. Found that `sNaN` and negative huge numbers fail the same way, so widened the problem, the fix and the test, and added `budget.py` to **Where**. **Files** is complete. A `Decimal` delay that is accepted and fails later is another fault, retry.policy-03.
