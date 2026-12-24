# operations.options
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 30 | `formats` key removed | `tests` (all) | caught |  |
| 2 | 17 | All keys required | `tests` (all), then mypy | caught (mypy) | The type check is the test here: `tests/typing/rejected.py` and the examples fail |

Each run used `-x` on the whole `tests` folder. The unmutated copy passed: 1603 passed, 1 skipped.

## Considered and kept
- It repeats the parameters of `OperationDecorator.__call__`. Python cannot derive one from the other, and `test_operation_options_match_the_general_form` holds them together.

## Unproven
None.
