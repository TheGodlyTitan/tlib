---
id: CONTRACT-0044
title: "The public `closed` attribute is not documented"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/stream.py:28-31"
symbol: "Stream"
files:
  - "src/endpoint/messages/stream.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.stream-08"
question: ""
answer: ""
note: ""
commits:
  - "77ade466e1842990709ae630084eb001df3f495b"
duplicate_of: ""
---

## Problem

`closed` is public and the tests rely on it, but `Attributes` lists only `response`. A caller cannot tell whether it is meant to be read. The docs standard says `Attributes` holds public attributes (`python-coding/references/docs.md`, "Attributes").

## Evidence

`closed` is set at line 49 and read by `tests/test_execution.py` (lines 628-663, 745), `tests/test_failures.py` line 62 and `tests/test_reliability.py` line 400, through `transport.streams`. `docs/guides/testing.md` line 33 tells users to check that each stream was closed.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/stream.py:27-32`:

```python

    Attributes
    ----------
    response : `Response`
        The status and headers. Its `content` is empty.

```

## Context

- **Callers:** `Stream` is used at `endpoint/src/endpoint/engine/attempts.py:125`, `endpoint/src/endpoint/engine/drivers.py:43`, `endpoint/src/endpoint/engine/hops.py:127`, `endpoint/src/endpoint/engine/reply.py:19`, `endpoint/src/endpoint/engine/responses.py:44`, `endpoint/src/endpoint/operations/base.py:113`, `endpoint/src/endpoint/operations/base.py:263`, `endpoint/src/endpoint/operations/blocking.py:63` and 5 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_encoding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_rate_retry.py`, `endpoint/tests/test_unwrap.py`.

Legacy HUNT-001/messages.stream-08 · local/endpoint/hunts/001/findings.md:300 · local/endpoint/hunts/001/modules/messages.stream.md:686

`endpoint/src/endpoint/messages/stream.py:28-31`. `Stream` class docstring, lines 28-31

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.stream.md:290, trace.md:216. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 77ade46.

## Fix

Under `response` in `Attributes`:

```
    closed : `bool`
        Whether the connection has been released.
```

  Tested alone: 1603 passed, 1 skipped on 3.14; ruff and mypy pass.

**Trade-offs and behavior changes:**

None. Docstring only. It does make `closed` a stated part of the public API.

## Test

None possible beyond review.

## Verified

confirmed -- `closed` is public, read by tests and the testing guide, and not under `Attributes`
