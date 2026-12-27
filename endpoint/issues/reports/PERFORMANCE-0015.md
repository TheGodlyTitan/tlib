---
id: PERFORMANCE-0015
title: "Binding wide operations scans every accepted name for each keyword"
type: performance
severity: low
status: fixed
where: "src/endpoint/binding/plan.py:89-91"
symbol: "BindingPlan.arguments"
files:
  - "src/endpoint/binding/plan.py"
  - "tests/test_core.py"
depends: []
after: []
known_as:
  - "submission/HUNT-004/binding.plan-01"
question: ""
answer: ""
note: ""
commits:
  - "4847a3780b9dd69fb5b88ce538367cb066afce2d"
duplicate_of: ""
---

## Problem

A 512-keyword operation takes over a millisecond just to bind supplied values. A precomputed membership index reduced that phase to about 0.1 ms. At four keywords the extra check slightly increased measured time.

## Evidence

Run with PYTHONPATH pointing at the scratch endpoint/src from 5999c726020e3be5e4c405f155e249b5ee9c3d7b before and after the change below. Windows. The three HUNT-004 binding and encoding sketches ran together, each on a distinct measured path.

~~~python
from statistics import median
from timeit import repeat

from endpoint import PathTemplate, RequestValidationError
from endpoint.binding import plan_binding

for size, count in ((4, 10000), (32, 2000), (128, 200), (512, 20)):
    names = [f"p{i}" for i in range(size)]
    args  = dict.fromkeys(names, "x")
    scope = {}
    exec(f"def lookup(self, *, {', '.join(names)}): pass", scope)
    plan = plan_binding(scope["lookup"], PathTemplate.parse("/"))
    assert plan.arguments((), args) == args
    try:
        plan.arguments((), {"unknown": 2})
    except RequestValidationError as exc:
        assert ", ".join(names) in str(exc)
    else:
        raise AssertionError
    samples = repeat("plan.arguments((), args)", globals=globals(), number=count, repeat=7)
    print(size, round(median(samples) * 1e6 / count, 3))
~~~

Median microseconds per call before / after across seven batches, by keyword count. Current httpx2, msgspec and pydantic versions were 2.18.1, 0.23.0 and 2.14.4. Minimum versions were 2.0.0, 0.18.4 and 2.4.2. Python 3.13 unavailable.

| Python | 4 | 32 | 128 | 512 |
|---|---|---|---|---|
| 3.14.3 | 1.403 / 1.5 | 11.445 / 7.048 | 94.619 / 26.517 | 1248.755 / 105.37 |
| 3.12.10 | 1.269 / 1.344 | 9.606 / 6.308 | 83.287 / 22.883 | 1138.91 / 93.825 |
| 3.12.10 minimum | 1.329 / 1.375 | 10.104 / 6.232 | 85.179 / 23.633 | 1181.03 / 93.82 |

## Cause

Membership in the accepted tuple scans up to every declared name. Passing every name as a keyword costs quadratic comparisons on every call, even after the declaration is resolved.

## Context

HUNT-004. operations.arguments.plan_call and BaseOperation.page_calls use the same plan in both modes. The script generates a signature from local integer indices and times argument binding only. Hundreds of keywords are a stress case. Reusing an index costs memory per resolved plan. Preserve accepted as a tuple because diagnostics and tests rely on declaration order.

## Fix

Import field from dataclasses and insert this into BindingPlan after its existing fields. Replace `if name not in self.accepted:` with `if name not in (self._names if type(name) is str else self.accepted):` to retain tuple comparisons for nonstandard keyword keys.

~~~python
    _names: frozenset[str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_names", frozenset(self.accepted))
~~~

## Test

Check missing, duplicate, unexpected and bound arguments, preserving the ordered diagnostic. Compare scaling for wide and short calls. The three scratch changes passed 1,083 tests on 3.14.3 across test_core, test_binding, test_adapters, test_encoding and test_codecs.

## Verified

2026-12-25. Independent decode verifier reproduced with a fresh copy. Median microseconds before and after on 3.14, 3.12 and 3.12 with minimum versions respectively. 512 keywords took 1246.145 to 176.635, 1509.82 to 178.005 and 1760.29 to 118.57. Diagnostics retained declaration order. Four keywords on 3.14 regressed from 1.406 to 2.129. 1153 tests passed on patched 3.14. Python 3.13 unavailable.

2026-12-26. Author's own check of 4847a37, not independent. Regression test failed before the fix and passes after. Differs from the report: a set is made per call above 16 keywords, so no plan stores an index and short calls stay on the tuple. 3.14 median us, before to after: 512 keywords 1218 to 99, four 1.40 to 1.44. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 4847a37. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 512 keywords 1159 to 93 us, four 1.38 to 1.39. Baselines matched, with only TEST-0118 failing on minimum dependencies.
