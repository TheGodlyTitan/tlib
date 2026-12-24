# operations.plan
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 56 | `status` ignored | `tests` (all) | caught |  |
| 2 | 58 | Only 200 accepted | `tests` (all) | caught |  |

Each run used `-x` on the whole `tests` folder. The unmutated copy passed: 1603 passed, 1 skipped.

## Considered and kept
- `Runtime.plans` stores these untyped, on purpose (import loop).

## Unproven
None.
