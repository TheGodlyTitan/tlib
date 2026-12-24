# retry.policy
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## retry.policy-01: `should_retry` returning False does not stop a rate limit read from another status
- Verdict:   confirmed -- 429 takes 1 attempt and 403 takes 3 on 3.12 and 3.14; the docstring is the right size of fix
- Final severity: low
- Where:     `RetryPolicy.should_retry`, lines 76-82 (with `should_retry_error`, lines 95-99)
- Type:      contract
- Severity:  low
- Problem:   The docstring and `docs/guides/reliability.md` say to override `should_retry` to read an API's own signal, "such as a header saying whether to retry". A "no" from that header stands on a 429, but is ignored where `ERRORS` reads a 403 (or any other status) as a `RateLimitError`. The base method already returns False for 403, so `should_retry_error` cannot tell "no" from "no opinion". The behaviour is described on `should_retry_error`, which the person overriding `should_retry` has no reason to read.
- Evidence:  Script (3.12 and 3.14); the override is the same as `StripeRetry` in `examples/stripe`:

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
- Fix:       say so where the override is made (docstring only):

        Override to read an API's own signal, such as a header saying
        whether to retry. `False` does not stop a `RateLimitError` read
        from a status other than 429; override `should_retry_error` too.

- Trade-off: None. Docstring only; ruff, mypy and full `tests` pass. Changing the behaviour instead would need `should_retry` to have a third answer, which is a public interface change.
- Test:      none for a docstring. `tests/test_rate_retry.py` already fixes the 429 half (`test_an_apis_own_verdict_on_a_429_still_stands`).

## retry.policy-02: `statuses` is missing from the class docstring
- Verdict:   confirmed -- `statuses` is not in the class docstring
- Final severity: low
- Where:     `RetryPolicy`, lines 31-56 (field at line 61)
- Type:      contract
- Severity:  low
- Problem:   `Attributes` lists every public field except `statuses`. `docs/reference.md` sends readers to `pydoc` for parameters. The name does not say that leaving out 429 also turns off retries for a 403 read as a `RateLimitError`; only the `should_retry_error` docstring says it.
- Evidence:  `RetryPolicy.__doc__.count("statuses")` prints `0`. With `RetryPolicy(statuses=frozenset({503}))`, `should_retry_error(Response(403, ...), RateLimitError)` prints `False`.
- Fix:       add the entry:

        statuses : `frozenset[int]`
            Statuses repeated, `RETRY_STATUSES` by default. Leaving out 429
            also leaves out every other status read as a `RateLimitError`.

- Trade-off: None. Docstring only; ruff, mypy and full `tests` pass (tested together with retry.policy-01; the two edits do not touch).
- Test:      none; docstring.

## retry.policy-03: Nothing checks that the wait is random below the bound
- Verdict:   confirmed -- both mutations pass the full suite and fail the added line
- Final severity: low
- Where:     `RetryPolicy.next_delay`, line 129
- Type:      test
- Severity:  low
- Problem:   The jitter is documented and keeps many clients from retrying at once. Returning the bound itself passes the whole suite, and so does drawing only from its upper half.
- Evidence:  Mutations 29 and 30 below (`ceiling`, and `uniform(ceiling / 2, ceiling)`) survived the full `tests` folder.
- Fix:       one line in `test_backoff_doubles_up_to_its_ceiling` in `tests/test_execution.py`:

        assert min(waits) < ceiling / 2

- Trade-off: None. A test only; 200 draws all landing in one half has a chance of 2 to the power -200. Passes unchanged and fails on both mutants.
- Test:      the line above.

## Elsewhere
None.

## Mutations
The unmutated copy passed first (414 related, 1603 full).

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 25 | `{408, 429, 500, 502, 503, 504}` to `{429, 500, 502, 503, 504}` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 2 | 25 | `{408, 429, 500, 502, 503, 504}` to `{408, 429, 502, 503, 504}` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 3 | 25 | `{408, 429, 500, 502, 503, 504}` to `{408, 429, 500, 503, 504}` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 4 | 25 | `{408, 429, 500, 502, 503, 504}` to `{408, 429, 500, 502, 503}` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 5 | 25 | `{408, 429, 500, 502, 503, 504}` to `{408, 429, 500, 502, 503, 504, 501}` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 6 | 58 | `= 3` to `= 4` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 7 | 59 | `= 0.5` to `= 1.0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 8 | 60 | `= 30.0` to `= 60.0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 9 | 66 | `self.max_attempts < 1` to `self.max_attempts < 0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 10 | 70 | `not isfinite(wait) or wait < 0` to `wait < 0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 11 | 70 | `not isfinite(wait) or wait < 0` to `not isfinite(wait)` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 12 | 70 | `wait < 0:` to `wait <= 0:` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 13 | 68 | `("base_delay", "max_delay")` to `("base_delay",)` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 14 | 82 | `return response.status_code in self.statuses` to `return response.status_code >= 500` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 15 | 95 | `if self.should_retry(response): return True` to `if False: return True` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 16 | 97 | `response.status_code == 429 or 429 not in self.statuses` to `429 not in self.statuses` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 17 | 97 | `response.status_code == 429 or 429 not in self.statuses` to `response.status_code == 429` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 18 | 99 | `return issubclass(error, RateLimitError)` to `return False` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 19 | 115 | `attempt >= self.max_attempts` to `attempt > self.max_attempts` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 20 | 120 | `requested = response.retry_after` to `requested = None` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 21 | 121 | `if requested is None and self.reset_after` to `if self.reset_after` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 22 | 122 | `requested = self.reset_after(response)` to `requested = None` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 23 | 124 | `max(0.0, requested) if` to `requested if` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 24 | 124 | `requested <= self.max_delay` to `requested < self.max_delay` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 25 | 124 | `if requested <= self.max_delay else None` to `if requested <= self.max_delay else self.max_delay` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 26 | 127 | `min(attempt - 1, 1000)` to `(attempt - 1)` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 27 | 127 | `min(attempt - 1, 1000)` to `min(attempt, 1000)` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 28 | 128 | `min(self.max_delay, self.base_delay * doubled)` to `self.base_delay * doubled` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 29 | 129 | `uniform(0, ceiling)` to `ceiling` | full `tests` | survived | retry.policy-03 |
| 30 | 129 | `uniform(0, ceiling)` to `uniform(ceiling / 2, ceiling)` | full `tests` | survived | retry.policy-03 |
| 31 | 129 | `uniform(0, ceiling)` to `0.0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |

## Considered and kept
- A `RateLimitError` status is repeated even when `should_retry` declines it. It is intended and documented on `should_retry_error`; only its visibility is raised (retry.policy-01).
- `Retry-After` and `reset_after` waits get no jitter: the server named the time.
- A negative wait from `reset_after` becomes 0 and NaN ends the call; both are tested.
- `RETRY_STATUSES` is not exported from `endpoint`. `RetryPolicy().statuses` gives the same set.
- `max_attempts=float("nan")` is accepted and never stops. The type is `int`, so a type checker refuses it.
- `attempt - 1` is capped at 1000 so the product cannot overflow; tested.

## Unproven
None.
