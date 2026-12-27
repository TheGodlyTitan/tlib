---
id: PERFORMANCE-0014
title: "AdapterRegistry repeats model library detection for every object of the same class"
type: performance
severity: low
status: fixed
where: "src/endpoint/adapters/libraries.py:108-122"
symbol: "value_libraries"
files:
  - "src/endpoint/adapters/libraries.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "submission/HUNT-004/adapters.libraries-01"
question: ""
answer: ""
note: ""
commits:
  - "97cad22cb0a019acd3fc67bd656aefc854bf30cd"
duplicate_of: ""
---

## Problem

Encoding 1,000 instances of one msgspec struct through AdapterRegistry visits the class hierarchy 1,000 times. Inspecting it once reduces total encode time on 3.14 from 3.29 ms to 0.44 ms.

## Evidence

Run with PYTHONPATH pointing at the scratch endpoint/src from 5999c726020e3be5e4c405f155e249b5ee9c3d7b before and after the change below. Windows. The three HUNT-004 binding and encoding sketches ran together, each on a distinct measured path.

~~~python
from statistics import median
from timeit import repeat
from unittest.mock import patch

import msgspec
from endpoint import AdapterRegistry
from endpoint.adapters import libraries

class Item(msgspec.Struct):
    id: int

registry = AdapterRegistry()
for size, count in ((1, 1000), (100, 100), (1000, 10)):
    rows = [Item(i) for i in range(size)]
    with patch.object(libraries, "model_libraries", wraps=libraries.model_libraries) as spy:
        assert registry.encode(rows) == msgspec.json.encode(rows)
        calls = spy.call_count
    samples = repeat("registry.encode(rows)", globals=globals(), number=count, repeat=7)
    print(size, calls, round(median(samples) * 1e6 / count, 3))
~~~

Median microseconds per call before / after across seven batches, by row count. Current httpx2, msgspec and pydantic versions were 2.18.1, 0.23.0 and 2.14.4. Minimum versions were 2.0.0, 0.18.4 and 2.4.2. Python 3.13 unavailable.

| Python | 1 | 100 | 1000 |
|---|---|---|---|
| 3.14.3 | 5.321 / 5.519 | 332.785 / 47.485 | 3290.51 / 435.13 |
| 3.12.10 | 4.784 / 4.874 | 314.887 / 43.649 | 3135.74 / 376.28 |
| 3.12.10 minimum | 4.867 / 5.074 | 320.912 / 43.884 | 3123.31 / 378.93 |

## Cause

The traversal tracks container identities to avoid cycles but repeats model_libraries for every non-primitive leaf, even when just inspected. The spy counted 1, 100 and 1,000 calls before and one per batch afterward in each environment. The timing runs without the spy.

## Context

HUNT-004. AdapterRegistry.encode is shared by both client modes. PERFORMANCE-0003 addressed plain scalars. This affects actual model objects. Class identity matters because a metaclass need not support equality or hashing. Preserve mixed-library errors and per-call adapter rules. The scratch version holds distinct types only until encoding returns and assumes stable class metadata during that traversal.

## Fix

At the start of value_libraries initialize `kinds: dict[int, type] = {}`. Replace the two-line plain-leaf check inside the non-container branch with the following. Holding the classes prevents id reuse.

~~~python
            kind = type(item)
            key  = id(kind)
            if key not in PLAIN_LEAF_IDS and key not in kinds:
                kinds[key] = kind
                found |= model_libraries(kind)
~~~

## Test

Assert once per class within a body, independent scans on later calls, exact bytes, mixed-library refusal and unhashable metaclass support. The three scratch changes passed 1,083 tests on 3.14.3 across test_core, test_binding, test_adapters, test_encoding and test_codecs.

## Verified

2026-12-25. Independent decode verifier reproduced with a fresh copy. Median microseconds before and after on 3.14, 3.12 and 3.12 with minimum versions respectively. 1000 structs took 3417.75 to 467.51, 4284.84 to 659.23 and 6150.69 to 449.69. Library checks fell from 1000 to one with byte equality. One object on 3.14 regressed from 5.421 to 6.21. 1153 tests passed on patched 3.14. Python 3.13 unavailable.

2026-12-26. Author's own check of 97cad22, not independent. Regression test failed before the fix and passes after. 3.14 median us, before to after: 1000 structs 3236 to 440, one struct 5.31 to 5.34. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 97cad22. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 1000 structs 3148 to 437 us, one 5.08 to 5.33. Baselines matched, with only TEST-0118 failing on minimum dependencies.
