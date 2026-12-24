# retry.budget
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## retry.budget-01: Ten successes do not earn back one retry
- Verdict:   confirmed -- 0.9999999999999999 and False on 3.12 and 3.14; with the fix the tenth success buys a retry
- Final severity: low
- Where:     `RetryBudget.spend`, line 48 (with `earn`, line 56)
- Type:      bug
- Severity:  low
- Problem:   `refill=0.1` is the default. Ten floats of 0.1 add up to 0.9999999999999999, and `spend` asks for `tokens < 1`. A drained budget needs 11 successes for one retry, not 10. Anyone who uses the default budget meets this after an outage.
- Evidence:  Script (Python 3.12 and 3.14):

        from endpoint import RetryBudget
        b = RetryBudget()
        while b.spend(): pass
        for _ in range(10): b.earn()
        print("after 10 successes:", b.tokens, b.spend())

    Output: `after 10 successes: 0.9999999999999999 False`
- Fix:       allow for the rounding in `spend`:

        with self._lock:
            # Earned fractions can add up to just under 1.
            if self.tokens < 1 - 1e-9:
                return False
            self.tokens = max(0.0, self.tokens - 1)
            return True

    Tested alone: full `tests` pass on 3.12 (1601 passed, 3 skipped) and 3.14 (1603 passed, 1 skipped); ruff and mypy pass.
- Trade-off: A balance within 1e-9 below 1 now buys a retry, including a `capacity` in that range. `tokens` stops at 0.0 and never goes slightly negative. `spend` on 3.14: 319 ns before, 300 ns after (noise), and it runs only when a retry is about to happen.
- Test:

        def test_ten_successes_earn_one_retry():
            budget = RetryBudget()
            while budget.spend():
                pass
            for _ in range(10):
                budget.earn()
            assert budget.spend()
            assert not budget.spend()
            assert budget.tokens >= 0

    It fails on the unchanged module and passes with the fix.

## retry.budget-02: Nothing checks that a capacity or refill of zero is accepted
- Verdict:   confirmed -- `value > 0` passes the full suite and fails the test
- Final severity: low
- Where:     `RetryBudget.__init__`, line 35
- Type:      test
- Severity:  low
- Problem:   The docstring refuses only negative, infinite and NaN values, so 0 is allowed (`capacity=0` turns retries off, `refill=0` never earns). Changing `value >= 0` to `value > 0` passes the whole suite.
- Evidence:  Mutation 5 below survived the full `tests` folder.
- Fix:       add the test; no source change.
- Trade-off: None. A test only; checked that it passes on the unchanged module and fails on the mutant.
- Test:

        def test_a_budget_may_be_empty_or_earn_nothing():
            assert not RetryBudget(capacity=0).spend()
            assert RetryBudget(refill=0).refill == 0

## retry.budget-03: Nothing checks that threads sharing a budget cannot overspend it
- Verdict:   confirmed -- the suite passes without the lock and the test fails
- Final severity: low
- Where:     `RetryBudget.spend`, line 47; `_lock`, line 43
- Type:      test
- Severity:  low
- Problem:   The class is made to be shared by many calls and clients, and the lock is what keeps one token from being spent twice. Removing the lock passes the whole suite.
- Evidence:  Mutation 13 below (lock replaced by `contextlib.nullcontext()`) survived the full `tests` folder.
- Fix:       add the test; no source change.
- Trade-off: None. A test only; it sleeps about 40 ms. It passes on the unchanged module and fails without the lock. It relies on `tokens` staying a plain attribute that a subclass can turn into a property.
- Test:

        def test_a_budget_shared_by_threads_gives_each_token_once():
            class Slow(RetryBudget):
                @property
                def tokens(self):
                    time.sleep(0.01)
                    return self.held

                @tokens.setter
                def tokens(self, value):
                    self.held = value

            budget = Slow(capacity=1)
            given:  list[bool] = []
            threads = [
                Thread(target=lambda: given.append(budget.spend())) for _ in range(4)
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            assert sum(given) == 1

## Elsewhere
None.

## Mutations
The unmutated copy passed first (414 related, 1603 full).

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 33 | `capacity: float = 10.0` to `capacity: float = 11.0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 2 | 33 | `refill: float = 0.1` to `refill: float = 0.2` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 3 | 35 | `isfinite(value) and value >= 0` to `value >= 0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 4 | 35 | `isfinite(value) and value >= 0` to `isfinite(value)` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 5 | 35 | `value >= 0):` to `value > 0):` | full `tests` | survived | retry.budget-02 |
| 6 | 42 | `self.tokens = capacity` to `self.tokens = 0.0` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 7 | 48 | `if self.tokens < 1:` to `if self.tokens <= 0:` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 8 | 48 | `if self.tokens < 1:` to `if self.tokens <= 1:` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 9 | 50 | `self.tokens -= 1` to `pass` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 10 | 49 | `return False` to `return True` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 11 | 56 | `min(self.capacity, self.tokens + self.refill)` to `self.tokens + self.refill` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 12 | 56 | `self.tokens + self.refill)` to `self.tokens + 1)` | execution, reliability, rate_retry, properties, failures, settings | caught | - |
| 13 | 43 | `self._lock = Lock()` to `self._lock = __import__('contextlib').nullcontext()` | full `tests` | survived | retry.budget-03 |

## Considered and kept
- `capacity`, `refill` and `tokens` are public and writable. Tests and callers read `tokens`; nothing shows a caller writing them.
- A value that is not a number raises `TypeError` from `isfinite`, not `ConfigurationError`. The signature says `float`.
- The `Lock` makes a budget, and a policy holding one, impossible to deep-copy or pickle. No caller in `src`, `tests` or `examples` does either; a copy of a shared limit would also defeat it.
- A `threading.Lock` in async code: it is held for a few instructions and never across an `await`.

## Unproven
None.
