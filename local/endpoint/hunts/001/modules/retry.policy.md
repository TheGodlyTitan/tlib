# Module: retry.policy

- Stage: verified
- File: endpoint/src/endpoint/retry/policy.py

## retry.policy-01: `should_retry` returning False does not stop a rate limit read from another status

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/retry/policy.py:76-82`, `endpoint/src/endpoint/retry/policy.py:95-99`. `RetryPolicy.should_retry`, lines 76-82 (with `should_retry_error`, lines 95-99)
- Files: `endpoint/src/endpoint/retry/policy.py`, `endpoint/tests/test_rate_retry.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The docstring and `docs/guides/reliability.md` say to override `should_retry` to read an API's own signal, "such as a header saying whether to retry". A "no" from that header stands on a 429, but is ignored where `ERRORS` reads a 403 (or any other status) as a `RateLimitError`. The base method already returns False for 403, so `should_retry_error` cannot tell "no" from "no opinion". The behaviour is described on `should_retry_error`, which the person overriding `should_retry` has no reason to read.

### Evidence

Script (3.12 and 3.14); the override is the same as `StripeRetry` in `examples/stripe`:

      class Verdict(RetryPolicy):
          def should_retry(self, response):
              v = response.headers.get("stripe-should-retry")
              if v is not None:
                  return v == "true"
              return RetryPolicy.should_retry(self, response)

      class Things(Namespace):
          PATH = "/t"
          @operation.get("")
          def read(self) -> Response: ...

      class Api(Client):
          HOST = "https://x.test"
          ERRORS: ClassVar = {403: RateLimitError}

          @namespace()
          def things(self) -> Things: ...

      for status in (429, 403):
          t = MockTransport([Route("GET", "/t", status, b"", {"stripe-should-retry": "false"})])
          try: Api(transport=t, retry=Verdict(base_delay=0)).things.read()
          except Exception as e: print(status, type(e).__name__, "attempts:", len(t.calls))

  Output:

      429 RateLimitError attempts: 1
      403 RateLimitError attempts: 3

  The Stripe example itself maps no status to a `RateLimitError` other than 429, so it is not affected.

### Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/retry/policy.py:75-83`:

```python

    def should_retry(self, response: Response) -> bool:
        """Return whether this response is worth another attempt.

        Override to read an API's own signal, such as a header saying
        whether to retry.
        """
        return response.status_code in self.statuses

```

`endpoint/src/endpoint/retry/policy.py:94-100`:

```python
        """
        if self.should_retry(response):
            return True
        if response.status_code == 429 or 429 not in self.statuses:
            return False
        return issubclass(error, RateLimitError)

```

### Context

- **Callers:** `RetryPolicy` is used at `endpoint/src/endpoint/clients/base.py:127`, `endpoint/src/endpoint/clients/options.py:48`, `endpoint/src/endpoint/engine/runtime.py:127`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`.

### Fix

say so where the override is made (docstring only):

      Override to read an API's own signal, such as a header saying
      whether to retry. `False` does not stop a `RateLimitError` read
      from a status other than 429; override `should_retry_error` too.

**Trade-offs and behavior changes:**

None. Docstring only; ruff, mypy and full `tests` pass. Changing the behaviour instead would need `should_retry` to have a third answer, which is a public interface change.

### Test

none for a docstring. `tests/test_rate_retry.py` already fixes the 429 half (`test_an_apis_own_verdict_on_a_429_still_stands`).

### Verified

confirmed -- 429 takes 1 attempt and 403 takes 3 on 3.12 and 3.14; the docstring is the right size of fix

## retry.policy-02: `statuses` is missing from the class docstring

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/retry/policy.py:31-56`, `endpoint/src/endpoint/retry/policy.py:61`. `RetryPolicy`, lines 31-56 (field at line 61)
- Files: `endpoint/src/endpoint/retry/policy.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Attributes` lists every public field except `statuses`. `docs/reference.md` sends readers to `pydoc` for parameters. The name does not say that leaving out 429 also turns off retries for a 403 read as a `RateLimitError`; only the `should_retry_error` docstring says it.

### Evidence

`RetryPolicy.__doc__.count("statuses")` prints `0`. With `RetryPolicy(statuses=frozenset({503}))`, `should_retry_error(Response(403, ...), RateLimitError)` prints `False`.

### Cause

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

### Context

- **Callers:** `RetryPolicy` is used at `endpoint/src/endpoint/clients/base.py:127`, `endpoint/src/endpoint/clients/options.py:48`, `endpoint/src/endpoint/engine/runtime.py:127`. Found by searching for the name.
- **Related findings:** retry.policy-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`.

### Fix

add the entry:

      statuses : `frozenset[int]`
          Statuses repeated, `RETRY_STATUSES` by default. Leaving out 429
          also leaves out every other status read as a `RateLimitError`.

**Trade-offs and behavior changes:**

None. Docstring only; ruff, mypy and full `tests` pass (tested together with retry.policy-01; the two edits do not touch).

### Test

none; docstring.

### Verified

confirmed -- `statuses` is not in the class docstring

## retry.policy-03: Nothing checks that the wait is random below the bound

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/retry/policy.py:129`. `RetryPolicy.next_delay`, line 129
- Files: `endpoint/tests/test_execution.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The jitter is documented and keeps many clients from retrying at once. Returning the bound itself passes the whole suite, and so does drawing only from its upper half.

### Evidence

Mutations 29 and 30 below (`ceiling`, and `uniform(ceiling / 2, ceiling)`) survived the full `tests` folder.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 29 | 129 | `uniform(0, ceiling)` to `ceiling` | full `tests` | survived | retry.policy-03 |
| 30 | 129 | `uniform(0, ceiling)` to `uniform(ceiling / 2, ceiling)` | full `tests` | survived | retry.policy-03 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/retry/policy.py:128-129`:

```python
        ceiling = min(self.max_delay, self.base_delay * doubled)
        return uniform(0, ceiling)
```

### Context

- **Callers:** `RetryPolicy` is used at `endpoint/src/endpoint/clients/base.py:127`, `endpoint/src/endpoint/clients/options.py:48`, `endpoint/src/endpoint/engine/runtime.py:127`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`.

### Fix

one line in `test_backoff_doubles_up_to_its_ceiling` in `tests/test_execution.py`:

      assert min(waits) < ceiling / 2

**Trade-offs and behavior changes:**

None. A test only; 200 draws all landing in one half has a chance of 2 to the power -200. Passes unchanged and fails on both mutants.

### Test

the line above.

### Verified

confirmed -- both mutations pass the full suite and fail the added line

## Considered

- A `RateLimitError` status is repeated even when `should_retry` declines it. It is intended and documented on `should_retry_error`; only its visibility is raised (retry.policy-01).
- `Retry-After` and `reset_after` waits get no jitter: the server named the time.
- A negative wait from `reset_after` becomes 0 and NaN ends the call; both are tested.
- `RETRY_STATUSES` is not exported from `endpoint`. `RetryPolicy().statuses` gives the same set.
- `max_attempts=float("nan")` is accepted and never stops. The type is `int`, so a type checker refuses it.
- `attempt - 1` is capped at 1000 so the product cannot overflow; tested.

Every mutation tried is in `../original/modules/retry.policy.md`.

## Minor

- none

## Unproven

- none
