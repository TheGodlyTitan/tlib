# operations.item_page
Verdict: minor changes
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

## operations.item_page-01: Nothing type-checks a page whose items may be `None`
- Verdict:   confirmed -- dropping `| None` passes mypy and pyright today and fails them with a nullable page listing
- Final severity: low
- Where:     `ItemPage.items`, line 20
- Type:      test
- Severity:  low
- Problem:   The `| None` in the property is what lets `.items()` accept a page with a null list. Removing it passes the suite, mypy and pyright, though SDKs with such pages would then get type errors.
- Evidence:  Mutation 1 below.
- Fix:       In `tests/typing/accepted.py`, add a page with `books: list[Book] | None` and an `items` property returning it, a listing of it (`sparse`), and `assert_type(library.books.sparse.items(), Iterator[Book])`.
- Trade-off: None. Test file only; mypy and pyright pass with it.
- Test:      With those lines, mutation 1 fails in mypy and pyright.

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 20 | items no longer optional | `pytest -x` (full), mypy, pyright | survived | operations.item_page-01 |
| 2 | 20 | items typed Any | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |
| 3 | 19 | property becomes a method | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |

## Considered and kept
- A protocol with one read-only property, so a dataclass field, a property and a struct field all match.
- Not exported from `endpoint`: an SDK never names it, it only has `items`.
- `| None` on the property: a page with a null list is read as empty (`test_a_null_list_and_an_empty_body_hold_nothing`).

## Unproven
None.
