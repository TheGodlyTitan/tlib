---
id: CONTRACT-0056
title: "`should_retry` returning False does not stop a rate limit read from another status"
type: contract
severity: low
status: fixed
where: "src/endpoint/retry/policy.py:76-82"
symbol: "RetryPolicy.should_retry"
files:
  - "src/endpoint/retry/policy.py"
  - "tests/test_rate_retry.py"
depends: []
after: []
known_as:
  - "HUNT-001/retry.policy-01"
question: ""
answer: ""
note: ""
commits:
  - "1e8bb7c6942ae4afe98da62a66d62e5b8a1a77ee"
duplicate_of: ""
---

## Problem

The docstring and `docs/guides/reliability.md` say to override `should_retry` to read an API's own signal, "such as a header saying whether to retry". A "no" from that header stands on a 429, but is ignored where `ERRORS` reads a 403 (or any other status) as a `RateLimitError`. The base method already returns False for 403, so `should_retry_error` cannot tell "no" from "no opinion". The behaviour is described on `should_retry_error`, which the person overriding `should_retry` has no reason to read.

## Evidence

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

## Cause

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

## Context

- **Callers:** `RetryPolicy` is used at `endpoint/src/endpoint/clients/base.py:127`, `endpoint/src/endpoint/clients/options.py:48`, `endpoint/src/endpoint/engine/runtime.py:127`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`.

Legacy HUNT-001/retry.policy-01 · local/endpoint/hunts/001/findings.md:350 · local/endpoint/hunts/001/modules/retry.policy.md:6

`endpoint/src/endpoint/retry/policy.py:76-82`, `endpoint/src/endpoint/retry/policy.py:95-99`. `RetryPolicy.should_retry`, lines 76-82 (with `should_retry_error`, lines 95-99)

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/retry.policy.md:5, trace.md:270. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 1e8bb7c.

## Fix

say so where the override is made (docstring only):

      Override to read an API's own signal, such as a header saying
      whether to retry. `False` does not stop a `RateLimitError` read
      from a status other than 429; override `should_retry_error` too.

**Trade-offs and behavior changes:**

None. Docstring only; ruff, mypy and full `tests` pass. Changing the behaviour instead would need `should_retry` to have a third answer, which is a public interface change.

## Test

none for a docstring. `tests/test_rate_retry.py` already fixes the 429 half (`test_an_apis_own_verdict_on_a_429_still_stands`).

## Verified

confirmed -- 429 takes 1 attempt and 403 takes 3 on 3.12 and 3.14; the docstring is the right size of fix
