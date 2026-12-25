---
id: CONTRACT-0001
title: "Mapping keys are never built"
type: contract
severity: medium
status: fixed
where: "src/endpoint/adapters/structure.py:256-263"
symbol: "build_mapping"
files:
  - "src/endpoint/adapters/structure.py"
depends: []
after: []
known_as:
  - "HUNT-001/adapters.structure-04"
question: "Build the keys of a mapping as their declared type, and refuse a `NamedTuple`, in the default adapter? Recommended: Yes. A key type with number values, such as `dict[Literal[1, 2], X]`, then raises."
answer: "recommended"
note: ""
commits:
  - "07205e81a4a0e1c1bdcafca34438a45a33ecde51"
duplicate_of: ""
---

## Problem

`dict[date, int]`, `dict[UUID, Card]` and `dict[Size, Card]` keep text keys. A lookup by the declared key raises `KeyError`, though type checkers accept it. The documented limit is about simple values (`str`, `int`), but dates, enums and UUIDs are built everywhere else. The docstring says "every value built" and no guide mentions keys. `PydanticAdapter` and `MsgspecAdapter` both build them.

## Evidence

```python
class Size(Enum): SMALL = "s"
print(build({"2026-01-02": 1}, dict[date, int]), build({"s": 1}, dict[Size, int]))
from endpoint import PydanticAdapter, MsgspecAdapter
for adapter in (PydanticAdapter, MsgspecAdapter):
    print(adapter().decode(b'{"2026-01-02": 1}', dict[date, int]))
```
```
{'2026-01-02': 1} {'s': 1}
{datetime.date(2026, 1, 2): 1}
{datetime.date(2026, 1, 2): 1}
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

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/structure.py:255-264`:

```python

def build_mapping(value: Any, members: tuple[Any, ...], at: str) -> Any:
    """Return a dictionary with every value built."""
    source = expect_mapping(value, at)
    member = members[1] if len(members) == 2 else Any
    return {
        key: build_value(item, member, f"{at}.{key}")
        for key, item in source.items()
    }

```

## Context

- **Callers:** `build_mapping` is used at `endpoint/src/endpoint/adapters/structure.py:108`. Found by searching for the name.

Legacy HUNT-001/adapters.structure-04 · local/endpoint/hunts/001/findings.md:86 · local/endpoint/hunts/001/modules/adapters.structure.md:438

`endpoint/src/endpoint/adapters/structure.py:256-263`. `build_mapping`, lines 256-263

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.structure.md:187, trace.md:63. Raised medium, verdict revised, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 07205e8.

## Fix

**The verifier's correction. It wins over the first proposal below:**

JSON keys are always text, so a key type with number values can never match: `dict[Literal[1, 2], X]` and `dict[NumberEnum, X]` return text keys today and would raise `ResponseValidationError` for `{"1": ...}`. `PydanticAdapter` refuses both too; `MsgspecAdapter` reads them. Add this to the trade-off. The code is right as written. Because it changes what a response accepts, it needs the owner's decision.

**First proposal:**

```python
named, member = members if len(members) == 2 else (Any, Any)
return {
    build_value(key, named, f"{at}.{key}"):
        build_value(item, member, f"{at}.{key}")
    for key, item in source.items()
}
```

**Trade-offs and behavior changes:**

`int` keys stay text, as `int` values do. Stricter in two cases: `dict[Literal["a"], X]` refuses other keys, and `dict[int | float, X]` refuses text keys. `StdlibAdapter.encode` cannot write enum or date keys (`json` only calls its hook for values), so such a dictionary cannot be sent back unchanged. If this is not wanted, document it instead.

## Test

`build({"s": 1}, dict[Size, int]) == {Size.SMALL: 1}`, and the same with `date`.

## Verified

revised -- reproduced, and Pydantic and msgspec do build keys; the trade-off misses calls that work today and would fail
