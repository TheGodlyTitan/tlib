---
id: CONTRACT-0058
title: "A fallback's response carries no request"
type: contract
severity: low
status: fixed
where: "src/endpoint/testing/router.py:156-157"
symbol: "MockRouter.resolve"
files:
  - "src/endpoint/testing/router.py"
  - "tests/test_testing.py"
depends: []
after: []
known_as:
  - "HUNT-001/testing.router-04"
question: ""
answer: ""
note: ""
commits:
  - "a4fb41b8e961a2ee7b9ad8b1558e461642749d39"
duplicate_of: ""
---

## Problem

Every real transport and every route sets `Response.request`. A fallback written as `lambda request: Response(200, ...)`, as `tests/library.py` line 115 does, leaves it `None`. `response.links` then stays relative, and error text and `HTTPStatusError.request` are empty, unlike production.

## Evidence

```python
m = MockTransport(fallback=lambda r: Response(200, {"Link": "</x?page=2>; rel=next"}))
r = m.send(Request("GET", "https://h.test/x"))
r.request, r.links      # (None, {'next': '/x?page=2'}); real: the request, an absolute URL
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/testing/router.py:155-158`:

```python
        if route is None:
            if self.fallback is not None:
                return self.fallback(request)
            known = "\n  ".join(
```

## Context

- **Callers:** `MockRouter` is used at `endpoint/src/endpoint/testing/async_transport.py:23`, `endpoint/src/endpoint/testing/manifest.py:24`, `endpoint/src/endpoint/testing/transport.py:22`. Found by searching for the name.

Legacy HUNT-001/testing.router-04 · local/endpoint/hunts/001/findings.md:358 · local/endpoint/hunts/001/modules/testing.router.md:387

`endpoint/src/endpoint/testing/router.py:156-157`. `MockRouter.resolve`, lines 156-157

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/testing.router.md:191, trace.md:279. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits a4fb41b.

## Fix

Fill it in where the fallback left it out (`from dataclasses import replace`).

```python
if self.fallback is not None:
    built = self.fallback(request)
    if built.request is not None:
        return built
    return replace(built, request=request)
```

**Trade-offs and behavior changes:**

A test asserting `response.request is None` or relative links would change. Such a response is a new object, not the one the fallback returned. Full `tests` and `examples`, ruff and mypy pass.

## Test

Fails today, passes with the fix.

```python
def test_a_fallbacks_response_names_its_request():
    transport = MockTransport(fallback=lambda request: Response(200))
    request   = Request("GET", "https://h.test/x")
    assert transport.send(request).request is request
```

The hunt named no test file. `endpoint/tests/test_testing.py` is where tests of this code are now.

## Verified

confirmed -- reproduced, also through a client: response.request is None and links stay relative; the fix fills both
