# adapters.mismatch
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 9 | `Mismatch(ValueError)` becomes `Mismatch(Exception)` | full `tests` (Python 3.14) | survived | Does not matter. `Mismatch` is not exported. It is caught only by name, in `structure.build_union` and `StdlibAdapter.convert`. The only caller of `build_value` outside `structure` is `convert`, so no `Mismatch` reaches code that relies on the base class. |
| 2 | 9 | `Mismatch(ValueError)` becomes `Mismatch(TypeError)` | full `tests` (Python 3.14) | survived | Does not matter, for the same reason as 1. The `except (ValueError, TypeError)` in `build_dataclass` wraps only `kind(**built)`, not the recursive calls. |
| 3 | 9 | `Mismatch = ValueError` added after the class (the two are no longer distinct) | full `tests` (Python 3.14) | survived | Does not matter today. `build_scalar` and `build_dataclass` already turn the `ValueError`s they expect into `Mismatch`, and no test or caller makes another `ValueError` pass through `build_value`. A test would only pin an internal class. |
| 4 | 9 | `__str__` returns `''` (the message is lost) | full `tests` (Python 3.14) | caught (`test_a_value_of_another_shape_is_named`, `test_a_wrong_structure_is_rejected_where_it_is`, among others) | Covered. |

Setup check: the unmutated copy passed (exit 0). A copy with `raise RuntimeError` added to the module failed at import (exit 4). Each run used a copy of the snapshot with `-o "pythonpath=<copy>/src examples tests"`.

## Considered and kept
- A whole module for a two-line class. The owner decided on one class or job per module (known.md). Both `stdlib.py` and `structure.py` import it.
- Not placed in `endpoint.errors` and not an Endpoint error. It is an internal signal: `StdlibAdapter.convert` turns it into `ResponseValidationError` and keeps it as the cause. `build_value` has no other outside caller (grep of `snapshot/src`).
- `ValueError` as the base. Nothing depends on it (mutations 1 and 2). It is the normal base for a bad value, so changing it would be taste.
- The name `Mismatch` without an `Error` suffix. It is private to the package, ruff passes, and the docstring says what it means.
- The docstring says "shape", but `Mismatch` is also raised for a refused `Literal`, enum or date value, or a `__post_init__` refusal. No caller is misled: each raise site writes its own message, and the public error says "does not satisfy".

## Unproven
None.
