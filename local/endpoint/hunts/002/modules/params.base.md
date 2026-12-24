# Module: params.base

- Stage: verified
- File: endpoint/src/endpoint/params/base.py

## params.base-01: A custom `Param` for the query passes `check_operations`, then every call raises an empty `AssertionError`

- Severity: low
- Type: bug
- Where: `endpoint/src/endpoint/binding/resolve.py:176`, `resolve_marker`; `endpoint/src/endpoint/operations/arguments.py:157`, `encode_argument`
- Files: `endpoint/src/endpoint/binding/resolve.py`, `endpoint/tests/test_binding.py`
- Depends: none
- After: none
- Question: none
- Note: none
- Verdict: confirmed

### Problem

`Param`, `Query` and `Location` are public. A subclass of `Param` that returns `Location.QUERY` without subclassing `Query` is accepted, and `check_operations` passes. Each call then raises an `AssertionError` with no text.

- **Actual:** `AssertionError ''`.
- **Expected:** `DefinitionError` from `check_operations`.
- **Who meets it:** an SDK author writing a marker from the base class. It fails on the first call: low.
- **Why it is worth fixing:** no guide or example writes such a marker, but `Param` is public, `check_operations` passes a declaration that cannot work, and the empty `AssertionError` escapes `except EndpointError`, against `docs/guides/errors.md`. The fix is one check.

### Evidence

```python
from dataclasses import dataclass
from typing import Annotated
from endpoint import Client, Location, Param, Resource, mount, operation
from endpoint.testing import MockTransport, check_operations

@dataclass(frozen=True, slots=True)
class Filter(Param):
    @property
    def location(self) -> Location:
        return Location.QUERY

class R(Resource):
    @operation.get("/x")
    def get(self, q: Annotated[str | None, Filter()] = None) -> dict: ...

class Api(Client):
    HOST = "https://a.test"

    @mount()
    def r(self) -> R: ...

api = Api(transport=MockTransport([]))
for label, call in (("check_operations", lambda: check_operations(api)), ("get('v')", lambda: api.r.get("v"))):
    try:
        call()
        print(label, "-> passed")
    except Exception as exc:
        print(label, "->", type(exc).__name__, repr(str(exc)))
```

```text
check_operations -> passed
get('v') -> AssertionError ''
```

Python 3.12.10 and 3.14.3 print the same.

### Cause

`encode_argument` needs `style`, `send_none` and `spread`, and asserts `isinstance(marker, Query)` (`arguments.py:157`). Nothing earlier checks it. Under `python -O` the next line raises `AttributeError` instead.

### Context

- **Known as U-62.**
- **Callers:** `plan_binding` calls `resolve_marker` for every parameter.
- **Same fault elsewhere:** custom header, path and body markers need no subclass: they use `Param`'s own methods or `getattr`.
- **Must keep working:** subclasses of `Query`; a bare `Param` still says it "names no place".
- **Useful:** `check_wire_names` already tests `isinstance(marker, Query)`.

### Fix

```python
    if explicit is not None:
        # Only a `Query` says how a list or a `None` is written.
        if explicit.location is Location.QUERY and not isinstance(
            explicit, Query,
        ):
            raise DefinitionError(
                f"{qualname!r} annotates {name!r} with {explicit!r}, a query "
                f"marker which does not subclass Query",
            )
```

- **Tried:** yes. `check_operations` and calls raise the `DefinitionError`. Suite 3023 and 3031 passed; ruff, mypy, pyright clean.
- **Behavior changes:** an Endpoint error, earlier. Nothing that works today changes.
- **Trade-offs:** such a marker stays unsupported.
- **Rejected:** `getattr` defaults in `encode_argument`, to support it: more code for a use nobody asked for.

### Test

In `endpoint/tests/test_binding.py`, beside `test_a_marker_that_names_no_place_is_refused`: the class above raises `DefinitionError` matching "does not subclass Query".

### Verified

- Reproduced on 3.12 and 3.14; under `python -O` it is `AttributeError: 'F' object has no attribute 'spread'`. Custom `Param` subclasses for the header and the body work today, as said.
- Ran the fix: the query marker raises `DefinitionError`, the other two are unchanged, the suite gives 3023 and 3031 passed, and ruff, mypy and pyright are clean.

## Checked

- Every problem looked at here became a finding or proved wrong.
