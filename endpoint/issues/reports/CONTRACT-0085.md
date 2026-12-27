---
id: CONTRACT-0085
title: "A mount on an operation or a property fails with a raw `AttributeError` or `TypeError`"
type: contract
severity: low
status: fixed
where: "src/endpoint/mounts/declared.py:68"
symbol: "Mount.__init__"
files:
  - "src/endpoint/mounts/declared.py"
  - "tests/test_declarations.py"
depends: []
after: []
known_as:
  - "submission/ep17-mount-on-property-or-operation"
question: ""
answer: ""
note: "Found while checking CONTRACT-0070, which gave the operation a stricter test than the mount"
commits:
  - "067d67ff20f655b83a3f6e2163ce6a188b5225f2"
duplicate_of: ""
---

## Problem

Someone writes `@mount` above an already decorated operation, or, on Python 3.14, above a `property`.

- **Actual:** the class is accepted, and reading the mount raises `AttributeError` on 3.12 or `TypeError` on 3.14. Neither names the mount.
- **Expected:** `DefinitionError` when the class is defined, as `@operation` gives for both.
- **Who meets it:** nobody was found. It fails before anything is sent.

## Evidence

```python
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport

class Books(Resource): ...
def fn(self) -> Books: ...

for given in (operation.get("/y")(fn), property(fn)):
    try:
        class Api(Client):
            one = mount("/x")(given)
        Api("https://h.test", transport=MockTransport()).one
    except Exception as exc: print(type(exc).__name__, "|", exc)
```

```text
Python 3.12.10
AttributeError | 'Operation' object has no attribute '__annotations__'
DefinitionError | a mount is declared on a function, not a property; write a `def` for it

Python 3.14.3
TypeError | <Operation GET /y> does not have annotations
TypeError | <property object at 0x...> does not have annotations
```

## Cause

`Mount.__init__` asks only for `__name__`, which an `Operation` has, and a `property` since Python 3.13. `BaseOperation.__init__` also asks whether it can be called.

## Context

- **Must keep working:** a mount on a `classmethod` object works today and cannot be called, so the operation's test cannot be copied as it is
- **Related:** CONTRACT-0070; the draft `builtin-declaration-without-annotations.md`, whose fix would not cover 3.14

## Fix

In `Mount.__init__`, also refuse a `Declaration` and a `property`.

- **Tried:** no
- **Behavior changes:** the class of this error, and when it is raised
- **Trade-offs:** none known

## Test

In `endpoint/tests/test_declarations.py`, beside the other refused declarations: a mount on an operation and on a property raises `DefinitionError`.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. Reproduced from the evidence at f513489. The new test failed before the change and passes after it on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. The full suite, mypy, pyright, ruff, the coverage gate and the package check pass on the finished branch, but for TEST-0119 with the oldest dependencies. Checked by the session that made the change, not by a separate checker.
