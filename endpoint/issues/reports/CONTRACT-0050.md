---
id: CONTRACT-0050
title: "`pages` does not say a failing `next_page` raises `PaginationError`"
type: contract
severity: low
status: fixed
where: "src/endpoint/operations/paged_call.py:26-33"
symbol: "PagedCall.pages"
files:
  - "src/endpoint/operations/paged_call.py"
depends: []
after: []
known_as:
  - "HUNT-001/operations.paged_call-03"
question: ""
answer: ""
note: ""
commits:
  - "fb9e64919ae00a03add75dfdff1a3bf5a16d0335"
duplicate_of: ""
---

## Problem

Entry errors.pagination-E1 (this fault), confirmed. The docstring names two causes. `page_calls` also raises it when `next_page` raises, returns the wrong type or returns text that is not a URL. `AsyncPagedCall.pages` and `items` point here.

## Evidence

`operations/base.py` `read_next`; `tests/test_pages.py::test_a_next_page_that_cannot_be_read_names_the_operation` passes for `KeyError`, a bad URL and `5`. `docs/guides/pagination.md` ("Stopping") lists them.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/operations/paged_call.py:25-34`:

```python

        Raises
        ------
        `DefinitionError`
            If the operation declares no `next_page`.
        `PaginationError`
            If a page names one already visited, or the operation's
            `page_limit` is reached.
        """
        ...
```

## Context

- **Callers:** `PagedCall` is used at `endpoint/src/endpoint/operations/blocking.py:43`, `endpoint/src/endpoint/operations/blocking.py:67`, `endpoint/src/endpoint/operations/declared.py:58`, `endpoint/src/endpoint/operations/declared.py:63`, `endpoint/src/endpoint/operations/paged_call.py:51`, `endpoint/src/endpoint/operations/paged_call.py:55`, `endpoint/src/endpoint/operations/paged_call.py:60`, `endpoint/src/endpoint/operations/paged_call.py:64`. Found by searching for the name.
- **Same fault elsewhere:** also reported as errors.pagination-E1, below.

**errors.pagination-E1, seen from `errors.pagination`: `PagedCall.pages` does not say a failing `next_page` raises `PaginationError`**

The public docstring of `PagedCall.pages` lists two causes of `PaginationError`: a repeated page and `page_limit`. There is a third: `next_page` raises, returns the wrong type, or returns a bad URL. `AsyncPagedCall.pages` and `items` point to this docstring, so a reader of a hover does not learn it. `operations/base.py` (`page_calls`), `errors/pagination.py`, `docs/guides/pagination.md` and `CHANGELOG.md` all name it. It looks left over from the I-031 fix.

Verdict: confirmed -- a failing `next_page` raises `PaginationError` on 3.12 and 3.14, and the docstring does not say so; already covered

`operations/paged_call.py` lines 29-31: "If a page names one already visited, or the operation's `page_limit` is reached." Script, same output on 3.12 and 3.14:

    from endpoint import Client, Namespace, namespace, operation
    from endpoint.testing import MockTransport, Route

    def next_page(page, sent):
        return {"after": page["next"]}

    class Items(Namespace):
        @operation.get("/items", next_page=next_page)
        def linked(self, after: str | None = None) -> dict: ...

    class Api(Client):
        HOST = "https://api.test"
        @namespace(path="")
        def items(self) -> Items: ...

    t = MockTransport()
    t.script(Route.json("GET", "/items", {}))
    try:
        list(Api(transport=t).items.linked.pages())
    except Exception as e:
        print("pages():", type(e).__name__, e)

Output: `pages(): PaginationError 'Items.linked' could not read its next page: KeyError`

Suggested text: "If `next_page` fails or returns something else, a page names one already visited, or the operation's `page_limit` is reached." This is a docstring only change, so no test was run for it.

Legacy HUNT-001/operations.paged_call-03 · local/endpoint/hunts/001/findings.md:326 · local/endpoint/hunts/001/modules/operations.paged_call.md:246

`endpoint/src/endpoint/operations/paged_call.py:26-33`. `PagedCall.pages` docstring, lines 26-33

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/operations.paged_call.md:76, trace.md:245. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits fb9e649.

## Fix

Replace the `PaginationError` entry:

      `PaginationError`
          If `next_page` fails or returns something else, a page names
          one already visited, or the operation's `page_limit` is
          reached.

**Trade-offs and behavior changes:**

None. A docstring only.

## Test

None needed: the behaviour is tested.

## Verified

confirmed -- `read_next` raises `PaginationError` for both causes and the docstring names neither; covers errors.pagination-E1 (this fault)
