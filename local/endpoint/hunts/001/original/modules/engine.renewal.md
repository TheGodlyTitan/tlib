# engine.renewal
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 1 revised, 0 rejected

## engine.renewal-01: Nothing checks renewal nested through a second client
- Verdict:   revised -- the mutant passes the full suite on 3.14 and the test finds it, but then the test run itself never ends
- Final severity: low
- Correction: Use the `finishes` helper of engine.drivers-01 instead of the pool. The mutant then gives one ordinary failure:
  ```python
  def call():
      with pytest.raises(AuthenticationError):
          first.books.get(1)
  assert finishes(call)
  ```
  Passes on the snapshot on 3.12 and 3.14.
- Where:     `Renewal.renew`, line 66 (`(*renewing, self)`)
- Type:      test
- Severity:  low
- Problem:   If client A's `refresh` calls client B, and B's calls A, keeping the outer entries is what stops A waiting for itself. It can be lost with no test failing, and the result is a hang.
- Evidence:  Mutation `RENEWING.set((self,))` passes all 1603 tests.
- Fix:       (`Token` from `tests/test_renewal.py`; `EXPIRED = Route("GET", "/books/1", 401)`.)
  ```python
  def test_two_clients_renewing_through_each_other_do_not_hang():
      class Through(Token):
          def refresh(self, response):
              return self.other.request("GET", "/books/1", Response) is not None

      a, b = Through(), Through()
      first, second = (
          BLOCKING.library(BLOCKING.mock(routes=[EXPIRED]), {"auth": auth})
          for auth in (a, b)
      )
      a.other, b.other = second, first
      pool = ThreadPoolExecutor(1)
      with pytest.raises(AuthenticationError):
          pool.submit(first.books.get, 1).result(timeout=5)
      pool.shutdown(wait=False)
  ```
  Passes on the snapshot; hangs on the mutant.
- Trade-off: On a regression the test run does not exit, because the stuck thread is joined at exit. A new test only.
- Test:      The one above.

## Elsewhere
### engine.renewal-E1: A `TransportError` from `refresh` is retried and need not reach the caller
- Verdict:   confirmed -- `refresh` raised, the call was repeated and returned `{}`, on 3.12 and 3.14. No finding in auth.renewable covers it, so this entry owns the docstring change
- Final severity: low
- Correction: In `RenewableAuth.refresh`, replace "Whatever it raises reaches the caller." with:
  ```
  What it raises reaches the caller, but a `TransportError` counts as a failed attempt, which a retry policy may repeat.
  ```
- Module:    auth.renewable
- Severity:  low
- Problem:   `RenewableAuth.refresh` says "Whatever it raises reaches the caller." A `TransportError` (a token endpoint called through an Endpoint client) is caught by `open_attempts` like any failed attempt: with a retry policy the call is repeated, `refresh` runs again, and the error is lost if that works. Retrying is reasonable, so the docstring is what to change: say that a `TransportError` counts as a failed attempt.
- Evidence:  `refresh` raises `TransportError` the first time only; `retry=RetryPolicy(base_delay=0)`; 401 until the token changes:
  ```
  refresh raised, call returned {} refreshes 2
  ```

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 62 | no check for a nested renewal | tests (all) | caught (suite hangs) | - |
| 2 | 68 | ignore `seen` | tests (all) | caught | - |
| 3 | 72 | do not close the coroutine | tests (all) | caught | - |
| 4 | 78 | never raise `count` | tests (all) | caught | - |
| 5 | 79 | always return True | tests (all) | caught | - |
| 6 | 81 | do not reset `RENEWING` | tests (all) | caught | - |
| 7 | 82 | do not release the lock | tests (all) | caught (suite hangs) | - |
| 8 | 66 | forget outer renewals | tests (all) | survived | renewal-01 |
| 9 | 71 | never detect a coroutine | tests (all) | caught | - |

## Considered and kept
- Cancellation while waiting for the lock or inside `refresh` releases the lock (`steps.close()` runs the `finally`; covered by the tasks test).
- When `refresh` returns False or raises, each waiting call runs it again, one at a time. A failure is not shared on purpose: the next try may work.
- `refresh` calling its own client from a new thread would hang, as a thread does not inherit `RENEWING`. The docstring covers calls `refresh` makes itself.
- A task started inside `refresh` inherits `RENEWING` and never renews. No such use exists.
- A blocking client only spots coroutines, not other awaitables. `refresh` with another awaitable in blocking code has no real case.
- `lock: Any` holds a `threading.Lock` or `asyncio.Lock`; the engine only yields its `acquire`. The wrong kind for a client is chosen nowhere (`clients/base.py` picks by mode).

## Unproven
None.
