---
id: CONTRACT-0077
title: "The `paginate` docstring promises a stop that does not always come"
type: contract
severity: low
status: fixed
where: "src/endpoint/pagination/walk.py:40-41"
symbol: "paginate"
files:
  - "src/endpoint/pagination/walk.py"
depends: []
after: []
known_as:
  - "HUNT-002/pagination.walk-01"
question: ""
answer: ""
note: ""
commits:
  - "e1d360c33bfc5b33e1f4166215b5c77d1c400021"
duplicate_of: ""
---

## Problem

Known as U-87. The docstring says a page naming `first` has it fetched once more before the walk stops. With `limit` reached first it is not fetched, and if the fetched page names something new the walk goes on.

- **Actual:** `limit=2` stops without fetching `a`; a refetched `a` with a new token ends with no error.
- **Expected:** Words that hold: `first` is not recognised, so it can be fetched and yielded again (`walk.py:40-41`).
- **Who meets it:** A reader relying on the sentence to catch a loop back to `first`. Wording only.

## Evidence

```python
from endpoint import PaginationError, paginate

def walk(links, limit=1000):
    fetched, got = [], []
    def fetch(token):
        fetched.append(token)
        return "a2" if token == "a" else token   # `a` now names a new page
    try:
        for page in paginate("a", links.get, fetch, limit):
            got.append(page)
        end = "no error"
    except PaginationError as error:
        end = str(error)
    print(limit, got, fetched, "|", end)

walk({"a": "b", "b": "a"}, limit=2)
walk({"a": "b", "b": "a"})
```

```text
2 ['a', 'b'] ['b'] | stopped after 2 page(s): the API is still supplying a next page
1000 ['a', 'b', 'a2'] ['b', 'a'] | no error
```

Run on Python 3.12.10 and 3.14.3 with httpx2 2.18.1; the output is the same on both.

## Cause

`PageGuard` never learns the token of `first` (`walk.py:54-62`), so `a` is just a new token: the limit is checked before it is fetched, and afterwards only repeats of known tokens stop the walk.

## Context

- **Callers:** `paginate` is public; nothing in the package calls it.
- **Same fault elsewhere:** `paginate_async` behaves the same (run) and points to this docstring, so one edit covers both.
- **Must keep working:** `endpoint/tests/test_paginate.py`; the twin test compares the generated sources.
- **Useful:** Written by hunt 001, pagination.walk-01.

Legacy HUNT-002/pagination.walk-01 · local/endpoint/hunts/002/findings.md:131 · local/endpoint/hunts/002/modules/pagination.walk.md:6

`endpoint/src/endpoint/pagination/walk.py:40-41`, `paginate`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits e1d360c.

HUNT-001/U-87 · remaining.md:290 · **U-87**, `pagination.walk`: The `paginate` docstring says a first page named again is fetched once more before the walk stops; with a `limit` reached first it is not fetched, and if it then hands out a new token the walk carries on without an error. From pagination.walk-01.

## Fix

Say only what holds.

```python
        If a page names one already visited, or more than `limit` exist.
        The token of `first` is not known, so a page that names `first`
        is followed like any other, and `first` can be yielded twice.
```

- **Tried:** No, words only.
- **Behavior changes:** none
- **Trade-offs:** none
- **Rejected:** A new parameter for the first token: nothing asks for it.

## Test

None: words only.

## Verified

Ran the script on 3.12 and 3.14, and `paginate_async` with the same links: it yields `a`, `b`, `a2`. The proposed words match both.
