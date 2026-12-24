# Module: pagination.guard

- Stage: verified
- File: endpoint/src/endpoint/pagination/guard.py

## Considered

- `limit` below 1 is not refused. The first page is in hand before the guard is asked, so `limit=0` acts as `limit=1`: one page, then the error only if another follows. No caller passes it, and it stops a walk rather than lengthening it.
- The two messages do not name the operation, while the other walk errors in `operations/base.py` do. The guard also serves `paginate`, which has no operation, and the traceback shows the loop.
- A token is stored before the ceiling is checked. A refused walk is over, so this has no effect.
- `start` is used only by operation walks. `paginate` does not know the first token (see pagination.walk-01).

Every mutation tried is in `../original/modules/pagination.guard.md`.

## Minor

- none

## Unproven

- none
