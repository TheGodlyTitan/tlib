---
id: CONTRACT-0065
title: "`StdlibAdapter` lets a raw error out for a number of over 4,300 digits or a signalling NaN"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/stdlib.py:47"
symbol: "StdlibAdapter.convert"
files:
  - "src/endpoint/adapters/stdlib.py"
  - "tests/test_properties.py"
depends: []
after:
  - "BUG-0123"
known_as:
  - "HUNT-002/adapters.stdlib-01"
question: ""
answer: ""
note: ""
commits:
  - "7689c395b33176664565c42d911535bede3f5aa9"
duplicate_of: ""
---

## Problem

`convert` is called directly, or by a codec of the user's own, with one of these two values.

- **Actual:** a raw `ValueError` or `InvalidOperation`.
- **Expected:** `ResponseValidationError`, as for any other wrong value.
- **Who meets it:** no response can cause it: JSON with so many digits is refused earlier, and no codec here gives a `Decimal`. The suite records both as known faults.

## Evidence

```python
from datetime import date
from decimal import Decimal
from typing import Literal
from endpoint import StdlibAdapter

for label, value, kind in (
    ("a word", "x", date),
    ("10 ** 5000", 10 ** 5000, date),
    ("a word", "x", Literal["a", 1]),
    ("sNaN", Decimal("sNaN"), Literal["a", 1]),
):
    try: StdlibAdapter().convert(value, kind)
    except Exception as exc: print(label, "->", type(exc).__name__)
```

```text
a word -> ResponseValidationError
10 ** 5000 -> ValueError
a word -> ResponseValidationError
sNaN -> InvalidOperation
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

The message for a wrong value writes the number out, which Python refuses (`adapters/structure.py:97`, `:394`). A signalling NaN raises from the comparison at `adapters/structure.py:96`.

## Context

- **Callers:** `engine/responses.py`, and `decode` in the same class
- **Same fault elsewhere:** adapters.msgspec-01 and adapters.pydantic-01 cover the same two values in the other adapters
- **Must keep working:** a `DefinitionError` still passes through: it is not a `ValueError`
- **Useful:** none

Legacy HUNT-002/adapters.stdlib-01 · local/endpoint/hunts/002/findings.md:90 · local/endpoint/hunts/002/modules/adapters.stdlib.md:6

`endpoint/src/endpoint/adapters/stdlib.py:47`, `StdlibAdapter.convert`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-91 · remaining.md:136 · **U-91**, `adapters, codecs.form, messages.segments`: An integer of more than 4,300 digits raises a raw `ValueError` as a path value, in a `FormCodec` body, and when `StdlibAdapter` or `MsgspecAdapter` converts it to some types (bytes, date, an enum, a `Literal`). Found and held the same way.

HUNT-001/U-92 · remaining.md:140 · **U-92**, `adapters`: `Decimal("sNaN")` raises a raw `InvalidOperation` or `ValueError` when converted to a `Literal` (`StdlibAdapter`), an enum of numbers (`PydanticAdapter`) or `float` (`MsgspecAdapter`). Found and held the same way.

## Fix

Take both kinds of error as a refusal.

```python
        except (Mismatch, ValueError, ArithmeticError) as exc:
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** a mistake inside the adapter that raises one of these would be blamed on the response; `__cause__` still shows it. In a union, these two values still end the call instead of trying the next member
- **Rejected:** none

## Test

In `endpoint/tests/test_properties.py`, move the two `StdlibAdapter` cases out of `test_a_value_that_still_escapes`, whose strict expected failures would fail the suite, into a test that expects `ResponseValidationError`.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- `DefinitionError` derives only from `EndpointError`, so it still passes through. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies, comparing 13,920 type and value pairs with the code before. Both values raise ResponseValidationError, and an unbuildable type is still DefinitionError. The strict expected failures became ordinary tests and property values. Integrated baseline at f8fc98182fefb1b57df69f0ab249991155ee053d: 3869 passed, 22 skipped on 3.12.10; 3890 passed, 1 skipped on 3.14.3; ruff, mypy, pyright and docstrings clean.
