---
id: TYPING-0004
title: "Type checkers reject `HTTPXTransport(timeout=httpx2.Timeout(...))`, which works"
type: typing
severity: low
status: unverified
where: "src/endpoint/transports/httpx.py:67"
symbol: "HTTPXTransport.__init__"
files:
  - "src/endpoint/transports/httpx.py"
  - "src/endpoint/transports/async_httpx.py"
  - "src/endpoint/transports/client_options.py"
  - "tests/typing/accepted.py"
  - "tests/public_interface.txt"
depends: []
after:
  - "CONTRACT-0082"
known_as:
  - "submission/refactor-review-01/B9"
question: ""
answer: ""
note: "Found by the refactoring review of 2026-12-25, as B9."
commits: []
duplicate_of: ""
---

## Problem

A transport is given separate limits for connecting and reading, as an `httpx2.Timeout` or a tuple.

- **Actual:** it reaches HTTPX as given, and mypy and pyright both reject it.
- **Expected:** accepted. `test_any_other_timeout_reaches_httpx_as_given` in `tests/test_sessions.py` keeps it working.
- **Who meets it:** an SDK author who wants a short connect timeout and checks types.

## Evidence

```python
import httpx2

from endpoint import AsyncHTTPXTransport, HTTPXTransport

HTTPXTransport(timeout=httpx2.Timeout(3, connect=1))
HTTPXTransport(timeout=(1, 3, 3, 3))
AsyncHTTPXTransport(timeout=httpx2.Timeout(3, connect=1))
```

`mypy --strict evidence.py`:

```text
evidence.py:5: error: Argument "timeout" to "HTTPXTransport" has incompatible type "Timeout"; expected "float | None"  [arg-type]
evidence.py:6: error: Argument "timeout" to "HTTPXTransport" has incompatible type "tuple[int, int, int, int]"; expected "float | None"  [arg-type]
evidence.py:7: error: Argument "timeout" to "AsyncHTTPXTransport" has incompatible type "Timeout"; expected "float | None"  [arg-type]
Found 3 errors in 1 file (checked 1 source file)
```

Python 3.14.3, httpx2 2.18.2, pydantic 2.14.4, mypy 2.5.0, pyright 1.1.414. Run at b7a9598 and in the working tree that follows it (refactors of 2026-12-26, not committed), with the same output. Pyright rejects the `httpx2.Timeout` and tuple forms too.

## Cause

`timeout` is annotated `float | None`, and is handed to HTTPX's own client, which takes more.

## Context

- **Callers:** both transports' constructors, and `read_client_options` in the working tree
- **Must keep working:** `None` as 30 seconds, and a number as today
- **Related:** CONTRACT-0082 asks whether the same argument should be checked

## Fix

Annotate it with what HTTPX takes. The transports already import `httpx2` for type checking.

- **Tried:** no

## Test

In `tests/typing/accepted.py`: both forms, on both transports. Regenerate `tests/public_interface.txt`.

## Verified
