---
id: CONTRACT-0030
title: "`on_request` is also called for the resend after a renewal"
type: contract
severity: low
status: fixed
where: "src/endpoint/engine/observers.py:29-33"
symbol: "RequestObserver"
files:
  - "src/endpoint/engine/observers.py"
  - "tests/test_renewal.py"
depends: []
after: []
known_as:
  - "HUNT-001/engine.observers-01"
question: ""
answer: ""
note: ""
commits:
  - "22afdadf915dad030de740004b5861b498660764"
duplicate_of: ""
---

## Problem

The docstring says "Called once per attempt and once per redirect hop". Since renewal was added, a 401 adds a call that is neither. Someone counting attempts or credits from it is off by one.

## Evidence

A client with a renewable auth, no retry policy and no redirect, whose first reply is 401:
```
on_request calls, no retry and no redirect: 2
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/engine/observers.py:28-33`:

```python
type RequestObserver = Callable[[Request], None]
"""Reads one request about to be sent, before credentials are applied.

Raising from it refuses the request, which is how a spending cap is
enforced. Called once per attempt and once per redirect hop.
"""
```

## Context

- **Callers:** not searched: the finding names no single function or class.

Legacy HUNT-001/engine.observers-01 · local/endpoint/hunts/001/findings.md:243 · local/endpoint/hunts/001/modules/engine.observers.md:6

`endpoint/src/endpoint/engine/observers.py:29-33`. `RequestObserver` docstring, lines 29-33

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/engine.observers.md:5, trace.md:152. Raised low, verdict confirmed, first check passed, changes src+test+docs, side effect -. Converted scope is historical. Legacy commits 22afdad.

## Fix

```python
Raising from it refuses the request, which is how a spending cap is
enforced. Called before each request sent: every attempt, every redirect
hop, and the resend after credentials are renewed.
```

**Trade-offs and behavior changes:**

None: docstring only; checked that no test reads it.

## Test

`tests/test_renewal.py`: assert two `on_request` calls for one renewed call.

## Verified

confirmed -- a renewed call with no retry and no redirect calls `on_request` twice, on 3.12 and 3.14
