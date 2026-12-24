# Module: params.location

- Stage: verified
- File: endpoint/src/endpoint/params/location.py

## params.location-01: No test checks the values of `Location`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/params/location.py:13-16`. `Location`, lines 13-16
- Files: `endpoint/tests/test_binding.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

`Location` is a public `StrEnum`, so its values are part of what a caller sees. `spec.location == "query"` works, and the duplicate wire name error prints the value ("as the query parameter"). Any value can be renamed, or two values swapped, and the whole suite still passes. `tests/public_interface.txt` records the member names only.

### Evidence

Mutations 2 to 5 and 12 below. Each ran the full `tests` folder on a mutated copy and passed (1603 passed, 1 skipped), the same result as the unmutated copy.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 2 | 13 | `PATH = "route"` | full `tests` | survived | params.location-01 |
| 3 | 14 | `QUERY = "params"` | full `tests` | survived | params.location-01 |
| 4 | 15 | `HEADER = "headers"` | full `tests` | survived | params.location-01 |
| 5 | 16 | `BODY = "content"` | full `tests` | survived | params.location-01 |
| 12 | 13-14 | `PATH` and `QUERY` values swapped | full `tests` | survived | params.location-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/params/location.py:12-16`:

```python

    PATH   = "path"
    QUERY  = "query"
    HEADER = "header"
    BODY   = "body"
```

### Context

- **Callers:** `Location` is used at `endpoint/src/endpoint/binding/argument.py:49`, `endpoint/src/endpoint/binding/plan.py:107`, `endpoint/src/endpoint/binding/resolve.py:108`, `endpoint/src/endpoint/binding/resolve.py:121`, `endpoint/src/endpoint/binding/resolve.py:122`, `endpoint/src/endpoint/binding/resolve.py:123`, `endpoint/src/endpoint/binding/resolve.py:158`, `endpoint/src/endpoint/binding/resolve.py:249` and 15 more places. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_reliability.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_renewal.py`.

### Fix

Add to `tests/test_binding.py`, and add `Location,` to its `from endpoint import (...)` block:
```python
def test_a_location_reads_as_the_request_part_it_names():
    assert {each.name: each.value for each in Location} == {
        "PATH":   "path",
        "QUERY":  "query",
        "HEADER": "header",
        "BODY":   "body",
    }
```

**Trade-offs and behavior changes:**

A deliberate change to a value must now also change this test. No source or public API change. Checked on a copy (Python 3.14): 1604 passed, 1 skipped; ruff on `tests` and `src` passed; mypy found no issues in 232 files.

### Test

The test above. It fails for each of mutations 2 to 5 and 12.

### Verified

confirmed -- mutations 2 to 5 and 12 pass the full `tests` folder and fail the proposed test

## Considered

- `from __future__ import annotations` (line 1) does nothing here, because the module has no annotations. It has no effect on behaviour and matches the header of the other modules. Not worth a change.
- `StrEnum` rather than a plain `Enum`: `check_wire_names` in `binding/resolve.py` puts `{spec.location}` straight into its error message, which needs the plain value. The public interface record also pins the base class.
- No `COOKIE` member: nothing places an argument in a cookie, and there is no marker for it.
- `Location` is also the name of an HTTP response header (used in `engine/hops.py`). The docstring and the members make the meaning here clear, and the name is public. No rename.
- No entry in `elsewhere.md` is about this module.

Every mutation tried is in `../original/modules/params.location.md`.

## Minor

- none

## Unproven

- none
