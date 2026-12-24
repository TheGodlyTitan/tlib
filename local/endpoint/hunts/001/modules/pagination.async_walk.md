# Module: pagination.async_walk

- Stage: verified
- File: endpoint/src/endpoint/pagination/async_walk.py

## pagination.async_walk-01: No test checks that an awaited page is fetched only when the loop reaches it

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/pagination/async_walk.py:30-36`. `paginate_async`, lines 30-36
- Files: `endpoint/tests/test_paginate.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`docs/guides/pagination.md` says a walk "requests each one as the loop reaches it". If `paginate_async` fetched one page ahead, a caller who breaks early would send one extra request. All tests still pass with that change. The blocking walk is protected: the same mutation of `walk.py` is caught.

### Evidence

Mutation 8 below: `tests` gives 1603 passed, 1 skipped.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 8 | 31-36 | next page fetched before the current one is yielded | subset, then full `tests` | survived | pagination.async_walk-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/pagination/async_walk.py:29-36`:

```python
    page  = first
    while True:
        yield page
        following = token(page)
        if following is None or following == "":
            return
        guard.admit(following)
        page = await fetch(following)
```

### Context

- **Callers:** `paginate_async` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_paginate.py`, `endpoint/tests/test_twin.py`.

### Fix

Add to `tests/test_paginate.py`:

```python
def test_an_awaited_page_is_fetched_only_when_reached():
    fetched = []

    async def fetch(token):
        fetched.append(token)
        return token

    async def go():
        async for _ in paginate_async(0, {0: 1}.get, fetch):
            break

    asyncio.run(go())
    assert fetched == []
```

**Trade-offs and behavior changes:**

Test only. Checked: `tests`, ruff and mypy pass with it.

### Test

The one above. It fails on the mutant.

### Verified

confirmed -- fetch-ahead passes `tests`; the proposed test passes unchanged and fails under it

## Considered

- A link back to `first` fetches it again, as in `paginate`. The docstring says "raises the same errors", so pagination.walk-01 covers it.
- `token` is called without `await`. The signature types it as a plain function; only `fetch` does I/O.

Every mutation tried is in `../original/modules/pagination.async_walk.md`.

## Minor

- none

## Unproven

- none
