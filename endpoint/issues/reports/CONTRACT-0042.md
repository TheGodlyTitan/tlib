---
id: CONTRACT-0042
title: "`same_segment` calls values alike that are written differently"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/segments.py:67-68"
symbol: "same_segment"
files:
  - "src/endpoint/messages/segments.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.segments-01"
question: ""
answer: ""
note: ""
commits:
  - "874683d1730d693fd54db2690802397a0faf0306"
duplicate_of: ""
---

## Problem

The name and docstring say "written alike in a path". The shortcut answers `True` for any two equal values of one type. Equal values can be written differently: aware datetimes in two zones, `Decimal("1.0")` and `Decimal("1.00")`, `0.0` and `-0.0`. A call can then change the path text of a value that a mount fixed. It is low because no example fixes such a value.

## Evidence

Script on the unchanged source, same output on 3.12 and 3.14:
```python
a = datetime(2026,1,1,12,tzinfo=timezone.utc); b = a.astimezone(timezone(timedelta(hours=1)))
# for (a,b), (Decimal("1.0"),Decimal("1.00")), (0.0,-0.0):
print(same_segment(x, y), encode_segment(x), encode_segment(y))

class Snap(Resource[dict]):
    @operation.get("/{n}")
    def get(self, n: int, when: datetime | None = None) -> dict: ...
class Api(Client):
    HOST = "https://api.test"
    @namespace(path="/at/{when}", when=a)
    def snap(self) -> Snap: ...
t = MockTransport(); api = Api(transport=t)
# each call below is wrapped in try; the mock has no route, so it raises after recording
api.snap.get(1); api.snap.get(1, when=b); api.snap.request("GET", "/1", dict, path_params={"when": b})
print([c.url for c in t.calls])
```
```
True 2026-01-01T12:00:00+00:00 2026-01-01T13:00:00+01:00
True 1.0 1.00
True 0.0 -0.0
['https://api.test/at/2026-01-01T12:00:00+00:00/1', 'https://api.test/at/2026-01-01T13:00:00+01:00/1', 'https://api.test/at/2026-01-01T13:00:00+01:00/1']
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/segments.py:66-69`:

```python
    """
    if type(first) is type(second) and first == second:
        return True
    return encode_segment(first) == encode_segment(second)
```

## Context

- **Callers:** `same_segment` is used at `endpoint/src/endpoint/components/base.py:140`, `endpoint/src/endpoint/messages/segments.py:74`, `endpoint/src/endpoint/mounts/mount.py:195`. Found by searching for the name.

Legacy HUNT-001/messages.segments-01 · local/endpoint/hunts/001/findings.md:290 · local/endpoint/hunts/001/modules/messages.segments.md:6

`endpoint/src/endpoint/messages/segments.py:67-68`. `same_segment`, lines 67-68

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.segments.md:5, trace.md:205. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 874683d.

## Fix

Compare the text first. Use equality only for values that have no text (they rely on a marker's `encoder`).
```python
if first is second:
    return True
try:
    return encode_segment(first) == encode_segment(second)
except RequestValidationError:
    if type(first) is type(second) and first == second:
        return True
    raise
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. No public API change (`same_segment` is not top-level). Differences found: the three pairs above now give `False`, so `bind`, `request`, a declared call and a nested mount now refuse them. Equal values with no text form still pass. Cost on `check_fixed` (it runs only when a call supplies a fixed value): same object 137 -> 105 ns; equal but separate strings 151 ns -> 2.4 us; `119` against `"119"` unchanged at 2.4 us.

## Test

```python
noon = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
assert not same_segment(noon, noon.astimezone(timezone(timedelta(hours=1))))
assert not same_segment(Decimal("1.0"), Decimal("1.00"))
```
Fails on the unchanged source, passes with the fix.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

## Verified

confirmed -- output rerun on 3.12 and 3.14; the fix alone passes the suite; a declared call with an `encoder=` behaves as before, because it compares encoded values
