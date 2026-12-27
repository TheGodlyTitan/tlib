---
id: TYPING-0002
title: "Type checkers reject `ERRORS = {404: None}`, which components and operations accept"
type: typing
severity: low
status: fixed
where: "src/endpoint/errors/rules.py:47"
symbol: "ErrorRule"
files:
  - "src/endpoint/errors/rules.py"
  - "tests/typing/accepted.py"
depends: []
after:
  - "CONTRACT-0087"
known_as:
  - "submission/refactor-review-01/B3"
question: ""
answer: ""
note: "Found by the refactoring review of 2026-12-25, as B3."
commits:
  - "40b79a86c2d2fb6057889dcd1749724d9cc6c2e8"
duplicate_of: ""
---

## Problem

A component's `ERRORS` or an operation's `errors=` maps a status to `None`.

- **Actual:** it works, and mypy and pyright both reject it.
- **Expected:** accepted. The docstring of `BaseComponent` says `None` restores the framework's own class.
- **Who meets it:** an SDK author who uses the documented form and checks types.

## Evidence

```python
from typing import Any

from endpoint import Resource, operation


class Things(Resource[Any]):
    ERRORS = {404: None}

    @operation.get("/x", errors={404: None})
    def one(self) -> None: ...
```

`mypy --strict evidence.py`:

```text
evidence.py:7: error: Dict entry 0 has incompatible type "int": "None"; expected "int": "type[HTTPStatusError] | Callable[[Response], type[HTTPStatusError] | None]"  [dict-item]
evidence.py:9: error: Dict entry 0 has incompatible type "int": "None"; expected "int": "type[HTTPStatusError] | Callable[[Response], type[HTTPStatusError] | None]"  [dict-item]
Found 2 errors in 1 file (checked 1 source file)
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414. Run at b7a9598 and in the working tree that follows it (refactors of 2026-12-26, not committed), with the same output. Pyright rejects the same two lines.

## Cause

`ErrorRule` names an exception class or a function. It leaves out `None`, which `BaseComponent.__init_subclass__` and `BaseOperation.__init__` accept.

## Context

- **Callers:** every annotation of an error map, in `clients`, `components`, `operations` and `engine`
- **At runtime:** `error_class` already handles `None`

## Fix

Add `None` to `ErrorRule`. That is true of a client's `ERRORS` only if the client accepts `None` too.

- **Tried:** no

## Test

In `tests/typing/accepted.py`, which both checkers read: a component and an operation with `{404: None}`.

## Verified

2026-12-26: confirmed from the evidence at f513489.

2026-12-26, branch endpoint-issues. mypy and pyright rejected the lines added to tests/typing/accepted.py before the change and accept them after it. The suite passes on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, pydantic 2.4.2 and msgspec 0.18.4. Checked by the session that made the change, not by a separate checker.
