---
id: PERFORMANCE-0003
title: "Choosing the library for a body costs ten times as much as writing it"
type: performance
severity: low
status: fixed
where: "src/endpoint/adapters/libraries.py:91-92"
symbol: "value_libraries"
files:
  - "src/endpoint/adapters/libraries.py"
  - "tests/test_adapters.py"
depends:
  - "BUG-0028"
  - "TEST-0011"
  - "TEST-0012"
after: []
known_as:
  - "HUNT-001/adapters.libraries-03"
question: ""
answer: ""
note: ""
commits:
  - "a23dc8bca1259940e155e090fe2f1e8b3bb61fb9"
duplicate_of: ""
---

## Problem

Every leaf value in a body is classified again: MRO walk, `get_args`, set intersection and union. This runs on every `AdapterRegistry.encode`. It matters only for large bodies.

## Evidence

`timeit`, best of 5, Python 3.14 (3.12 gives similar times). Body `{"rows": [{"id": i, "name": "x", "ok": True, "score": 1.5} for i in range(10_000)]}`; small body `{"name": "x", "qty": 2, "tags": ["a", "b"]}`.

    small     value_libraries 8.4 us;      stdlib encode 3.3 us;    registry encode 13.0 us
    10k rows  value_libraries 77591.8 us;  stdlib encode 7900.1 us; registry encode 84090.0 us

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/libraries.py:71-82`:

```python
        return frozenset()
    alias  = target
    target = open_alias(alias)
    if target is not alias:
        opened = (*opened, alias)
    found  = {
        base.__module__.partition(".")[0]
        for base in getattr(target, "__mro__", ())
    }
    nested = [model_libraries(each, opened) for each in get_args(target)]
    return MODEL_LIBRARIES.intersection(found).union(*nested)

```

`endpoint/src/endpoint/adapters/libraries.py:90-92`:

```python
    else:
        return model_libraries(type(value))
    return frozenset().union(*(value_libraries(item) for item in items))
```

## Context

- **Callers:** `value_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:92`, `endpoint/src/endpoint/adapters/registry.py:112`; `model_libraries` is used at `endpoint/src/endpoint/adapters/libraries.py:80`, `endpoint/src/endpoint/adapters/libraries.py:91`, `endpoint/src/endpoint/adapters/registry.py:72`. Found by searching for the name.

Legacy HUNT-001/adapters.libraries-03 · local/endpoint/hunts/001/findings.md:134 · local/endpoint/hunts/001/modules/adapters.libraries.md:192

`endpoint/src/endpoint/adapters/libraries.py:91-92`, `endpoint/src/endpoint/adapters/libraries.py:72-81`. `value_libraries`, lines 91-92; `model_libraries`, lines 72-81

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.libraries.md:84, trace.md:31. Raised low, verdict revised, first check failed: regression, changes src+test, side effect -. Converted scope is historical. Legacy commits a23dc8b.

## Fix

**Decided when all findings were combined. This wins over the rest:**

- adapters.libraries-03: skip plain values rather than adding a cache.
- adapters.libraries-02 and -03. Chosen: -02 first, then -03 without a cache. Why: Same speed for dictionaries, nothing kept in memory.

**The verifier's correction. It wins over the first proposal below:**

Instead of `lru_cache`, skip the plain leaves. No kept classes and no hashability trade-off; full `tests` pass. On 3.14, 10,000 rows: registry encode about 120 ms today, 49 ms with the cache, 46 ms with this. It does not speed up a long list of model instances, which the cache would. With adapters.libraries-02 applied:

    PLAIN = frozenset({str, int, float, bool, type(None)})

    if not isinstance(item, (dict, list, tuple, set, frozenset)):
        if type(item) not in PLAIN:
            found |= model_libraries(type(item))

**First proposal:**

Work each class out once.

    from functools import lru_cache

    @lru_cache(maxsize=256)
    def class_libraries(kind: type) -> frozenset[str]:
        """Return `model_libraries` of a value's class, worked out once."""
        return model_libraries(kind)

and in `value_libraries`:

    kind: type = type(value)
    return class_libraries(kind)

The local is needed: mypy rejects `class_libraries(type(value))` on an `Any` value as not `Hashable`. Tested alone: full tests, ruff, mypy and pyright pass. It does not depend on 02. If 02 is applied, the call is `found |= class_libraries(type(item))`.

**Trade-offs and behavior changes:**

After the fix: 10k rows `value_libraries` 23 ms (from 78), registry encode 31 ms (from 84); small body 2.9 us (from 8.1). The cache keeps up to 256 classes alive. A class whose metaclass defines `__eq__` without `__hash__` would raise `TypeError`; today it works. No such class is in the code or examples. No public name changes.

## Test

No behaviour changes, so the existing registry tests cover it. Recheck with the timing above.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

revised -- the cost is real; a smaller fix gets the same gain for dictionary bodies without a cache
