# messages.result
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
None.

## Mutations
Run on a copy of `src` with `pytest -q -p no:cacheprovider -o "pythonpath=<copy> examples tests" tests` (Python 3.14). The `-o` is needed: `pythonpath = ["src", ...]` in pyproject beats `PYTHONPATH`, so without it the mutants are never imported. The unmutated copy passed (1603 passed, 1 skipped), and `endpoint.__file__` pointed into the copy.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 24 | Add `raise RuntimeError` to the class body (check that the copy is the code under test) | tests | caught (exit 4, import fails) | Sanity check |
| 2 | 14 | Remove `frozen=True` | tests | survived | A declaration, the same as on the other value types here. No caller assigns to a `Result`. A test would only restate the decorator. |
| 3 | 14 | Remove `slots=True` | tests | survived | Memory layout only. No behaviour that a caller relies on. |
| 4 | 14 | Add `eq=False` | tests | survived | No code in `src`, `tests` or `examples` compares two `Result` objects, and the docstring does not promise equality. |
| 5 | 23-24 | Swap the order of `value` and `response` | tests | caught (13 failed) | |
| 6 | 23 | Leave `value` out of the `repr` | tests | survived | Cosmetic. |

## Considered and kept
- `Response` is imported only under `TYPE_CHECKING`, so `typing.get_type_hints(Result)` raises `NameError`. Nothing resolves these hints: `engine/responses.py` `decode_body` matches `get_origin(plain) is Result` and builds it directly, before any adapter. This is how the package imports annotation-only names.
- `hash(Result(1, response))` raises `TypeError: unhashable type: 'Headers'`, although the class is a frozen dataclass. The cause is `Response`, which is unhashable itself, and `value` is often unhashable too. No caller hashes either.
- Setting a name that is not a field (`result.other = 2`) raises `TypeError` from `super()` instead of `FrozenInstanceError`, on 3.12 and 3.14. This is CPython's behaviour for `frozen=True, slots=True`. The assignment is still refused.
- `Result[int](1, response)`, `==`, `pickle`, `deepcopy` and `dataclasses.replace` all work on 3.12 and 3.14 (script run).
- The module has no docstring. The import standard marks it optional, and the class docstring says what the module holds.
- `check_response` refuses a bare `Result` but accepts `Result[Result]`. Nobody would write that, and the check is in `engine.responses`, so it is not recorded as a problem.

## Unproven
None.
