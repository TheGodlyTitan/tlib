# pagination.guard
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
"subset" is the tests named paginate, declarations, pages, items, twin, unwrap, response_formats. The unmutated copy passes `tests` (1603 passed, 1 skipped). Runs used `-x` and `faulthandler_timeout=15`.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 46 | `>` to `>=` | subset | caught | - |
| 2 | 25 | `pages` starts at 0 | subset | caught | - |
| 3 | 45 | `pages` never counted | subset | caught | - |
| 4 | 40 | no revisit check | subset | caught | - |
| 5 | 44 | `admit` does not record the token | subset | caught | - |
| 6 | 30 | `start` records nothing | subset | caught | - |
| 7 | 16 | `PAGE_CEILING = 1001` | subset | caught | - |
| 8 | 24 | limit argument ignored | subset | caught | - |

## Considered and kept
- `limit` below 1 is not refused. The first page is in hand before the guard is asked, so `limit=0` acts as `limit=1`: one page, then the error only if another follows. No caller passes it, and it stops a walk rather than lengthening it.
- The two messages do not name the operation, while the other walk errors in `operations/base.py` do. The guard also serves `paginate`, which has no operation, and the traceback shows the loop.
- A token is stored before the ceiling is checked. A refused walk is over, so this has no effect.
- `start` is used only by operation walks. `paginate` does not know the first token (see pagination.walk-01).

## Unproven
None.
