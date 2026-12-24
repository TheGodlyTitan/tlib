# pagination.async_walk
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## pagination.async_walk-01: No test checks that an awaited page is fetched only when the loop reaches it
- Verdict:   confirmed -- fetch-ahead passes `tests`; the proposed test passes unchanged and fails under it
- Final severity: low
- Where:     `paginate_async`, lines 30-36
- Type:      test
- Severity:  low
- Problem:   `docs/guides/pagination.md` says a walk "requests each one as the loop reaches it". If `paginate_async` fetched one page ahead, a caller who breaks early would send one extra request. All tests still pass with that change. The blocking walk is protected: the same mutation of `walk.py` is caught.
- Evidence:  Mutation 8 below: `tests` gives 1603 passed, 1 skipped.
- Fix:       Add to `tests/test_paginate.py`:

  ```python
  def test_an_awaited_page_is_fetched_only_when_reached():
      fetched = []

      async def fetch(token):
          fetched.append(token)
          return token

      async def go():
          async for _ in paginate_async(0, {0: 1}.get, fetch):
              break

      asyncio.run(go())
      assert fetched == []
  ```
- Trade-off: Test only. Checked: `tests`, ruff and mypy pass with it.
- Test:      The one above. It fails on the mutant.

## Elsewhere
None.

## Mutations
"subset" is the tests named paginate, declarations, pages, items, twin, unwrap, response_formats. The unmutated copy passes `tests` (1603 passed, 1 skipped). Runs used `-x` and `faulthandler_timeout=15`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 33 | stop only at `None`, so `""` is followed | subset | caught | - |
| 2 | 33 | `if not following:` | subset, then full `tests` | survived | pagination.walk-02 |
| 3 | 35 | `guard.admit` removed | subset | caught | - (the test hangs and the fault handler ends the run) |
| 4 | 35-36 | `admit` after `fetch` | subset, then full `tests` | survived | pagination.walk-03 |
| 5 | 28 | `PageGuard(PAGE_CEILING)`, limit ignored | subset | caught | - |
| 6 | 22 | default limit 5000 | subset | caught | - |
| 7 | 31 | `first` not yielded | subset | caught | - |
| 8 | 31-36 | next page fetched before the current one is yielded | subset, then full `tests` | survived | pagination.async_walk-01 |

## Considered and kept
- A link back to `first` fetches it again, as in `paginate`. The docstring says "raises the same errors", so pagination.walk-01 covers it.
- `token` is called without `await`. The signature types it as a plain function; only `fetch` does I/O.

## Unproven
None.
