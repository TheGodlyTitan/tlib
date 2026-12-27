---
id: CONTRACT-0083
title: "Python 3.12 fails with a raw `AttributeError` for an operation or mount on a builtin"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/hints.py:245"
symbol: "written_annotations"
files:
  - "src/endpoint/binding/hints.py"
  - "tests/test_declarations.py"
depends: []
after: []
known_as:
  - "submission/ep17/generics/builtin-declaration-without-annotations"
question: ""
answer: ""
note: "Found while fixing CONTRACT-0070, whose files do not include hints.py"
commits:
  - "faa165fd3d0713f6417ed6d1d90d82241de3fe3d"
duplicate_of: ""
---

## Problem

Someone declares an operation or a mount on a builtin such as `len`, which has a name and no annotations.

- **Actual:** on Python 3.12, reading it raises `AttributeError: 'builtin_function_or_method' object has no attribute '__annotations__'`. On 3.14 the operation answers with the component's `MODEL`, and the mount raises `DefinitionError`.
- **Expected:** the same on 3.12 as on 3.14.
- **Who meets it:** nobody was found. It fails before anything is sent.

## Evidence

```python
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport, Route

class Books(Resource):
    PATH, MODEL = "/books", dict
    count = operation.get("/count")(len)

class Api(Client):
    HOST = "https://h.test"
    @mount()
    def books(self) -> Books: ...
    other = mount()(len)

api = Api(transport=MockTransport([Route.json("GET", "/books/count", {"n": 1})]))
for read in (lambda: api.books.count(), lambda: api.other):
    try: print(read())
    except Exception as exc: print(type(exc).__name__, "|", exc)
```

```text
Python 3.12.10, newest and oldest dependencies
AttributeError | 'builtin_function_or_method' object has no attribute '__annotations__'
AttributeError | 'builtin_function_or_method' object has no attribute '__annotations__'

Python 3.14.3
{'n': 1}
DefinitionError | @mount 'other' has no return annotation; it must name the component class it mounts
```

## Cause

`written_annotations` ends in `dict(fn.__annotations__)`. `evaluated_annotations`, beside it, ends in `dict(getattr(fn, "__annotations__", {}))`.

## Context

- **Callers:** `BaseOperation.resolve_response`, `Mount.resolve_child`, `type_hints`
- **Same fault elsewhere:** `staticmethod(len)`, `dict`, `int` and `str.upper` fail alike on 3.12. So does a mount on a `functools.partial` given a `__name__` and no annotations
- **Must keep working:** `operation.get("/x", response=dict)(len)` answers on both Pythons today
- **Related:** CONTRACT-0070 refuses what has no name at all

## Fix

```python
    return dict(getattr(fn, "__annotations__", {}))
```

- **Tried:** no
- **Behavior changes:** 3.12 does what 3.14 does
- **Trade-offs:** none known

## Test

In `endpoint/tests/test_declarations.py`: a mount on `len` raises `DefinitionError` naming the missing return annotation, and an operation on `len` under a component with `MODEL` answers.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. Reproduced from the evidence at f513489. The new test failed before the change and passes after it on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. The full suite, mypy, pyright, ruff, the coverage gate and the package check pass on the finished branch, but for TEST-0119 with the oldest dependencies. Checked by the session that made the change, not by a separate checker.
