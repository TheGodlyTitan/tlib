---
id: CONTRACT-0041
title: "Two docstrings name things that are not there"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/request.py:1"
symbol: "Request.with_headers"
files:
  - "src/endpoint/messages/request.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.request-05"
question: ""
answer: ""
note: ""
commits:
  - "a2621e2f92d00745b444d5898baebb17d3a2fc7a"
duplicate_of: ""
---

## Problem

The module says it holds "the method it carries". `OpMethod` has its own module, `messages/method.py`. `with_headers` says it is "Used by authentication and middleware". Endpoint has no middleware, and `docs/observers.md:76` says so. The docstring standard also asks a docstring not to name the code that calls it. What a caller does need, that names are compared without case and `extra` wins, is not said.

## Evidence

`grep -rni middleware src docs examples README.md` finds two lines: this docstring, and `docs/observers.md:76`: "defined place in the call, so there is no middleware order to get wrong." This module's `__all__` holds only `Request`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:1-2`:

```python
"""Holds the request a transport is handed, and the method it carries.

```

`endpoint/src/endpoint/messages/request.py:105-108`:

```python

        Used by authentication and middleware, which add headers without
        owning the rest of the request.
        """
```

## Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Related findings:** messages.request-02, messages.request-06.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

Legacy HUNT-001/messages.request-05 · local/endpoint/hunts/001/findings.md:283 · local/endpoint/hunts/001/modules/messages.request.md:384

`endpoint/src/endpoint/messages/request.py:1`, `endpoint/src/endpoint/messages/request.py:106-107`. module docstring, line 1; `Request.with_headers`, lines 106-107

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.request.md:168, trace.md:197. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits a2621e2.

## Fix

```python
"""Holds the request a transport is handed.
```
```python
        """Return a copy carrying `extra` merged over its headers.

        Names are compared without case, and one in `extra` wins.
        """
```

**Trade-offs and behavior changes:**

None. Only docstrings change. The full `tests` folder (1603 passed), ruff and mypy pass with it. It edits the same docstring as messages.request-02, which adds a `Raises` section below this text.

## Test

The merge rule is covered by the tests in messages.request-06.

## Verified

confirmed -- grep finds no middleware and the module exports only `Request`
