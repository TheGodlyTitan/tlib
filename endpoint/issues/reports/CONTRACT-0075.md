---
id: CONTRACT-0075
title: "A number of over 4,300 digits in a query, path or form raises a raw `ValueError`"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/query.py:261"
symbol: "query_scalar"
files:
  - "src/endpoint/messages/query.py"
  - "tests/test_properties.py"
depends: []
after:
  - "BUG-0152"
known_as:
  - "HUNT-002/messages.query-02"
question: ""
answer: ""
note: ""
commits:
  - "03ed7c49be34748938df5dfe83e21be8cce180a9"
  - "8424de8f10d06789ed0f226746b03a1fa30f562c"
  - "d50ec471efbb2fa9de0577a44bdc3ffacebf36e2"
duplicate_of: ""
---

## Problem

A caller passes `10 ** 5000` as a parameter.

- **Actual:** a raw `ValueError` from Python.
- **Expected:** `RequestValidationError`, or `RequestEncodingError` from a codec, as for any value with no text form.
- **Who meets it:** nobody: no API takes such a number. The suite records it as a known fault.

## Evidence

```python
from endpoint import Client, FormCodec
from endpoint.testing import MockTransport

api = Client("https://h.test", transport=MockTransport())
for label, call in {
    "query": lambda: api.request("GET", "/x", None, params={"n": 10 ** 5000}),
    "path": lambda: api.request("GET", "/{n}", None, path_params={"n": 10 ** 5000}),
    "form": lambda: FormCodec().encode({"n": 10 ** 5000}),
}.items():
    try: call()
    except Exception as exc: print(label, "->", type(exc).__name__)
```

```text
query -> ValueError
path -> ValueError
form -> ValueError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`str(value)` in `query_scalar` is where every scalar becomes text, and Python refuses to write so many digits.

## Context

- **Callers:** `messages/segments.py:48`, `engine/parts.py:48`, `params/base.py:60`, `codecs/csv_codec.py:30` and `messages/query.py:236`
- **Same fault elsewhere:** all of them go through this function. A `Fraction` with such numbers fails at its last line, which is the same `str(value)`
- **Must keep working:** every ordinary number is written as today
- **Useful:** none

Legacy HUNT-002/messages.query-02 · local/endpoint/hunts/002/findings.md:124 · local/endpoint/hunts/002/modules/messages.query.md:116

`endpoint/src/endpoint/messages/query.py:261`, `query_scalar`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 03ed7c4 8424de8 d50ec47.

HUNT-001/U-91 · remaining.md:136 · **U-91**, `adapters, codecs.form, messages.segments`: An integer of more than 4,300 digits raises a raw `ValueError` as a path value, in a `FormCodec` body, and when `StdlibAdapter` or `MsgspecAdapter` converts it to some types (bytes, date, an enum, a `Literal`). Found and held the same way.

## Fix

Let both kinds of value reach one `str(value)`, and raise the function's own error there. Python's text does not hold the number.

```python
    kind = type(value)
    if not isinstance(value, (str, int, float)) and (
            ...):  # the three tests of today
        raise RequestValidationError(...)  # as today
    try:
        return str(value)
    except ValueError as exc:  # Python writes at most 4,300 digits.
        raise RequestValidationError(
            f"a value of type {kind.__name__} has no text form: {exc}",
        ) from exc
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only, also where the `__str__` of a caller's own class raises `ValueError`
- **Trade-offs:** none
- **Rejected:** none

## Test

In `endpoint/tests/test_properties.py`, move the `FormCodec` and `PathTemplate` cases out of `test_a_value_that_still_escapes`, whose strict expected failures would fail the suite, into a test that expects each error. Add a `Fraction` of `10 ** 5000`.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- A `Fraction` of such numbers also raised a raw `ValueError`, from the last line of the function, which the first fix did not reach. Rewrote it to cover both lines, and tried it: a `Fraction` gives `RequestValidationError` too. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. `10 ** 5000`, its negative and a `Fraction` of it raise Endpoint errors in a query, path, header, form and CSV, through both clients. Reversing the three commits failed 2 tests. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
