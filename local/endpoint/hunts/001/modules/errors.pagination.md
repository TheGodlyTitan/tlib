# Module: errors.pagination

- Stage: verified
- File: endpoint/src/endpoint/errors/pagination.py

## Considered

- `paginate()` and `paginate_async()` let an error from `token` escape as it is (`paginate({}, lambda p: p["next"], ...)` raises `KeyError: 'next'`), although the class says it is raised "when what follows a page cannot be read". Kept: that sentence is true of operation walks, where I-031 put the wrapping into `read_next`. The `paginate` docstring promises `PaginationError` only for a repeated page or the limit, and `docs/guides/pagination.md` ties the "fails" case to `next_page`. `token` is the caller's own function, called from the caller's own loop.
- The class docstring against the raise sites: the five `raise PaginationError` statements (`operations/base.py` 350, 380, 386; `pagination/guard.py` 41, 47) are all covered by its three causes.
- `raise ... from None` for a next page that is not a URL (`operations/base.py`): it keeps the URL out of the traceback. `test_pages.py` asserts the message does not hold it.
- A module of its own for one empty class: this follows the owner's decision to group errors by what failed.
- No attributes (page count, last token): no caller needs them.

Every mutation tried is in `../original/modules/errors.pagination.md`.

## Minor

- none

## Unproven

- none
