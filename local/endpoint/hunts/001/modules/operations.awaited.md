# Module: operations.awaited

- Stage: verified
- File: endpoint/src/endpoint/operations/awaited.py

## Considered

- `bound_call` reports a signature with `self`. Fixed by operations.blocking-01, which owns the change to this module too.
- `walk_items` is a generator expression, so `walk` still runs, and checks the arguments, when `items()` is called.
- `walk` is a plain method that returns an async iterator: the request plan needs no `await`.
- `send` awaits `reply.close()` only for an `AsyncStream`, the one reply that holds a connection here.

Every mutation tried is in `../original/modules/operations.awaited.md`.

## Minor

- none

## Unproven

- none
