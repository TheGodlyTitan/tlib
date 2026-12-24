# Module: operations.item_page

- Stage: verified
- File: endpoint/src/endpoint/operations/item_page.py

## operations.item_page-01: Nothing type-checks a page whose items may be `None`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/operations/item_page.py:20`. `ItemPage.items`, line 20
- Files: `endpoint/tests/typing/accepted.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The `| None` in the property is what lets `.items()` accept a page with a null list. Removing it passes the suite, mypy and pyright, though SDKs with such pages would then get type errors.

### Evidence

Mutation 1 below.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 20 | items no longer optional | `pytest -x` (full), mypy, pyright | survived | operations.item_page-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/operations/item_page.py:19-21`:

```python
    @property
    def items(self) -> Iterable[ItemT] | None:
        """Return this page's items, in order."""
```

### Context

- **Callers:** `ItemPage` is used at `endpoint/src/endpoint/operations/async_paged_call.py:52`, `endpoint/src/endpoint/operations/async_paged_call.py:56`, `endpoint/src/endpoint/operations/paged_call.py:60`, `endpoint/src/endpoint/operations/paged_call.py:64`. Found by searching for the name.

### Fix

In `tests/typing/accepted.py`, add a page with `books: list[Book] | None` and an `items` property returning it, a listing of it (`sparse`), and `assert_type(library.books.sparse.items(), Iterator[Book])`.

**Trade-offs and behavior changes:**

None. Test file only; mypy and pyright pass with it.

### Test

With those lines, mutation 1 fails in mypy and pyright.

### Verified

confirmed -- dropping `| None` passes mypy and pyright today and fails them with a nullable page listing

## Considered

- A protocol with one read-only property, so a dataclass field, a property and a struct field all match.
- Not exported from `endpoint`: an SDK never names it, it only has `items`.
- `| None` on the property: a page with a null list is read as empty (`test_a_null_list_and_an_empty_body_hold_nothing`).

Every mutation tried is in `../original/modules/operations.item_page.md`.

## Minor

- none

## Unproven

- none
