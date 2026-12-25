---
id: CONTRACT-0062
title: "With `MsgspecAdapter`, a typing mistake in a model's annotation raises a raw `SyntaxError`"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/msgspec.py:55"
symbol: "MsgspecAdapter.decode"
files:
  - "src/endpoint/adapters/msgspec.py"
  - "tests/test_adapters.py"
depends: []
after:
  - "BUG-0133"
known_as:
  - "HUNT-002/adapters.msgspec-03"
question: ""
answer: ""
note: ""
commits:
  - "925596b612bbe638dc4fd0cd42c7ac9392d7a628"
duplicate_of: ""
---

## Problem

A model has a quoted annotation with a mistake in it, such as `"str["`.

- **Actual:** a raw `SyntaxError` from the first call that reads the model.
- **Expected:** `DefinitionError`, which `StdlibAdapter` raises for the same model.
- **Who meets it:** someone writing a new model, on its first use. The message shows the mistake.

## Evidence

```python
from dataclasses import dataclass
from endpoint import MsgspecAdapter, StdlibAdapter

@dataclass
class Book:
    title: "str["  # a typing mistake

for adapter in (StdlibAdapter(), MsgspecAdapter()):
    for call in (
        lambda: adapter.decode(b'{"title": "Dune"}', Book),
        lambda: adapter.convert({"title": "Dune"}, Book),
    ):
        try: call()
        except Exception as exc: print(type(adapter).__name__, "->", type(exc).__name__)
```

```text
StdlibAdapter -> DefinitionError
StdlibAdapter -> DefinitionError
MsgspecAdapter -> SyntaxError
MsgspecAdapter -> SyntaxError
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`decode` and `convert` take `TypeError` and `NameError` as signs of a type that cannot be built. A `SyntaxError` is neither.

## Context

- **Callers:** `engine/responses.py`, for every body
- **Same fault elsewhere:** adapters.pydantic-02 is the same fault there; `StdlibAdapter` is right
- **Must keep working:** a wrong value is still `ResponseValidationError`
- **Useful:** none

Legacy HUNT-002/adapters.msgspec-03 · local/endpoint/hunts/002/findings.md:84 · local/endpoint/hunts/002/modules/adapters.msgspec.md:205

`endpoint/src/endpoint/adapters/msgspec.py:55`, `MsgspecAdapter.decode`

Baseline 6d97b68b0d02. Recorded outcome fixed. Legacy commits 925596b.

## Fix

Add it to both clauses.

```python
        except (TypeError, NameError, SyntaxError) as exc:
            raise unbuildable(target, exc) from exc
```

- **Tried:** yes: the script shows the expected result, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** a model whose `__post_init__` raises `SyntaxError` itself, as `ast.literal_eval` does for bad text, is reported as a type that cannot be built. Today that error escapes raw
- **Rejected:** none

## Test

In `endpoint/tests/test_adapters.py`, the msgspec section: the model of the script raises `DefinitionError` from `decode` and `convert`.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: named the trade-off for a model that itself raises `SyntaxError`, found by running one.
