# pagination.walk
Verdict: minor changes
Verified: 2026-12-23, 3 confirmed, 0 revised, 0 rejected

## pagination.walk-01: The docstring does not say that a link back to `first` fetches it again
- Verdict:   confirmed -- `a` is yielded twice on 3.12 and 3.14 and the docstring does not say so; words only
- Final severity: low
- Where:     `paginate`, `walk.py` lines 36-39
- Type:      contract
- Severity:  low
- Problem:   The docstring says `PaginationError` is raised "If a page names one already visited". The token of `first` is not known to `paginate`. So when a later page names `first`, it is fetched and yielded a second time, and the error comes one step later. A caller who writes items as they arrive processes them twice. I-030 fixed this for operation walks only; its entry says `paginate` cannot know the first token. `paginate_async` behaves the same and points to this docstring.
- Evidence:  Same output on 3.12 and 3.14:

  ```python
  from endpoint import paginate, PaginationError
  links = {"a": "b", "b": "a"}          # `first` is page "a"
  fetched = []
  try:
      for page in paginate("a", links.get, lambda t: fetched.append(t) or t):
          print("yield", page)
  except PaginationError as e:
      print(e)
  print("fetched", fetched)
  ```

  ```
  yield a
  yield b
  yield a
  stopped: the API supplied a next page already visited
  fetched ['b', 'a']
  ```
- Fix:       Docstring only. The behavior cannot change without a new parameter, and nothing asks for one.

  ```
          If a page names one already visited, or more than `limit` exist.
          The token of `first` is not known, so a page that names `first`
          has it fetched once more before the walk stops.
  ```
- Trade-off: None. No code changes. Tried in a copy: `tests`, ruff, mypy and `lint_docs.py` on the package pass.
- Test:      None needed for a docstring.

## pagination.walk-02: No test follows a token of `0`
- Verdict:   confirmed -- `if not following` passes `tests` in both walkers; the test catches both
- Final severity: low
- Where:     `paginate` line 56; `paginate_async` line 33
- Type:      test
- Severity:  low
- Problem:   `0` is a real token, for example a page index or offset. Only `None` and `""` end a walk. If the check became `if not following:`, a walk would stop early with no error and lose pages. All tests still pass with that change, in either module.
- Evidence:  Mutation 2 here and mutation 2 in `async_walk`: `tests` gives 1603 passed, 1 skipped.
- Fix:       In `tests/test_paginate.py`, let the fixture expose its fetches (`fetched = run.fetched = []` in place of `fetched = []`) and add:

  ```python
  def test_a_token_of_zero_is_followed(walk):
      with pytest.raises(PaginationError, match="already visited"):
          walk({0: 0})
      assert walk.fetched == [0]
  ```
- Trade-off: Test only. Checked: `tests`, ruff and mypy pass with it.
- Test:      The one above. It fails on the mutant in the blocking and the awaited run.

## pagination.walk-03: No test checks that a refused page is never requested
- Verdict:   confirmed -- swapping `admit` and `fetch` passes `tests` in both walkers; the test catches both
- Final severity: low
- Where:     `paginate` lines 58-59; `paginate_async` lines 35-36
- Type:      test
- Severity:  low
- Problem:   `guard.admit` must run before `fetch`. If the two lines are swapped, a walk sends one request past `limit`, and requests a repeated page again. All tests still pass, in either module. The error is raised either way, and no test looks at what was fetched when it is.
- Evidence:  Mutation 4 here and mutation 4 in `async_walk`: `tests` gives 1603 passed, 1 skipped.
- Fix:       With the fixture change from pagination.walk-02, add:

  ```python
  def test_a_refused_page_is_not_fetched(walk):
      with pytest.raises(PaginationError, match="after 2 page"):
          walk({0: 1, 1: 2}, limit=2)
      assert walk.fetched == [1]
  ```
- Trade-off: Test only. Depends on the fixture line in pagination.walk-02. Checked: `tests`, ruff and mypy pass with it.
- Test:      The one above. It fails on the swapped lines in the blocking and the awaited run.

## Elsewhere
None.

## Mutations
"subset" is the tests named paginate, declarations, pages, items, twin, unwrap, response_formats. The unmutated copy passes `tests` (1603 passed, 1 skipped). Runs used `-x` and `faulthandler_timeout=15`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 56 | stop only at `None`, so `""` is followed | subset | caught | - |
| 2 | 56 | `if not following:` | subset, then full `tests` | survived | pagination.walk-02 |
| 3 | 58 | `guard.admit` removed | subset | caught | - (the test hangs and the fault handler ends the run) |
| 4 | 58-59 | `admit` after `fetch` | subset, then full `tests` | survived | pagination.walk-03 |
| 5 | 51 | `PageGuard(PAGE_CEILING)`, limit ignored | subset | caught | - |
| 6 | 22 | default limit 5000 | subset | caught | - |
| 7 | 54 | `first` not yielded | subset | caught | - |
| 8 | 54-59 | next page fetched before the current one is yielded | subset | caught | - |

## Considered and kept
- An error from `token` or `fetch` is not wrapped. Both are the caller's own functions, called in the caller's loop. The docstring promises `PaginationError` only for a repeated page or the limit.
- The loop is written twice, here and in `async_walk`, and the end test a third time in `operations/base.py`. One must await and one must not, and the shared part is one line.
- `first` stays referenced for the whole walk, since it is a parameter. That is one page.

## Unproven
None.
