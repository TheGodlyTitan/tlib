# engine.drivers
Verdict: minor changes
Verified: 2026-12-23, 0 confirmed, 1 revised, 0 rejected

## engine.drivers-01: Nothing checks that a blocking client closes the engine when a step is interrupted
- Verdict:   revised -- the mutant passes the full suite on 3.14 and the test finds it, but then the test run itself never ends
- Final severity: low
- Correction: Run the call on a daemon thread, so a stuck one does not hold up the exit. With this form the mutant gives one ordinary failure after five seconds:
  ```python
  def finishes(call):
      """Return whether `call` ends in time, on a thread that may be left."""
      thread = Thread(target=call, daemon=True)
      thread.start()
      thread.join(5)
      return not thread.is_alive()
  ```
  The end of the test is then `assert finishes(lambda: library.books.get(1))` and `assert caught.type is KeyboardInterrupt`. engine.renewal-01 uses the same helper. Passes on the snapshot on 3.12 and 3.14.
- Where:     `run_sync`, line 58 (`steps.close()`)
- Type:      test
- Severity:  low
- Problem:   A `KeyboardInterrupt` inside `refresh` leaves the engine suspended while it holds the renewal lock. Without `steps.close()` the lock stays held for as long as the traceback lives, and the next call hangs. The awaited twin is covered by the cancellation test; the blocking one is not.
- Evidence:  Replacing `steps.close()` with `pass` in `run_sync` passes all 1603 tests. The same change in `run_async` hangs the suite.
- Fix:       (`Token`, `OK` from `tests/test_renewal.py`; `EXPIRED = Route("GET", "/books/1", 401)`.)
  ```python
  def test_an_interrupted_renewal_releases_the_lock():
      class Interrupted(Token):
          def refresh(self, response):
              if not self.refused:
                  self.refused.append(response)
                  raise KeyboardInterrupt
              return super().refresh(response)

      library = BLOCKING.library(
          BLOCKING.mock(EXPIRED, EXPIRED, OK), {"auth": Interrupted()},
      )
      # `caught` keeps the traceback alive.
      with pytest.raises(KeyboardInterrupt) as caught:
          library.books.get(1)
      pool = ThreadPoolExecutor(1)
      assert pool.submit(library.books.get, 1).result(timeout=5).id == 1
      assert caught.type is KeyboardInterrupt
      pool.shutdown()
  ```
  Passes on the snapshot; hangs or fails on the mutant.
- Trade-off: On a regression the test run does not exit, because the stuck thread is joined at exit. A new test only.
- Test:      The one above.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 37 | `run_sync` raises instead of throwing into the engine | tests (all) | caught | - |
| 2 | 44 | `run_sync` leaves the stream open | tests (all) | caught | - |
| 3 | 74 | `run_async` leaves the stream open | tests (all) | caught | - |
| 4 | 66 | `run_async` throws `BaseException` into the engine | tests (all) | survived | Same behaviour: the engine catches no `BaseException`, so it leaves at once either way |
| 5 | 43 | `run_sync` does not close the engine | tests (all) | survived | drivers-01 |
| 6 | 74 | `run_async` does not close the engine | tests (all) | caught (suite hangs) | - |

## Considered and kept
- The two drivers repeat each other. Merging them needs one of them to fake the other's `await`.
- Cancelling while a rejected stream is being read leaves `value` as the coroutine, so the driver closes nothing. `AsyncStream.__aiter__` closes it: a script cancelling there saw the body closed.

## Unproven
None.
