# Module: errors.rules

- Stage: verified
- File: endpoint/src/endpoint/errors/rules.py

## errors.rules-01: The status table is tested against itself

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/errors/rules.py:32`, `endpoint/tests/test_core.py:276`. `STATUS_ERRORS`, line 32; `tests/test_core.py` line 276
- Files: `endpoint/tests/test_core.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The test takes its cases from `STATUS_ERRORS`, so it expects whatever the table says. Five changes to the table pass the whole `tests` folder: removing 304, 400, 409 or 422, and mapping 409 to `BadRequestError`. Any of them would break a caller's `except ConflictError:` (or the other class) with no test failing.

### Evidence

The test:
```python
@pytest.mark.parametrize("status, expected", sorted(STATUS_ERRORS.items()))
def test_each_mapped_status_resolves(status, expected):
    assert status_error(status) is expected
```
Mutation rows 1, 2, 6, 7 and 9 below. Unmutated copy: `1603 passed, 1 skipped`. Each of those mutants also: exit code 0.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 33 | remove `304: NotModifiedError` | `tests` | SURVIVED | errors.rules-01 |
| 2 | 34 | remove `400: BadRequestError` | `tests` | SURVIVED | errors.rules-01 |
| 6 | 38 | remove `409: ConflictError` | `tests` | SURVIVED | errors.rules-01 |
| 7 | 39 | remove `422: UnprocessableEntityError` | `tests` | SURVIVED | errors.rules-01 |
| 9 | 38 | `409: ConflictError` -> `409: BadRequestError` | `tests` | SURVIVED | errors.rules-01 |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/errors/rules.py:31-33`:

```python

STATUS_ERRORS: dict[int, type[HTTPStatusError]] = {
    304: NotModifiedError,
```

### Context

- **Callers:** `STATUS_ERRORS` is used at `endpoint/src/endpoint/errors/rules.py:113`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`, `endpoint/tests/test_error_base.py`.

### Fix

Write the table out in the test. Import the six classes `test_core.py` does not import yet, and drop the `STATUS_ERRORS` import.
```python
@pytest.mark.parametrize("status, expected", [
    (304, NotModifiedError),
    (400, BadRequestError),
    (401, AuthenticationError),
    (403, ForbiddenError),
    (404, NotFoundError),
    (409, ConflictError),
    (422, UnprocessableEntityError),
    (429, RateLimitError),
])
def test_each_mapped_status_resolves(status, expected):
    assert status_error(status) is expected
```

**Trade-offs and behavior changes:**

The table is written twice. A new status must be added to both. No API change.

### Test

This is the test. In a copy it passes (`1603 passed, 1 skipped`), and all five mutants then fail with `1 failed`.

### Verified

confirmed -- all five mutants pass the full suite on 3.14, and the written-out table fails on each

## errors.rules-02: `status_error` has an `overrides` parameter that only tests use

- Severity: low
- Type: simplicity
- Where: `endpoint/src/endpoint/errors/rules.py:91-111`. `status_error`, lines 91-111
- Files: `endpoint/src/endpoint/errors/rules.py`, `endpoint/tests/test_core.py`
- Depends: errors.rules-01
- Status: open
- Question: Remove the unused `overrides` parameter of the public `status_error`? Recommended: Yes.
- Note: none

### Problem

The docstring says `overrides` holds the "per-operation or per-component mappings that win over the defaults". The engine never passes it. Real overrides are merged in `operations/base.py` (line 272) and read by `error_class` with `rules.get(status)`, which also handles function rules. A reader is led to a second override path that does not run.

### Evidence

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

### Cause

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

### Context

- **Callers:** `status_error` is used at `endpoint/src/endpoint/errors/rules.py:87`. Found by searching for the name.
- **Related findings:** components.base-01.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_core.py`.

### Fix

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

### Test

The remaining `status_error` tests. With fixes 01 and 02 in a copy: `tests` and `examples` give `2034 passed, 1 skipped` on 3.14 and `2032 passed, 3 skipped` on 3.12; ruff and mypy pass. Pyright was not run.

### Verified

confirmed -- no caller outside the tests, checked in `src`, `tests`, `examples`, `docs` and the changelog. It does not conflict with components.base-01, which adds `check_errors` to the same module: both were applied together and pass

## Considered

- A function rule that returns `None` skips the maps further out and uses the framework default. So a client's `{403: MyForbidden}` is not used when a component's function for 403 returns `None`. The docstring of `response_error`, `operations.md` and `guides/errors.md` all say `None` means the framework's own class.
- A function rule that raises is not caught, so its exception replaces the status error. `read_message` catches, but a rule does not. `tests/test_failures.py` (the "error rule" case) expects the caller's exception to come out, with the stream closed.
- The rule runs twice for a retried or finally rejected call (retry policy, then the exception). This is a recorded decision.
- `chosen or status_error(status)` tests truth, not `is None`. A class is always true unless its metaclass says otherwise.
- `response_error` writes `response.request` into the message, which is `None` for a hand-built `Response`. Both transports and the mock router set it, and the request's `str` hides credentials.
- `STATUS_ERRORS` is a plain mutable dict in capitals. Nothing in the package writes to it, and `ERRORS` is the documented way to change a mapping.
- `examples/stripe/errors.py` has its own `STATUS_ERRORS` with another meaning. It is private to that example.
- The module's place and imports are right: it needs only `status.py` at run time, as `errors/__init__.py` promises.

Every mutation tried is in `../original/modules/errors.rules.md`.

## Minor

- none

## Unproven

- none
