# Module: adapters.stdlib

- Stage: verified
- File: endpoint/src/endpoint/adapters/stdlib.py

## adapters.stdlib-01: `StdlibAdapter` lets a raw error out for a number of over 4,300 digits or a signalling NaN

- Severity: low
- Type: contract
- Where: `endpoint/src/endpoint/adapters/stdlib.py:47`, `StdlibAdapter.convert`
- Files: `endpoint/src/endpoint/adapters/stdlib.py`, `endpoint/tests/test_properties.py`
- Depends: none
- After: adapters.structure-01
- Question: none
- Note: none
- Verdict: confirmed

### Problem

`convert` is called directly, or by a codec of the user's own, with one of these two values.

- **Actual:** a raw `ValueError` or `InvalidOperation`.
- **Expected:** `ResponseValidationError`, as for any other wrong value.
- **Who meets it:** no response can cause it: JSON with so many digits is refused earlier, and no codec here gives a `Decimal`. The suite records both as known faults.

### Evidence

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

### Cause

The message for a wrong value writes the number out, which Python refuses (`adapters/structure.py:97`, `:394`). A signalling NaN raises from the comparison at `adapters/structure.py:96`.

### Context

- **Callers:** `engine/responses.py`, and `decode` in the same class
- **Same fault elsewhere:** adapters.msgspec-01 and adapters.pydantic-01 cover the same two values in the other adapters
- **Must keep working:** a `DefinitionError` still passes through: it is not a `ValueError`
- **Useful:** none

### Fix

Take both kinds of error as a refusal.

```python
        except (Mismatch, ValueError, ArithmeticError) as exc:
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** a mistake inside the adapter that raises one of these would be blamed on the response; `__cause__` still shows it. In a union, these two values still end the call instead of trying the next member
- **Rejected:** none

### Test

In `endpoint/tests/test_properties.py`, move the two `StdlibAdapter` cases out of `test_a_value_that_still_escapes`, whose strict expected failures would fail the suite, into a test that expects `ResponseValidationError`.

### Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- `DefinitionError` derives only from `EndpointError`, so it still passes through. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.

## Checked

- **The rest of U-90 to U-92**: the msgspec and Pydantic parts are real and are in adapters.msgspec-01 and adapters.pydantic-01. U-90 does not touch this adapter: a lone surrogate gives an Endpoint error for every type tried.
