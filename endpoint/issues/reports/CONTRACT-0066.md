---
id: CONTRACT-0066
title: "`StdlibAdapter` returns a plain `dict` for `Counter`, `OrderedDict` and `defaultdict`, and leaves a `Counter`'s keys as text"
type: contract
severity: low
status: fixed
where: "src/endpoint/adapters/structure.py:361"
symbol: "build_mapping"
files:
  - "src/endpoint/adapters/structure.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "HUNT-002/adapters.structure-03"
question: "Build `Counter`, `OrderedDict` and `defaultdict` as declared? Today each comes back as a plain `dict`, and a `Counter`'s keys stay text. Building them changes the class of a result that works today, and a `defaultdict` then adds a key that is only read; refusing them would make such a model fail; leaving it keeps the wrong keys. Recommended: leave it, since no model here declares one"
answer: "Fix it: build each class as declared, with its keys built"
note: "Legitimate: the result is not the declared class, and a Counter's keys have the wrong type with no error."
commits:
  - "9600086f8c330190361180ee6fd73db5b926a5a4"
duplicate_of: ""
---

## Problem

A model declares `Counter[date]` or another kind of dictionary.

- **Actual:** a plain `dict`; for `Counter[date]` the keys are not dates.
- **Expected:** the declared class, as Pydantic gives, or a refusal.
- **Who meets it:** nobody here declares one. `dict[date, int]` works.

## Evidence

```python
from collections import Counter, OrderedDict, defaultdict
from datetime import date
from endpoint import PydanticAdapter, StdlibAdapter

for kind in (dict[date, int], Counter[date], OrderedDict[date, int], defaultdict[date, int]):
    for adapter in (StdlibAdapter(), PydanticAdapter()):
        print(type(adapter).__name__, repr(adapter.convert({"2026-01-02": 3}, kind)))
```

```text
StdlibAdapter {datetime.date(2026, 1, 2): 3}
PydanticAdapter {datetime.date(2026, 1, 2): 3}
StdlibAdapter {'2026-01-02': 3}
PydanticAdapter Counter({datetime.date(2026, 1, 2): 3})
StdlibAdapter {datetime.date(2026, 1, 2): 3}
PydanticAdapter OrderedDict({datetime.date(2026, 1, 2): 3})
StdlibAdapter {datetime.date(2026, 1, 2): 3}
PydanticAdapter defaultdict(<class 'int'>, {datetime.date(2026, 1, 2): 3})
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`build_mapping` reads the types only when there are two, and `Counter` has one. It always returns a `dict`.

## Context

- **Callers:** `build_value` at `adapters/structure.py:118`
- **Same fault elsewhere:** none
- **Must keep working:** `dict`, `Mapping` and `TypedDict`
- **Useful:** none

Legacy HUNT-002/adapters.structure-03 · local/endpoint/hunts/002/findings.md:92 · local/endpoint/hunts/002/modules/adapters.structure.md:202

`endpoint/src/endpoint/adapters/structure.py:361`, `build_mapping`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-15 · remaining.md:100 · **U-15**, `adapters.structure`: `Counter[date]` keeps text keys and gives a plain dictionary. **Retested.**

## Fix

Pass the target and its class to `build_mapping`. A single argument is a `Counter`'s key. A bare `dict` has none, and stays as it is.

```python
    members = get_args(target)
    if len(members) == 1:  # A `Counter` names only its key.
        members = (*members, int)
    named, member = members if len(members) == 2 else (Any, Any)
    built = {...}  # as today
    if kind is defaultdict:
        factory  = get_origin(member) or member
        is_known = members and isinstance(factory, type)
        return defaultdict(factory if is_known else None, built)
    return kind(built) if kind in (Counter, OrderedDict) else built
```

- **Tried:** yes: the script gives what Pydantic gives, the full suite passes on 3.14 and 3.12, and ruff and mypy are clean
- **Behavior changes:** the class of the result
- **Trade-offs:** reading a missing key of a `defaultdict` adds it, where the plain `dict` raises `KeyError`
- **Rejected:** none

## Test

In `endpoint/tests/test_adapters.py`: each class comes back as declared, with its keys built.

## Verified

- Ran the script on 3.14.3, on 3.12.10 and with the oldest dependencies on 3.12: the output is as shown.
- Nobody had tried the fix. The sketch failed for a bare `dict`, which has no arguments. Corrected it and tried it: every class of the script comes back as declared, and `dict`, `Mapping`, `MutableMapping` and `ChainMap` are unchanged. Tried with this area's other fixes in one scratch copy, the eight known faults of `tests/test_properties.py` turned into ordinary tests: the full suite passes on 3.14 (3038 passed) and 3.12 (3030 passed) but for the one test messages.origins-02 changes on purpose. ruff and mypy are clean.
- Changed: the fix, the question, and Files, since `adapters/stdlib.py` needs no change.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies, comparing 13,920 type and value pairs with the code before. The output equals Pydantic's. Only builtin types are used as a default factory, never a user's class. As with dict, a key that is not text, such as a date, cannot be sent back, and Counter[SomeIntEnum] now refuses text numbers. Integrated baseline at f8fc98182fefb1b57df69f0ab249991155ee053d: 3869 passed, 22 skipped on 3.12.10; 3890 passed, 1 skipped on 3.14.3; ruff, mypy, pyright and docstrings clean.
