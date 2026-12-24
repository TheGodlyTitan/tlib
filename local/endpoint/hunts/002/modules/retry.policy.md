# Module: retry.policy

- Stage: verified
- File: endpoint/src/endpoint/retry/policy.py

## retry.policy-01: The reliability guide does not say a "no" can be overridden for rate limits

- Severity: low
- Type: docs
- Where: `endpoint/docs/guides/reliability.md:62-64`
- Files: `endpoint/docs/guides/reliability.md`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

Known as U-40. The guide says to override `should_retry` to read an API's own signal. Where `ERRORS` reads a status other than 429 as a `RateLimitError`, a `False` from the override is ignored.

- **Actual:** A 403 mapped to `RateLimitError` is sent 3 times although the override said no.
- **Expected:** The guide says what the `should_retry` docstring says: `False` does not stop that case; override `should_retry_error` too.
- **Who meets it:** A client that maps a 403 to `RateLimitError` and follows the guide. The docstring already says it.

### Evidence

```python
from typing import ClassVar
from endpoint import Client, EndpointError, RateLimitError, Resource, RetryPolicy, mount, operation
from endpoint.testing import MockTransport, Route

class Verdict(RetryPolicy):
    def should_retry(self, response):
        verdict = response.headers.get("x-should-retry")
        return verdict == "true" if verdict else super().should_retry(response)

class Things(Resource[dict]):
    @operation.get("")
    def read(self) -> dict: ...

class Api(Client):
    HOST = "https://a.test"
    ERRORS: ClassVar = {403: RateLimitError}
    @mount(path="/t")
    def t(self) -> Things: ...

for status in (429, 503, 403):
    m = MockTransport([Route("GET", "/t", status, b"", {"x-should-retry": "false"})])
    try:
        Api(transport=m, retry=Verdict(base_delay=0)).t.read()
    except EndpointError as error:
        print(status, type(error).__name__, "attempts:", len(m.calls))
```

```text
429 RateLimitError attempts: 1
503 InternalServerError attempts: 1
403 RateLimitError attempts: 3
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

### Cause

`should_retry_error` (`retry/policy.py:101-105`) repeats a `RateLimitError` after `should_retry` declines, while `statuses` holds 429. Intended, and documented on both methods. The lead's wording "statuses in `statuses` are repeated whatever it returns" is not so: an override's `False` stops a 503 and a 429.

### Context

- **Callers:** `engine/attempts.py:89` calls `should_retry_error`.
- **Same fault elsewhere:** The docstrings are right. `examples/stripe` maps no other status to `RateLimitError`, so it is not affected.
- **Must keep working:** `test_an_apis_own_verdict_on_a_429_still_stands` in `endpoint/tests/test_rate_retry.py`.
- **Useful:** Hunt 001, retry.policy-01, chose words over a behavior change.

### Fix

Add one sentence to the guide.

```python
While `statuses` holds 429, `False` does not stop the repeat of a
`RateLimitError` that `ERRORS` reads from another status; override
`should_retry_error` as well.
```

- **Tried:** No, words only.
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** Changing `should_retry_error`: it needs `should_retry` to give a third answer, a public change.

### Test

None: words only.

### Verified

Ran the script on 3.12 and 3.14. Without 429 in `statuses` the override's `False` does stop it, so the proposed sentence now says when it holds.

## retry.policy-02: A retry setting with an enormous number fails with a raw Python error

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/retry/policy.py:74`, `RetryPolicy.__post_init__`; `endpoint/src/endpoint/retry/budget.py:35`, `RetryBudget.__init__`
- Files: `endpoint/src/endpoint/retry/policy.py`, `endpoint/src/endpoint/retry/budget.py`, `endpoint/tests/test_settings.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller gives `RetryPolicy` or `RetryBudget` a number no `float` can hold: a huge `int` or `Fraction`, positive or negative, or `Decimal("sNaN")`.

- **Actual:** a raw `OverflowError`, or `ValueError` for `sNaN`.
- **Expected:** `ConfigurationError`, which `Raises` in both docstrings names for a value that cannot be used.
- **Who meets it:** nobody realistic: the number needs more than 308 digits, or is a signalling NaN. It fails visibly, when the setting is made.

### Evidence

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

### Cause

Both check the number with `math.isfinite`, which turns it into a `float` first and raises when it cannot.

### Context

- **Callers:** every client with a retry policy or a budget
- **Same fault elsewhere:** `RetryBudget.__init__` in `endpoint/src/endpoint/retry/budget.py`. A time limit is messages.options-03.
- **Must keep working:** a `Decimal` or `Fraction`, which `RetryBudget` keeps in its own type
- **Useful:** none

### Fix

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

### Test

In `endpoint/tests/test_settings.py`, beside `test_a_retry_budget_must_be_a_real_amount`: each value in the script, and `Decimal("sNaN")` for both classes, raises `ConfigurationError`.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Ran `-1`, `0`, `inf`, NaN, huge `int` and `Fraction`, and `Decimal` values through every setting before and after: only the raw errors changed, and accepted values stay accepted. Found that `sNaN` and negative huge numbers fail the same way, so widened the problem, the fix and the test, and added `budget.py` to **Where**. **Files** is complete. A `Decimal` delay that is accepted and fails later is another fault, retry.policy-03.

## retry.policy-03: A `Decimal` retry delay is accepted, then the first retry fails with a raw `TypeError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/retry/policy.py:134`, `RetryPolicy.next_delay`
- Files: `endpoint/src/endpoint/retry/policy.py`, `endpoint/tests/test_settings.py`
- Depends: none
- After: retry.policy-02
- Question: none
- Note: none
- Verdict: confirmed

### Problem

A caller takes a delay from settings that read numbers as `Decimal`. The policy is made without complaint, and the first call that has to be repeated raises a `TypeError` in place of the server's error.

- **Actual:** `TypeError: unsupported operand type(s) for *: 'decimal.Decimal' and 'float'` after one attempt.
- **Expected:** the retries, as `RetryBudget` manages with a `Decimal`.
- **Who meets it:** nobody was found, and the delays are annotated `float`, so a type checker objects. It fails visibly.

### Evidence

```python
from decimal import Decimal
from endpoint import Client, Response, RetryPolicy
from endpoint.testing import MockTransport, Route

for label, delay in (("0.0", 0.0), ('Decimal("0")', Decimal("0"))):
    wire = MockTransport([Route("GET", "/x", 503, b"", {})])
    try:
        api = Client("https://h.test", transport=wire, retry=RetryPolicy(base_delay=delay))
        api.request("GET", "/x", Response)
    except Exception as exc: print(label, "->", type(exc).__name__, "| attempts:", len(wire.calls))
```

```text
0.0 -> InternalServerError | attempts: 3
Decimal("0") -> TypeError | attempts: 1
```

Python 3.14.3 and 3.12.10, and 3.12 with the oldest supported versions: the same.

### Cause

`next_delay` passes `min(max_delay, base_delay * doubled)` to `random.uniform`, which multiplies it by a `float`. A `Decimal` refuses that.

### Context

- **Callers:** the retry loop, for both client modes
- **Same fault elsewhere:** a `Decimal` `max_delay`, where it is the smaller of the two
- **Must keep working:** `int`, `float` and `Fraction` delays; a `Retry-After` compared with a `Decimal` `max_delay`
- **Useful:** none

### Fix

Make the bound a `float`.

```python
        ceiling = float(min(self.max_delay, self.base_delay * doubled))
```

- **Tried:** yes, in a scratch copy, on its own: the script shows three attempts for both, the full suite passes on 3.14 (3031 passed) and mypy is clean
- **Behavior changes:** only calls that raised
- **Trade-offs:** none
- **Rejected:** refusing a `Decimal` when the policy is made: a `Retry-After` path works with one today

### Test

In `endpoint/tests/test_settings.py`: `next_delay(1, None)` of a policy with a `Decimal` `base_delay`, and of one with a `Decimal` `max_delay` below `base_delay`, returns a `float`.

### Verified

- Ran the script on 3.14, 3.12 and the oldest versions: the output is as shown, and three attempts for both with the fix.
- With the fix, the full suite passes on 3.14 (3031 passed) and 3.12 (3023 passed).
- With one random seed, `int`, `float` and `Fraction` delays give the same waits before and after, for attempts 1, 2 and 1,500.
- Added the line number.

## Checked

- Every problem looked at here became a finding or proved wrong.
