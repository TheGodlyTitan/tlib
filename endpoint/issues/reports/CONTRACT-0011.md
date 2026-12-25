---
id: CONTRACT-0011
title: "The models guide says a dataclass field holding `None` is omitted"
type: contract
severity: low
status: fixed
where: "docs/guides/models.md:25-27"
symbol: "MsgspecAdapter.encode"
files:
  - "docs/guides/models.md"
  - "src/endpoint/adapters/msgspec.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.msgspec-08"
question: ""
answer: ""
note: ""
commits:
  - "1bd6d8bdf550978297dc68deee1195e8ec117444"
duplicate_of: ""
---

## Problem

The guide says "a Pydantic or dataclass field holding `None` is omitted". This adapter builds and sends dataclasses too, and writes the field as `null`. A user who moves a client with dataclass bodies to `MsgspecAdapter` sends different requests, and `omit_defaults=True` does not exist for a dataclass. The module's docstring is right; the guide is not.

## Evidence

For `@dataclass class D: a: int | None = None`: `StdlibAdapter().encode(D())` gives `b'{}'`, `PydanticAdapter` the same, `MsgspecAdapter` gives `b'{"a":null}'`.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/msgspec.py:29-33`:

```python
    -----
    Requires ``msgspec``, which the framework does not depend on. A
    field holding `None` is sent as ``null``; declare a request struct
    with ``omit_defaults=True`` to leave it out.
    """
```

## Context

- **Callers:** `MsgspecAdapter` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_generics.py`.

Legacy HUNT-001/adapters.msgspec-08 · local/endpoint/hunts/001/findings.md:145 · local/endpoint/hunts/001/modules/adapters.msgspec.md:602

`endpoint/docs/guides/models.md:25-27`, `endpoint/src/endpoint/adapters/msgspec.py:30-32`. `docs/guides/models.md` lines 25-27, against `MsgspecAdapter.encode` and the class docstring, lines 30-32

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.msgspec.md:183, trace.md:42. Raised low, verdict confirmed, first check passed, changes docs, side effect -. Converted scope is historical. Legacy commits 1bd6d8b.

## Fix

In the guide, after that sentence: "`MsgspecAdapter` writes a dataclass as it does a struct, so there the field is sent as `null`."

**Trade-offs and behavior changes:**

Documentation only. Changing the wire form instead would change requests that work today.

## Test

None needed for the text.

## Verified

confirmed -- `b'{"a":null}'` from msgspec, `b'{}'` from the other two, against the guide's sentence
