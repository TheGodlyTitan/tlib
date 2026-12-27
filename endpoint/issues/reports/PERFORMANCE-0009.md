---
id: PERFORMANCE-0009
title: "PathTemplate.parse scans the full placeholder list for every name"
type: performance
severity: low
status: fixed
where: "src/endpoint/messages/template.py:101"
symbol: "PathTemplate.parse"
files:
  - "src/endpoint/messages/template.py"
  - "tests/test_core.py"
depends: []
after: []
known_as:
  - "submission/HUNT-003/messages.template-01"
question: ""
answer: ""
note: ""
commits:
  - "198816a229d0d289aa99467b7e7ccfe2f21d8bbf"
duplicate_of: ""
---

## Problem

Public PathTemplate.parse takes quadratic time to check valid paths for duplicate names. A generated template with 1,024 distinct names took 12 ms to parse on Python 3.14. Most hand-written paths have very few names.

## Evidence

Windows, 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run this script from the parent of a scratch endpoint directory with PYTHONPATH set to its src, then repeat after the scratch change below. Both scratch edits to query.py and template.py were present in the after run, each outside the other's timed path.

```python
from statistics import median
from timeit import repeat
from pathlib import Path

import endpoint
from endpoint import DefinitionError, PathTemplate

assert Path(endpoint.__file__).resolve().is_relative_to(Path(__file__).parent)
for size, count in ((1, 5000), (16, 1500), (128, 150), (1024, 5)):
    names = [f"p{i}" for i in range(size)]
    path  = "".join(f"/{{{name}}}" for name in names)
    parse = lambda: PathTemplate.parse(path)
    assert parse().params == frozenset(names) and list(parse()) == names
    try:
        PathTemplate.parse("/{z}/{b}/{z}/{b}")
    except DefinitionError as exc:
        assert "placeholder(s) b, z;" in str(exc)
    else:
        raise AssertionError
    samples = repeat(parse, number=count, repeat=7)
    print("path", size, round(median(samples) * 1e6 / count, 2))
```

Median microseconds per call before / after across seven batches, by placeholder count. Current dependencies were httpx2 2.18.1, msgspec 0.23.0 and pydantic 2.14.4. Minimum versions were 2.0.0, 0.18.4 and 2.4.2. Python 3.13 unavailable.

| Python | 1 | 16 | 128 | 1024 |
|---|---|---|---|---|
| 3.14.3 | 3.38 / 3.46 | 12.17 / 9.07 | 248.04 / 51.88 | 12085.88 / 390.42 |
| 3.12.10 | 2.93 / 5.15 | 11.48 / 11.99 | 209.90 / 83.09 | 10967.42 / 408.22 |
| 3.12.10 minimum | 3.36 / 2.92 | 13.04 / 8.56 | 225.88 / 50.71 | 12979.68 / 383.98 |

## Cause

Each names.count(name) traverses every placeholder, including on the common successful path. The parser already needs the set of unique names for its result.

## Context

HUNT-003. Mounts and declared operations parse during declaration. Direct request paths are parsed on each call by messages/addresses.py. This stress case does not predict speedups for short paths. Small inputs showed mixed results.

## Fix

Import Counter from collections. Replace the duplicates assignment with the following code. Keep the existing sorted diagnostic for repeated names.

```python
        distinct = frozenset(names)
        if len(distinct) == len(names):
            return cls(template=normalised, params=distinct)

        duplicates = {k for k, n in Counter(names).items() if n > 1}
```

## Test

Check order and membership for distinct names, and the sorted error listing for multiple repeated names. Compare scaling with increasing unique counts. The combined scratch changes passed 1,017 focused tests with 19 skipped on Python 3.12.10 with minimum dependencies.

## Verified

2026-12-25. Independent decode verifier reproduced 1024 names, median microseconds before and after 17689.78 to 459.54 on 3.14, 14267.06 to 470.22 on 3.12 and 17576.04 to 473.20 on minimum dependencies. Checked empty paths, slash normalization and sorted duplicate diagnostics in all three environments. 300 core and messages tests passed on 3.14. Large inputs are atypical. Python 3.13 unavailable.

2026-12-26. Author's own check of 198816a, not independent. Regression test failed before the fix and passes after. 3.14 median us, before to after: 1024 names 10417 to 365, one name 2.9 to 2.8. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 198816a. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 1024 names 10065 to 360 us, one name 2.79 to 2.71. Baselines matched, with only TEST-0118 failing on minimum dependencies.
