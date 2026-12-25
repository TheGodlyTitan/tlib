---
id: CONTRACT-0070
title: "Declaring an operation from a `functools.partial` fails with an unclear `AttributeError`"
type: contract
severity: low
status: fixed
where: "src/endpoint/operations/base.py:112"
symbol: "Operation.__init__"
files:
  - "src/endpoint/operations/base.py"
  - "src/endpoint/mounts/declared.py"
  - "tests/test_declarations.py"
depends: []
after: []
known_as:
  - "HUNT-002/binding.plan-01"
question: "Today the class statement raises `AttributeError` about `__name__`. Raise `DefinitionError` instead (a), which changes only that error's class and words, or leave it (b)? Recommended: (b), nobody does this, and it fails at import on the right line"
answer: "Fix it: (a), raise DefinitionError from both decorators"
note: "Legitimate: a wrong declaration should raise Endpoint's own error and say what is needed."
commits:
  - "d468624687a790b7457b9d1b387ddf1bcf8f538a"
duplicate_of: ""
---

## Problem

Someone decorates a `partial`, a `partialmethod` or a callable object instead of a function.

- **Actual:** `AttributeError: ... has no attribute '__name__'`, when the class is defined.
- **Expected:** `DefinitionError` that says a function is needed.
- **Who meets it:** nobody was found. It fails at import, before anything is sent.

## Evidence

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

## Cause

The operation reads `fn.__name__`, which only a function has.

## Context

- **Callers:** every `operation.get` and the other decorators
- **Same fault elsewhere:** `mount()` the same (`mounts/declared.py:60`); run with a `partial` and a `partialmethod`
- **Must keep working:** a function wrapped by a decorator that uses `functools.wraps` has a name and works
- **Useful:** `check_called` in `binding/declaration.py` words a similar mistake

Legacy HUNT-002/binding.plan-01 · local/endpoint/hunts/002/findings.md:103 · local/endpoint/hunts/002/modules/binding.plan.md:6

`endpoint/src/endpoint/operations/base.py:112`, `Operation.__init__`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-28 · remaining.md:165 · **U-28**, `binding.plan`: `plan_binding` on a `functools.partial` raises a bare `AttributeError`.

## Fix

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

## Test

In `endpoint/tests/test_declarations.py`: a `partial` raises `DefinitionError` from `operation.get` and from `mount`.

## Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Added the mount's file and fix, which **Files** and the test missed, and tried both.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. With the source undone 14 cases fail. Over 61 kinds of object none that worked before changed. A mount on an operation or property is separate, in CONTRACT-0085. Integrated baseline at 2099786536831f4ac992154c0813c13598f53e7d: 3830 passed, 22 skipped, 2 xfailed on 3.12.10; 3851 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
