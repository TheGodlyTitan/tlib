---
id: CONTRACT-0033
title: "`ResponseValidationError` docstring leaves out `unwrap` failures"
type: contract
severity: low
status: fixed
where: "src/endpoint/errors/response.py:22-26"
symbol: "ResponseValidationError"
files:
  - "src/endpoint/errors/response.py"
  - "docs/reference.md"
  - "tests/test_unwrap.py"
depends: []
after: []
known_as:
  - "HUNT-001/errors.response-01"
question: ""
answer: ""
note: ""
commits:
  - "ee98289c5e6fcb29826febfd960f715e63437c7a"
duplicate_of: ""
---

## Problem

The docstring says the body "did not satisfy the operation's response model" and that the class wraps "whatever the model adapter raised". It is also raised when the operation's `unwrap` fails. Then `__cause__` is what `unwrap` raised, such as `KeyError` or `IndexError`, not an adapter error. A caller who reads the class docstring and inspects `__cause__` as a Pydantic or msgspec error is misled. Rated low, not medium, because `docs/operations.md` line 204 to 206 states the behaviour.

## Evidence

`operations/base.py`, `BaseOperation.open_result`, raises `ResponseValidationError(...) from exc` around `self.unwrap(decoded)`. `tests/test_unwrap.py` line 167 to 169 asserts the cause is `IndexError`. The `unwrap` feature came in commit e764a0c; this docstring has not changed since the package split (859d4a7). Script, run on 3.12 and 3.14:

    from operator import itemgetter
    from endpoint import Client, Namespace, namespace, operation, ResponseValidationError
    from endpoint.testing import MockTransport, Route

    class Items(Namespace[dict]):
        PATH = "/items"
        @operation.get("/", response=dict, unwrap=itemgetter("data"))
        def one(self) -> dict: ...

    class Api(Client):
        HOST = "https://api.test"
        @namespace()
        def items(self) -> Items: ...

    api = Api(transport=MockTransport([Route.json("GET", "/items", {"other": 1})]))
    try:
        api.items.one()
    except ResponseValidationError as exc:
        print(exc)
        print("cause:", repr(exc.__cause__))

Output:

    'Items.one' could not unwrap its response: KeyError
    cause: KeyError('data')

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/errors/response.py:21-26`:

```python
class ResponseValidationError(ResponseError):
    """A decoded body did not satisfy the operation's response model.

    Wraps whatever the model adapter raised, which stays available as
    `__cause__`.
    """
```

## Context

- **Callers:** `ResponseValidationError` is used at `endpoint/src/endpoint/adapters/msgspec.py:50`, `endpoint/src/endpoint/adapters/msgspec.py:65`, `endpoint/src/endpoint/adapters/pydantic.py:78`, `endpoint/src/endpoint/adapters/pydantic.py:89`, `endpoint/src/endpoint/adapters/stdlib.py:48`, `endpoint/src/endpoint/adapters/stdlib.py:52`, `endpoint/src/endpoint/operations/base.py:407`. Found by searching for the name.
- **Must keep working:** existing tests that name this code are in `endpoint/tests/test_formats.py`, `endpoint/tests/test_adapters.py`, `endpoint/tests/test_failures.py`, `endpoint/tests/test_unwrap.py`.

Legacy HUNT-001/errors.response-01 · local/endpoint/hunts/001/findings.md:253 · local/endpoint/hunts/001/modules/errors.response.md:6

`endpoint/src/endpoint/errors/response.py:22-26`. `ResponseValidationError` docstring, lines 22 to 26

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/errors.response.md:5, trace.md:164. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits ee98289.

## Fix

Docstring only. Keep the first line, so `docs/reference.md` needs no change.

    """A decoded body did not satisfy the operation's response model.

    Also raised when the operation's `unwrap` could not read the model.
    What the adapter or `unwrap` raised stays available as `__cause__`.
    """

Tried in a scratch copy: `tests` gives 1603 passed, 1 skipped, and `ruff check src` passes.

**Trade-offs and behavior changes:**

None. No behaviour or public signature changes.

## Test

The behaviour is already covered by `tests/test_unwrap.py` line 167 to 169. No new test is needed for wording.

## Verified

confirmed -- `unwrap` failing gives `ResponseValidationError` with a `KeyError` as its cause, on 3.12 and 3.14; only text changes
