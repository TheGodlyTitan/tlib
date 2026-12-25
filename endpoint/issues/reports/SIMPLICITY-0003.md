---
id: SIMPLICITY-0003
title: "The bytes check in `query_scalar` can never decide anything"
type: simplicity
severity: low
status: rejected
where: "src/endpoint/messages/query.py:182-183"
symbol: "query_scalar"
files:
  - "src/endpoint/messages/query.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.query-05"
question: ""
answer: ""
note: "Not worth changing: not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees"
commits: []
duplicate_of: ""
---

## Problem

`bytes`, `bytearray` and `memoryview` all define `__iter__`, so the `hasattr(kind, "__iter__")` test on the next line already refuses them. A reader has to work out why both are there.

## Evidence

Mutation 28 replaces the check with `False` and the suite passes. On 3.12 and 3.14, `[hasattr(t, "__iter__") for t in (bytes, bytearray, memoryview)]` prints `[True, True, True]`. A subclass inherits it.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 28 | 182 | bytes check removed | `tests` | survived | messages.query-05: it changes nothing |

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/query.py:181-184`:

```python
    kind = type(value)
    if (isinstance(value, (bytes, bytearray, memoryview))
            or hasattr(kind, "__iter__") or kind.__str__ is object.__str__):
        raise RequestValidationError(
```

## Context

- **Callers:** `query_scalar` is used at `endpoint/src/endpoint/engine/parts.py:47`, `endpoint/src/endpoint/messages/query.py:66`, `endpoint/src/endpoint/messages/query.py:99`, `endpoint/src/endpoint/messages/segments.py:48`, `endpoint/src/endpoint/params/base.py:54`. Found by searching for the name.
- **Related findings:** messages.query-03.

Legacy HUNT-001/messages.query-05 · local/endpoint/hunts/001/findings.md:378 · local/endpoint/hunts/001/modules/messages.query.md:463

`endpoint/src/endpoint/messages/query.py:182-183`. `query_scalar`, lines 182-183

Baseline e69ba4588b2f. Recorded outcome rejected. See original/modules/messages.query.md:221, trace.md:192. Raised low, verdict rejected, first check -, changes -, side effect -. Converted scope is historical.

## Fix

kind = type(value)
      if hasattr(kind, "__iter__") or kind.__str__ is object.__str__:

  Tried alone in a copy, with the tests of messages.query-03: the `tests` folder passes on 3.12 and 3.14, ruff and mypy are clean.

**Trade-offs and behavior changes:**

None found. About 55 values, the three byte types among them, gave the same results and messages before and after, and the timings are the same. The docstring still names bytes, which is still true.

## Test

The existing `b"x"` cases and `test_a_buffer_is_refused_in_a_query` from messages.query-03.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

## Verified

rejected -- not worth fixing: the explicit bytes check states the documented refusal (`bytes, or iterable and not text`) instead of leaving it to the fact that bytes types define `__iter__`; `is_collection` names them the same way, and removing it changes nothing a caller sees
