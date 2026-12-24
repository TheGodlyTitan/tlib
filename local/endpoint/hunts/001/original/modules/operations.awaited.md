# operations.awaited
Verdict: minor changes
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 64 | unreadable stream left open | `pytest -x` (full) | caught (pytest) | - |
| 2 | 51 | no update_wrapper | `pytest -x` (full) | survived | operations.blocking-01: its test covers both modes. |
| 3 | 53 | items is pages | `pytest -x` (full) | caught (pytest) | - |
| 4 | 69 | using ignores the format | `pytest -x` (full) | caught (pytest) | - |
| 5 | 74 | walk prepares lazily | `pytest -x` (full) | caught (pytest) | - |
| 6 | 89 | pages not unwrapped | `pytest -x` (full) | caught (pytest) | - |
| 7 | 91 | next_page given unwrapped page | `pytest -x` (full) | caught (pytest) | - |
| 8 | 48 | call not unwrapped | `pytest -x` (full) | caught (pytest) | - |
| 9 | 62 | no handling of decode error | `pytest -x` (full) | caught (pytest) | - |

## Considered and kept
- `bound_call` reports a signature with `self`. Fixed by operations.blocking-01, which owns the change to this module too.
- `walk_items` is a generator expression, so `walk` still runs, and checks the arguments, when `items()` is called.
- `walk` is a plain method that returns an async iterator: the request plan needs no `await`.
- `send` awaits `reply.close()` only for an `AsyncStream`, the one reply that holds a connection here.

## Unproven
None.
