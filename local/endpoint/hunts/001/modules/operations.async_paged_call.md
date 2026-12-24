# Module: operations.async_paged_call

- Stage: verified
- File: endpoint/src/endpoint/operations/async_paged_call.py

## Considered

- `.items()` rejects `Result[Page]` under pyright on 3.13+: fixed by operations.paged_call-01, which owns the change here too.
- `.items()` rejects `| None` pages: fixed by operations.paged_call-02.
- `pages` and `items` docstrings point to `PagedCall`; what they miss is fixed by operations.paged_call-03.
- `__call__` returns `Coroutine[Any, Any, T]`, so a missing `await` is reported (`tests/typing/rejected.py`).

Every mutation tried is in `../original/modules/operations.async_paged_call.md`.

## Minor

- none

## Unproven

- none
