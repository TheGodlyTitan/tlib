---
id: PERFORMANCE-0016
title: "CSV encoding sends every plain string cell through scalar conversion"
type: performance
severity: low
status: fixed
where: "src/endpoint/codecs/csv_codec.py:28-30"
symbol: "cell_text"
files:
  - "src/endpoint/codecs/csv_codec.py"
  - "tests/test_codecs.py"
depends: []
after: []
known_as:
  - "submission/HUNT-004/codecs.csv_codec-01"
question: ""
answer: ""
note: ""
commits:
  - "9a0df5e6b1139c9652fea34969523c0538b3c693"
duplicate_of: ""
---

## Problem

CSVCodec.encode spends time inspecting the type of every cell even when every value is already text. A 1,000-row, eight-column body fell from 6.86 to 4.33 ms on Python 3.14.

## Evidence

Run with PYTHONPATH pointing at the scratch endpoint/src from 5999c726020e3be5e4c405f155e249b5ee9c3d7b before and after the change below. Windows. The three HUNT-004 binding and encoding sketches ran together, each on a distinct measured path.

~~~python
from statistics import median
from timeit import repeat

from endpoint import CSVCodec

codec = CSVCodec()
for size, count in ((1, 1000), (100, 100), (1000, 10)):
    data = [dict.fromkeys("abcdefgh", "value") for i in range(size)]
    assert codec.decode(codec.encode(data)) == data
    samples = repeat("codec.encode(data)", globals=globals(), number=count, repeat=7)
    print(size, round(median(samples) * 1e6 / count, 3))
~~~

Median microseconds per call before / after across seven batches, by row count. Current httpx2, msgspec and pydantic versions were 2.18.1, 0.23.0 and 2.14.4. Minimum versions were 2.0.0, 0.18.4 and 2.4.2. Python 3.13 unavailable.

| Python | 1 | 100 | 1000 |
|---|---|---|---|
| 3.14.3 | 14.321 / 12.252 | 680.559 / 437.794 | 6859.41 / 4333.42 |
| 3.12.10 | 12.647 / 10.352 | 651.48 / 393.486 | 6699.65 / 3888.96 |
| 3.12.10 minimum | 12.781 / 10.606 | 665.259 / 460.526 | 6517.97 / 4800.04 |

## Cause

cell_text delegates every non-None value to query_scalar, which checks enums, booleans and temporal types before converting a plain string back to itself.

## Context

HUNT-004. CSVCodec.encode serves both modes. Leave query_scalar intact for all other types including str subclasses, whose own conversion may matter. This concerns only writing cells. It does not change handling of empty header names or quoted input on decode.

## Fix

At the top of cell_text before its existing return, insert the following guard.

~~~python
    if type(value) is str:
        return value
~~~

## Test

Check byte equality for plain text, quoting, Unicode, str subclasses, enums, None and boolean cells. Compare throughput on string-heavy rows. The three scratch changes passed 1,083 tests on 3.14.3 across test_core, test_binding, test_adapters, test_encoding and test_codecs.

## Verified

2026-12-25. Independent decode verifier reproduced with a fresh copy. Median microseconds before and after on 3.14, 3.12 and 3.12 with minimum versions respectively. Encoding 1000 rows of eight strings took 13758.1 to 10429.71, 13353.56 to 8268.79 and 12072.5 to 5582.96. The complete round trip preserved the input. 1153 tests passed on patched 3.14. Python 3.13 unavailable.

2026-12-26. Author's own check of 9a0df5e, not independent. Regression test failed before the fix and passes after. 3.14 median us, before to after: 1000 rows 6735 to 4124, one row 14.0 to 11.2. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 9a0df5e. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 1000 rows 6768 to 4004 us, one row 13.8 to 11.0. Baselines matched, with only TEST-0118 failing on minimum dependencies.
