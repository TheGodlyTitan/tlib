# operations.async_paged_call
Verdict: minor changes
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 43 | items overload list removed | `pytest -x` (full), mypy, pyright | survived | operations.paged_call-04 |
| 2 | 47 | items overload Result[list] removed | `pytest -x` (full), mypy, pyright | caught (pyright) | - |
| 3 | 52 | items overload ItemPage removed | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |
| 4 | 54 | items overload Result[ItemPage] removed | `pytest -x` (full), mypy, pyright | survived | operations.paged_call-01: its test line covers it. |
| 5 | 25 | pages typed Any | `pytest -x` (full), mypy, pyright | caught (pytest, mypy, pyright) | - |
| 6 | 34 | using typed Any | `pytest -x` (full), mypy, pyright | caught (pytest) | - |
| 7 | 23 | call typed Any | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |

## Considered and kept
- `.items()` rejects `Result[Page]` under pyright on 3.13+: fixed by operations.paged_call-01, which owns the change here too.
- `.items()` rejects `| None` pages: fixed by operations.paged_call-02.
- `pages` and `items` docstrings point to `PagedCall`; what they miss is fixed by operations.paged_call-03.
- `__call__` returns `Coroutine[Any, Any, T]`, so a missing `await` is reported (`tests/typing/rejected.py`).

## Unproven
None.
