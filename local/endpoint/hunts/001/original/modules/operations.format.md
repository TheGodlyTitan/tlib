# operations.format
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 10 | Not frozen (unhashable) | `tests` (all) | caught |  |
| 2 | 10 | Mutable but hashable | `tests` (all) | survived | Only mutability changes; hashing is what matters and row 1 covers it |

Each run used `-x` on the whole `tests` folder. The unmutated copy passed: 1603 passed, 1 skipped.

## Considered and kept
- `model: type[T]` makes mypy refuse `Format(..., Dog | Cat)`, though `response=` takes a union. No caller lists a union format, and `Any` would lose the type `.using` returns. PEP 747 is the real answer (see I-054).
- `frozen=True` is needed: a `Format` is a key in `others`.

## Unproven
None.
