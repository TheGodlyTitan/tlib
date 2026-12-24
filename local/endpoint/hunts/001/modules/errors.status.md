# Module: errors.status

- Stage: verified
- File: endpoint/src/endpoint/errors/status.py

## errors.status-01: No test checks two promises of `combine_errors`

- Severity: low
- Type: test
- Where: `endpoint/src/endpoint/errors/status.py:164-180`. `combine_errors`, lines 164-180; the tests belong in `tests/test_error_base.py`
- Files: `endpoint/tests/test_error_base.py`
- Depends: none
- Status: open
- Question: none
- Note: none

### Problem

The code is right today, but two of its promises can break unnoticed. First, the docstring says what `base` defines wins over `error`. An SDK whose `ERROR_BASE` defines its own `retry_after` relies on this. Second, the combined class is kept per pair. If it were kept by the status class alone, two SDKs in one process would raise each other's errors, and `except` clauses would miss them.

### Evidence

Two changes to a copy of the module each leave the whole `tests` folder passing (1603 passed, 1 skipped):

```python
# Mutation 23: the parents of the built class swapped
(error, base),       # was (base, error)

# Mutation 22: the lookup ignores the base
combined = next((v for (b, e), v in COMBINED_ERRORS.items() if e is error), None)
# was COMBINED_ERRORS.get((base, error))
```

The existing tests use one `ERROR_BASE` (`ApiError`), and it defines nothing that a status class also defines.

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 22 | 168 | Lookup by `error` alone | full | Survived | errors.status-01. Caught with its tests |
| 23 | 172 | Parents of the built class swapped | full | Survived | errors.status-01. Caught with its tests |

### Cause

Nothing in the test suite guards these lines.

`endpoint/src/endpoint/errors/status.py:163-181`:

```python
    """
    if issubclass(error, base):
        return error
    if issubclass(base, error):
        return base
    combined = COMBINED_ERRORS.get((base, error))
    if combined is None:
        built = type(
            f"{base.__name__}[{error.__name__}]",
            (base, error),
            {
                "__module__": base.__module__,
                "__doc__":    error.__doc__,
                "_PARENTS":   (base, error),
            },
        )
        combined = COMBINED_ERRORS.setdefault((base, error), built)
    return combined

```

### Context

- **Callers:** `combine_errors` is used at `endpoint/src/endpoint/errors/rules.py:88`, `endpoint/src/endpoint/errors/status.py:195`. Found by searching for the name.

### Fix

No source change. Add to `tests/test_error_base.py`:

```python
def test_the_base_wins_over_the_class_for_the_status():
    class Late(HTTPStatusError):
        retry_after = 5.0

    class Slow(Api):
        ERROR_BASE = Late

    error = fail(lambda api: api.things.read(), 429, kind=Slow)
    assert isinstance(error, RateLimitError)
    assert error.retry_after == 5.0


def test_two_clients_do_not_share_a_combined_class():
    class OtherError(HTTPStatusError):
        """Another API's own error."""

    class Other(Api):
        ERROR_BASE = OtherError

    first  = fail(lambda api: api.things.read(), 404)
    second = fail(lambda api: api.things.read(), 404, kind=Other)
    assert isinstance(second, OtherError)
    assert not isinstance(second, ApiError)
    assert not isinstance(first, OtherError)
```

Tried in a copy: `tests/test_error_base.py` passes on Python 3.12 and 3.14 (21 passed), the full `tests` folder passes on 3.14, and ruff is clean. With the new tests, mutation 23 fails the first one and mutation 22 fails the second.

**Trade-offs and behavior changes:**

None. Tests only.

### Test

The two tests above.

### Verified

confirmed -- both mutants pass the full suite on 3.14, and each test fails on its own mutant

## Considered

- A copied error whose body is XML has `body` as `None`. The class docstring says so. The codecs belong to the client and may not pickle. `detail` and the message are kept as text.
- `combine_errors` raises a bare `TypeError` where the two classes list shared parents in opposite orders, for example `Api(Mixin, HTTPStatusError)` and `Gone(HTTPStatusError, Mixin)`. Through a client this replaces the 404. It was reproduced by script, but it needs an unusual mistake in the SDK's own classes. Python's message names the clashing parents, and the first test of that status shows it. An `ERROR_BASE` whose `__init_subclass__` needs an argument fails in the same way.
- A subclass with `__slots__` loses those values when copied. Python's own exceptions do the same: only `__dict__` is carried. The base has a `__dict__`, so slots gain nothing here.
- A subclass whose `__new__` needs the response cannot be copied. The comment and docstrings promise support for an own `__init__`, not `__new__`. Keyword-only `__init__` arguments work, checked by script.
- `rebuild_error` skips `__init__`. A subclass may take other arguments (`Told` in the tests), and `args` holds the message alone.
- Combining a class that is already combined gives an error that does not pickle. The engine never does it: `base` is always the client's `ERROR_BASE`, and rules name ordinary classes. `combine_errors` is not exported from `endpoint.errors`.
- `COMBINED_ERRORS` never drops a class. It holds one per pair of declared classes, which is a small fixed number. Its `setdefault` keeps one class when two threads build at once.
- `__str__` calls `_explanation()` and not `detail`. A subclass may build `detail` from `str(self)`, which would then recurse. Mutation 4 shows the test for it.
- `_explain` is set by `engine/failures.py` after construction. This lets a subclass define its own `__init__`, as the comment says.
- Notes added with `add_note` survive copying and pickling, checked by script on both Pythons. The cause and traceback do not, as with any pickled Python exception.
- No entry in `elsewhere.md` is about this module.

Every mutation tried is in `../original/modules/errors.status.md`.

## Minor

- none

## Unproven

- none
