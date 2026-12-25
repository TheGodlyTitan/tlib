---
id: SIMPLICITY-0002
title: "`status_error` has an `overrides` parameter that only tests use"
type: simplicity
severity: low
status: fixed
where: "src/endpoint/errors/rules.py:91-111"
symbol: "status_error"
files:
  - "src/endpoint/errors/rules.py"
  - "tests/test_core.py"
depends:
  - "TEST-0053"
after: []
known_as:
  - "HUNT-001/errors.rules-02"
question: "Remove the unused `overrides` parameter of the public `status_error`? Recommended: Yes."
answer: "recommended"
note: ""
commits:
  - "430aa2ea29d7e354023a17d1be24cd00173ef7bf"
duplicate_of: ""
---

## Problem

The docstring says `overrides` holds the "per-operation or per-component mappings that win over the defaults". The engine never passes it. Real overrides are merged in `operations/base.py` (line 272) and read by `error_class` with `rules.get(status)`, which also handles function rules. A reader is led to a second override path that does not run.

## Evidence

Every call to `status_error` in `src`, `tests` and `examples`:
```
src/endpoint/errors/rules.py:87            chosen or status_error(status)
tests/test_core.py:278, 282, 286           status_error(status)
tests/test_core.py:291-293, 299            status_error(..., overrides)   <- the only users
examples/minecraft/tests/test_minecraft.py:500   status_error(status)
```
`status_error` is not exported from `endpoint`, is not in `docs/reference.md` and is not in `tests/public_interface.txt`. The parameter has been there since the first commit of the module; no later caller appeared.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 22 | 109 | `overrides` never read | `tests` | caught | goes away with errors.rules-02 |

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/errors/rules.py:90-112`:

```python

def status_error(
    status:    int,
    overrides: Mapping[int, type[HTTPStatusError]] | None = None,
) -> type[HTTPStatusError]:
    """Return the exception class for one HTTP status code.

    Resolution runs most specific first: an exact match in `overrides`,
    then an exact match in `STATUS_ERRORS`, then the class for the status
    family. Any unmapped 5xx is `InternalServerError`; anything else
    unmapped is `HTTPStatusError`.

    Parameters
    ----------
    overrides : `Mapping[int, type[HTTPStatusError]]` | `None`
        Per-operation or per-component mappings that win over the
        defaults. `None` consults the defaults alone.
    """
    if overrides is not None:
        mapped = overrides.get(status)
        if mapped is not None:
            return mapped

```

## Context

- **Callers:** `status_error` is used at `endpoint/src/endpoint/errors/rules.py:87`. Found by searching for the name.
- **Related findings:** components.base-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

Legacy HUNT-001/errors.rules-02 · local/endpoint/hunts/001/findings.md:255 · local/endpoint/hunts/001/modules/errors.rules.md:88

`endpoint/src/endpoint/errors/rules.py:91-111`. `status_error`, lines 91-111

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/errors.rules.md:37, trace.md:166. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 430aa2e.

## Fix

Remove the parameter and its branch.
```python
def status_error(status: int) -> type[HTTPStatusError]:
    """Return the exception class for one HTTP status code.

    An exact match in `STATUS_ERRORS` wins, then the class for the status
    family. Any unmapped 5xx is `InternalServerError`; anything else
    unmapped is `HTTPStatusError`.
    """
    default = STATUS_ERRORS.get(status)
    if default is not None:
        return default

    if 500 <= status < 600:
        return InternalServerError

    return HTTPStatusError
```
In `tests/test_core.py`, delete `test_a_status_an_override_leaves_out_keeps_its_own_class` and `test_an_override_wins_over_the_default`.

**Trade-offs and behavior changes:**

`status_error` is in `endpoint.errors.__all__`, so code that imports it from there and passes `overrides` would break. Nothing in the repository does. The package has one public root, `endpoint`, which does not export it.

## Test

The remaining `status_error` tests. With fixes 01 and 02 in a copy: `tests` and `examples` give `2034 passed, 1 skipped` on 3.14 and `2032 passed, 3 skipped` on 3.12; ruff and mypy pass. Pyright was not run.

## Verified

confirmed -- no caller outside the tests, checked in `src`, `tests`, `examples`, `docs` and the changelog. It does not conflict with components.base-01, which adds `check_errors` to the same module: both were applied together and pass
