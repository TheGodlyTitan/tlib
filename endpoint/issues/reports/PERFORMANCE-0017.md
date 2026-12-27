---
id: PERFORMANCE-0017
title: "StdlibAdapter resolves the same dataclass and field types for every row in a list"
type: performance
severity: low
status: fixed
where: "src/endpoint/adapters/structure.py:569-573"
symbol: "build_items"
files:
  - "src/endpoint/adapters/structure.py"
  - "tests/test_adapters.py"
depends: []
after:
  - "PERFORMANCE-0010"
known_as:
  - "submission/HUNT-004/adapters.structure-01"
question: ""
answer: ""
note: ""
commits:
  - "890c1568e04ea6745b8a2fcc7d9ad53597b6108e"
duplicate_of: ""
---

## Problem

The default adapter repeats model dispatch, generic binding and field discovery on each record in a typed list. For a page of 1,000 generic references shaped like the Pokemon example, a scratch change cut JSON decoding from 10.741 to 2.172 ms on Python 3.14. A list of generic boxes containing nested records also improved, from 20.469 to 11.967 ms.

## Evidence

Windows, 5999c726020e3be5e4c405f155e249b5ee9c3d7b. Run this script with PYTHONPATH set to the unmodified package src. It compares the current implementation and an in-memory variant in alternating order, checking equality and generic type retention before timing. Each case uses 1,000 records. Results are median milliseconds per call over six batches of two calls. Decode includes JSON parsing. Convert starts with parsed values. Neither includes transport or input generation.

```python
import json
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from timeit import timeit

from endpoint import StdlibAdapter
from endpoint.adapters import structure

@dataclass
class Item:
    id: int
    name: str
    active: bool

@dataclass
class Reference[T]:
    name: str
    url: str

@dataclass
class Page[T]:
    count: int
    results: list[Reference[T]]

@dataclass
class Box[T]:
    id: int
    data: T

adapter = StdlibAdapter()
rows    = [{"id": i, "name": f"Item {i}", "active": True} for i in range(1000)]
links   = [{"name": f"item-{i}", "url": f"/items/{i}"} for i in range(1000)]
nested  = [{"id": i, "data": row} for i, row in enumerate(rows)]
boxed   = [{"id": i, "data": i} for i in range(1000)]
original = structure.build_items
source   = Path(structure.__file__).read_text()
from pathlib import Path

def changed(source):
    insert = """    if kind is list and type(value) is list and value and type(value[0]) is dict:
        record = get_origin(member) or member
        if (type(record) is type and is_dataclass(record)
                and not is_pydantic_dataclass(record)):
            hints = member_types(member, record)
            specs = tuple(spec for spec in fields(record) if spec.init)
            from dataclasses import field
            empty = field().metadata
            if all(
                spec.metadata is empty and any(hints.get(spec.name) is s for s in SCALARS)
                for spec in specs
            ):
                names = tuple(spec.name for spec in specs)
                result = []
                for index, row in enumerate(value):
                    if (type(row) is not dict or not all(type(k) is str for k in row)
                            or tuple(row) != names):
                        result.append(build_value(row, member, f"{at}[{index}]"))
                        continue
                    try:
                        made = record(**row)
                    except REFUSALS as exc:
                        raise Mismatch(
                            f"{at}[{index}]: {record.__name__} refused it: {exc}",
                        ) from exc
                    if member is not record:
                        remember_type(made, member)
                    result.append(made)
                return result
            return [
                build_dataclass(row, member, record, f"{at}[{i}]", hints)
                for i, row in enumerate(value)
            ]
"""
    marker = "    member = members[0] if members else Any\n"
    assert source.count(marker) == 1 and insert not in source
    return source.replace(marker, marker + insert).replace(
        "def build_dataclass(value: Any, target: Any, kind: type, at: str)",
        "def build_dataclass(value: Any, target: Any, kind: type, at: str, hints=None)",
    ).replace(
        "\n    members = member_types(target, kind)\n    built:",
        "\n    members = member_types(target, kind) if hints is None else hints\n    built:",
    )


scope = vars(structure).copy()
exec(changed(source), scope)
patched = scope["build_items"]
for target, values in (
    (list[Item], rows),
    (Page[Item], {"count": 1000, "results": links}),
    (list[Box[int]], boxed),
    (list[Box[Item]], nested),
):
    body = json.dumps(values).encode()
    for call in ("adapter.decode(body, target)", "adapter.convert(values, target)"):
        structure.build_items = original
        expected = eval(call)
        times    = [[], []]
        for i in range(6):
            for j in (i % 2, 1 - i % 2):
                structure.build_items = (original, patched)[j]
                result = eval(call)
                assert expected == result
                if isinstance(result, Page):
                    assert result.__orig_class__ == Page[Item]
                    assert all(x.__orig_class__ == Reference[Item] for x in result.results)
                elif isinstance(result[0], Box):
                    assert all(x.__orig_class__ == target.__args__[0] for x in result)
                times[j].append(timeit(call, globals=globals(), number=2) * 500)
        a, b = map(median, times)
        print(target, call, f"{a:.3f} -> {b:.3f} ms, {a/b:.1f}x", flush=True)
```

Python 3.14.3 and 3.12.10 used httpx2 2.18.1, pydantic 2.14.4 and msgspec 0.23.0. The last run used Python 3.12.10 with 2.0.0, 2.4.2 and 0.18.4 respectively.

```text
env3.14
list[__main__.Item] adapter.decode(body, target) 6.550 -> 1.702 ms, 3.8x
list[__main__.Item] adapter.convert(values, target) 6.136 -> 0.991 ms, 6.2x
__main__.Page[__main__.Item] adapter.decode(body, target) 10.741 -> 2.172 ms, 4.9x
__main__.Page[__main__.Item] adapter.convert(values, target) 10.763 -> 1.636 ms, 6.6x
list[__main__.Box[int]] adapter.decode(body, target) 10.810 -> 2.159 ms, 5.0x
list[__main__.Box[int]] adapter.convert(values, target) 10.018 -> 1.633 ms, 6.1x
list[__main__.Box[__main__.Item]] adapter.decode(body, target) 20.469 -> 11.967 ms, 1.7x
list[__main__.Box[__main__.Item]] adapter.convert(values, target) 19.721 -> 12.143 ms, 1.6x
env3.12
list[__main__.Item] adapter.decode(body, target) 6.101 -> 1.549 ms, 3.9x
list[__main__.Item] adapter.convert(values, target) 5.415 -> 0.953 ms, 5.7x
__main__.Page[__main__.Item] adapter.decode(body, target) 10.320 -> 2.140 ms, 4.8x
__main__.Page[__main__.Item] adapter.convert(values, target) 9.799 -> 1.914 ms, 5.1x
list[__main__.Box[int]] adapter.decode(body, target) 10.422 -> 2.532 ms, 4.1x
list[__main__.Box[int]] adapter.convert(values, target) 10.541 -> 1.830 ms, 5.8x
list[__main__.Box[__main__.Item]] adapter.decode(body, target) 21.934 -> 11.429 ms, 1.9x
list[__main__.Box[__main__.Item]] adapter.convert(values, target) 18.582 -> 11.015 ms, 1.7x
envold
list[__main__.Item] adapter.decode(body, target) 6.947 -> 1.838 ms, 3.8x
list[__main__.Item] adapter.convert(values, target) 5.775 -> 1.015 ms, 5.7x
__main__.Page[__main__.Item] adapter.decode(body, target) 11.257 -> 2.748 ms, 4.1x
__main__.Page[__main__.Item] adapter.convert(values, target) 10.245 -> 1.728 ms, 5.9x
list[__main__.Box[int]] adapter.decode(body, target) 10.272 -> 2.485 ms, 4.1x
list[__main__.Box[int]] adapter.convert(values, target) 9.396 -> 1.665 ms, 5.6x
list[__main__.Box[__main__.Item]] adapter.decode(body, target) 18.258 -> 10.314 ms, 1.8x
list[__main__.Box[__main__.Item]] adapter.convert(values, target) 16.820 -> 9.359 ms, 1.8x
```

## Cause

`build_items` invokes `build_value` separately on every item. Even when the target is the same dataclass, each call discovers that class again. `build_dataclass` resolves member types, loops through dataclass fields, obtains wire names and constructs diagnostic paths for scalar values. The declared type cache does not cache parameter substitution for a concrete generic model.

## Context

The Pokemon example declares `Page[EntityT].results` as `list[Reference[EntityT]]` in examples/pokemon/models.py. Both blocking and awaited clients can use this adapter. PERFORMANCE-0002 avoided substitution for non-generic models. PERFORMANCE-0004 shortened scalar dispatch. PERFORMANCE-0010 concerns containers of pass-through values. This case still constructs a new model per row. Both list changes touch the same function, so serialize edits.

## Fix

Resolve the row schema once per populated list of ordinary dataclasses. For rows with plain scalar fields, no metadata and matching ordered keys, the constructor can take the dictionary directly. For nested fields reuse resolved hints and run the existing field conversion. Keep diagnostics, alias processing, defaults, custom mappings, Pydantic and generic type retention. Do not cache globally by target equality, which could confuse differently ordered unions. The proof assumes a class definition remains stable during one list conversion. Its empty-metadata identity check can conservatively miss the shortcut on other Python implementations. Keep the fallback whenever the type or row is uncertain.

## Test

Compare empty and populated lists, mismatched scalar inputs, missing and extra keys, aliases, generic references, nested models and invalid later rows. Assert that each constructor runs once, refusal errors name the index and type arguments survive. On Python 3.14 the scratch source passed 947 tests in tests/test_adapters.py, tests/test_generics.py, tests/test_execution.py and examples/pokemon/tests.

## Verified

2026-12-25. Independent calls verifier measured 1000 generic references in ms before and after. 3.14 gave 19.171 to 3.928, 3.12 gave 16.627 to 3.438 and minimum dependencies gave 12.987 to 2.813. Nested Box[Item] improved 1.6 times in all three. 50 paired controls per environment compared values or exact exception type and message for aliases, defaults, InitVar, mixed rows, mappings, nested data and refusals. The scratch change passed 947 tests on 3.14. Python 3.13 unavailable.

2026-12-26. Author's own check of 890c156, not independent. Regression test failed before the fix and passes after. Differs from the report: one field plan is read per list and used for every row, with no separate path for flat rows. 3.14 median us, before to after: 1000 Item 5767 to 2054, Ref[Item] 10019 to 2325, Box[Item] 17744 to 9007. A single record outside a list 5.6 to 6.4. 174337 odd-input cases across all ten fixes gave the same output as f0d0d80 on 3.14 and on 3.12 with minimum dependencies. Suites matched the baseline in all three environments.

2026-12-26. Independent checker passed 890c156. Its regression test fails without the source change. About 170000 generated cases matched f0d0d80 on all three environments. 1000 Item 5534 to 1935 us. A single record 5.34 to 6.07. Baselines matched, with only TEST-0118 failing on minimum dependencies.
