---
id: PERFORMANCE-0004
title: "Plain scalars go through the whole type dispatch"
type: performance
severity: low
status: fixed
where: "src/endpoint/adapters/structure.py:75-106"
symbol: "build_value"
files:
  - "src/endpoint/adapters/structure.py"
  - "tests/test_adapters.py"
depends:
  - "TEST-0020"
after: []
known_as:
  - "HUNT-001/adapters.structure-07"
question: ""
answer: ""
note: ""
commits:
  - "547553ff0e7cecd44744b6210ab19c548c57c59e"
duplicate_of: ""
---

## Problem

Most values in a response are `str`, `int`, `float` or `bool`, and need no work. Each still goes through `open_alias`, two `get_origin` calls, `is_dataclass` and `is_typeddict` before `kind in SCALARS`. This runs for every field of every object with the default adapter.

## Evidence

10,000 dataclasses of ten fields (six plain scalars, `str | None`, `int | None`, `list[str]`, one bool). Best of five, two alternating runs, Python 3.14:

```
json.loads           about 12 ms
build, snapshot      350 ms, 379 ms
build, with the fix  271 ms, 235 ms
```
```python
import json, time
@dataclass
class R:
    a: int; b: str; c: str; d: float; e: bool
    f: str | None; g: int | None; h: list[str]; i: str; j: str
row = dict(a=1, b="x", c="y", d=1.5, e=True, f=None, g=3, h=["a", "b"], i="q", j="z")
rows = json.loads(json.dumps([row] * 10000))
best = []
for _ in range(5):
    start = time.perf_counter(); build(rows, list[R]); best.append(time.perf_counter() - start)
print(round(min(best) * 1000, 1))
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

`endpoint/src/endpoint/adapters/structure.py:74-107`:

```python
    """
    target = open_alias(target)
    origin = get_origin(target)

    if target is None or target is Any or isinstance(target, TypeVar):
        return value
    if origin in (Annotated, Required, NotRequired):
        return build_value(value, get_args(target)[0], at)
    if origin in (Union, UnionType):
        return build_union(value, get_args(target), at)
    if origin is Literal:
        if value in get_args(target):
            return value
        raise Mismatch(f"{at}: {value!r} is not one of {get_args(target)}")
    if target is NoneType:
        if value is None:
            return None
        raise Mismatch(f"{at}: expected null, got {type(value).__name__}")

    kind = origin or target
    if not isinstance(kind, type):
        return value
    if is_dataclass(kind):
        return build_dataclass(value, target, kind, at)
    if is_typeddict(kind):
        members = member_types(target, kind)
        known   = expect_mapping(value, at)
        return {
            key: build_value(item, members.get(key, Any), f"{at}.{key}")
            for key, item in known.items()
        }
    if kind in SCALARS or kind is object:
        return value
    if issubclass(kind, Mapping):
```

## Context

- **Callers:** `build_value` is used at `endpoint/src/endpoint/adapters/stdlib.py:46`, `endpoint/src/endpoint/adapters/structure.py:81`, `endpoint/src/endpoint/adapters/structure.py:168`, `endpoint/src/endpoint/adapters/structure.py:178`. Found by searching for the name.

Legacy HUNT-001/adapters.structure-07 · local/endpoint/hunts/001/findings.md:166 · local/endpoint/hunts/001/modules/adapters.structure.md:810

`endpoint/src/endpoint/adapters/structure.py:75-106`. `build_value`, lines 75-106

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.structure.md:317, trace.md:66. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits 547553f.

## Fix

First lines of `build_value`:

```python
if target in SCALARS:
    return value
```

Keep the later check: an alias of `str` still needs it.

**Trade-offs and behavior changes:**

Two lines that look repeated, so say why in a comment. The gain is about 8 to 14 ms per 1,000 objects, which matters only for large responses.

## Test

None needed; behavior does not change.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- measured again, three runs each: 342-365 ms before, 229-242 ms after; behavior does not change
