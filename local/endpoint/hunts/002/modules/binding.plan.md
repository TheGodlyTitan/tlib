# Module: binding.plan

- Stage: verified
- File: endpoint/src/endpoint/binding/plan.py

## binding.plan-01: Declaring an operation from a `functools.partial` fails with an unclear `AttributeError`

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/operations/base.py:112`, `Operation.__init__`
- Files: `endpoint/src/endpoint/operations/base.py`, `endpoint/src/endpoint/mounts/declared.py`, `endpoint/tests/test_declarations.py`
- Depends: none
- After: none
- Question: Today the class statement raises `AttributeError` about `__name__`. Raise `DefinitionError` instead (a), which changes only that error's class and words, or leave it (b)? Recommended: (b), nobody does this, and it fails at import on the right line
- Note: none
- Verdict: confirmed

### Problem

Someone decorates a `partial`, a `partialmethod` or a callable object instead of a function.

- **Actual:** `AttributeError: ... has no attribute '__name__'`, when the class is defined.
- **Expected:** `DefinitionError` that says a function is needed.
- **Who meets it:** nobody was found. It fails at import, before anything is sent.

### Evidence

```python
import functools
from endpoint import Resource, operation

def find(self, kind, limit: int = 20) -> int: ...

try:
    class Books(Resource):
        find = operation.get("/books")(functools.partial(find, kind="new"))
except Exception as exc: print(type(exc).__name__, "|", exc)
```

```text
AttributeError | 'functools.partial' object has no attribute '__name__'
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

### Cause

The operation reads `fn.__name__`, which only a function has.

### Context

- **Callers:** every `operation.get` and the other decorators
- **Same fault elsewhere:** `mount()` the same (`mounts/declared.py:60`); run with a `partial` and a `partialmethod`
- **Must keep working:** a function wrapped by a decorator that uses `functools.wraps` has a name and works
- **Useful:** `check_called` in `binding/declaration.py` words a similar mistake

### Fix

Raise `DefinitionError` in `Operation.__init__` and `Mount.__init__`, before each reads `fn.__name__`.

```python
        if not hasattr(fn, "__name__"):
            raise DefinitionError(
                f"an operation is declared on a function, not a "
                f"{type(fn).__name__}",
            )
        # and the same in Mount.__init__, with "a mount is declared"
```

- **Tried:** yes: a `partial` raises `DefinitionError` from `operation.get` and `mount`, a `partialmethod` from `mount`, and the full suite passes (with the other fixes of this batch)
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** none

### Test

In `endpoint/tests/test_declarations.py`: a `partial` raises `DefinitionError` from `operation.get` and from `mount`.

### Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Added the mount's file and fix, which **Files** and the test missed, and tried both.

## Checked

- Every problem looked at here became a finding or proved wrong.
