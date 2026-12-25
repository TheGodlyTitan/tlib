---
id: CONTRACT-0076
title: "A mount that fixes a value to `None` over one already set raises the wrong kind of error"
type: contract
severity: low
status: fixed
where: "src/endpoint/mounts/declared.py:218"
symbol: "Mount.__get__"
files:
  - "src/endpoint/mounts/declared.py"
  - "tests/test_layers.py"
depends: []
after: []
known_as:
  - "HUNT-002/mounts.declared-01"
question: ""
answer: ""
note: ""
commits:
  - "278f50dccfb25191f990716301b2396a74531ff1"
duplicate_of: ""
---

## Problem

A nested mount fixes a path value to `None`, `""` or `".."`, where an outer one has already set it.

- **Actual:** `RequestValidationError` about text, which names neither the mount nor the parameter.
- **Expected:** the `DefinitionError` that any other second value gives, which `Raises` promises.
- **Who meets it:** nobody realistic: it takes a second mount for the same name, with a value that has no path text, or `bind(shelf=None)` above a mount that fixes `shelf`.

## Evidence

```python
from endpoint import Client, Resource, mount, operation
from endpoint.testing import MockTransport

class Pages(Resource):
    @operation.get("/x")
    def find(self) -> int: ...

class Shelf(Resource):
    @mount("/pages", shelf="b")
    def other(self) -> Pages: ...
    @mount("/pages", shelf=None)
    def empty(self) -> Pages: ...

class Api(Client):
    @mount("/{shelf}")
    def shelf(self) -> Shelf: ...

shelf = Api("https://h.test", transport=MockTransport()).shelf.bind(shelf="a")
for name in ("other", "empty"):
    try: getattr(shelf, name)
    except Exception as exc: print(type(exc).__name__, "|", exc)
```

```text
DefinitionError | @mount 'other' fixes shelf to 'b', but 'a' is already bound above it
RequestValidationError | a value of type NoneType has no text form; pass text, or set encoder= on its marker
```

Python 3.14.3 and 3.12.10, the same output, with httpx2 2.18.1, Pydantic 2.14.4 and msgspec 0.23.0. The oldest supported versions, on 3.12, give the same.

## Cause

`__get__` compares the two with `same_segment`, which raises for a value with no text.

## Context

- **Callers:** reading any mount
- **Same fault elsewhere:** `BaseComponent.bind` had the same fault and catches it (`components/base.py:170`)
- **Must keep working:** two equal values are accepted
- **Useful:** the `try` in `bind`

Legacy HUNT-002/mounts.declared-01 · local/endpoint/hunts/002/findings.md:127 · local/endpoint/hunts/002/modules/mounts.declared.md:6

`endpoint/src/endpoint/mounts/declared.py:218`, `Mount.__get__`

Baseline 6d97b68b0d02. Recorded outcome open.

HUNT-001/U-66 · remaining.md:255 · **U-66**, `mounts.declared`: A nested mount that fixes a value with no path text (`None`) over an already fixed one raises `RequestValidationError` instead of `DefinitionError`, and names neither the mount nor the parameter. From messages.segments-01.

## Fix

Use the same `try` as `bind`, and import `RequestValidationError` from `endpoint.errors`.

```python
            if name not in bound:
                continue
            try:
                same = same_segment(bound[name], value)
            except RequestValidationError:  # It has no text to compare.
                same = False
            if not same:
```

- **Tried:** yes, with every other fix proposed for the entries added after the first sweep in one scratch copy: the script shows the expected result, the full suite passes on 3.14 (3039 passed) and 3.12 (3031 passed), and ruff and mypy are clean
- **Behavior changes:** the class of this error only
- **Trade-offs:** none
- **Rejected:** none

## Test

In `endpoint/tests/test_layers.py`: the second mount of the script raises `DefinitionError` naming the mount and the parameter.

## Verified

Ran the script on 3.12, 3.14 and the oldest dependencies: the output is as shown. Also `""`, `".."` and a bound `None`: each raised `RequestValidationError` and raises `DefinitionError` with the fix, while equal values are still accepted. Added the missing import and the `bind` route. The full suite passes with the fix.

2026-12-25. A fresh Opus checker passed it on Python 3.12, 3.14 and the oldest dependencies. With the source undone 24 cases fail. Over 37 by 37 values, bound or mounted, in both modes, every pair accepted before still is. Integrated baseline at 2099786536831f4ac992154c0813c13598f53e7d: 3830 passed, 22 skipped, 2 xfailed on 3.12.10; 3851 passed, 1 skipped, 2 xfailed on 3.14.3; ruff, mypy, pyright and docstrings clean.
