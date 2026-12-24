# Module: operations.declared

- Stage: verified
- File: endpoint/src/endpoint/operations/declared.py

## Considered

- `__get__` builds a new bound call on every read. Measured at about 3 us on Python 3.14, which is nothing next to a request.
- The `async def` check is in `__set_name__`, so it does not fire for an `async def` operation inherited from a mixin that is not a `SyncComponent`. The call still works, blocking. A type checker already rejects a declaration whose `self` is not a component.
- `cast("SyncComponent", obj)`: `obj` may also be a mixin on a client, but `plan_for` then raises `DefinitionError` before anything is sent.
- `iscoroutinefunction` is taken from `inspect`, so a wrapped `async def` is judged by what the decorator returns. The body is never run, so nothing depends on it.

Every mutation tried is in `../original/modules/operations.declared.md`.

## Minor

- none

## Unproven

- none
