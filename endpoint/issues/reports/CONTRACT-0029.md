---
id: CONTRACT-0029
title: "`bind` gives an unnamed error for a refused value of a fixed name"
type: contract
severity: low
status: fixed
where: "src/endpoint/components/base.py:140"
symbol: "bind"
files:
  - "src/endpoint/components/base.py"
  - "tests/test_binding.py"
depends: []
after: []
known_as:
  - "HUNT-001/components.base-03"
question: ""
answer: ""
note: ""
commits:
  - "1fccb2050c1414a6f4c99b8c830ce03c54daec0b"
duplicate_of: ""
---

## Problem

From messages.segments-E1 (this fault). `bind(kind=None)`, `""` or `".."` on a name the mount fixed raises `RequestValidationError` from `same_segment`. It does not name the parameter. The docstring says `DefinitionError`.

## Evidence

Mount `namespace(kind="x")` on `PATH = "/t/{kind}"`:
```
bind(kind='y')  !! DefinitionError F.kind is fixed to 'x' by its mount and cannot be bound to 'y'
bind(kind=None) !! RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
bind(kind='')   !! RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/components/base.py:139-141`:

```python
        for name in self.fixed & set(params):
            if not same_segment(params[name], self.bound[name]):
                raise DefinitionError(
```

## Context

- **Callers:** `BaseComponent` is used at `endpoint/src/endpoint/components/async_component.py:23`, `endpoint/src/endpoint/components/base.py:76`, `endpoint/src/endpoint/components/base.py:116`, `endpoint/src/endpoint/components/base.py:159`, `endpoint/src/endpoint/components/base.py:281`, `endpoint/src/endpoint/components/component.py:23`, `endpoint/src/endpoint/mounts/decorators.py:19`, `endpoint/src/endpoint/mounts/decorators.py:25` and 20 more places. Found by searching for the name.
- **Same fault elsewhere:** also reported as messages.segments-E1, below.
- **Related findings:** messages.segments-02.

**messages.segments-E1, seen from `messages.segments`: `bind` gives an unnamed `RequestValidationError` for a refused value of a fixed parameter**

`BaseComponent.bind` calls `same_segment` on a fixed name. `bind(kind=None)` or `bind(kind="")` raises `RequestValidationError` that does not name the parameter. The docstring says `bind` raises `DefinitionError` for a fixed parameter bound to another value.

Verdict: confirmed -- covered by components.base-03

With the mount from 02:
```
api.items.bind(kind=None)
  RequestValidationError a value of type NoneType has no text form; pass text, or set encoder= on its marker
api.items.bind(kind="")
  RequestValidationError '' is not a path value: it is empty, '.' or '..', or has such a part between slashes
```

Legacy HUNT-001/components.base-03 · local/endpoint/hunts/001/findings.md:225 · local/endpoint/hunts/001/modules/components.base.md:235

`endpoint/src/endpoint/components/base.py:140`. `bind`, line 140

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/components.base.md:72, trace.md:132. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 1fccb20.

## Fix

Import `RequestValidationError` from `endpoint.errors`, then:
```python
for name in self.fixed & set(params):
    try:
        same = same_segment(params[name], self.bound[name])
    except RequestValidationError:
        same = False
    if not same:
        raise DefinitionError(...)  # unchanged
```

**Trade-offs and behavior changes:**

Tested alone: 1603 passed, 1 skipped; ruff and mypy pass. Only fixed names with a value that has no path text change, from `RequestValidationError` to `DefinitionError`. Code catching the former around `bind` would miss it. `request` is not changed (messages.segments-02).

## Test

```python
# api mounts PATH = "/{kind}" with namespace(kind="x")
for value in (None, "", ".."):
    with pytest.raises(DefinitionError, match="kind is fixed"):
        api.items.bind(kind=value)
```
Fails before the fix, passes after.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

## Verified

confirmed -- reproduced; applied with messages.segments-02 for the first time: no conflict, `bind` raises DefinitionError and `request` names the parameter
