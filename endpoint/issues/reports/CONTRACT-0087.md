---
id: CONTRACT-0087
title: "A client cannot undo an inherited `ERRORS` entry with `None`, though a component and an operation can"
type: contract
severity: low
status: fixed
where: "src/endpoint/clients/base.py:156"
symbol: "BaseClient.__init__"
files:
  - "src/endpoint/clients/base.py"
  - "docs/guides/errors.md"
  - "tests/test_client.py"
depends: []
after: []
known_as:
  - "submission/refactor-review-01/B4"
question: "Should `ERRORS = {404: None}` on a client restore Endpoint's own class? Today it is refused with `ConfigurationError`. Accepting it lets a client subclass undo an inherited entry; refusing it keeps a mistaken `None` visible there. Recommended: accept it, since components and operations allow it and nothing that works today changes."
answer: "Your recommendations are approved. (Owner, 2026-12-26)"
note: "Found by the refactoring review of 2026-12-25, as B4."
commits:
  - "b8348bf82f2c2b3592063dc966a1bdff10c85dd2"
duplicate_of: ""
---

## Problem

A client subclass writes `ERRORS = {404: None}` to go back to Endpoint's own class for that status.

- **Actual:** making the client raises `ConfigurationError`.
- **Expected:** the same as on a component, whose docstring says `None` restores the framework's own class, and as in an operation's `errors=`.
- **Who meets it:** an SDK with a client that extends another one's error map.

## Evidence

```python
from endpoint import Client, ConflictError, Resource, operation


class Base(Client):
    HOST   = "https://h.test"
    ERRORS = {404: ConflictError}


class Sub(Base):
    ERRORS = {404: None}


class Things(Resource):
    ERRORS = {404: None}

    @operation.get("/x", errors={404: None})
    def one(self) -> None: ...


print("component and operation: accepted")
try:
    Sub()
except Exception as exc:
    print(f"client: {type(exc).__name__}: {exc}")
```

```text
component and operation: accepted
client: ConfigurationError: ERRORS maps 404 to None, which is neither an exception class nor a function
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414, and Python 3.12. Run at b7a9598 and in the working tree that follows it (refactors of 2026-12-26, not committed), with the same output.

## Cause

`BaseComponent.__init_subclass__` and `BaseOperation.__init__` replace `None` with `HTTPStatusError` before they call `check_errors`. `BaseClient.__init__` passes its map as it is.

## Context

- **Callers:** both client modes
- **Reading the map:** `error_class` already treats a `None` rule as no rule
- **Must keep working:** any other value that cannot be called is still refused

## Fix

Have `check_errors` accept `None`, which also removes the replacement in the component and the operation.

- **Tried:** no

## Test

In `tests/test_client.py`: a client with an inherited entry set to `None` raises `NotFoundError` for a 404, in both modes. A value such as `1` is still refused.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. Reproduced from the evidence at f513489. The new test failed before the change and passes after it on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. The full suite, mypy, pyright, ruff, the coverage gate and the package check pass on the finished branch, but for TEST-0119 with the oldest dependencies. Checked by the session that made the change, not by a separate checker.
