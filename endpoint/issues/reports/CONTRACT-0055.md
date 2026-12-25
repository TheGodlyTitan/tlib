---
id: CONTRACT-0055
title: "Docstring says multipart sends the value \"as files\""
type: contract
severity: low
status: fixed
where: "src/endpoint/params/body.py:23"
symbol: "Body"
files:
  - "src/endpoint/params/body.py"
depends: []
after: []
known_as:
  - "HUNT-001/params.body-02"
question: ""
answer: ""
note: ""
commits:
  - "65dfdf86b08f2c998589445fc8a3c7170b7cf99f"
duplicate_of: ""
---

## Problem

`multipart/form-data` does not send everything as files. Text and numbers go as plain fields (`engine/parts.py:23-26`). `docs/operations.md:103` says "files and fields". A reader of the docstring could expect a text value to arrive as an upload.

## Evidence

A `Body(media_type="multipart/form-data")` given `{"name": "x", "n": 2, "f": b"z"}` produced these parts:

    (('name', (None, 'x')), ('n', (None, '2')), ('f', b'z'))

`(None, ...)` is a part with no filename, which is a plain field.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/params/body.py:22-24`:

```python
        The ``Content-Type`` to send. The default encodes the value as
        JSON; ``multipart/form-data`` sends it as files; any type with a
        registered codec goes through that. A `bytes` value is sent as
```

## Context

- **Callers:** `Body` is used at `endpoint/src/endpoint/binding/resolve.py:173`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_generics.py`, `endpoint/tests/test_binding.py`, `endpoint/tests/test_core.py`, `endpoint/tests/test_client.py`.

Legacy HUNT-001/params.body-02 · local/endpoint/hunts/001/findings.md:339 · local/endpoint/hunts/001/modules/params.body.md:114

`endpoint/src/endpoint/params/body.py:23`. `Body` docstring, line 23

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/params.body.md:66, trace.md:259. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 65dfdf8.

## Fix

Replace lines 22-25 of the docstring text:

        The ``Content-Type`` to send. The default encodes the value as
        JSON; ``multipart/form-data`` sends it as parts, which are files
        or plain fields; any type with a registered codec goes through
        that. A `bytes` value is sent as it is under every type but
        multipart.

Tested alone: full `tests` 1603 passed, 1 skipped; ruff and mypy clean; `lint_docs` clean.

**Trade-offs and behavior changes:**

None. It is docstring text only; checked with the full suite, including the public interface test.

## Test

None needed; the behaviour is already tested.

## Verified

confirmed -- a text field and a number go as parts with no filename, so `as files` is wrong
