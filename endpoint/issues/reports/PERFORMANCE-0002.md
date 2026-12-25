---
id: PERFORMANCE-0002
title: "Every object fills every field's type, even for a class with no parameters"
type: performance
severity: low
status: fixed
where: "src/endpoint/adapters/fields.py:40-44"
symbol: "member_types"
files:
  - "src/endpoint/adapters/fields.py"
  - "tests/test_adapters.py"
depends:
  - "TEST-0005"
after: []
known_as:
  - "HUNT-001/adapters.fields-05"
question: ""
answer: ""
note: ""
commits:
  - "afdb6719171ac24742a87c80f896946903afc087"
duplicate_of: ""
---

## Problem

`member_types` runs for every dataclass and `TypedDict` object decoded. It calls `fill_type` for each field, although a class with no type parameters and no generic base has nothing to fill.

## Evidence

10,000 dataclasses of ten fields, best of 7, three alternating runs each:

```python
import json, time
@dataclass
class R:
    a: int; b: str; c: str; d: float; e: bool
    f: str | None; g: int | None; h: list[str]; i: str; j: str
row = dict(a=1, b="x", c="y", d=1.5, e=True, f=None, g=3, h=["a", "b"], i="q", j="z")
rows = json.loads(json.dumps([row] * 10000))
best = []
for _ in range(7):
    t = time.perf_counter(); build(rows, list[R]); best.append(time.perf_counter() - t)
print(round(min(best) * 1000, 1))
```
```
3.12: before 339.8, 352.1, 353.4 ms   after 304.0, 315.6, 308.7 ms
3.14: before 353.7, 351.1, 349.3 ms   after 317.0, 318.1, 309.9 ms
```

**Shared by every finding in this report:**

All fixes below were tested one at a time in their own copy, on Python 3.14:
full `tests` 1603 passed, 1 skipped; `ruff check src` and `mypy src` pass. On
3.12: 1601 passed, 3 skipped. The example tests (433) pass too. The fixes were
not tested together.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/adapters/fields.py:39-45`:

```python
    """
    filled = dict(zip(getattr(kind, "__parameters__", ()), get_args(target)))
    return {
        name: fill_type(hint, filled)
        for name, hint in declared_types(kind).items()
    }

```

## Context

- **Callers:** `member_types` is used at `endpoint/src/endpoint/adapters/fields.py:76`, `endpoint/src/endpoint/adapters/structure.py:99`, `endpoint/src/endpoint/adapters/structure.py:129`. Found by searching for the name.
- **Related findings:** adapters.fields-04.

Legacy HUNT-001/adapters.fields-05 · local/endpoint/hunts/001/findings.md:120 · local/endpoint/hunts/001/modules/adapters.fields.md:548

`endpoint/src/endpoint/adapters/fields.py:40-44`. `member_types`, lines 40-44

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/adapters.fields.md:235, trace.md:17. Raised low, verdict confirmed, first check passed, changes src, side effect -. Converted scope is historical. Legacy commits afdb671.

## Fix

```python
    parameters = getattr(kind, "__parameters__", ())
    if not parameters and not getattr(kind, "__orig_bases__", None):
        return dict(declared_types(kind))
    filled = dict(zip(parameters, get_args(target)))
```

**Trade-offs and behavior changes:**

Three more lines for about 10% on large responses. A field written as a bare generic alias stays the alias where it became `Alias[Any]`; the walk treats both alike. With adapters.fields-04 this still holds, since a class with no parameters and no generic base has no default to apply.

## Test

None needed; behavior does not change.

The hunt named no test file. `endpoint/tests/test_adapters.py` is where tests of this code are now.

## Verified

confirmed -- measured, best of 25, three alternating runs: 343-355 ms before, 302-306 ms after on 3.12 and 3.14; full tests pass

2026-12-24. The report described a real fault: independent check of the recorded fix follows.

2026-12-24. Independent check passed. Decoding 100 plain ten-field objects calls `fill_type` 0 times, against 1000 before. Counted, not timed. Behavior is unchanged, so no test guards it. Snapshot 52ba996 on Python 3.14.3 and 3.12.10 with current dependencies, and 3.12.10 with httpx2 2.0.0, Pydantic 2.4.2 and msgspec 0.18.4. Baseline: 3475 passed, 1 skipped, 2 xfailed on 3.14.3 and 3461 passed, 15 skipped, 2 xfailed on 3.12.10. A deliberate failure in the copy was caught.
