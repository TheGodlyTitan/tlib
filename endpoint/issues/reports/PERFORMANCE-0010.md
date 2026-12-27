---
id: PERFORMANCE-0010
title: "StdlibAdapter walks every item even when the response needs only a shallow copy"
type: performance
severity: low
status: fixed
where: "src/endpoint/adapters/structure.py:569-627"
symbol: "build_items, build_mapping"
files:
  - "src/endpoint/adapters/structure.py"
  - "tests/test_adapters.py"
depends: []
after: []
known_as:
  - "submission/HUNT-003/adapters.structure-pass-01"
question: ""
answer: ""
note: ""
commits:
  - "64145bb31b34da95df4406f7f9153d6f5ace5b45"
duplicate_of: ""
---

## Problem

When a client requests a JSON array as `list[Any]`, the default adapter constructs a path and resolves a type for every item. All items already have their final value. On 10,000 integers, skipping that work cut full JSON decoding from 19.14 ms to 1.08 ms on Python 3.14. The same waste affects plain scalar lists and string-keyed dictionaries with arbitrary values.

## Evidence

On Windows at 5999c726020e3be5e4c405f155e249b5ee9c3d7b, run this in a fresh process with PYTHONPATH pointing at the unmodified package src. It compares the original functions against a temporary variant in memory. Each entry is the median of eight batches of three calls in alternating order. JSON generation is outside timing. Decode includes JSON parsing. Convert starts from already parsed values. Neither includes transport. The proof checks value equality, outer type and fresh allocation before timing each variant.

```python
import json
from pathlib import Path
from statistics import median
from timeit import timeit
from typing import Any

from endpoint import StdlibAdapter
from endpoint.adapters import structure

source = Path(structure.__file__).read_text()
before = structure.build_items, structure.build_mapping
source = source.replace("    built  = [", """    if kind is list and (type(value) is list or type(value) is tuple):
        if member is Any or any(member is scalar for scalar in SCALARS):
            return list(value)
    built  = [""")
source = source.replace("    built = {\n        build_value(key, named,", """    if kind is dict and type(source) is dict and named is str and member is Any:
        if all(type(key) is str for key in source):
            return source.copy()
    built = {
        build_value(key, named,""")
scope = vars(structure).copy()
exec(source, scope)
after = scope["build_items"], scope["build_mapping"]
adapter = StdlibAdapter()
values  = list(range(10000))
pairs   = {str(k): k for k in values}
for target, value in ((list[Any], values), (list[int], values), (dict[str, Any], pairs)):
    body = json.dumps(value).encode()
    for call in ("adapter.decode(body, target)", "adapter.convert(value, target)"):
        times = [[], []]
        for i in range(8):
            for j in (i % 2, 1 - i % 2):
                structure.build_items, structure.build_mapping = (before, after)[j]
                result = eval(call)
                assert type(result) is type(value) and result == value and result is not value
                times[j].append(timeit(call, globals=globals(), number=3) * 1000 / 3)
        a, b = map(median, times)
        print(target, call, f"{a:.4f} -> {b:.4f} ms, {a/b:.1f}x")
```

The first two environments use Python 3.12.10 and 3.14.3 with httpx2 2.18.1, pydantic 2.14.4 and msgspec 0.23.0. The last uses Python 3.12.10 with 2.0.0, 2.4.2 and 0.18.4 respectively.

```text
env3.12
list[typing.Any] adapter.decode(body, target) 18.7038 -> 1.1799 ms, 15.9x
list[typing.Any] adapter.convert(value, target) 15.0808 -> 0.0388 ms, 388.8x
list[int] adapter.decode(body, target) 3.4712 -> 0.8926 ms, 3.9x
list[int] adapter.convert(value, target) 2.6533 -> 0.0316 ms, 83.9x
dict[str, typing.Any] adapter.decode(body, target) 16.5485 -> 3.1569 ms, 5.2x
dict[str, typing.Any] adapter.convert(value, target) 14.4768 -> 0.7318 ms, 19.8x
env3.14
list[typing.Any] adapter.decode(body, target) 19.1446 -> 1.0834 ms, 17.7x
list[typing.Any] adapter.convert(value, target) 16.3190 -> 0.0412 ms, 395.8x
list[int] adapter.decode(body, target) 3.5754 -> 0.8261 ms, 4.3x
list[int] adapter.convert(value, target) 2.7948 -> 0.0441 ms, 63.4x
dict[str, typing.Any] adapter.decode(body, target) 16.3440 -> 3.2625 ms, 5.0x
dict[str, typing.Any] adapter.convert(value, target) 17.4944 -> 0.6456 ms, 27.1x
envold
list[typing.Any] adapter.decode(body, target) 13.9188 -> 0.8997 ms, 15.5x
list[typing.Any] adapter.convert(value, target) 12.9590 -> 0.0320 ms, 405.2x
list[int] adapter.decode(body, target) 3.4700 -> 0.9041 ms, 3.8x
list[int] adapter.convert(value, target) 2.5759 -> 0.0344 ms, 74.8x
dict[str, typing.Any] adapter.decode(body, target) 16.3363 -> 3.2154 ms, 5.1x
dict[str, typing.Any] adapter.convert(value, target) 14.5248 -> 0.6703 ms, 21.7x
```

### Public client check

Run this standalone script with PYTHONPATH pointing first to the original src, then the scratch src with the two guards above inserted in structure.py, then repeat in reverse order. Each value is a median in ms per call from seven batches. The client, canned route and body are prepared outside the timer. The mock records each request. Other local tests were running, so use the ranges to judge variation.

~~~python
from dataclasses import make_dataclass
from statistics import median
from timeit import repeat
from typing import Any

import endpoint
from endpoint import Client
from endpoint.testing import MockTransport, Route

print(endpoint.__file__)
Item = make_dataclass("Item", [("id", int), ("name", str), ("active", bool)])
rows = [{"id": i, "name": f"Item {i}", "active": True} for i in range(1000)]
for target, data, expected in (
    (list[Any], list(range(10000)), list(range(10000))),
    (list[int], list(range(10000)), list(range(10000))),
    (list[Item], rows, [Item(**row) for row in rows]),
    (list[Any], [1], [1]),
):
    wire = MockTransport([Route.json("GET", "/items", data)])
    with Client(host="https://bench.test", transport=wire) as client:
        assert client.request("GET", "/items", target) == expected
        count = 5 if len(data) > 1 else 100
        times = repeat(
            'client.request("GET", "/items", target)',
            globals=globals(), number=count, repeat=7,
        )
        assert len(wire.calls) == count * 7 + 1
        print(target, len(data), round(median(times) * 1000 / count, 4))
~~~

| Python | Target and count | Original runs | Scratch runs |
|---|---|---|---|
| 3.14.3 | list[Any] 10,000 | 15.1318, 16.9348 | 1.0449, 0.9455 |
| 3.14.3 | list[int] 10,000 | 4.2582, 5.3203 | 1.0615, 1.1089 |
| 3.14.3 | list[Item] 1,000 | 6.7756, 10.5393 | 7.4085, 7.2737 |
| 3.14.3 | list[Any] 1 | 0.0868, 0.1122 | 0.0910, 0.0871 |
| 3.12.10 | list[Any] 10,000 | 14.4787, 31.9248 | 1.1720, 1.4711 |
| 3.12.10 | list[int] 10,000 | 3.8105, 5.1692 | 1.1984, 2.5208 |
| 3.12.10 | list[Item] 1,000 | 6.8680, 9.7930 | 7.8303, 8.2907 |
| 3.12.10 | list[Any] 1 | 0.0863, 0.1163 | 0.0884, 0.1172 |

Only the large list[Any] case consistently shows an order-of-magnitude effect in this mock client check. There is no clear improvement on the dataclass or one-element controls. No network latency is included.

## Cause

The comprehension in `build_items` calls `build_value` and formats an index for every element, then copies the new list again. The mapping comprehension builds paths for both keys and values. Each Any goes through alias and origin checks. PERFORMANCE-0004 shortened individual scalar dispatch but left these loops in place.

## Context

The sync and async Minecraft examples declare `dict[str, Any]` responses. Both calling styles can use the default adapter. It leaves scalar values as supplied, including mismatched types, and does no work inside Any. A custom iterable or mapping can have different iteration semantics, and a non-string key can raise when formatted. Keep the ordinary path for these cases. Do not return the original container from convert.

## Fix

After validating the outer shape, use a shallow list copy for exact lists or tuples targeting plain lists of Any or the four pass-through scalars. Copy exact dictionaries targeting dict[str, Any] only when every key is an exact string. Match type objects by identity. Leave typed records, unions, subclasses and other collections alone.

## Test

Check empty and nested values, tuple input, mismatched scalar values, independent outer containers and preserved inner identities. Check conversion of dates and dataclasses still runs, invalid shapes still fail, and custom mappings and list subclasses follow their original paths. Repeat the benchmark on the same interpreter and compare medians.

## Verified

2026-12-25. Independent calls verifier confirmed in a fresh copy. Median list[Any] decode for 10000 integers in ms before and after was 17.6907 to 1.2174 on 3.12, 19.4115 to 1.4860 on 3.14 and 22.0580 to 1.3594 on minimum dependencies. list[int] improved 3.2 to 4.4 times and dict[str, Any] 4.3 to 6.1 times. Mock Client.request with the patched file took 17.4733 to 1.6679 on 3.14 and 18.8522 to 1.4081 on 3.12. No consistent speedup for small lists or dataclasses. 721 tests passed on patched 3.14. Empty lists, nested identity, tuples, mismatched scalars, unions, nonstring keys, invalid shapes and dataclasses checked in all three environments. Python 3.13 unavailable.

2026-12-26. Author's own check of 64145bb, not independent. Regression test failed before the fix and passes after. 3.14 median us for convert, before to after: list[Any] of 10000 12672 to 23, list[int] 2682 to 23, dict[str, Any] 13403 to 529. The mapping copy also covers scalar values. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 64145bb. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. list[Any] of 10000 12325 to 22 us, one item 5.15 to 3.65. Baselines matched, with only TEST-0118 failing on minimum dependencies.
