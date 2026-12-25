---
id: CONTRACT-0052
title: "The docstring does not say that a link back to `first` fetches it again"
type: contract
severity: low
status: fixed
where: "src/endpoint/pagination/walk.py:36-39"
symbol: "paginate"
files:
  - "src/endpoint/pagination/walk.py"
depends: []
after: []
known_as:
  - "HUNT-001/pagination.walk-01"
question: ""
answer: ""
note: ""
commits:
  - "be88314cab6098337c9ca1be574ed28170e84009"
duplicate_of: ""
---

## Problem

The docstring says `PaginationError` is raised "If a page names one already visited". The token of `first` is not known to `paginate`. So when a later page names `first`, it is fetched and yielded a second time, and the error comes one step later. A caller who writes items as they arrive processes them twice. I-030 fixed this for operation walks only; its entry says `paginate` cannot know the first token. `paginate_async` behaves the same and points to this docstring.

## Evidence

Same output on 3.12 and 3.14:

```python
from endpoint import paginate, PaginationError
links = {"a": "b", "b": "a"}          # `first` is page "a"
fetched = []
try:
    for page in paginate("a", links.get, lambda t: fetched.append(t) or t):
        print("yield", page)
except PaginationError as e:
    print(e)
print("fetched", fetched)
```

```
yield a
yield b
yield a
stopped: the API supplied a next page already visited
fetched ['b', 'a']
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/pagination/walk.py:35-40`:

```python

    Raises
    ------
    `PaginationError`
        If a page names one already visited, or more than `limit` exist.

```

## Context

- **Callers:** `paginate` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_declarations.py`, `endpoint/tests/test_paginate.py`, `endpoint/tests/test_twin.py`.

Legacy HUNT-001/pagination.walk-01 · local/endpoint/hunts/001/findings.md:333 · local/endpoint/hunts/001/modules/pagination.walk.md:6

`endpoint/src/endpoint/pagination/walk.py:36-39`. `paginate`, `walk.py` lines 36-39

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/pagination.walk.md:5, trace.md:252. Raised low, verdict confirmed, first check passed, changes src, side effect U-87. Converted scope is historical. Legacy commits be88314.

## Fix

Docstring only. The behavior cannot change without a new parameter, and nothing asks for one.

```
        If a page names one already visited, or more than `limit` exist.
        The token of `first` is not known, so a page that names `first`
        has it fetched once more before the walk stops.
```

**Trade-offs and behavior changes:**

None. No code changes. Tried in a copy: `tests`, ruff, mypy and `lint_docs.py` on the package pass.

## Test

None needed for a docstring.

## Verified

confirmed -- `a` is yielded twice on 3.12 and 3.14 and the docstring does not say so; words only

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. `first` is still yielded twice, and the docstring now says it can be. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
