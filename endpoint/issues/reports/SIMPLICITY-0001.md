---
id: SIMPLICITY-0001
title: "The `Required` and `NotRequired` branch is never used"
type: simplicity
severity: low
status: fixed
where: "src/endpoint/adapters/structure.py:80"
symbol: "build_value"
files:
  - "src/endpoint/adapters/structure.py"
  - "tests/test_adapters.py"
depends:
  - "TEST-0020"
after: []
known_as:
  - "HUNT-001/adapters.structure-09"
question: "The Required/NotRequired branch is reached, against what the finding says: removing it stops conversion for type R = Required[date] in a TypedDict and for convert(v, Required[date]). Keep it and add a test? Recommended: yes, keep the branch and add the test."
answer: "yes, keep the branch and add the test"
note: ""
commits:
  - "d18b7cb7cfbb59a39e96806f1e8dd1553c020065"
duplicate_of: ""
---

## Problem

These markers are legal only on `TypedDict` fields. Field types come from `declared_types`, which calls `get_type_hints` without `include_extras`, and that removes them. A reader is told the walk meets them when it does not.

## Evidence

Python documentation, `typing.get_type_hints`: it replaces `Annotated[T, ...]`, `Required[T]`, `NotRequired[T]` and `ReadOnly[T]` with `T` unless `include_extras` is true. With both names removed, the full suite passes and this still builds both dates:

```python
from typing import TypedDict, Required, NotRequired
class Row(TypedDict): a: Required[date]; b: NotRequired[date]
print(build({"a": "2026-01-02", "b": "2026-01-02"}, Row))
# {'a': datetime.date(2026, 1, 2), 'b': datetime.date(2026, 1, 2)}
```

**Shared by every finding in this report:**

All output below is the same on Python 3.12 and 3.14. All fixes below were
applied together in a copy. There the full suite (1603 passed on 3.14, 1601 on
3.12), the example tests (433), mypy and ruff pass. The new tests named under
"Test" fail on the snapshot and pass on the copy, except those of -08, which
pass on both and fail on the mutants.

Every script starts with this:

```python
from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Final, Literal, NamedTuple, NewType
from endpoint import StdlibAdapter
build = StdlibAdapter().convert

@dataclass
class Card: id: int
@dataclass
class Cat: name: str = ""; meow: int = 0
@dataclass
class Dog: name: str = ""; bark: int = 0
@dataclass
class Bird: name: str = ""; wing: int = 0
```

**The mutations concerned:**

| # | Line | Change | Tests run | Result | Finding or reason |
|---|---|---|---|---|---|
| 1 | 80 | Drop `Required` and `NotRequired` from the branch | all of `tests` | survived | adapters.structure-09: the two names are never reached |

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:79-81`:

```python
        return value
    if origin in (Annotated, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
```

## Context

- **Callers:** `build_value` is used at `endpoint/src/endpoint/adapters/stdlib.py:46`, `endpoint/src/endpoint/adapters/structure.py:81`, `endpoint/src/endpoint/adapters/structure.py:168`, `endpoint/src/endpoint/adapters/structure.py:178`. Found by searching for the name.

Legacy HUNT-001/adapters.structure-09 · local/endpoint/hunts/001/findings.md:168 · local/endpoint/hunts/001/modules/adapters.structure.md:1114

`endpoint/src/endpoint/adapters/structure.py:80`. `build_value`, line 80, and two imports

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.structure.md:393, trace.md:68. Raised low, verdict confirmed, first check passed, changes test, side effect -. Converted scope is historical. Legacy commits d18b7cb.

## Fix

Drop the two names and their imports. With -02 the line becomes `if origin in (Annotated, Final):`.

**Trade-offs and behavior changes:**

None found. `Annotated` must stay, for a response type and for a type alias.

## Test

Existing tests cover it.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- the Python documentation says what is claimed, the full suite passes without the two names, and `TypedDict` fields still build on 3.12 and 3.14
