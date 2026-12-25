---
id: PERFORMANCE-0001
title: "Nested tagged unions take exponential time on valid data"
type: performance
severity: medium
status: fixed
where: "src/endpoint/adapters/structure.py:171-180"
symbol: "build_union"
files:
  - "src/endpoint/adapters/structure.py"
  - "tests/test_adapters.py"
depends:
  - "BUG-0001"
after: []
known_as:
  - "HUNT-001/adapters.structure-06"
question: ""
answer: ""
note: ""
commits:
  - "69cf88c0fbe33e564487cc51938d900dab9d2c08"
duplicate_of: ""
---

## Problem

For `Add | Mul`, each with a `Literal` tag, the wrong member is found only when its tag is read. If the tag is declared after a recursive field, the whole subtree is built first, thrown away, and built again for the right member. That doubles at every level. A valid response of a few hundred bytes can hang the client, and the server chooses the depth. A tag declared first avoids it for dataclasses. For a `TypedDict` the order of keys in the response decides, so the author cannot avoid it.

## Evidence

```python
import time
@dataclass
class Add: left: "Add | Mul | int"; op: Literal["add"]
@dataclass
class Mul: left: "Add | Mul | int"; op: Literal["mul"]
for depth in (12, 14, 16, 18):
    value = 1
    for _ in range(depth): value = {"left": value, "op": "mul"}
    start = time.perf_counter(); build(value, Add | Mul)
    print(depth, round(time.perf_counter() - start, 3))
```
```
snapshot: 12 0.163 | 14 0.654 | 16 5.082 | 18 14.642   (seconds)
fixed:    12 0.001 | 14 0.001 | 16 0.001 | 18 0.001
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

`endpoint/src/endpoint/adapters/structure.py:132-134`:

```python

    for spec in fields(kind):
        if not spec.init:
```

`endpoint/src/endpoint/adapters/structure.py:170-181`:

```python
    reasons: list[str] = []
    for member in rank_members(value, others):
        if member in SCALARS:
            accepted = (int, float) if member is float else member
            if isinstance(value, accepted):
                return value
            continue
        try:
            return build_value(value, member, at)
        except Mismatch as exc:
            reasons.append(str(exc))

```

## Context

- **Callers:** `build_union` is used at `endpoint/src/endpoint/adapters/structure.py:83`; `build_dataclass` is used at `endpoint/src/endpoint/adapters/structure.py:97`. Found by searching for the name.

Legacy HUNT-001/adapters.structure-06 · local/endpoint/hunts/001/findings.md:87 · local/endpoint/hunts/001/modules/adapters.structure.md:653

`endpoint/src/endpoint/adapters/structure.py:171-180`, `endpoint/src/endpoint/adapters/structure.py:133`. `build_union`, lines 171-180, with `build_dataclass`, line 133

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.structure.md:256, trace.md:65. Raised medium, verdict revised, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 69cf88c.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.fields-01 before or with adapters.structure-01, then -06. In the combined loop the `NewType` branch comes first.

**The verifier's correction. It wins over the first proposal below:**

Medium holds, and the case is wider than shown: the cost grows with the number of members, not only by two. Five members with the tag last take 0.7 s at depth 6. The fix must be applied on the corrected adapters.structure-01. Missing trade-off: `wire_types` resolves the annotations of every dataclass in the union, not only of the one built. `A | B`, where `B` has a field type imported only under `TYPE_CHECKING`, builds an `A` today and would raise `DefinitionError`. A `TypedDict` member already does that, and `B` could never be built, so this is acceptable but must be in the changelog.

**First proposal:**

Check the tags before building a member. Apply with -01, which has already opened the members. `known_keys` becomes `wire_types`, which returns the types with the keys:

```python
# build_union, just before `try:`
wrong = wrong_tag(value, member)
if wrong is not None:
    reasons.append(f"{at}.{wrong}: not the value {member} needs")
    continue

def wrong_tag(value: Any, member: Any) -> str | None:
    """Return the key whose `Literal` type rules a record out, if any."""
    types = wire_types(member) if isinstance(value, Mapping) else None
    for name, hint in (types or {}).items():
        if get_origin(hint) is Literal and name in value:
            if value[name] not in get_args(hint):
                return name
    return None

def wire_types(member: Any) -> Mapping[str, Any] | None:
    """Return a record type's fields by wire key, or `None` for another."""
    kind = get_origin(member) or member
    if is_typeddict(kind):
        return declared_types(kind)
    if isinstance(kind, type) and is_dataclass(kind):
        types = declared_types(kind)
        return {
            wire_name(spec): types[spec.name]
            for spec in fields(kind) if spec.init
        }
    return None
```

`rank_members` calls `wire_types(member)` and counts `len(value.keys() & keys.keys())`.

**Trade-offs and behavior changes:**

The error text for a wrong tag changes slightly. Two recursive members with no `Literal` tag can still double when the data is invalid deep down. A tag behind a `type` alias is not seen early, only later as today.

## Test

16 levels of `Mul` build to a `Mul` in under half a second. Counting constructor calls would be steadier than a clock.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

revised -- the doubling is real and the fix removes it; the trade-off misses one input that works today
