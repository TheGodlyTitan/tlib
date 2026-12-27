---
id: PERFORMANCE-0008
title: "RequestOptions walks every string parameter as a possible nested iterator"
type: performance
severity: low
status: fixed
where: "src/endpoint/messages/query.py:192"
symbol: "replace_iterators"
files:
  - "src/endpoint/messages/query.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "submission/HUNT-003/messages.query-01"
question: ""
answer: ""
note: ""
commits:
  - "1363f0a9e6ab17f1033583b5a76a7fb62cfb2a87"
duplicate_of: ""
---

## Problem

Constructing RequestOptions for a flat dict repeatedly tests whether each known string is a mapping or collection. The same walk runs over a copy in engine/requests.py when preparing a call. For 128 string parameters the public constructor alone took about ten times as long as the scratch variant.

## Evidence

Windows, 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run this script from the parent of a scratch endpoint directory with PYTHONPATH set to its src, then repeat after the scratch change below. Both scratch edits to query.py and template.py were present in the after run, each outside the other's timed path.

```python
from statistics import median
from timeit import repeat
from pathlib import Path

import endpoint
from endpoint import RequestOptions

assert Path(endpoint.__file__).resolve().is_relative_to(Path(__file__).parent)
for size, count in ((1, 4000), (16, 1500), (128, 250), (1024, 30)):
    values = {f"p{i}": str(i) for i in range(size)}
    build  = lambda: RequestOptions(params=values)
    assert build().params is values
    mixed = {"ids": [1, iter((2, 3))]}
    assert RequestOptions(params=mixed).params == {"ids": [1, [2, 3]]}
    samples = repeat(build, number=count, repeat=7)
    print("query", size, round(median(samples) * 1e6 / count, 2))
```

Median microseconds per call before / after across seven batches, by parameter count. Current dependencies were httpx2 2.18.1, msgspec 0.23.0 and pydantic 2.14.4. Minimum versions were 2.0.0, 0.18.4 and 2.4.2. Python 3.13 unavailable.

| Python | 1 | 16 | 128 | 1024 |
|---|---|---|---|---|
| 3.14.3 | 3.17 / 2.35 | 15.21 / 4.36 | 107.89 / 10.89 | 849.83 / 69.99 |
| 3.12.10 | 3.88 / 2.10 | 16.87 / 3.08 | 106.04 / 10.19 | 829.86 / 66.02 |
| 3.12.10 minimum | 3.13 / 2.18 | 14.08 / 3.23 | 104.17 / 10.37 | 789.45 / 66.07 |

## Cause

The mapping branch builds an intermediate list of triples, recurses on every value and checks identity afterward. A plain string or None cannot contain an iterator.

## Context

HUNT-003. RequestOptions.__post_init__ and request assembly share this helper for blocking and async calls. Keep iterator materialization for nested or one-shot inputs and rejection of iterators added to options later. A mixed dictionary pays an extra scan up to the first other type.

## Fix

Insert this guard at the start of replace_iterators, leaving the fallback unchanged.

```python
    if type(value) is dict and all(
        type(item) is str or item is None for item in value.values()
    ):
        return value
```

## Test

Check that flat dictionaries with strings and None retain identity, mixed nested iterators are consumed once, and custom mappings retain their behavior. Compare construction time separately from URL encoding. The combined scratch changes passed 1,017 focused tests with 19 skipped on Python 3.12.10 with minimum dependencies.

## Verified

2026-12-25. Independent decode verifier reproduced constructor cost with 128 strings. Median microseconds before and after were 109.49 to 13.25 on 3.14, 198.90 to 15.44 on 3.12 and 139.27 to 10.75 on minimum dependencies. One string on 3.14 regressed from 3.41 to 4.21 in this run. Check common small inputs before landing. Verified dict and UserDict identity and nested iterators in all three environments. 300 core and messages tests passed on 3.14. Python 3.13 unavailable.

2026-12-26. Author's own check of 1363f0a, not independent. Regression test failed before the fix and passes after. 3.14 median us, before to after: 128 strings 98.3 to 5.1, one string 3.1 to 1.8, so the small-input regression is gone. A mapping whose last of four values is an int 5.5 to 5.8. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 1363f0a. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 128 strings 97 to 5.2 us, one string 3.06 to 1.74. Baselines matched, with only TEST-0118 failing on minimum dependencies.
