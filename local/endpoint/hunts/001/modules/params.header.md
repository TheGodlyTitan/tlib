# Module: params.header

- Stage: verified
- File: endpoint/src/endpoint/params/header.py

## params.header-01: No test checks every underscore is replaced, or that an alias is kept as written

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/params/header.py:21-23`. `Header.wire_name`, `src/endpoint/params/header.py` lines 21-23
- Files: `endpoint/tests/test_core.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

Two ordinary breakages pass the whole suite. A name with two underscores could send `x-api_key`. An alias such as `X_Tag` could be rewritten to `X-Tag`. Either would send the wrong header to SDK users. The code is correct today.

### Evidence

Mutations M4 and M5 below, run against the full `tests` folder on a copy of the snapshot (Python 3.14). The unmutated copy gave `1603 passed, 1 skipped`.
```
M4  return (self.alias or python_name).replace("_", "-")        rc 0  1603 passed, 1 skipped
M5  return self.alias or python_name.replace("_", "-", 1)       rc 0  1603 passed, 1 skipped
```
The only test of the rule is `test_a_header_parameter_reads_underscores_as_hyphens` in `tests/test_core.py`. It uses `if_match`, which has one underscore and no alias. `docs/operations.md` line 102 states the rule: "Underscores become hyphens".

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| M4 | 23 | alias hyphenated too | full `tests` | survived | params.header-01 |
| M5 | 23 | only the first underscore replaced | full `tests` | survived | params.header-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/params/header.py:20-23`:

```python

    def wire_name(self, python_name: str) -> str:
        """Return the header name, with underscores read as hyphens."""
        return self.alias or python_name.replace("_", "-")
```

### Context

- **Callers:** `Header` is not used elsewhere in the package by name. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_binding.py`, `endpoint/tests/test_execution.py`, `endpoint/tests/test_reliability.py`, `endpoint/tests/test_client.py`.

### Fix

No source change. Add to `tests/test_core.py`:
```python
def test_every_underscore_of_a_name_is_a_hyphen_and_an_alias_is_kept():
    def op(
        self,
        x_api_key: Annotated[str, Header()]        = "",
        tag:       Annotated[str, Header("X_Tag")] = "",
    ) -> None: ...

    plan = plan_for(op)
    assert [spec.wire for spec in plan.headers] == ["x-api-key", "X_Tag"]
```

**Trade-offs and behavior changes:**

None. Test only. Checked on the copy: full `tests` gave `1604 passed, 1 skipped`, ruff passed on `src tests examples`, mypy passed. No public name changes.

### Test

The test above. It fails under M4 and under M5 (`1 failed, 1603 passed` each).

### Verified

confirmed -- mutations M4 and M5 pass the full `tests` folder and fail the proposed test

## Considered

- `from_` is sent as `from-`, not `from`. This follows the documented rule literally. `alias="From"` covers it, and no example or test has such a name.
- An alias is not hyphenated. An alias is the exact wire name, and some APIs use underscores in header names.
- `self.alias or ...` treats `alias=""` as no alias. `Param.wire_name` does the same, and an empty header name cannot be sent anyway.
- `Header` overrides `wire_name` rather than the binder special-casing headers. The naming rule stays with the marker it belongs to.
- `location` and `wire_name` live in a module of their own, one class per module, as the owner decided.
- No case folding here. Header names are compared without case in `check_wire_names` (`binding/resolve.py`), and the written case is kept on the wire.

Every mutation tried is in `../original/modules/params.header.md`.

## Minor

- none

## Unproven

- none
