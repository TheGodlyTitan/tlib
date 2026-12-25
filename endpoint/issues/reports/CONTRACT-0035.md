---
id: CONTRACT-0035
title: "The docstring leaves out DefinitionError"
type: contract
severity: low
status: fixed
where: "src/endpoint/messages/addresses.py:42-46"
symbol: "fill_address"
files:
  - "src/endpoint/messages/addresses.py"
  - "tests/test_messages.py"
depends: []
after: []
known_as:
  - "HUNT-001/messages.addresses-04"
question: ""
answer: ""
note: ""
commits:
  - "509513fb3c131eb1764dcb1a75cf3a34ad4666ce"
duplicate_of: ""
---

## Problem

"Raises" lists only `RequestValidationError`. A relative path can also raise `DefinitionError`, from `parse` (malformed or repeated placeholder) and from `join` (same placeholder as the prefix). These are not subclasses of each other, so a caller catching the listed one misses it.

## Evidence

```
'/items/{id'        -> DefinitionError path '/items/{id' contains a malformed placeholder; ...
'/{a}/{a}'          -> DefinitionError path '/{a}/{a}' repeats the placeholder(s) a; ...
'/{a}' under /x/{a} -> DefinitionError cannot mount '/{a}' under '/x/{a}': ...
```

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/messages/addresses.py:41-47`:

```python

    Raises
    ------
    `RequestValidationError`
        If `values` names no placeholder of the path, or a placeholder has
        no value.
    """
```

## Context

- **Callers:** `fill_address` is used at `endpoint/src/endpoint/clients/base.py:282`, `endpoint/src/endpoint/components/base.py:210`. Found by searching for the name.
- **Related findings:** messages.addresses-02.

Legacy HUNT-001/messages.addresses-04 · local/endpoint/hunts/001/findings.md:260 · local/endpoint/hunts/001/modules/messages.addresses.md:267

`endpoint/src/endpoint/messages/addresses.py:42-46`. `fill_address`, lines 42-46

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/messages.addresses.md:116, trace.md:172. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 509513f.

## Fix

Add to "Raises":
```
`DefinitionError`
    If the path of a relative URL is malformed, repeats a placeholder,
    or shares one with `prefix`.
```
  After messages.addresses-02, drop "of a relative URL". Alone, this passes `tests`, ruff and mypy.

**Trade-offs and behavior changes:**

None. Docstring only. No code changes.

## Test

`pytest.raises(DefinitionError)` on `fill_address(PathTemplate.parse("/x/{a}"), "/{a}", {}, {})`.

The hunt named no test file. `endpoint/tests/test_messages.py` is where tests of this code are now.

## Verified

confirmed -- the three `DefinitionError` cases rerun; the class is not a `RequestValidationError`
