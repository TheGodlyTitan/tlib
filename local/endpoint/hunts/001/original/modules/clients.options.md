# clients.options
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
Unmutated copy: 1603 passed, 1 skipped, and mypy clean.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 61 | 24 | `total=True` | tests, mypy | caught (by mypy, 27 errors; pytest alone passes) | |
| 62 | 44 | `timeout` narrowed to `int` | tests | caught | |
| 63 | 48 | `retry` key removed | tests | caught | |

## Considered and kept
- `auth` and `bound` are left out. The docstring gives the reason, and `examples/scrydex` passes both itself.
- A constructor that sets `headers=` itself would collide with the same key in `options`. `examples/nws/client.py` merges into `options` first, which works.
- `transport: Any`, matching the constructor, which serves both modes.

## Unproven
None.
