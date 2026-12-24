# operations.declared
Verdict: sound
Verified: 2026-12-23, 0 confirmed, 0 revised, 0 rejected

## Elsewhere
None.

## Mutations
| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 40 | no async-def-on-blocking check | `pytest -x` (full), mypy, pyright | caught (pytest) | - |
| 2 | 40 | check applies to every component | `pytest -x` (full), mypy, pyright | not counted | The mutant fails at import, when the awaited test components are defined. Mutation 1 covers the check. |
| 3 | 39 | skip super().__set_name__ | `pytest -x` (full), mypy, pyright | caught (pytest) | - |
| 4 | 65 | class access not returned | `pytest -x` (full), mypy, pyright | caught (pytest) | - |
| 5 | 54 | awaited overload typed blocking | `pytest -x` (full), mypy, pyright | caught (mypy, pyright) | - |
| 6 | 50 | class-access overload -> Any | `pytest -x` (full), mypy, pyright | survived | Does not matter much: only introspection reads an operation from the class, and `testing` uses `vars()`, not attribute access. |

## Considered and kept
- `__get__` builds a new bound call on every read. Measured at about 3 us on Python 3.14, which is nothing next to a request.
- The `async def` check is in `__set_name__`, so it does not fire for an `async def` operation inherited from a mixin that is not a `SyncComponent`. The call still works, blocking. A type checker already rejects a declaration whose `self` is not a component.
- `cast("SyncComponent", obj)`: `obj` may also be a mixin on a client, but `plan_for` then raises `DefinitionError` before anything is sent.
- `iscoroutinefunction` is taken from `inspect`, so a wrapped `async def` is judged by what the decorator returns. The body is never run, so nothing depends on it.

## Unproven
None.
