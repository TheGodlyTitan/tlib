---
id: CONTRACT-0043
title: "A refused value for a fixed parameter does not name the parameter"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/segments.py:72-78"
symbol: "check_fixed"
files:
  - "src/endpoint/messages/segments.py"
  - "tests/test_security.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.segments-02"
question: ""
answer: ""
note: ""
commits:
  - "08f67fd3fa486cd3e78812889ca4814de978cd64"
duplicate_of: ""
---

## Problem

If the supplied value has no path text (`None`, `""`, `".."`), the error comes from inside `same_segment`. It does not name the parameter and does not say it is fixed. For `None` it tells the caller to set `encoder=`, which does not help. A wrapper that forwards an optional `kind=None` meets this. Other path errors name the parameter (`render_named` in `template.py`).

## Evidence

A mount `@namespace(path="/{kind}", kind="y")` on a resource with `def get(self, n: int, kind: str | None = None)`:
```
api.items.get(1, kind=None)
  RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
api.items.request("GET","/1",dict,path_params={"kind": None})
  RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
api.items.request("GET","/1",dict,path_params={"kind": ""})
  RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/segments.py:71-78`:

```python

def check_fixed(name: str, declared: object, supplied: object) -> None:
    """Raise if a call contradicts a value its mount fixed."""
    if not same_segment(declared, supplied):
        raise RequestValidationError(
            f"path parameter {name!r} is fixed to {declared!r} by the mount "
            f"and cannot be {supplied!r}",
        )
```

## Context

- **Callers:** `check_fixed` is used at `endpoint/src/endpoint/components/base.py:208`, `endpoint/src/endpoint/operations/arguments.py:77`. Found by searching for the name.
- **Related findings:** components.base-03.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_security.py`.

Legacy HUNT-001/messages.segments-02 · local/endpoint/hunts/001/findings.md:291 · local/endpoint/hunts/001/modules/messages.segments.md:98

`endpoint/src/endpoint/messages/segments.py:72-78`. `check_fixed`, lines 72-78

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.segments.md:56, trace.md:206. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 08f67fd.

## Fix

**The verifier's correction. It wins over the first proposal below:**

It does not reach `bind`; components.base-03 does, and the two apply together.

**First proposal:**

In `check_fixed`:
```python
try:
    same = same_segment(declared, supplied)
except RequestValidationError as exc:
    raise RequestValidationError(
        f"path parameter {name!r} is fixed to {declared!r} by the mount: "
        f"{exc}",
    ) from exc
if not same:
    raise RequestValidationError(...)  # unchanged
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Only the message text of these errors changes; the class is the same. The `encoder=` advice stays in the chained text. `bind` calls `same_segment` directly, so it is not changed (see E1).

## Test

```python
with pytest.raises(RequestValidationError, match="'kind' is fixed"):
    check_fixed("kind", "hr", None)
```
Fails on the unchanged source, passes with the fix.

The hunt named no test file. `endpoint/tests/test_security.py` is where tests of this code are now.

## Verified

confirmed -- messages rerun; the fix alone passes the suite, ruff and mypy
