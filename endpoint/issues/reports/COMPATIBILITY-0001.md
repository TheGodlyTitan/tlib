---
id: COMPATIBILITY-0001
title: "On the oldest supported msgspec, sending an enum of floats raises a raw `EncodeError`"
type: compatibility
severity: low
status: fixed
where: "src/endpoint/adapters/msgspec.py:95"
symbol: "MsgspecAdapter.encode"
files:
  - "src/endpoint/adapters/msgspec.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-002/adapters.msgspec-02"
question: ""
answer: ""
note: ""
commits:
  - "a993c1dbcf50d58629eaa236c7f4e103dfb2f164"
duplicate_of: ""
---

## Problem

On msgspec 0.18.4, sending an enum whose values are neither text nor whole numbers raises msgspec's own error.

- **Actual:** `msgspec.EncodeError`, which is not an `EndpointError`.
- **Expected:** `RequestEncodingError`, or the body, as from msgspec 0.19.0 on. `endpoint/docs/compatibility.md:25` supports 0.18.4 and later.
- **Who meets it:** only a user held at msgspec 0.18.4 who sends such an enum. Low because it is rare and fails visibly.

## Evidence

```python
from enum import Enum
from endpoint import MsgspecAdapter

class Rate(Enum):
    HALF = 0.5

try:
    print(MsgspecAdapter().encode({"rate": Rate.HALF}))
except Exception as exc:
    print(type(exc).__module__, type(exc).__name__, "|", exc)
```

```text
msgspec EncodeError | Only enums with int or str values are supported
```

That is Python 3.12.10 with msgspec 0.18.4. Versions 0.19.0, 0.20.0, 0.21.1, 0.22.0 and 0.23.0 write `b'{"rate":0.5}'`. An enum holding `None` behaves the same way.

## Cause

- `msgspec.json.encode` (line 87) raises `EncodeError`, whose base is `msgspec.MsgspecError`, not `ValueError`.
- Line 95 catches only `(TypeError, ValueError, RecursionError)`.

## Context

- **Known as:** U-21, first half. The second half is under Minor.
- **Callers:** `AdapterRegistry.encode` (`endpoint/src/endpoint/adapters/registry.py:140`) passes the error on.
- **Same fault elsewhere:** none. Decoding into such an enum gives `DefinitionError` on every version.
- **Must keep working:** the check for NaN below line 88 raises `ValueError` and must still be caught.
- **Useful:** none

Legacy HUNT-002/adapters.msgspec-02 · local/endpoint/hunts/002/findings.md:83 · local/endpoint/hunts/002/modules/adapters.msgspec.md:125

`endpoint/src/endpoint/adapters/msgspec.py:95`, `MsgspecAdapter.encode`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits a993c1d.

HUNT-001/U-21 · remaining.md:110 · **U-21**, `adapters.msgspec`: On msgspec 0.18.4 an enum with a float value raises a bare `EncodeError`, and unhashable items for `set[Any]` raise `DefinitionError`.

## Fix

Name msgspec's base error in the clause. `msgspec` is already imported there.

```python
        except (
            msgspec.MsgspecError, TypeError, ValueError, RecursionError,
        ) as exc:
```

- **Tried:** yes, in the scratch copy of adapters.msgspec-01. On 0.18.4 the script gives `RequestEncodingError`. Full suite results are listed there.
- **Behavior changes:** only the class of this error, on 0.18.4.
- **Trade-offs:** none
- **Rejected:** raising the oldest supported version to 0.19.0, a larger promise to change for one enum.

## Test

In `endpoint/tests/test_adapters.py`, the msgspec section: encode an enum of a float. Either the body is `b'{"rate":0.5}'` or `RequestEncodingError` is raised. It can fail only in the CI job for the oldest versions.

## Verified

- Ran the script on 3.12 with msgspec 0.18.4: the output is as shown, and with the fix it is `RequestEncodingError`. On 0.23.0 the body is written, before and after.
- The full suite on 3.12 with Pydantic 2.4.2 and msgspec 0.18.4 gives the same failures with the fix as without it, all in two examples that need newer versions (`endpoint/docs/compatibility.md:27`), and one more that comes by chance: the `SystemError` under Unproven, which a direct call also gives without the fix.
- Ran U-20 and the second half of U-21 on the old and new versions: both are true, are already Endpoint errors that name the cause, and belong under Minor.
- Checked with the other adapter findings, as listed under adapters.generics-01.
