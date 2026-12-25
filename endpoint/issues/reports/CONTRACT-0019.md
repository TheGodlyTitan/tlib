---
id: CONTRACT-0019
title: "The two-marker error does not name the operation or parameter"
type: contract
severity: low
status: fixed
where: "src/endpoint/binding/resolve.py:149-155"
symbol: "resolve_marker"
files:
  - "src/endpoint/binding/resolve.py"
  - "tests/test_binding.py"
depends: []
after: []
known_as:
  - "HUNT-001/binding.resolve-03"
question: ""
answer: ""
note: ""
commits:
  - "2c74252c016280b117a3f4dc8027385f92288917"
duplicate_of: ""
---

## Problem

Every other error from this module names the operation. This one prints only the annotation, with every marker field, so an SDK author cannot tell which of many operations is broken.

## Evidence

Output on 3.14 for `size: Annotated[int, Query("a")] | Annotated[str, Query("b")]`:

      DefinitionError typing.Annotated[int, Query(alias='a', encoder=None,
      style=<QueryStyle.REPEAT: 'repeat'>, send_none=False, spread=False)] |
      typing.Annotated[str, Query(alias='b', ...)] holds two parameter markers;
      write one around the whole union

**Shared by every finding in this report:**

The unchanged copy passed first. Line numbers are those of `src/endpoint/binding/resolve.py`. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

## Cause

The code at fault, as it was when this was found. **Problem** says how it goes wrong.

`endpoint/src/endpoint/binding/resolve.py:148-156`:

```python
    """
    try:
        explicit = annotated_marker(annotation)
    except UNRESOLVED as exc:
        raise DefinitionError(
            f"{qualname!r} annotates {name!r} with a type alias that cannot "
            f"be resolved at runtime: {exc}",
        ) from exc

```

`endpoint/src/endpoint/binding/resolve.py:217-219`:

```python
    if len(found) > 1:
        raise DefinitionError(
            f"{annotation!r} holds two parameter markers; write one around "
```

## Context

- **Callers:** `resolve_marker` is used at `endpoint/src/endpoint/binding/resolve.py:95`; `annotated_marker` is used at `endpoint/src/endpoint/binding/resolve.py:150`, `endpoint/src/endpoint/binding/resolve.py:235`. Found by searching for the name.

Legacy HUNT-001/binding.resolve-03 · local/endpoint/hunts/001/findings.md:187 · local/endpoint/hunts/001/modules/binding.resolve.md:146

`endpoint/src/endpoint/binding/resolve.py:149-155`, `endpoint/src/endpoint/binding/resolve.py:218`. `resolve_marker`, lines 149-155; `annotated_marker`, line 218

Baseline e69ba4588b2f. Recorded outcome fixed. See original/modules/binding.resolve.md:52, trace.md:88. Raised low, verdict confirmed, first check passed, changes src+test, side effect -. Converted scope is historical. Legacy commits 2c74252.

## Fix

In `resolve_marker`, add a clause before `except UNRESOLVED`:

      except DefinitionError as exc:
          raise DefinitionError(f"{qualname!r} annotates {name!r}: {exc}") from exc

**Trade-offs and behavior changes:**

The message gains a prefix. The class is unchanged and the existing `match="two parameter markers"` still passes. Each fix was applied alone to a full copy. It passed the whole `tests` folder on 3.14 (1603 passed, 1 skipped) and 3.12 (1601 passed, 3 skipped), `ruff check src` and mypy. No fix depends on another.

## Test

In `test_a_union_of_two_markers_is_refused`, match `"list' annotates 'size'.*two parameter markers"`.

The hunt named no test file. `endpoint/tests/test_binding.py` is where tests of this code are now.

## Verified

confirmed -- reproduced on 3.12 and 3.14; fix and test pass
