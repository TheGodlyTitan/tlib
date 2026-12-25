---
id: CONTRACT-0039
title: "`is_idempotent` says it covers the whole request, but reads only the method"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/request.py:87"
symbol: "Request.is_idempotent"
files:
  - "src/endpoint/messages/request.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.request-03"
question: ""
answer: ""
note: ""
commits:
  - "e6989e4f704214b59c8b227ea2cfbe4db9dd5401"
duplicate_of: ""
---

## Problem

Its docstring is "Return whether repeating this request is safe". The class docstring says that an idempotency key's "presence makes any method safe to repeat". For a `POST` with a key the two disagree: the property returns `False`. Someone who reads this public property to decide whether to send again gets the wrong answer. The value itself is right. `may_repeat` (`engine/attempts.py:140`) adds `or request.idempotency_key is not None` itself, and `renew_key` (`operations/pages.py:140`) needs the answer for the method alone.

## Evidence

Script and output (3.12 and 3.14):
```python
from endpoint import Request
print(Request("POST", "https://a.test", idempotency_key="k").is_idempotent)
```
```
False
```
Making the property count the key breaks `test_a_key_the_caller_wrote_as_a_header_stays_with_the_first_page` (mutation M5), so the docstring is what must change.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/request.py:86-88`:

```python
    def is_idempotent(self) -> bool:
        """Return whether repeating this request is safe."""
        return self.method.upper() in IDEMPOTENT_METHODS
```

## Context

- **Callers:** `Request` is used at `endpoint/src/endpoint/auth/api_key.py:42`, `endpoint/src/endpoint/auth/base.py:21`, `endpoint/src/endpoint/auth/basic.py:38`, `endpoint/src/endpoint/auth/bearer.py:34`, `endpoint/src/endpoint/auth/none.py:18`, `endpoint/src/endpoint/cache/keys.py:15`, `endpoint/src/endpoint/engine/call.py:47`, `endpoint/src/endpoint/engine/call.py:61` and 29 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_cache.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_security.py`.

Legacy HUNT-001/messages.request-03 · local/endpoint/hunts/001/findings.md:281 · local/endpoint/hunts/001/modules/messages.request.md:247

`endpoint/src/endpoint/messages/request.py:87`. `Request.is_idempotent`, line 87

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.request.md:112, trace.md:195. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits e6989e4.

## Fix

`"""Return whether the method alone makes a repeat safe."""`

**Trade-offs and behavior changes:**

None. Only the docstring changes. The full `tests` folder (1603 passed), ruff and mypy pass with it.

## Test

Already covered: M5 is caught.

## Verified

confirmed -- `False` for a `POST` with a key, against the class docstring
