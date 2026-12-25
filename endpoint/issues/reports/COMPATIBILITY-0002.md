---
id: COMPATIBILITY-0002
title: "On the oldest supported msgspec, a huge whole number for a `float` field raises a raw `SystemError`"
type: compatibility
severity: low
status: fixed
where: "src/endpoint/adapters/msgspec.py:74"
symbol: "MsgspecAdapter.convert"
files:
  - "src/endpoint/adapters/msgspec.py"
  - "tests/test_adapters.py"
depends: []
after:
  - "BUG-0133"
known_as:
  - "HUNT-002/adapters.msgspec-04"
question: ""
answer: ""
note: ""
commits:
  - "a1dd6161accee5e32da3edab898d06c4cdc40ec0"
duplicate_of: ""
---

## Problem

`convert` is given a Python integer above about 1.8e308 for a `float`, on msgspec 0.18.4.

- **Actual:** a raw `SystemError` from inside msgspec.
- **Expected:** `ResponseValidationError`, as on newer versions.
- **Who meets it:** no response: JSON and text with the same digits are refused properly. But `10 ** 400` is among the values of `endpoint/tests/test_properties.py`, so the CI job for the oldest versions can fail by chance: 3 of 8 runs did.

## Evidence

```python
import msgspec
from endpoint import MsgspecAdapter

print("msgspec", msgspec.__version__)
try: MsgspecAdapter().convert(10 ** 400, float)
except Exception as exc: print(type(exc).__name__)
```

```text
msgspec 0.18.4
SystemError
```

Python 3.12.10 with msgspec 0.18.4. With 0.23.0, on 3.12 and 3.14, it is `ResponseValidationError`.

## Cause

msgspec 0.18.4 returns a result with an exception still set, which Python reports as `SystemError`. `convert` does not catch it.

## Context

- **Callers:** `engine/responses.py`, after a codec
- **Same fault elsewhere:** `decode` gives `ResponseValidationError` for the same digits
- **Must keep working:** the same number is accepted for `int`, `Decimal` and `float | int`
- **Useful:** msgspec fixed it in a later version

Legacy HUNT-002/adapters.msgspec-04 · local/endpoint/hunts/002/findings.md:85 · local/endpoint/hunts/002/modules/adapters.msgspec.md:288

`endpoint/src/endpoint/adapters/msgspec.py:74`, `MsgspecAdapter.convert`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits a1dd616.

## Fix

Name it beside the other refusals in `convert`.

```python
        except (
            msgspec.ValidationError, RecursionError, SystemError, *REFUSALS,
        ) as exc:
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** raising the oldest supported msgspec for one value nobody sends

## Test

In `endpoint/tests/test_adapters.py`, the msgspec section: `convert(10 ** 400, float)` raises `ResponseValidationError`. It can fail only in the CI job for the oldest versions.

## Verified

- Ran the script on all three: `SystemError` with msgspec 0.18.4, `ResponseValidationError` with 0.23.0.
- Ran the property test for this adapter with the oldest dependencies and no saved examples: 3 of 8 runs failed. Later runs show this `SystemError`, with `10 ** 400` and `float`.
- With the fix the oldest dependencies give `ResponseValidationError` for `float`, `list[float]`, `dict[str, float]` and `float | None`. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the title said a decimal field, but `Decimal` works and only `float` fails. Added how often the property test fails.
