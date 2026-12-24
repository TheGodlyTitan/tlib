# errors.pagination
Verdict: sound
Verified: 2026-12-23, 1 confirmed, 0 revised, 0 rejected

None.

## Elsewhere
### errors.pagination-E1: `PagedCall.pages` does not say a failing `next_page` raises `PaginationError`
- Verdict:   confirmed -- a failing `next_page` raises `PaginationError` on 3.12 and 3.14, and the docstring does not say so; already covered
- Final severity: low
- Owner: operations.paged_call-03
- Module:    operations.paged_call
- Severity:  low
- Problem:   The public docstring of `PagedCall.pages` lists two causes of `PaginationError`: a repeated page and `page_limit`. There is a third: `next_page` raises, returns the wrong type, or returns a bad URL. `AsyncPagedCall.pages` and `items` point to this docstring, so a reader of a hover does not learn it. `operations/base.py` (`page_calls`), `errors/pagination.py`, `docs/guides/pagination.md` and `CHANGELOG.md` all name it. It looks left over from the I-031 fix.
- Evidence:  `operations/paged_call.py` lines 29-31: "If a page names one already visited, or the operation's `page_limit` is reached." Script, same output on 3.12 and 3.14:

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

## Mutations
The unmutated copy passed the full `tests` folder first: 1603 passed, 1 skipped (Python 3.14). Each mutant imported from its own copy.

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 11 | Base `EndpointError` changed to `Exception` | full `tests` | caught by `test_public_interface.py` | |
| 2 | 11 | Added `ValueError` as a second base | full `tests` | caught by `test_public_interface.py` | |
| 3 | 7 | Removed `"PaginationError"` from `__all__` | full `tests` | survived | Does not matter. `errors/__init__.py` imports the name explicitly and nothing star-imports this submodule. |

## Considered and kept
- `paginate()` and `paginate_async()` let an error from `token` escape as it is (`paginate({}, lambda p: p["next"], ...)` raises `KeyError: 'next'`), although the class says it is raised "when what follows a page cannot be read". Kept: that sentence is true of operation walks, where I-031 put the wrapping into `read_next`. The `paginate` docstring promises `PaginationError` only for a repeated page or the limit, and `docs/guides/pagination.md` ties the "fails" case to `next_page`. `token` is the caller's own function, called from the caller's own loop.
- The class docstring against the raise sites: the five `raise PaginationError` statements (`operations/base.py` 350, 380, 386; `pagination/guard.py` 41, 47) are all covered by its three causes.
- `raise ... from None` for a next page that is not a URL (`operations/base.py`): it keeps the URL out of the traceback. `test_pages.py` asserts the message does not hold it.
- A module of its own for one empty class: this follows the owner's decision to group errors by what failed.
- No attributes (page count, last token): no caller needs them.

## Unproven
None.
